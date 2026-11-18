"""What the web process keeps: the counters behind the quotas, a ledger of what it accepted, and
the queue the worker empties (DEVELOPMENT_PLAN.md §4, §15.6).

No submission stays here. An accepted one sits in queue/ until the worker has pushed it, and the
ledger keeps only its id, team, time and size -- the numbers the limits hang on.

Every limit is checked and counted in one transaction (BEGIN IMMEDIATE): a limit that is checked,
then awaited, then counted is not a limit (Playbook §3.6), and tests/test_service.py fires the
requests at once to hold that.

**Two users write this database.** The web process, and the worker, which takes off the ledger
what is no longer in the repository (forget() below, DEVELOPMENT_PLAN.md §23.6). They share a
group, so the file has to be writable for it. SQLite creates the file under the process's umask
and gives the files it puts next to it (-wal, -shm) the mode of the database: a database that the
group may only read is one the worker cannot write, and worse, the -wal and -shm files it leaves
behind while trying are then its own and closed to the web process, and every submission after
that fails (found in the server repository's VM on 2026-11-18). Hence MODE, and hence forget()
does not open a database it could not write.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import stat
from contextlib import closing
from pathlib import Path

import rules

SCHEMA = """
CREATE TABLE IF NOT EXISTS attempts (
    slug TEXT NOT NULL, day TEXT NOT NULL, team TEXT NOT NULL, n INTEGER NOT NULL,
    PRIMARY KEY (slug, day, team)
);
CREATE TABLE IF NOT EXISTS accepted (
    id TEXT PRIMARY KEY, slug TEXT NOT NULL, team TEXT NOT NULL, shown TEXT NOT NULL,
    received TEXT NOT NULL, day TEXT NOT NULL, bytes INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS accepted_by_day ON accepted (slug, day);
"""


# Owner and group read and write, nobody else: see the head of this file.
MODE = 0o660
DATABASE = "state.sqlite"


class LedgerClosed(Exception):
    """The ledger is not there or not writable for this process. Nothing was opened."""


def forget(state_dir: Path, sids: list[str]) -> int:
    """Take submissions off the ledger, from a process that is not the web process: the worker.
    Returns how many were known.

    It opens the database only if it could also write it and the directory around it. Opening a
    WAL database creates files next to it; done without the right to write the database itself,
    that leaves files behind that lock the web process out.
    """
    db = Path(state_dir) / DATABASE
    if (
        not db.is_file()
        or not os.access(db, os.W_OK)
        or not os.access(db.parent, os.W_OK)
    ):
        raise LedgerClosed("the ledger is not writable for this process")
    with closing(sqlite3.connect(db, timeout=30, isolation_level=None)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        n = sum(
            conn.execute("DELETE FROM accepted WHERE id=?", (sid,)).rowcount
            for sid in sids
        )
        conn.execute("COMMIT")
        return n


class Store:
    def __init__(self, state_dir: Path) -> None:
        self.dir = Path(state_dir)
        self.queue = self.dir / "queue"
        self.incoming = self.dir / "incoming"
        for d in (self.dir, self.queue, self.incoming):
            d.mkdir(parents=True, exist_ok=True)
        self.db = self.dir / DATABASE
        with closing(self._connect()) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(SCHEMA)
        self.share()

    def share(self) -> None:
        """Make the database writable for the group, whatever the umask it was created under."""
        for path in (self.db, Path(f"{self.db}-wal"), Path(f"{self.db}-shm")):
            try:
                if stat.S_IMODE(path.stat().st_mode) != MODE:
                    os.chmod(path, MODE)
            except OSError:
                # Not there, or not this process's file: whoever owns it sets its mode.
                pass

    def _connect(self) -> sqlite3.Connection:
        # Autocommit, so that the transactions below are exactly the ones written out.
        return sqlite3.connect(self.db, timeout=30, isolation_level=None)

    # ------------------------------------------------------------------ the team's ten a day

    def reserve(self, slug: str, team: str, day: str) -> int | None:
        """Count one attempt of this team today. Returns how many it has left afterwards, or None
        if today's are used up (and then nothing was counted)."""
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            # Yesterday's counters are of no use to anybody; without this a new name a day would
            # leave a row forever.
            conn.execute(
                "DELETE FROM attempts WHERE slug=? AND day<?", (slug, day)
            )
            row = conn.execute(
                "SELECT n FROM attempts WHERE slug=? AND day=? AND team=?",
                (slug, day, team),
            ).fetchone()
            used = row[0] if row else 0
            if used >= rules.TEAM_PER_DAY:
                conn.execute("ROLLBACK")
                return None
            conn.execute(
                "INSERT INTO attempts (slug, day, team, n) VALUES (?, ?, ?, 1) "
                "ON CONFLICT (slug, day, team) DO UPDATE SET n = n + 1",
                (slug, day, team),
            )
            conn.execute("COMMIT")
            return rules.TEAM_PER_DAY - used - 1

    def release(self, slug: str, team: str, day: str) -> None:
        """Give an attempt back: the refusal was the service's, not the file's (§4.2)."""
        with closing(self._connect()) as conn:
            conn.execute(
                "UPDATE attempts SET n = n - 1 WHERE slug=? AND day=? AND team=? AND n > 0",
                (slug, day, team),
            )

    # --------------------------------------------------- the competition's limits, and the ledger

    def accept(
        self,
        *,
        sid: str,
        slug: str,
        team: str,
        shown: str,
        received: str,
        day: str,
        size: int,
    ) -> str | None:
        """Enter a submission in the ledger if the competition has room for it. Returns None when
        it is entered, else the key of the refusal."""
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            today = conn.execute(
                "SELECT COUNT(*) FROM accepted WHERE slug=? AND day=?",
                (slug, day),
            ).fetchone()[0]
            count, stored = conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(bytes), 0) FROM accepted WHERE slug=?",
                (slug,),
            ).fetchone()
            refusal = None
            if (
                count >= rules.STORED_MAX
                or stored >= rules.BYTES_MAX
                or stored + size > rules.BYTES_RESERVE
            ):
                refusal = "sub.full"
            elif today >= rules.ALL_PER_DAY:
                refusal = "sub.quota.day"
            if refusal:
                conn.execute("ROLLBACK")
                return refusal
            conn.execute(
                "INSERT INTO accepted (id, slug, team, shown, received, day, bytes) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (sid, slug, team, shown, received, day, size),
            )
            conn.execute("COMMIT")
            return None

    def forget(self, sids: list[str]) -> int:
        """Take submissions out of the ledger: what the moderation discarded no longer counts
        against the limits (§4.7). Returns how many were known."""
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            n = sum(
                conn.execute("DELETE FROM accepted WHERE id=?", (sid,)).rowcount
                for sid in sids
            )
            conn.execute("COMMIT")
            return n

    def totals(self, slug: str) -> tuple[int, int]:
        """(submissions, bytes) the ledger holds for this competition."""
        with closing(self._connect()) as conn:
            return tuple(
                conn.execute(
                    "SELECT COUNT(*), COALESCE(SUM(bytes), 0) FROM accepted WHERE slug=?",
                    (slug,),
                ).fetchone()
            )

    # -------------------------------------------------------------------------------- the queue

    def stage(self, sid: str, files: dict[str, bytes]) -> Path:
        """Write the files of a submission where the worker does not look yet."""
        target = self.incoming / sid
        for name, data in files.items():
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return target

    def enqueue(self, sid: str, meta: dict) -> Path:
        """Hand a staged submission to the worker: one rename, so it never sees half of one."""
        staged = self.incoming / sid
        (staged / "meta.json").write_text(
            json.dumps(meta, indent=2, ensure_ascii=False, sort_keys=True)
            + "\n",
            encoding="utf-8",
        )
        os.rename(staged, self.queue / sid)
        return self.queue / sid

    def discard(self, sid: str) -> None:
        shutil.rmtree(self.incoming / sid, ignore_errors=True)

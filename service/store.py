"""What the web process keeps: the counters behind the quotas, a ledger of what it accepted, and
the queue the worker empties (DEVELOPMENT_PLAN.md §4, §15.6).

No submission stays here. An accepted one sits in queue/ until the worker has pushed it, and the
ledger keeps only its id, team, time and size -- the numbers the limits hang on.

Every limit is checked and counted in one transaction (BEGIN IMMEDIATE): a limit that is checked,
then awaited, then counted is not a limit (Playbook §3.6), and tests/test_service.py fires the
requests at once to hold that.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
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


class Store:
    def __init__(self, state_dir: Path):
        self.dir = Path(state_dir)
        self.queue = self.dir / "queue"
        self.incoming = self.dir / "incoming"
        for d in (self.dir, self.queue, self.incoming):
            d.mkdir(parents=True, exist_ok=True)
        self.db = self.dir / "state.sqlite"
        with closing(self._connect()) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(SCHEMA)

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
            conn.execute("DELETE FROM attempts WHERE slug=? AND day<?", (slug, day))
            row = conn.execute("SELECT n FROM attempts WHERE slug=? AND day=? AND team=?", (slug, day, team)).fetchone()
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
            conn.execute("UPDATE attempts SET n = n - 1 WHERE slug=? AND day=? AND team=? AND n > 0", (slug, day, team))

    # --------------------------------------------------- the competition's limits, and the ledger

    def accept(self, *, sid: str, slug: str, team: str, shown: str, received: str, day: str, size: int) -> str | None:
        """Enter a submission in the ledger if the competition has room for it. Returns None when
        it is entered, else the key of the refusal."""
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            today = conn.execute("SELECT COUNT(*) FROM accepted WHERE slug=? AND day=?", (slug, day)).fetchone()[0]
            count, stored = conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(bytes), 0) FROM accepted WHERE slug=?", (slug,)
            ).fetchone()
            refusal = None
            if count >= rules.STORED_MAX or stored >= rules.BYTES_MAX or stored + size > rules.BYTES_RESERVE:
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
            n = sum(conn.execute("DELETE FROM accepted WHERE id=?", (sid,)).rowcount for sid in sids)
            conn.execute("COMMIT")
            return n

    def totals(self, slug: str) -> tuple[int, int]:
        """(submissions, bytes) the ledger holds for this competition."""
        with closing(self._connect()) as conn:
            return tuple(
                conn.execute("SELECT COUNT(*), COALESCE(SUM(bytes), 0) FROM accepted WHERE slug=?", (slug,)).fetchone()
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
            json.dumps(meta, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
        )
        os.rename(staged, self.queue / sid)
        return self.queue / sid

    def discard(self, sid: str) -> None:
        shutil.rmtree(self.incoming / sid, ignore_errors=True)

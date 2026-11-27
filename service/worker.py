"""The worker: what is queued becomes commits in the submissions repository.

    uv run python -m service.worker --state DIR --clone DIR --remote URL [--branch submissions]

One commit per submission (DEVELOPMENT_PLAN.md §15.6), on a branch of its own, with the time the
web process received it as author and committer date -- the time is set on this side, not by a
stranger's clock (§15.1). Each submission is a directory of its own:

    <slug>/submissions/<team key>/<id>/submission.csv, code/..., meta.json

A queued submission is removed only after the push has succeeded. A run that dies in between is
repeated without harm: what is already committed is not committed twice, and the push is retried.

This is the only process that talks to the outside, and the only one that holds the key
(§15.5.3); how git finds it (GIT_SSH_COMMAND) is the unit's business, not this file's.

**It does not trust the queue** (§19.10). The web process faces the outside; if it were taken
over, what it writes into the queue would be the way to this process and its key. So nothing in a
queued submission is used as it stands: every name is matched against service/shape.py, links are
refused, only the listed files are read (never a tree copied), every directory is opened once and
read through its descriptor (never through a path a second time), and the target is built from the
checked parts. What does not pass is set aside in the queue as .refused-<id> and the run ends
with a failure, so that somebody looks.

Nothing of a submission reaches the journal: a failed git call is reported by its step and its
status, never with its arguments, which carry the team's name.

**It follows the repository, also backwards** (§23). The owner can erase a submission from the
history of the branch and push that with force. This clone then must neither bring it back nor
keep it: only what was committed here and not yet pushed is put on top of the new history
(prepare), and after every run whatever no branch reaches any more is thrown away at once
(forget). A run with an empty queue does just that.

**It erases what the moderation page on the server was asked to** (§23.6). That page has no key;
it leaves a request (service/erasure.py), and this process, which has the key, writes the branch
anew without the submission and pushes that with force (service/history.py). A request is
trusted as little as the queue: three checked fields, and the path is built from them.

**It tells the ledger what is gone.** Whatever submission was in this clone's tree before the
run and is not after it -- erased here, erased by the owner, or discarded by the moderation --
is taken off the web process's ledger, so its row no longer names a team that asked to be
forgotten and no longer counts against the limits (§4.7). What it could not tell the ledger it
writes down in its own clone (OWED) and tells it in the next run: after a run that failed at
this last step the tree no longer shows that anything is gone.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import rules

from service import discard, erasure, history, shape, teams

IDENTITY = {
    "GIT_AUTHOR_NAME": "compete",
    "GIT_AUTHOR_EMAIL": "compete@noreply.invalid",
    "GIT_COMMITTER_NAME": "compete",
    "GIT_COMMITTER_EMAIL": "compete@noreply.invalid",
    # Nobody's configuration but the clone's own, and never a question on a terminal.
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_TERMINAL_PROMPT": "0",
}
# No hook and no file-system monitor: both are ways to make git run a program.
HARDENED = ("-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false")
# The submissions repository is another repository: the one of the code does not protect it.
GITIGNORE = "# The hidden labels never belong here, not even for a moment (DEVELOPMENT_PLAN.md §15.5.2).\nground_truth.csv\n"
REFUSED = ".refused-"
# Inside the clone's .git, where git keeps nothing of its own under this name: the ids the ledger
# has not been told about yet.
OWED = "compete-ledger-owed"


# The steps that talk to GitHub, and the pauses before each further try (DEVELOPMENT_PLAN.md
# §19.12): fetch and push failed now and then at the full and the half hour, and the next run
# went through. Three tries take about a minute more, far under the unit's five; a fault that
# stays (key gone, repository gone) still ends the run with status 1, which the watch sees.
NETWORK = frozenset({"fetch", "push"})
PAUSES = (15, 45)
pause: Callable[[float], None] = time.sleep
# What git says about a failed fetch or push goes into the journal: the first few lines, each one
# short, and no path inside the submissions tree (it would carry a team's key).
SAID_LINES = 3
SAID_WIDTH = 160
IN_TREE = re.compile(r"\S*submissions/\S*")


def said(stderr: str | bytes, step: str) -> str:
    """What git wrote about a failed *step*, fit for the journal: for fetch and push the first
    lines, printable only, shortened, paths of submissions blanked; for every other step nothing,
    because its arguments and its words can name a team."""
    if step not in NETWORK:
        return ""
    text = (
        stderr.decode("utf-8", "replace")
        if isinstance(stderr, bytes)
        else stderr
    )
    lines = []
    for line in text.splitlines():
        line = "".join(c for c in line if c.isprintable()).strip()
        if line:
            line = IN_TREE.sub("[…]", line)
            lines.append(
                line
                if len(line) <= SAID_WIDTH
                else line[: SAID_WIDTH - 1] + "…"
            )
        if len(lines) == SAID_LINES:
            break
    return " | ".join(lines)


class GitFailed(Exception):
    """A git call that did not succeed. Says which step and which status, and for fetch and push
    what git said about it (said()), nothing else: the arguments name a team, and this text ends
    up in the journal."""

    def __init__(self, step: str, status: int, words: str = "") -> None:
        self.step, self.status, self.words = step, status, words
        super().__init__(
            f"git {step} failed with status {status}"
            + (f" ({words})" if words else "")
        )


def tried(step: str, attempt: Callable[[], tuple[int, str | bytes]]) -> None:
    """Run *attempt* (status, stderr); for fetch and push again after each of PAUSES, saying so
    on the error channel. Raises GitFailed with the last status if no try went through."""
    waits = list(PAUSES) if step in NETWORK else []
    while True:
        status, stderr = attempt()
        if not status:
            return
        failure = GitFailed(step, status, said(stderr, step))
        if not waits:
            raise failure
        wait = waits.pop(0)
        print(
            f"service.worker: {failure}; trying again in {wait} s",
            file=sys.stderr,
            flush=True,
        )
        pause(wait)


class Refused(Exception):
    """A queued submission that is not what the web process writes."""


def git(
    clone: Path, *args: str, date: str = "", check: bool = True
) -> subprocess.CompletedProcess:
    env = {**os.environ, **IDENTITY}
    if date:
        env |= {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
    done: subprocess.CompletedProcess | None = None

    def attempt() -> tuple[int, str]:
        nonlocal done
        done = subprocess.run(
            ["git", *HARDENED, "-C", str(clone), *args],
            env=env,
            capture_output=True,
            text=True,
        )
        return (done.returncode if check else 0), done.stderr

    tried(args[0], attempt)
    assert done is not None
    return done


def plumbing(clone: Path) -> Callable[..., Any]:
    """How service/history.py calls git in this clone: hardened like git() above, output as
    bytes, and a failure named by its step only."""

    def run(
        *args: str, env: dict | None = None, data: bytes | None = None
    ) -> bytes:
        out = b""

        def attempt() -> tuple[int, bytes]:
            nonlocal out
            done = subprocess.run(
                ["git", *HARDENED, "-C", str(clone), *args],
                env={**os.environ, **IDENTITY, **(env or {})},
                input=data,
                capture_output=True,
            )
            out = done.stdout
            return done.returncode, done.stderr

        tried(args[0], attempt)
        return out

    return run


def has(clone: Path, ref: str) -> bool:
    return (
        git(
            clone, "rev-parse", "--verify", "--quiet", ref, check=False
        ).returncode
        == 0
    )


def prepare(clone: Path, remote: str, branch: str) -> None:
    """A clone that stands on the remote branch, with anything not yet pushed on top of it."""
    if not (clone / ".git").is_dir():
        clone.mkdir(parents=True, exist_ok=True)
        git(clone, "init", "--quiet", "--initial-branch", branch)
        git(clone, "remote", "add", "origin", remote)
    tracking = f"refs/remotes/origin/{branch}"
    # Where the remote stood when this clone last looked: everything up to there has been pushed.
    before = git(
        clone, "rev-parse", "--verify", "--quiet", tracking, check=False
    ).stdout.strip()
    git(clone, "fetch", "--quiet", "origin")
    if has(clone, tracking):
        if has(clone, "HEAD") and before:
            # The moderation works on the same branch; its commits come first. Put on top is
            # only what was committed here since the last look, never the whole old history:
            # if a submission was erased from the branch, a plain rebase would find its commit
            # missing over there and bring it back.
            git(
                clone, "rebase", "--quiet", "--onto", f"origin/{branch}", before
            )
        elif has(clone, "HEAD"):
            git(clone, "rebase", "--quiet", f"origin/{branch}")
        else:
            git(clone, "checkout", "--quiet", "-B", branch, f"origin/{branch}")
    elif not has(clone, "HEAD"):
        (clone / ".gitignore").write_text(GITIGNORE, encoding="utf-8")
        git(clone, "add", "--", ".gitignore")
        git(clone, "commit", "--quiet", "-m", "Abgabe-Depot angelegt")


def forget(clone: Path) -> None:
    """Throw away what no branch reaches any more, now. git keeps old commits in the reflog and
    as loose objects for weeks; a submission that was erased from the history would lie here
    until then, readable for whoever reads this directory."""
    history.purge(plumbing(clone), clone / ".git")


def carry_out(clone: Path, branch: str, requests: int) -> int:
    """Erase what was asked for (service/erasure.py) and remove each request once it is done.
    Returns how many requests were carried out. What is not a request is set aside.

    *requests* is the open directory; like the queue it is read through its descriptor only.
    A request for something that is not in the history (any more) is done by being removed.
    """
    done = 0
    for name in sorted(
        entry for entry in os.listdir(requests) if not entry.startswith(".")
    ):
        try:
            if not erasure.NAME.fullmatch(name):
                raise Refused("not a request's name")
            record = erasure.parse(plain_file(name, erasure.MAX, requests))
            if record is None:
                raise Refused("not a request")
        except Refused:
            set_aside(name, requests)
            continue
        history.erase_path(
            plumbing(clone), clone / ".git", branch, erasure.path_of(record)
        )
        os.unlink(name, dir_fd=requests)
        done += 1
    return done


# Nothing in the queue is reached through a path twice. A directory is opened once, as a
# descriptor that can only be a real directory (O_DIRECTORY | O_NOFOLLOW), and everything below it
# is opened relative to that descriptor. O_NOFOLLOW guards only the last part of a path; the parts
# before it the kernel resolves, so a check on a path says nothing about the next open of the same
# path -- the web process could swap `code` for a link in between. With descriptors, a swap can
# only change which plain file of the web process's own is read.
AS_DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
AS_FILE = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def open_directory(name: str | Path, dir_fd: int | None = None) -> int:
    try:
        return os.open(name, AS_DIRECTORY, dir_fd=dir_fd)
    except OSError:
        raise Refused("not a directory of its own") from None


def plain_file(name: str, cap: int, dir_fd: int) -> bytes:
    """The bytes of a regular file of at most *cap* bytes, directly inside the open directory."""
    try:
        descriptor = os.open(name, AS_FILE, dir_fd=dir_fd)
    except OSError:
        raise Refused("not a plain file") from None
    try:
        # Asked of the descriptor before anything is read from it: a directory opens just as
        # well, and wrapping one in a file object fails with an error that is not a refusal.
        status = os.fstat(descriptor)
        if not stat.S_ISREG(status.st_mode) or status.st_size > cap:
            raise Refused(f"not a plain file of at most {cap} bytes")
        chunks, left = [], cap
        while left and (chunk := os.read(descriptor, left)):
            chunks.append(chunk)
            left -= len(chunk)
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def lying_there(root: int) -> tuple[set[str], int | None]:
    """(the names of everything in the open submission, the open code/ directory if there is one).

    The listing is a check for consistency, not the guard: what guards is that every later open
    goes through these descriptors.
    """
    found, has_code = set(), False
    with os.scandir(root) as entries:
        for entry in entries:
            if entry.is_symlink():
                raise Refused("a link in the submission")
            if entry.is_dir(follow_symlinks=False):
                if entry.name != shape.CODE_DIR:
                    raise Refused("a directory that is not code/")
                has_code = True
            elif entry.is_file(follow_symlinks=False):
                found.add(entry.name)
            else:
                raise Refused("something that is neither file nor directory")
    if not has_code:
        return found, None
    code = open_directory(shape.CODE_DIR, root)
    try:
        with os.scandir(code) as entries:
            for entry in entries:
                if entry.is_symlink() or not entry.is_file(
                    follow_symlinks=False
                ):
                    raise Refused("something in code/ that is not a plain file")
                found.add(f"{shape.CODE_DIR}/{entry.name}")
    except BaseException:
        os.close(code)
        raise
    return found, code


def read_item(name: str, queue: int) -> tuple[dict, dict[str, bytes]]:
    """A queued submission, checked: (its record, its files by stored name). Or Refused.

    *queue* is the open queue directory, *name* an entry of it.
    """
    if not shape.SID.fullmatch(name):
        raise Refused("not a submission's directory")
    root = open_directory(name, queue)
    try:
        return read_open_item(name, root)
    finally:
        os.close(root)


def read_open_item(
    sid_of_directory: str, root: int
) -> tuple[dict, dict[str, bytes]]:
    try:
        meta = json.loads(plain_file(shape.META, shape.META_MAX, root))
    except ValueError:
        raise Refused("meta.json is not JSON") from None
    if not isinstance(meta, dict):
        raise Refused("meta.json is not a record")
    slug, sid, team, key = (
        meta.get(name) for name in ("competition", "id", "team", "key")
    )
    received, size, names = (
        meta.get("received"),
        meta.get("bytes"),
        meta.get("files"),
    )
    terms = meta.get("terms")

    if not isinstance(slug, str) or not shape.SLUG.fullmatch(slug):
        raise Refused("no competition by that name")
    if sid != sid_of_directory:
        raise Refused("the id is not the directory's name")
    # A key is a team name that is its own normal form; the shown name must lead to that key.
    if not isinstance(key, str) or teams.normalise(key)[:2] != (key, key):
        raise Refused("not a team key")
    if not isinstance(team, str) or teams.normalise(team)[1] != key:
        raise Refused("the team name does not belong to the key")
    if not isinstance(received, str):
        raise Refused("no time of receipt")
    try:
        moment = dt.datetime.fromisoformat(received)
    except ValueError:
        raise Refused("no time of receipt") from None
    if moment.tzinfo is None:
        raise Refused("a time of receipt without a zone")
    # Which wording of the terms was accepted goes into the repository with the submission.
    if not isinstance(terms, str) or not shape.TERMS.fullmatch(terms):
        raise Refused("no accepted terms")
    if not isinstance(names, list) or not all(
        isinstance(name, str) for name in names
    ):
        raise Refused("no proper list of files")
    if len(set(names)) != len(names) or "submission.csv" not in names:
        raise Refused("no proper list of files")
    # How long each file may be. A name without a cap is a name no submission has.
    caps: dict[str, int] = {}
    for name in names:
        cap = shape.cap_of(name)
        if cap is None:
            raise Refused("a file name no submission has")
        caps[name] = cap
    if len(names) > len(shape.STORED) + rules.CODE_FILES_MAX:
        raise Refused("a file name no submission has")

    present, code = lying_there(root)
    try:
        if present != {*names, shape.META}:
            raise Refused("what lies there is not what is listed")
        files = {}
        for name in names:
            if name in shape.STORED:
                files[name] = plain_file(name, caps[name], root)
            elif code is None:
                # Cannot be, after the comparison above: a listed file of code/ without code/.
                raise Refused("what lies there is not what is listed")
            else:
                files[name] = plain_file(
                    name.partition("/")[2], caps[name], code
                )
    finally:
        if code is not None:
            os.close(code)

    in_code = sum(
        len(data) for name, data in files.items() if name not in shape.STORED
    )
    if (
        in_code > rules.CODE_MAX
        or isinstance(size, bool)
        or size != sum(len(data) for data in files.values())
    ):
        raise Refused("the sizes do not add up")
    record = {
        "competition": slug,
        "id": sid,
        "team": team,
        "key": key,
        "received": moment.isoformat(),
        "terms": terms,
        "bytes": size,
        "files": sorted(names),
    }
    return record, files


def place(clone: Path, record: dict, files: dict[str, bytes]) -> str:
    """Write a checked submission into the clone. Returns its path relative to the clone.

    The path is built from the checked parts, one directory at a time, and no part of it may be a
    link: a link checked out from the repository must not lead the writing somewhere else.
    """
    parts = (record["competition"], "submissions", record["key"], record["id"])
    path = clone
    for part in parts[:-1]:
        path = path / part
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            raise Refused("the place in the repository is not a directory")
        path.mkdir(exist_ok=True)
    target = path / parts[-1]
    if target.is_symlink():
        raise Refused("the place in the repository is a link")
    if target.exists():
        shutil.rmtree(target)
    target.mkdir()
    if any("/" in name for name in files):
        (target / shape.CODE_DIR).mkdir()
    for name, data in files.items():
        (target / name).write_bytes(data)
    (target / shape.META).write_text(
        json.dumps(record, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return "/".join(parts)


def set_aside(name: str, queue: int) -> None:
    """Out of the way of the next run, and still there for whoever looks."""
    target, count = REFUSED + name, 0
    while True:
        try:
            os.stat(target, dir_fd=queue, follow_symlinks=False)
        except FileNotFoundError:
            break
        count += 1
        target = f"{REFUSED}{name}.{count}"
    os.rename(name, target, src_dir_fd=queue, dst_dir_fd=queue)


def refused(queue: Path) -> list[str]:
    return sorted(
        name for name in os.listdir(queue) if name.startswith(REFUSED)
    )


def owed(clone: Path) -> set[str]:
    """The ids an earlier run could not take off the ledger."""
    try:
        lines = (clone / ".git" / OWED).read_text(encoding="ascii").split()
    except (OSError, ValueError):
        return set()
    return {line for line in lines if shape.SID.fullmatch(line)}


def owe(clone: Path, sids: set[str]) -> None:
    """Write down what the ledger still has to be told, or that there is nothing left."""
    note = clone / ".git" / OWED
    if not sids:
        note.unlink(missing_ok=True)
        return
    fresh = note.with_name(f".{OWED}.new")
    fresh.write_text(
        "".join(f"{sid}\n" for sid in sorted(sids)), encoding="ascii"
    )
    os.replace(fresh, note)


def discard_listed(clone: Path, lists: int) -> dict[str, int]:
    """Remove from the tree what the scorer's lists name (service/discard.py), one commit per
    competition, and return how many per competition. Nothing is pushed here.

    *lists* is the open directory, read through its descriptor only, and never written: it is
    the scorer's. A list that is no list is skipped (unreadable_lists() reports it). An entry
    counts only for a submission in the tree, and never for the newest of its team, whatever the
    list says: the highest id of a team stays.
    """
    present = history.ids_in_tree(plumbing(clone))
    newest: dict[tuple[str, str], str] = {}
    for slug, key, sid in present:
        newest[(slug, key)] = max(newest.get((slug, key), ""), sid)
    removed = {}
    for name in sorted(
        entry for entry in os.listdir(lists) if not entry.startswith(".")
    ):
        try:
            wanted = discard.parse(name, plain_file(name, discard.MAX, lists))
        except Refused:
            wanted = None
        if wanted is None:
            continue
        slug = name.removesuffix(".json")
        gone = sorted(
            {
                (key, sid)
                for key, sid in wanted
                if (slug, key, sid) in present and newest[(slug, key)] != sid
            }
        )
        if not gone:
            continue
        for key, sid in gone:
            git(
                clone,
                "rm",
                "-r",
                "--quiet",
                "--",
                erasure.path_of({"competition": slug, "key": key, "id": sid}),
            )
        git(
            clone,
            "commit",
            "--quiet",
            "-m",
            f"{slug}: {len(gone)} verworfen (je Team bleiben die "
            f"{rules.KEEP_BEST} besten und die neuste)",
        )
        removed[slug] = len(gone)
    return removed


def unreadable_lists(lists: Path) -> list[str]:
    """The files in the scorer's directory of lists that are no list, for the run's report."""
    handle = open_directory(lists)
    try:
        bad = []
        for name in sorted(
            entry for entry in os.listdir(handle) if not entry.startswith(".")
        ):
            try:
                data = plain_file(name, discard.MAX, handle)
            except Refused:
                bad.append(name)
                continue
            if discard.parse(name, data) is None:
                bad.append(name)
        return bad
    finally:
        os.close(handle)


def in_tree(clone: Path) -> set[str]:
    """The id of every submission in the clone's tree, empty for a clone that has none yet."""
    if not (clone / ".git").is_dir() or not has(clone, "HEAD"):
        return set()
    return {sid for _, _, sid in history.ids_in_tree(plumbing(clone))}


def run(
    queue: Path,
    clone: Path,
    remote: str,
    branch: str = "submissions",
    requests: Path | None = None,
    ledger: Any = None,
    discards: Path | None = None,
) -> list[str]:
    """Commit everything queued, discard what the scorer's lists name, push, then erase what
    was asked for. Returns the ids that were pushed.

    What is refused is set aside (see refused()) and does not hold up the rest. *requests* is
    the directory of service/erasure.py, *ledger* takes the ids that are gone (Store.forget),
    *discards* is the scorer's directory of lists (service/discard.py).
    """
    # The queue itself must be a directory and not a link to one: it lies in a directory the web
    # process owns. The same goes for the requests, which the moderation page owns.
    handle = open_directory(queue)
    asking = (
        open_directory(requests)
        if requests is not None and requests.exists()
        else None
    )
    lists = (
        open_directory(discards)
        if discards is not None and discards.exists()
        else None
    )
    try:
        waiting = sorted(
            name for name in os.listdir(handle) if not name.startswith(".")
        )
        asked = asking is not None and any(
            not name.startswith(".") for name in os.listdir(asking)
        )
        if not waiting and not asked and not (clone / ".git").is_dir():
            return []
        # Also with nothing to commit the clone follows the repository: what was erased or
        # discarded there must not stay here until somebody happens to submit.
        before = in_tree(clone)
        prepare(clone, remote, branch)
        pushed = []
        for name in waiting:
            try:
                record, files = read_item(name, handle)
                relative = place(clone, record, files)
            except Refused:
                set_aside(name, handle)
                continue
            git(clone, "add", "--", relative)
            if git(
                clone, "diff", "--cached", "--quiet", check=False
            ).returncode:
                message = (
                    f"{record['competition']}: {record['key']} {record['id']}"
                )
                git(
                    clone,
                    "commit",
                    "--quiet",
                    "-m",
                    message,
                    date=record["received"],
                )
            pushed.append(name)
        discarded = (
            discard_listed(clone, lists)
            if lists is not None and has(clone, "HEAD")
            else {}
        )
        if pushed or discarded:
            git(clone, "push", "--quiet", "origin", f"HEAD:refs/heads/{branch}")
        for name in pushed:
            # Relative to the open queue, like the reading. A link that was swapped in for the
            # directory is not followed (rmtree refuses it) but set aside for whoever looks.
            try:
                shutil.rmtree(name, dir_fd=handle)
            except OSError:
                set_aside(name, handle)
        if asking is not None and asked and has(clone, "HEAD"):
            carry_out(clone, branch, asking)
        forget(clone)
        if ledger is not None:
            gone = (before - in_tree(clone)) | owed(clone)
            if gone:
                # Written down first: if the ledger cannot be told now, the next run still knows.
                owe(clone, gone)
                ledger(sorted(gone))
                owe(clone, set())
        return pushed
    finally:
        os.close(handle)
        if asking is not None:
            os.close(asking)
        if lists is not None:
            os.close(lists)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument(
        "--state",
        type=Path,
        required=True,
        help="the web process's state directory (its queue/)",
    )
    p.add_argument(
        "--clone",
        type=Path,
        required=True,
        help="working clone of the submissions repository",
    )
    p.add_argument("--remote", required=True, help="where to push")
    p.add_argument("--branch", default="submissions")
    p.add_argument(
        "--requests",
        type=Path,
        help="the moderation page's requests to erase (service/erasure.py)",
    )
    p.add_argument(
        "--discards",
        type=Path,
        help="the scorer's lists of what the rule discards (service/discard.py)",
    )
    args = p.parse_args(argv)
    queue = args.state / "queue"

    def ledger(sids: list[str]) -> None:
        # Opened only when something is gone, and only if this process may write it: most runs
        # never touch the web process's database (service/store.py says why that matters).
        from service import store

        store.forget(args.state, sids)

    try:
        done = run(
            queue,
            args.clone,
            args.remote,
            args.branch,
            requests=args.requests,
            ledger=ledger,
            discards=args.discards,
        )
    except GitFailed as failure:
        print(
            f"service.worker: {failure}; what is queued stays queued",
            file=sys.stderr,
            flush=True,
        )
        return 1
    except Exception as error:  # noqa: BLE001  (a traceback would quote what was submitted)
        print(
            f"service.worker: {type(error).__name__}; what is queued stays queued",
            file=sys.stderr,
            flush=True,
        )
        return 1
    aside = (
        refused(queue)
        + (
            refused(args.requests)
            if args.requests and args.requests.is_dir()
            else []
        )
        + (
            unreadable_lists(args.discards)
            if args.discards and args.discards.is_dir()
            else []
        )
    )
    print(
        f"service.worker: {len(done)} submission(s) pushed, {len(aside)} set aside as refused",
        flush=True,
    )
    return 1 if aside else 0


if __name__ == "__main__":
    raise SystemExit(main())

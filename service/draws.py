"""Requests for a new run: the moderation page on the server writes them, the draw carries them
out (DEVELOPMENT_PLAN.md §40).

The page has no label, no seed and no way to write either. So it cannot draw anything itself. It
leaves a request: a small file in a directory that it may write to and the draw, which runs as
the scorer's user, reads. A request names one competition and the run the owner saw as the
current one when ticking the box: `after`. The draw makes run `after + 1` and nothing else, so a
request that was overtaken (sent twice, or after somebody else drew) draws nothing.

The draw does not take the page's word for more than that (§19.10 applies here as it does to the
queue): the page shows strangers' files, and whoever took it over could write here. A request is
two fields of a known shape and nothing else. Whatever else lies in the directory is removed
unread and makes the draw's run fail, so that somebody looks.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import stat
from pathlib import Path

from service import shape

NAME = re.compile(r"[0-9a-f]{32}\.json")
# Two short fields. More than this is not a request.
MAX = 200
# The highest run a request may name: as many as the history's file names allow (runs.NAME).
LAST = 999_999


def valid(record: object) -> bool:
    if not isinstance(record, dict) or set(record) != {"competition", "after"}:
        return False
    slug, after = record["competition"], record["after"]
    return (
        isinstance(slug, str)
        and bool(shape.SLUG.fullmatch(slug))
        # bool is an int to Python; true is no run.
        and type(after) is int
        and 1 <= after < LAST
    )


def parse(data: bytes) -> dict | None:
    """The request in these bytes, or None if they are none."""
    if not 0 < len(data) <= MAX:
        return None
    try:
        record = json.loads(data)
    except ValueError:
        return None
    return record if valid(record) else None


def ask(directory: Path, slug: str, after: int) -> bool:
    """Leave a request. Returns False if the same one is already waiting.

    Written under a hidden name and renamed, so the draw never reads half a file.
    """
    record = {"competition": slug, "after": after}
    if not valid(record):
        raise ValueError("not a request")
    if record in asked(directory):
        return False
    name = secrets.token_hex(16) + ".json"
    hidden = directory / f".{name}"
    handle = os.open(
        hidden, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o660
    )
    with os.fdopen(handle, "wb") as out:
        # The draw runs as another user of the same group and has to read and remove this. The
        # mode asked for above is cut by the umask; this one is not.
        os.fchmod(out.fileno(), 0o660)
        out.write(json.dumps(record, sort_keys=True).encode("utf-8"))
    os.rename(hidden, directory / name)
    return True


def read_all(directory: Path) -> list[tuple[str, dict | None]]:
    """Every name in *directory* that is not hidden, with its request or None where it is none.
    The directory is opened once, and each file through its descriptor, never through a link."""
    try:
        folder = os.open(
            directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        )
    except OSError:
        return []
    try:
        found: list[tuple[str, dict | None]] = []
        for name in sorted(os.listdir(folder)):
            if name.startswith("."):
                continue  # what ask() is still writing
            record = None
            if NAME.fullmatch(name):
                try:
                    handle = os.open(
                        name,
                        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                        dir_fd=folder,
                    )
                except OSError:
                    handle = -1
                if handle >= 0:
                    try:
                        # A directory or a pipe under a request's name is not a request.
                        if stat.S_ISREG(os.fstat(handle).st_mode):
                            record = parse(os.read(handle, MAX + 1))
                    except OSError:
                        record = None
                    finally:
                        os.close(handle)
            found.append((name, record))
        return found
    finally:
        os.close(folder)


def asked(directory: Path) -> list[dict]:
    """What is asked and not yet done, for the page to say so."""
    return [record for _, record in read_all(directory) if record is not None]


def remove(directory: Path, name: str) -> None:
    """Take a request, or what lies under a name in the directory, away: done, overtaken, or no
    request. A directory under that name is left; the draw reports it."""
    try:
        folder = os.open(
            directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        )
    except OSError:
        return
    try:
        os.unlink(name, dir_fd=folder)
    except FileNotFoundError:
        pass
    finally:
        os.close(folder)

"""Requests to erase: the moderation page on the server writes them, the worker carries them out
(DEVELOPMENT_PLAN.md §23).

The page on the server has no key and no way out; the worker has both. So the page cannot erase
anything itself. It leaves a request: a small file in a directory that it may write to and the
worker reads. One request names one submission, or with `id` null everything of one team.

The worker does not take the page's word for more than that (§19.10 applies here as it does to
the queue): the page shows strangers' files, and whoever took it over could write here. A
request is three fields of a known shape and nothing else, and what the worker makes of it is a
path built from the checked parts: `<slug>/submissions/<key>[/<id>]`. Whatever else lies in the
directory is set aside and makes the worker's run fail, so that somebody looks.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import stat
from pathlib import Path

from service import shape, teams

NAME = re.compile(r"[0-9a-f]{32}\.json")
# Three short fields. More than this is not a request.
MAX = 600


def fingerprint(rows: list[dict]) -> str:
    """A name for exactly this set of submissions. A page shows a list, somebody confirms it, and
    what was confirmed is done only if the list is still the same."""
    lines = sorted(f"{row['key']}/{row['id']}" for row in rows)
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def valid(record: object) -> bool:
    if not isinstance(record, dict) or set(record) != {
        "competition",
        "key",
        "id",
    }:
        return False
    slug, key, sid = record["competition"], record["key"], record["id"]
    return (
        isinstance(slug, str)
        and bool(shape.SLUG.fullmatch(slug))
        # A key is a team name that is its own normal form: no dot and no slash, a safe path part.
        and isinstance(key, str)
        and teams.normalise(key)[:2] == (key, key)
        and (
            sid is None
            or (isinstance(sid, str) and bool(shape.SID.fullmatch(sid)))
        )
    )


def path_of(record: dict) -> str:
    """What a checked request means in the repository."""
    team = f"{record['competition']}/submissions/{record['key']}"
    return f"{team}/{record['id']}" if record["id"] else team


def parse(data: bytes) -> dict | None:
    """The request in these bytes, or None if they are none."""
    try:
        record = json.loads(data)
    except ValueError:
        return None
    return record if valid(record) else None


def ask(directory: Path, slug: str, key: str, sid: str | None) -> bool:
    """Leave a request. Returns False if the same one is already waiting.

    Written under a hidden name and renamed, so the worker never reads half a file.
    """
    record = {"competition": slug, "key": key, "id": sid}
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
        # The worker is another user of the same group and has to read this. The mode asked for
        # above is cut by the umask; this one is not.
        os.fchmod(out.fileno(), 0o660)
        out.write(json.dumps(record, sort_keys=True).encode("utf-8"))
    os.rename(hidden, directory / name)
    return True


def asked(directory: Path) -> list[dict]:
    """What is asked and not yet done, for the page to say so. What is not a request is not
    listed here; the worker deals with it."""
    found: list[dict] = []
    try:
        names = sorted(os.listdir(directory))
    except OSError:
        return found
    for name in names:
        if not NAME.fullmatch(name):
            continue
        try:
            handle = os.open(
                directory / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            )
        except OSError:
            continue
        try:
            # A directory or a pipe under a request's name is not a request, and must not stop
            # the page that lists them.
            data = (
                os.read(handle, MAX + 1)
                if stat.S_ISREG(os.fstat(handle).st_mode)
                else b""
            )
        except OSError:
            data = b""
        finally:
            os.close(handle)
        # Longer than a request can be: the worker refuses it by its size, so it is not listed.
        record = parse(data) if 0 < len(data) <= MAX else None
        if record is not None:
            found.append(record)
    return found

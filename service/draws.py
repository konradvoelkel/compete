"""Requests for a new run: the moderation page on the server writes them, the draw carries them
out (DEVELOPMENT_PLAN.md §40).

The page has no label and no way to write one. So it cannot draw anything itself. It leaves a
request: a small file in a directory that it may write to and the draw, which runs as the
scorer's user, reads. A request names one competition and the run the owner saw as the current
one when ticking the box: `after`. The draw makes run `after + 1` and nothing else, so a request
that was overtaken (sent twice, or after somebody else drew) draws nothing.

Since §40.4 a request may also carry the seeds the owner typed, one or both: `train_seed`,
`test_seed`. A field left empty is rolled by the draw, as before. A typed seed is a number of at
least DIGITS digits, without a leading zero, below 2**BITS, and the two differ: a test seed that
is a training seed would publish the test pictures with their classes. That no earlier run had
it, only the draw can say, because only it reads the history; it removes such a request
(Repeated). A typed seed is as secret as the labels, and it lies in the request until the draw
has taken it, normally seconds.

Since §43.6 and §43.7 a request may ask for three more things, each named by `action`:

* `reset`: set the competition back to no run (the draw puts history and labels aside). It
  names the run the owner saw as current (`after`), like a new run, so an overtaken one does
  nothing. Run 1 is then a new run with `after` 0.
* `public`: turn a competition made on the moderation page on or off for the site (`public`,
  true or false).
* `create` (§47): make a challenge from its `fields` (slug, task, size, generator, example,
  texts; never a seed). The draw runs the generator with seed 0 first and makes nothing where it
  fails. It is not public until a `public` request says so.
* `edit` (§47): change the `fields` of a challenge that can change (generator, example, texts).
  A new generator ends the current run, and only with `end` ticked; the draw runs it first.
* `delete` (§45): put a challenge aside, one that is not public: its entry, history and labels;
  its slug stays taken.

A new run of a challenge has one seed (`seed`, §47.3); one of this repository's competitions has
two, as before.

The draw does not take the page's word for more than that (§19.10 applies here as it does to the
queue): the page shows strangers' files, and whoever took it over could write here. A request is
these fields of a known shape and nothing else. Whatever else lies in the directory is removed
unread and makes the draw's run fail, so that somebody looks.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import stat
from pathlib import Path

import challenge

from service import shape

NAME = re.compile(r"[0-9a-f]{32}\.json")
# A few short fields, or a challenge with two files of code (at most CODE_MAX bytes each, which
# JSON may write at twice their length) and its texts. More than this is not a request.
MAX = 600_000
# The highest run a request may name: as many as the history's file names allow (runs.NAME).
LAST = 999_999
# A seed: as many bits as make_data.py draws for run 1's test set.
BITS = 128
# A typed seed has at least this many digits (Konrad, 2026-11-19): a date or 42 is found by
# trying, by whoever has the generator.
DIGITS = 20
# The decimal digits of 2**BITS - 1: no seed is longer.
LONGEST = len(str((1 << BITS) - 1))
TYPED = re.compile(rf"[1-9][0-9]{{{DIGITS - 1},{LONGEST - 1}}}")
SEEDS = ("train_seed", "test_seed")
# The one seed of a challenge's run (§47.3).
SEED = "seed"
NEEDED = {"competition", "after"}
ACTIONS = ("reset", "public", "create", "edit", "delete")


class Repeated(Exception):
    """A typed seed that an earlier run had: the draw removes the request and draws nothing."""


def typed(text: object) -> bool:
    """Whether *text* is a seed as the owner may type it. Nothing is cut or mended: a space,
    a leading zero or a sign makes it none."""
    return (
        isinstance(text, str)
        and bool(TYPED.fullmatch(text))
        and int(text) < 1 << BITS
    )


def slug_and_run(record: dict) -> bool:
    slug, after = record["competition"], record["after"]
    return (
        isinstance(slug, str)
        and bool(shape.SLUG.fullmatch(slug))
        # bool is an int to Python; true is no run. 0: there is none yet (§43.6).
        and type(after) is int
        and 0 <= after < LAST
    )


def valid(record: object) -> bool:
    if not isinstance(record, dict):
        return False
    action = record.get("action")
    if action is None:
        if not NEEDED <= set(record) <= {*NEEDED, *SEEDS, SEED}:
            return False
        if SEED in record and set(record) & set(SEEDS):
            return False  # a challenge's run has one seed, one of the repository's two
        chosen = [record[name] for name in (*SEEDS, SEED) if name in record]
        return (
            slug_and_run(record)
            and all(typed(seed) for seed in chosen)
            and len(set(chosen)) == len(chosen)
        )
    if action == "reset":
        return set(record) == {"action", *NEEDED} and slug_and_run(record)
    if action == "delete":
        return (
            set(record) == {"action", "competition"}
            and isinstance(record["competition"], str)
            and bool(shape.SLUG.fullmatch(record["competition"]))
        )
    if action == "public":
        return (
            set(record) == {"action", "competition", "public"}
            and isinstance(record["competition"], str)
            and bool(shape.SLUG.fullmatch(record["competition"]))
            and type(record["public"]) is bool
        )
    if action == "create":
        if set(record) != {"action", "fields"}:
            return False
        try:
            challenge.request_fields(record["fields"], new=True)
        except challenge.Unfit:
            return False
        return True
    if action == "edit":
        if set(record) != {"action", "competition", "fields", "end"}:
            return False
        if not (
            isinstance(record["competition"], str)
            and bool(shape.SLUG.fullmatch(record["competition"]))
            and type(record["end"]) is bool
        ):
            return False
        try:
            challenge.request_fields(record["fields"], new=False)
        except challenge.Unfit:
            return False
        return True
    return False


def leave(directory: Path, record: dict) -> bool:
    """Leave the request *record*. Returns False where the same request is waiting already.

    Written under a hidden name and renamed, so the draw never reads half a file."""
    if not valid(record):
        raise ValueError("not a request")
    if any(other == record for other in asked(directory)):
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
        out.write(
            json.dumps(record, sort_keys=True, ensure_ascii=False).encode(
                "utf-8"
            )
        )
    os.rename(hidden, directory / name)
    return True


def parse(data: bytes) -> dict | None:
    """The request in these bytes, or None if they are none."""
    if not 0 < len(data) <= MAX:
        return None
    try:
        record = json.loads(data)
    except ValueError:
        return None
    return record if valid(record) else None


def ask(
    directory: Path,
    slug: str,
    after: int,
    seeds: dict[str, str] | None = None,
) -> bool:
    """Leave a request, with the seeds the owner typed, if any. Returns False if one for the same
    run is already waiting.

    Written under a hidden name and renamed, so the draw never reads half a file.
    """
    record: dict[str, object] = {
        "competition": slug,
        "after": after,
        **(seeds or {}),
    }
    if not valid(record):
        raise ValueError("not a request")
    if any(
        (other["competition"], other["after"]) == (slug, after)
        for other in asked(directory)
    ):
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

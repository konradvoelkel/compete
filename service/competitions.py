"""Every competition: this repository's own, and those made on the moderation page
(DEVELOPMENT_PLAN.md §43.7).

A competition made on the moderation page is one file in a directory of the server:

    <competitions>/<slug>.json    slug, kind, parameters, titles, public or not, made when

No seed and no label is in it (tools/kinds.py, Definition). Only the draw writes there
(service/draw.py, as the scorer's user, on a request of the moderation page); the web process,
the moderation page, the scorer and the draw read it. A file there is read the way the seed
history is: through the directory's descriptor, never through a link, small, JSON, and every
field checked by its kind. A file that is not such a definition is left out and said, by its
name, and holds up nothing else.
"""

from __future__ import annotations

import json
import os
import re
import stat
from dataclasses import replace
from pathlib import Path

import build as site_build
from contest import Contest

import kinds

# The name of a definition's file. Nothing else is read there.
NAME = re.compile(r"([a-z][a-z0-9]{2,23})\.json")
# A definition is small; a bigger file is none.
MAX = 4_000
# The web process and the moderation page are other users: they read, the draw writes.
MODE = 0o644
# Where a deleted competition's definition is put aside, as <slug>-<moment>.json (§45).
RETIRED = ".retired"
STAMP = re.compile(r"([a-z][a-z0-9]{2,23})-[0-9]{8}T[0-9]{6}Z\.json")


def code_slugs() -> frozenset[str]:
    return frozenset(site_build.COMPETITIONS)


def read_one(folder: int, name: str) -> dict:
    """One file, opened through the directory's descriptor, never through a link. Raises
    kinds.Unfit for anything that is not a small regular file of JSON."""
    try:
        handle = os.open(
            name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder
        )
    except OSError as error:
        raise kinds.Unfit(f"{type(error).__name__}") from None
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            raise kinds.Unfit("not a file")
        data = os.read(handle, MAX + 1)
    finally:
        os.close(handle)
    if len(data) > MAX:
        raise kinds.Unfit("too large")
    try:
        record = json.loads(data)
    except ValueError:
        raise kinds.Unfit("not JSON") from None
    if not isinstance(record, dict):
        raise kinds.Unfit("not a definition")
    return record


def read_all(
    folder: Path | None,
) -> tuple[list[kinds.Definition], list[str]]:
    """The definitions in *folder*, in the order they were made, and what could not be read
    there, as "name: reason". Nothing where there is no folder."""
    if folder is None:
        return [], []
    try:
        handle = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except FileNotFoundError:
        return [], []
    except OSError as error:
        return [], [f"{folder.name}/: {type(error).__name__}"]
    found: list[kinds.Definition] = []
    unread: list[str] = []
    try:
        for name in sorted(os.listdir(handle)):
            if name.startswith("."):
                continue  # what the draw writes under a hidden name, before it is a file
            match = NAME.fullmatch(name)
            if not match:
                unread.append(f"{name}: not a definition's name")
                continue
            try:
                record = read_one(handle, name)
                definition = kinds.checked(record, taken=code_slugs())
            except kinds.Unfit as unfit:
                unread.append(f"{name}: {unfit}")
                continue
            if definition.slug != match.group(1):
                unread.append(f"{name}: names another slug")
                continue
            found.append(definition)
    finally:
        os.close(handle)
    found.sort(key=lambda d: (d.created, d.slug))
    return found, unread


def every(folder: Path | None, public_only: bool = False) -> list[Contest]:
    """Every competition: this repository's first, in the order of COMPETITIONS, then those of
    *folder* in the order they were made. *public_only*: only what the site shows."""
    contests = [
        site_build.load_competition(slug) for slug in site_build.COMPETITIONS
    ]
    contests += [kinds.make(d) for d in read_all(folder)[0]]
    return [c for c in contests if c.public or not public_only]


def find(
    folder: Path | None, slug: str, public_only: bool = False
) -> Contest | None:
    """The competition *slug*, or None where there is none (or it is not public, with
    *public_only*)."""
    for contest in every(folder, public_only):
        if contest.slug == slug:
            return contest
    return None


def write(folder: Path, definition: kinds.Definition) -> None:
    """Keep *definition* in *folder*, in one rename, readable for the other users. Requires a
    definition that kinds.checked() returned and an existing folder."""
    target = folder / f"{definition.slug}.json"
    if target.is_symlink():
        raise kinds.Unfit(f"{target.name} is a link")
    fresh = folder / f".{definition.slug}.json.new"
    fresh.unlink(missing_ok=True)
    handle = os.open(
        fresh, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, MODE
    )
    with os.fdopen(handle, "wb") as out:
        os.fchmod(out.fileno(), MODE)
        out.write(
            (
                json.dumps(definition.as_json(), indent=2, ensure_ascii=False)
                + "\n"
            ).encode("utf-8")
        )
        out.flush()
        os.fsync(out.fileno())
    os.replace(fresh, target)


def published(folder: Path, slug: str, public: bool) -> kinds.Definition | None:
    """Turn the switch of *slug* to *public* and keep it. Returns the definition as it is now,
    or None where *folder* has no such competition."""
    for definition in read_all(folder)[0]:
        if definition.slug == slug:
            changed = replace(definition, public=public)
            if changed != definition:
                write(folder, changed)
            return changed
    return None


def retired_slugs(folder: Path | None) -> frozenset[str]:
    """The slugs of deleted competitions: taken for good, because submissions in the repository
    and seeds put aside still carry them (§45)."""
    if folder is None:
        return frozenset()
    try:
        names = os.listdir(folder / RETIRED)
    except OSError:
        return frozenset()
    return frozenset(
        found.group(1) for name in names if (found := STAMP.fullmatch(name))
    )


def retire(folder: Path, slug: str, stamp: str) -> None:
    """Put the definition of *slug* aside under <folder>/.retired/<slug>-<stamp>.json, in one
    rename; nothing is deleted. Raises kinds.Unfit where there is no such file or a link."""
    source = folder / f"{slug}.json"
    if source.is_symlink() or not source.is_file():
        raise kinds.Unfit(f"{slug}.json: not a definition to put aside")
    shelf = folder / RETIRED
    if shelf.is_symlink():
        raise kinds.Unfit(f"{RETIRED}/ is a link")
    shelf.mkdir(mode=0o755, exist_ok=True)
    target = shelf / f"{slug}-{stamp}.json"
    if target.exists():
        raise kinds.Unfit(f"{target.name} lies aside already")
    os.rename(source, target)

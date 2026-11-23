"""Every competition: this repository's own, and the challenges made on the moderation page
(DEVELOPMENT_PLAN.md §43.7, §47).

A challenge is one file in a directory of the server:

    <competitions>/<slug>.json            its entry (tools/challenge.py): slug, task, generator,
                                          example, texts, public or not, and what the draw found
    <competitions>/.versions/<slug>-<moment>.json   an entry as it was before a change (§47.5)
    <competitions>/.retired/<slug>-<moment>.json    a deleted one (§45)

No seed and no label is in it. Only the draw writes there (service/draw.py, as the scorer's
user, on a request of the moderation page); the web process, the moderation page, the scorer and
the draw read it. A file there is read the way the seed history is: through the directory's
descriptor, never through a link, of a bounded size, JSON, and every field checked. A file that
is not such an entry is left out and said, by its name, and holds up nothing else.
"""

from __future__ import annotations

import json
import os
import re
import stat
from dataclasses import replace
from pathlib import Path

import build as site_build
import challenge
from challenge import Entry, Unfit
from contest import Contest

# The name of an entry's file. Nothing else is read there.
NAME = re.compile(r"([a-z][a-z0-9]{2,23})\.json")
# An entry holds two files of code and the pictures of a card; a bigger file is none.
MAX = 1_000_000
# The web process and the moderation page are other users: they read, the draw writes.
MODE = 0o644
# Where a deleted competition's definition is put aside, as <slug>-<moment>.json (§45).
RETIRED = ".retired"
# Where an entry is kept as it was before a change, under the same kind of name (§47.5).
VERSIONS = ".versions"
STAMP = re.compile(r"([a-z][a-z0-9]{2,23})-[0-9]{8}T[0-9]{6}Z\.json")


def code_slugs() -> frozenset[str]:
    return frozenset(site_build.COMPETITIONS)


def read_one(folder: int, name: str) -> dict:
    """One file, opened through the directory's descriptor, never through a link. Raises
    Unfit for anything that is not a small regular file of JSON."""
    try:
        handle = os.open(
            name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder
        )
    except OSError as error:
        raise Unfit(f"{type(error).__name__}") from None
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            raise Unfit("not a file")
        data = os.read(handle, MAX + 1)
    finally:
        os.close(handle)
    if len(data) > MAX:
        raise Unfit("too large")
    try:
        record = json.loads(data)
    except ValueError:
        raise Unfit("not JSON") from None
    if not isinstance(record, dict):
        raise Unfit("not an entry")
    return record


def read_all(
    folder: Path | None,
) -> tuple[list[Entry], list[str]]:
    """The entries in *folder*, in the order they were made, and what could not be read there,
    as "name: reason". Nothing where there is no folder."""
    if folder is None:
        return [], []
    try:
        handle = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except FileNotFoundError:
        return [], []
    except OSError as error:
        return [], [f"{folder.name}/: {type(error).__name__}"]
    found: list[Entry] = []
    unread: list[str] = []
    try:
        for name in sorted(os.listdir(handle)):
            if name.startswith("."):
                continue  # what the draw writes under a hidden name, before it is a file
            match = NAME.fullmatch(name)
            if not match:
                unread.append(f"{name}: not an entry's name")
                continue
            try:
                record = read_one(handle, name)
                # A challenge of this repository is kept here too, once (§47.6, migrate()).
                definition = challenge.checked(record)
            except Unfit as unfit:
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


def made(entry: Entry) -> Contest:
    """The competition of *entry*: one of this repository's at home in its directory there."""
    home = site_build.ROOT / entry.slug if entry.slug in code_slugs() else None
    return challenge.make(entry, home)


def every(folder: Path | None, public_only: bool = False) -> list[Contest]:
    """Every competition: this repository's first, in the order of COMPETITIONS, then those of
    *folder* in the order they were made. Where *folder* keeps one of this repository's
    (§47.6), that one is it. *public_only*: only what the site shows."""
    kept = {entry.slug: entry for entry in read_all(folder)[0]}
    contests = [
        made(kept.pop(slug))
        if slug in kept
        else site_build.load_competition(slug)
        for slug in site_build.COMPETITIONS
    ]
    contests += [
        made(entry) for entry in kept.values() if entry.facts is not None
    ]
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


def entry(folder: Path | None, slug: str) -> Entry | None:
    """The entry of the challenge *slug*, or None where there is none."""
    for found in read_all(folder)[0]:
        if found.slug == slug:
            return found
    return None


def entry_or_repo(folder: Path | None, slug: str) -> Entry | None:
    """The entry of *slug*: the one *folder* keeps, or, for one of this repository's that is
    not kept there yet, its entry.json (§47.6). None where there is neither."""
    found = entry(folder, slug)
    if found is None and slug in code_slugs():
        return challenge.repo_entry(site_build.ROOT / slug)
    return found


def write(folder: Path, definition: Entry) -> None:
    """Keep the entry *definition* in *folder*, in one rename, readable for the other users.
    Requires an entry that challenge.checked() takes and an existing folder."""
    challenge.checked(definition.as_json())
    target = folder / f"{definition.slug}.json"
    if target.is_symlink():
        raise Unfit(f"{target.name} is a link")
    fresh = folder / f".{definition.slug}.json.new"
    fresh.unlink(missing_ok=True)
    handle = os.open(
        fresh, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, MODE
    )
    with os.fdopen(handle, "wb") as out:
        os.fchmod(out.fileno(), MODE)
        out.write(challenge.json_bytes(definition))
        out.flush()
        os.fsync(out.fileno())
    os.replace(fresh, target)


def published(folder: Path, slug: str, public: bool) -> Entry | None:
    """Turn the switch of *slug* to *public* and keep it. Returns the entry as it is now, or
    None where *folder* has no such challenge."""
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


def keep_version(folder: Path, slug: str, stamp: str) -> None:
    """Keep the entry of *slug* as it is under <folder>/.versions/<slug>-<stamp>.json, a copy,
    before it is changed (§47.5). Raises Unfit where there is no such file or a link."""
    source = folder / f"{slug}.json"
    if source.is_symlink() or not source.is_file():
        raise Unfit(f"{slug}.json: not an entry to keep")
    shelf = folder / VERSIONS
    if shelf.is_symlink():
        raise Unfit(f"{VERSIONS}/ is a link")
    shelf.mkdir(mode=0o755, exist_ok=True)
    target = shelf / f"{slug}-{stamp}.json"
    if target.exists():
        raise Unfit(f"{target.name} is kept already")
    handle = os.open(
        target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, MODE
    )
    with os.fdopen(handle, "wb") as out:
        os.fchmod(out.fileno(), MODE)
        out.write(source.read_bytes())


def retire(folder: Path, slug: str, stamp: str) -> None:
    """Put the definition of *slug* aside under <folder>/.retired/<slug>-<stamp>.json, in one
    rename; nothing is deleted. Raises Unfit where there is no such file or a link."""
    source = folder / f"{slug}.json"
    if source.is_symlink() or not source.is_file():
        raise Unfit(f"{slug}.json: not an entry to put aside")
    shelf = folder / RETIRED
    if shelf.is_symlink():
        raise Unfit(f"{RETIRED}/ is a link")
    shelf.mkdir(mode=0o755, exist_ok=True)
    target = shelf / f"{slug}-{stamp}.json"
    if target.exists():
        raise Unfit(f"{target.name} lies aside already")
    os.rename(source, target)

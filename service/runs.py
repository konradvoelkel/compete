"""The runs of a competition: which there are, since when, where their labels lie, and which
run a submission belongs to (DEVELOPMENT_PLAN.md §40).

A run is one draw of the data: training pictures, test pictures and their hidden classes, from
two seeds. Every run drawn on the server (service/draw.py) has a file in the seed history:

    <seeds>/<slug>/<n>.json      the seeds of run n and the moment it began; secret, backed up
    <seeds>/<slug>/reset.json    where the competition was reset (§43.6): no seed, a moment
    <labels>/<slug>.<n>.csv      the hidden labels of run n
    <labels>/<slug>.csv          the hidden labels of a run 1 that came with the repository

**A competition of this repository may have brought its run 1 along** (geomforms1, until its
reset): then run 1 has no beginning and no file of its own, and its labels lie where they always
lay. With reset.json in its history, and for every competition made on the moderation page,
every run is drawn, run 1 too, each with its beginning, and before the first there is none
(DEVELOPMENT_PLAN.md §43.6).

The seed history is as secret as the labels: whoever has it draws them again. Only the scorer's
user reads it, and nothing it reads leaves this module but run numbers and the moments they
began.

Which run a submission belongs to says the time it was received: the last run that began before;
none (0), where it came before the first, or after the last ended. A run of a challenge ends when
its generator changes (§47.3): its file then names the moment as `until`, and until the next one
begins there is none.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import stat
from pathlib import Path

from sitelib import Run

from service import shape

# The name of a run's file in the history. Nothing else is read there but RESET.
NAME = re.compile(r"([1-9][0-9]{0,5})\.json")
RESET = "reset.json"
# Where a reset puts a competition's history aside, under <slug>-<moment> (§43.6).
RETIRED = ".retired"
STAMP = re.compile(r"[0-9]{8}T[0-9]{6}Z")
# A run's file holds its seeds and, for a challenge, the generator it was drawn with (§47.3);
# a bigger one is no run's file.
MAX = 400_000
# Only the scorer's user reads and writes the history.
MODE = 0o600


class Broken(Exception):
    """The history holds something that is not a run's file, or files that do not fit together.
    The text names the place, never a seed."""


def labels_file(
    labels: Path, slug: str, number: int, brought: bool = True
) -> Path:
    """Where the hidden labels of run *number* lie: a run 1 the competition brought along
    (*brought*, see drawn()) where they always did, every drawn run under its number."""
    return (
        labels / f"{slug}.csv"
        if number == 1 and brought
        else labels / f"{slug}.{number}.csv"
    )


def labels_name(name: str, slug: str) -> bool:
    """Whether *name* is the file of a drawn run's labels of *slug*: <slug>.<n>.csv."""
    stem = f"{slug}."
    number = name.removeprefix(stem).removesuffix(".csv")
    return (
        name.startswith(stem)
        and name.endswith(".csv")
        and NAME.fullmatch(f"{number}.json") is not None
    )


def retired_files(seeds: Path | None, slug: str) -> list[dict]:
    """Every run's file of every history of *slug* that a reset put aside, read like the
    history: through the directories' descriptors, never through a link. For the draw, which
    must not give a new run a seed an old one had (§43.6)."""
    if seeds is None or not shape.SLUG.fullmatch(slug):
        return []
    try:
        shelf = os.open(
            seeds / RETIRED, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        )
    except FileNotFoundError:
        return []
    except OSError as error:
        raise Broken(f"{RETIRED}/: {type(error).__name__}") from None
    found: list[dict] = []
    try:
        for aside in sorted(os.listdir(shelf)):
            if not (
                aside.startswith(f"{slug}-")
                and STAMP.fullmatch(aside.removeprefix(f"{slug}-"))
            ):
                continue
            try:
                folder = os.open(
                    aside,
                    os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                    dir_fd=shelf,
                )
            except OSError as error:
                raise Broken(
                    f"{RETIRED}/{aside}: {type(error).__name__}"
                ) from None
            try:
                for name in sorted(os.listdir(folder)):
                    if NAME.fullmatch(name):
                        found.append(read_seed(folder, name))
            finally:
                os.close(folder)
    finally:
        os.close(shelf)
    return found


def drawn(seeds: Path | None, slug: str, brought: bool) -> bool:
    """Whether every run of *slug* is drawn, run 1 included: always for a competition that did
    not bring its first run along (*brought*), and for one that did once it is reset."""
    if not brought:
        return True
    if seeds is None or not shape.SLUG.fullmatch(slug):
        return False
    return (seeds / slug / RESET).is_file()


def read_seed(folder: int, name: str) -> dict:
    """One file of the history, opened through the directory's descriptor and never through a
    link. Raises Broken for anything that is not a small regular file of JSON."""
    try:
        handle = os.open(
            name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder
        )
    except OSError as error:
        raise Broken(f"{name}: {type(error).__name__}") from None
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            raise Broken(f"{name}: not a file")
        data = os.read(handle, MAX + 1)
    finally:
        os.close(handle)
    if len(data) > MAX:
        raise Broken(f"{name}: too large to be a run's file")
    try:
        record = json.loads(data)
    except ValueError:
        raise Broken(f"{name}: not JSON") from None
    if not isinstance(record, dict):
        raise Broken(f"{name}: not a run's file")
    return record


def moment_of(value: object, name: str, what: str) -> str:
    if not isinstance(value, str):
        raise Broken(f"{name}: {what} that is no moment")
    try:
        moment = dt.datetime.fromisoformat(value)
    except ValueError:
        raise Broken(f"{name}: {what} that is no moment") from None
    if moment.utcoffset() != dt.timedelta(0):
        raise Broken(f"{name}: {what} that is not in UTC")
    return value


def until_of(record: dict, since: str | None, name: str) -> str | None:
    """The end a run's file names, where its run ended without a next one (§47.3)."""
    if "until" not in record:
        return None
    until = moment_of(record["until"], name, "an end")
    if since is None or dt.datetime.fromisoformat(
        until
    ) <= dt.datetime.fromisoformat(since):
        raise Broken(f"{name}: ends before it begins")
    return until


def since_of(
    record: dict, number: int, name: str, brought: bool = True
) -> str | None:
    """The beginning a run's file names: none for a run 1 that was brought along, a moment in
    UTC for every drawn one."""
    since = record.get("since")
    if number == 1 and brought:
        if since is not None:
            raise Broken(f"{name}: run 1 has no beginning")
        return None
    if not isinstance(since, str):
        raise Broken(f"{name}: a run without a beginning")
    try:
        moment = dt.datetime.fromisoformat(since)
    except ValueError:
        raise Broken(f"{name}: a beginning that is no moment") from None
    if moment.utcoffset() != dt.timedelta(0):
        raise Broken(f"{name}: a beginning that is not in UTC")
    return since


def seed_files(seeds: Path | None, slug: str) -> dict[int, dict]:
    """Every file of the competition's history, by run number, read once. Empty where there is
    no history: then there is run 1 alone."""
    if seeds is None or not shape.SLUG.fullmatch(slug):
        return {}
    try:
        folder = os.open(
            seeds / slug, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        )
    except FileNotFoundError:
        return {}
    except OSError as error:
        raise Broken(f"{slug}/: {type(error).__name__}") from None
    try:
        found = {}
        for name in sorted(os.listdir(folder)):
            if name.startswith(".") or name == RESET:
                continue  # what the draw writes under a hidden name, before it is a run
            match = NAME.fullmatch(name)
            if not match:
                raise Broken(f"{slug}/{name}: not a run's file")
            number = int(match.group(1))
            record = read_seed(folder, name)
            if record.get("competition") != slug:
                raise Broken(f"{slug}/{name}: a file of another competition")
            if (number > 1 or "since" in record) and record.get(
                "run"
            ) != number:
                raise Broken(f"{slug}/{name}: names another run")
            found[number] = record
        return found
    finally:
        os.close(folder)


def history(seeds: Path | None, slug: str, brought: bool = True) -> list[Run]:
    """The runs of *slug*, oldest first. Where the competition brought its run 1 along and is
    not reset (drawn()), run 1 always, and one for every later file of the history; otherwise
    one for every file, run 1 included, and none before the first is drawn. The numbers have no
    gap, and each run began after the one before. Raises Broken otherwise: a history that does
    not fit together scores nothing."""
    files = seed_files(seeds, slug)
    every_drawn = drawn(seeds, slug, brought)
    runs = [] if every_drawn else [Run(1)]
    for number in sorted(n for n in files if every_drawn or n > 1):
        expected = runs[-1].number + 1 if runs else 1
        if number != expected:
            raise Broken(f"{slug}/: run {expected} is missing")
        since = since_of(
            files[number], number, f"{slug}/{number}.json", not every_drawn
        )
        before = runs[-1].since if runs else None
        if (
            before is not None
            and since is not None
            and dt.datetime.fromisoformat(since)
            <= dt.datetime.fromisoformat(before)
        ):
            raise Broken(
                f"{slug}/{number}.json: begins before run {number - 1}"
            )
        until = until_of(files[number], since, f"{slug}/{number}.json")
        if (
            runs
            and runs[-1].until is not None
            and (
                since is None
                or dt.datetime.fromisoformat(since)
                < dt.datetime.fromisoformat(runs[-1].until)
            )
        ):
            raise Broken(
                f"{slug}/{number}.json: begins before run {number - 1} ended"
            )
        runs.append(Run(number, since, until))
    if 1 in files and not every_drawn:
        since_of(files[1], 1, f"{slug}/1.json")
    return runs


def current(runs: list[Run]) -> Run | None:
    """The run that is going: the last, unless it ended without a next one (§47.3)."""
    if not runs or runs[-1].until is not None:
        return None
    return runs[-1]


def run_of(runs: list[Run], received: str) -> int:
    """The run a submission received at *received* (ISO 8601) belongs to: the last that began
    at or before that moment, and 0 where none had (before the first drawn run) or where that
    one had ended (§47.3)."""
    if not runs:
        return 0
    moment = dt.datetime.fromisoformat(received)
    first = runs[0]
    if (
        first.since is not None
        and dt.datetime.fromisoformat(first.since) > moment
    ):
        return 0
    chosen = first
    for run in runs[1:]:
        if (
            run.since is not None
            and dt.datetime.fromisoformat(run.since) <= moment
        ):
            chosen = run
    if (
        chosen.until is not None
        and dt.datetime.fromisoformat(chosen.until) <= moment
    ):
        return 0
    return chosen.number

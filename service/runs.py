"""The runs of a competition: which there are, since when, where their labels lie, and which
run a submission belongs to (DEVELOPMENT_PLAN.md §40).

A run is one draw of the data: training pictures, test pictures and their hidden classes, from
two seeds. Run 1 is the set that came with the repository; every later one is drawn on the server
(service/draw.py) and has a file in the seed history:

    <seeds>/<slug>/<n>.json    the seeds of run n and the moment it began; secret, backed up
    <labels>/<slug>.csv        the hidden labels of run 1, where they always lay
    <labels>/<slug>.<n>.csv    the hidden labels of run n >= 2

The seed history is as secret as the labels: whoever has it draws them again. Only the scorer's
user reads it, and nothing it reads leaves this module but run numbers and the moments they
began. A file of run 1 may lie there too (the owner's `ground_truth.seed.json`, copied by hand);
it has no beginning, because run 1 began before anything was submitted.

Which run a submission belongs to says the time it was received: the last run that began before.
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

# The name of a run's file in the history. Nothing else is read there.
NAME = re.compile(r"([1-9][0-9]{0,5})\.json")
# A seed file is small; a bigger one is no seed file.
MAX = 4_000
# Only the scorer's user reads and writes the history.
MODE = 0o600


class Broken(Exception):
    """The history holds something that is not a run's file, or files that do not fit together.
    The text names the place, never a seed."""


def labels_file(labels: Path, slug: str, number: int) -> Path:
    """Where the hidden labels of run *number* lie: run 1 where they always did."""
    return (
        labels / f"{slug}.csv"
        if number == 1
        else labels / f"{slug}.{number}.csv"
    )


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


def since_of(record: dict, number: int, name: str) -> str | None:
    """The beginning a run's file names: none for run 1, a moment in UTC for every later one."""
    since = record.get("since")
    if number == 1:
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
            if name.startswith("."):
                continue  # what the draw writes under a hidden name, before it is a run
            match = NAME.fullmatch(name)
            if not match:
                raise Broken(f"{slug}/{name}: not a run's file")
            number = int(match.group(1))
            record = read_seed(folder, name)
            if record.get("competition") != slug:
                raise Broken(f"{slug}/{name}: a file of another competition")
            if number > 1 and record.get("run") != number:
                raise Broken(f"{slug}/{name}: names another run")
            found[number] = record
        return found
    finally:
        os.close(folder)


def history(seeds: Path | None, slug: str) -> list[Run]:
    """The runs of *slug*, oldest first: run 1 always, and one for every later file of the
    history. The numbers have no gap, and each run began after the one before. Raises Broken
    otherwise: a history that does not fit together scores nothing."""
    files = seed_files(seeds, slug)
    runs = [Run(1)]
    for number in sorted(n for n in files if n > 1):
        if number != runs[-1].number + 1:
            raise Broken(f"{slug}/: run {runs[-1].number + 1} is missing")
        since = since_of(files[number], number, f"{slug}/{number}.json")
        before = runs[-1].since
        if (
            before is not None
            and since is not None
            and dt.datetime.fromisoformat(since)
            <= dt.datetime.fromisoformat(before)
        ):
            raise Broken(
                f"{slug}/{number}.json: begins before run {number - 1}"
            )
        runs.append(Run(number, since))
    if 1 in files:
        since_of(files[1], 1, f"{slug}/1.json")
    return runs


def run_of(runs: list[Run], received: str) -> int:
    """The run a submission received at *received* (ISO 8601) belongs to: the last that began
    at or before that moment."""
    moment = dt.datetime.fromisoformat(received)
    number = runs[0].number
    for run in runs[1:]:
        if (
            run.since is not None
            and dt.datetime.fromisoformat(run.since) <= moment
        ):
            number = run.number
    return number

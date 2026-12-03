"""Drawing a new run on the server (DEVELOPMENT_PLAN.md §40), and the other requests of the
moderation page that change a competition: reset it, make one, show it on the site (§43.6, §43.7).

    uv run python -m service.draw --draws DIR --seeds DIR --clone DIR --labels DIR --tables DIR --www DIR --board DIR [--competitions DIR] [--generator SOCKET | --generator-subprocess]

A run is one draw of a competition's data: training pictures, test pictures and their hidden
labels, from one seed and the competition's generator (§47.3; geomforms1's runs 1 and 2 had two
seeds and tools/make_data.py, and their files say so). The owner asks for a new one on the
moderation page, which leaves a request (service/draws.py). This process runs as the scorer's
user, the one that reads the labels, and carries each request out:

1. the seed: what the owner typed on the moderation page (§40.4), or 128 bits from the operating
   system (`secrets`). No page shows it, and no command line or shell history holds it. A seed
   that an earlier run had is not drawn: the request is removed (draws.Repeated);
2. seed and generator first, into a hidden file of the history (`<seeds>/<slug>/.<n>.json`):
   whatever goes wrong after this, the run can be drawn again from it;
3. the data, twice, in the generator's own process (service/generate.py), compared, and held
   against the facts of the entry;
4. the hidden labels into `<labels>/<slug>.<n>.csv`;
5. the run's file in the history, `<seeds>/<slug>/<n>.json`, with seed, generator, the moment it
   begins and the hashes of what was written. From this moment submissions count for the new run;
6. the pictures next to the score tables, `<tables>/<slug>.npz`, in one rename: the scorer
   checks them there and, where the competition is public, puts a copy into its tree, where the
   web server takes it from (§43.7: a competition that is not public shows nothing);
7. the hidden file goes, and the scorer runs (service/score.py): every page that names the run or
   shows its pictures is written anew, and earlier submissions stand under "earlier runs".

Every run of this command first keeps this repository's challenges in the directory of the
challenges where they are not yet (§47.6, migrate()), then completes what an earlier one left
half done: a hidden file of the history without its run, a run without its labels or pictures.
From its seed and its own generator it draws the same data again; where a file is there and is
not what its run's file names, it refuses. A run of before §47 holds no generator and cannot be
drawn again; its files are what there is.

The other requests (service/draws.py):

* **reset** puts the competition's history aside (`<seeds>/.retired/<slug>-<moment>/`) and its
  labels (`<labels>/retired/<slug>-<moment>/`), deletes nothing, and leaves `reset.json` in a new
  history: from then on every run of it is drawn, run 1 too, and until then it has none;
* **create** (§47) runs the generator of a new challenge with seed 0 in a process of its own
  (service/generate.py), twice, and keeps its entry in `<competitions>/<slug>.json`
  (service/competitions.py), not public, with the facts of that draw, where the slug is free;
* **edit** (§47) changes an entry; a new generator is run first, and it ends the current run
  (its file in the history gets `until`), only where the request says so;
* **public** turns an entry's switch.

**A run of a challenge** (§47.3) has one seed, and its file in the history holds the generator it
was drawn with, word for word: the run can be drawn again from it, whatever the entry says now.
**The generator never runs in this process**: it is code from a form, and this user reads every
label. It runs where service/generate.py says, on the server behind a socket of its own
(`--generator`), in the local stack and the tests as a subprocess (`--generator-subprocess`);
named neither, no generator runs and what needs one is refused (fail closed, §47.12). While it
runs, the draw lets go of the scorer's lock: a generator may take minutes, and writes come only
after it. What it says when it fails reaches the moderation page only for seed 0, never for a
run's seed (it could print the seed), and never the journal.

The command ends with 0 where every request was carried out or refused for a reason the moderation
page shows (a generator's own error, a seed a run had before), and with 1 where the draw itself
failed: no generator's unit, a run that could not be drawn or completed, a write, the scorer.

What became of each request, the moderation page reads in `<tables>/requests.json`.

After any of them the scorer runs, so that the site says what is now true.

The seed history is as secret as the labels: whoever has it draws them again. It lies in a
directory only this user reads, and the role backs it up encrypted. Nothing leaves this process
but the pictures, which are public, and the run's number and beginning.

Nothing of a submission and nothing of a seed reaches the journal: a failure is reported by its
kind.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import secrets
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import challenge
import numpy as np
import sitelib
from challenge import Entry, Unfit
from contest import Contest
from sitelib import Run

from service import competitions, draws, runs, score
from service import generate as generator_process

# The size of a run: what run 1 has, so that a run is a run, whichever it is.
# A seed: as many bits as make_data.py drew for run 1's test set.
BITS = draws.BITS
# The history and the labels: the scorer's user alone.
SECRET_MODE = 0o600
SECRET_DIR_MODE = 0o700


class Refused(Exception):
    """A draw that cannot go on without somebody looking. The text names places and numbers,
    never a seed."""


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_secret(path: Path, content: bytes) -> None:
    """Write a file only this user reads, in one rename. Never over a link."""
    fresh = path.with_name(f".{path.name}.new")
    fresh.unlink(missing_ok=True)
    handle = os.open(
        fresh,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
        SECRET_MODE,
    )
    with os.fdopen(handle, "wb") as out:
        os.fchmod(out.fileno(), SECRET_MODE)
        out.write(content)
        out.flush()
        os.fsync(out.fileno())
    os.replace(fresh, path)


def secret_dir(folder: Path) -> Path:
    """A directory only this user reads, made here where it is missing. Never a link."""
    if folder.is_symlink():
        raise Refused(f"{folder.name}/ is a link")
    if not folder.is_dir():
        folder.mkdir(mode=SECRET_DIR_MODE)
        folder.chmod(SECRET_DIR_MODE)
    return folder


def history_dir(seeds: Path, slug: str) -> Path:
    """The competition's directory in the history, made here for its first later run: the role
    makes <seeds>, this the directory below, for this user alone."""
    folder = seeds / slug
    if folder.is_symlink():
        raise Refused(f"{slug}/ in the seed history is a link")
    if not folder.is_dir():
        folder.mkdir(mode=SECRET_DIR_MODE)
        folder.chmod(SECRET_DIR_MODE)
    return folder


def read_record(folder: Path, name: str) -> dict:
    """A file of the history, read the way runs.py reads them: through the directory's
    descriptor, never through a link."""
    handle = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        return runs.read_seed(handle, name)
    except runs.Broken as broken:
        raise Refused(str(broken)) from None
    finally:
        os.close(handle)


def put_labels(path: Path, content: bytes) -> None:
    """The hidden labels of a run, unless they are there already with exactly this content."""
    if path.is_symlink():
        raise Refused(f"{path.name} is a link")
    if path.exists():
        if path.read_bytes() != content:
            raise Refused(
                f"{path.name} is there and is not what the run's seeds give"
            )
        return
    write_secret(path, content)


def contest_of(slug: str, folder: Path | None) -> Contest:
    """The competition *slug*, of this repository or made on the moderation page (*folder*).
    Raises Refused where there is none."""
    found = competitions.find(folder, slug)
    if found is None:
        raise Refused(f"{slug}: no such competition")
    return found


def put_pictures(tables: Path, contest: Contest, content: bytes) -> bool:
    """The pictures of the current run next to the score tables (score.pictures_name()), in one
    rename: the scorer publishes them from there where the competition is public."""
    if not contest.COMPETITION.training:
        return False
    return score.publish_table(
        tables, score.pictures_name(contest.slug), content
    )


def history_of(contest: Contest, seeds: Path) -> list[Run]:
    try:
        return runs.history(seeds, contest.slug, contest.brought_first_run)
    except runs.Broken as broken:
        raise Refused(f"seed history: {broken}") from None


def labels_of(contest: Contest, seeds: Path, labels: Path, number: int) -> Path:
    """Where the labels of run *number* of *contest* lie (runs.labels_file())."""
    brought = not runs.drawn(seeds, contest.slug, contest.brought_first_run)
    return runs.labels_file(labels, contest.slug, number, brought)


def used(seeds: Path, slug: str) -> set[int]:
    """Every seed a run of *slug* ever had: training and test seeds of its history, of every
    history put aside by a reset (§43.6: a training set that was published stays published),
    and run 1's training seed from its manifest where it brought one (tools/app_files.py)."""
    found: set[int] = set()
    try:
        files = list(runs.seed_files(seeds, slug).values())
        files += runs.retired_files(seeds, slug)
    except runs.Broken as broken:
        raise Refused(f"seed history: {broken}") from None
    for record in files:
        for name in (*draws.SEEDS, draws.SEED):
            try:
                found.add(int(record[name]))
            except (KeyError, TypeError, ValueError):
                pass  # run 1's file has no training seed, a challenge's run one seed
    manifest = sitelib.ROOT / slug / "data" / "manifest.json"
    if manifest.is_file():
        try:
            found.add(
                int(json.loads(manifest.read_text("utf-8"))["train"]["seed"])
            )
        except (KeyError, TypeError, ValueError):
            raise Refused(
                f"{slug}/data/manifest.json: no training seed"
            ) from None
    return found


def draw(
    slug: str | Contest,
    after: int,
    seeds: Path,
    labels: Path,
    tables: Path,
    *,
    chosen: dict[str, str] | None = None,
    now: Callable[[], dt.datetime] = utc_now,
    folder: Path | None = None,
    runner: Runner | None = None,
) -> Run | None:
    """Carry out a request for a new run of *slug*: run *after* + 1, if *after* is the current
    run (0: there is none yet), from the seed the owner typed (*chosen*) or one rolled, with its
    generator called through *runner* (§47.3). Returns the new run, or None for a request that
    was overtaken. Raises draws.Repeated for a seed a run had before."""
    contest = slug if isinstance(slug, Contest) else contest_of(slug, folder)
    history = history_of(contest, seeds)
    current = history[-1].number if history else 0
    if current != after:
        return None
    chosen = chosen or {}
    if set(chosen) - {draws.SEED}:
        raise Refused(f"{contest.slug}: a run has one seed (§47.3)")
    return begin_challenge(
        entry_of(contest.slug, folder),
        contest,
        after + 1,
        seeds,
        labels,
        tables,
        runner or local_runner,
        now,
        chosen.get(draws.SEED),
    )


def entry_of(slug: str, folder: Path | None) -> Entry:
    """The entry of *slug*: the one the directory of the challenges keeps, or, for one of this
    repository's before it is kept there, its entry.json (§47.6)."""
    found = competitions.entry_or_repo(folder, slug)
    if found is None:
        raise Refused(f"{slug}: no entry")
    return found


def migrate(folder: Path) -> list[str]:
    """Keep each of this repository's challenges in the directory of the challenges, once
    (§47.6): from then on that entry is it, and the moderation page changes it. Its history,
    its labels and its run go on as they are. Returns what happened, one line each."""
    said = []
    for slug in sorted(competitions.code_slugs()):
        if competitions.entry(folder, slug) is None:
            competitions.write(
                folder, challenge.repo_entry(sitelib.ROOT / slug)
            )
            said.append(f"{slug}: kept in the directory of the challenges")
    return said


# ------------------------------------------------------------------ challenges (§47)

# How the draw has a challenge's generator called: its code and a seed in, the four arrays out.
# On the server over the socket of the generator's own unit, elsewhere as a subprocess
# (service/generate.py).
Runner = Callable[[str, int], dict[str, np.ndarray]]


def local_runner(code: str, seed: int) -> dict[str, np.ndarray]:
    return generator_process.call(code, seed)


def socket_runner(path: Path) -> Runner:
    def run(code: str, seed: int) -> dict[str, np.ndarray]:
        return generator_process.call(code, seed, socket_path=path)

    return run


# The kind of the failure where no generator may run on this machine.
NO_UNIT = "unit"
# The kinds of a failure that are this machine's, not the generator's: they make the draw fail,
# where a generator's own error is a refused request (§47.12).
MACHINE = frozenset({NO_UNIT, "socket"})


def no_runner(code: str, seed: int) -> dict[str, np.ndarray]:
    """Where neither the generator's unit nor a subprocess is named, no generator runs: the
    draw runs as the user that reads every label and seed (fail closed, §47.12)."""
    raise generator_process.Failed(
        NO_UNIT, "no generator's unit is named here (--generator)"
    )


def unlocked(runner: Runner, held: score.Held) -> Runner:
    """*runner* with the scorer's lock let go of while the generator runs. A generator may take
    ten minutes, twice, and the scorer after a submission waited for the lock and gave up
    (found in the VM on 2026-11-23, §47.12). The draw writes nothing while its generator runs,
    and the scorer writes nothing the draw reads: what a run's beginning writes, it writes
    after the generator, under the lock again."""

    def run(code: str, seed: int) -> dict[str, np.ndarray]:
        with held.released():
            return runner(code, seed)

    return run


class Unsaved(Exception):
    """A request of the moderation page that was not carried out: what the journal may say (no
    word of the generator's), and what the page may say (for seed 0, the generator's own).
    *machine* where the fault is this machine's, not the request's (MACHINE)."""

    def __init__(
        self, line: str, said: str = "", machine: bool = False
    ) -> None:
        super().__init__(line)
        self.line = line
        self.said = said or line
        self.machine = machine


def same(first: dict[str, np.ndarray], second: dict[str, np.ndarray]) -> bool:
    return all(
        first[name].dtype == second[name].dtype
        and first[name].shape == second[name].shape
        and np.array_equal(first[name], second[name])
        for name in challenge.ARRAYS
    )


def drawn_twice(
    code: str, seed: int, runner: Runner, slug: str
) -> dict[str, np.ndarray]:
    """The arrays of *code* for *seed*, drawn twice and compared: a seed is a recipe (§16.3).
    Raises generator_process.Failed, or Refused where the two differ."""
    first = runner(code, seed)
    if not same(first, runner(code, seed)):
        raise Refused(f"{slug}: two draws from the same seed differ")
    return first


def tried(
    task: str, size: int, code: str, runner: Runner, slug: str
) -> tuple[challenge.Facts, tuple[bytes, ...]]:
    """Run a generator with seed 0, twice, and take the facts of its draw and the pictures of
    the card from it. Raises Unsaved, with what the generator said, where it fails or draws
    something the task does not take: seed 0 is no run's, so its words may reach the page."""
    try:
        arrays = drawn_twice(code, challenge.ILLUSTRATION_SEED, runner, slug)
        facts = challenge.facts_of(arrays, task, size)
    except generator_process.Failed as failed:
        raise Unsaved(
            f"{slug}: the generator failed ({failed.kind})",
            f"generate(0): {failed.kind}\n{failed.said}".strip(),
            machine=failed.kind in MACHINE,
        ) from None
    except (Refused, Unfit) as error:
        raise Unsaved(f"{slug}: {error}") from None
    return facts, challenge.illustration_of(arrays, task, facts)


def seed_of(record: dict, slug: str, number: int, name: str) -> int:
    """The one seed of a challenge's run, as a number."""
    if record.get("competition") != slug or record.get("run") != number:
        raise Refused(f"{slug}/{name}: names another run")
    try:
        seed = int(record[draws.SEED])
    except (KeyError, TypeError, ValueError):
        raise Refused(f"{slug}/{name}: holds no seed") from None
    if not 0 < seed < 1 << BITS:
        raise Refused(f"{slug}/{name}: a seed out of range")
    return seed


def data_of_run(
    entry: Entry, record: dict, seed: int, runner: Runner
) -> tuple[bytes, bytes, challenge.Facts]:
    """The files of a challenge's run from its own generator and seed: the published .npz, the
    hidden labels, and the facts. Raises Refused; what the generator said stays here, since it
    knew the seed."""
    code = record.get("generator")
    if not isinstance(code, str):
        raise Refused(f"{entry.slug}: a run without its generator")
    try:
        arrays = drawn_twice(code, seed, runner, entry.slug)
        facts = challenge.facts_of(arrays, entry.task, entry.size)
    except generator_process.Failed as failed:
        raise Refused(
            f"{entry.slug}: the generator failed ({failed.kind})"
        ) from None
    except Unfit:
        raise Refused(
            f"{entry.slug}: this seed draws what the task does not take"
        ) from None
    archive, truth = challenge.files_of(arrays, entry.task, entry.size, facts)
    return archive, truth, facts


def begin_challenge(
    entry: Entry,
    contest: Contest,
    number: int,
    seeds: Path,
    labels: Path,
    tables: Path,
    runner: Runner,
    now: Callable[[], dt.datetime],
    typed: str | None = None,
) -> Run:
    """Draw run *number* of the challenge *entry* and let it begin, in the order of begin():
    seed and generator into a hidden file, the data, the labels, the run's file, the pictures.
    Raises draws.Repeated for a seed a run had before."""
    slug = entry.slug
    folder = history_dir(seeds, slug)
    hidden = f".{number}.json"
    if (folder / hidden).exists():
        record = read_record(folder, hidden)
    else:
        if typed is not None and not draws.typed(typed):
            raise Refused(f"{slug}: a typed seed that is none")
        record = {
            "competition": slug,
            "run": number,
            draws.SEED: typed or str(secrets.randbits(BITS)),
            "typed": typed is not None,
            "generator": entry.generator,
        }
        if int(record[draws.SEED]) in used(seeds, slug):
            raise draws.Repeated(f"{slug}: a seed that a run had before")
        write_secret(
            folder / hidden, (json.dumps(record, indent=2) + "\n").encode()
        )
    seed = seed_of(record, slug, number, hidden)
    archive, truth, facts = data_of_run(entry, record, seed, runner)
    if entry.facts is not None and not alike(facts, entry.facts):
        raise Refused(
            f"{slug}: this seed draws data of other sizes or types than the entry's facts"
        )
    put_labels(labels_of(contest, seeds, labels, number), truth)
    since = now().astimezone(dt.UTC).replace(microsecond=0)
    final = {
        **record,
        "since": since.isoformat(),
        "generator_sha256": sha256(str(record["generator"]).encode("utf-8")),
        "facts": facts.as_json(),
        "files": {"pictures": sha256(archive), "labels": sha256(truth)},
    }
    write_secret(
        folder / f"{number}.json", (json.dumps(final, indent=2) + "\n").encode()
    )
    put_pictures(tables, contest, archive)
    (folder / hidden).unlink()
    return Run(number, final["since"])


def complete_challenge(
    entry: Entry,
    contest: Contest,
    seeds: Path,
    labels: Path,
    tables: Path,
    runner: Runner,
    now: Callable[[], dt.datetime],
) -> Run | None:
    """complete() for a challenge: a run begun and not finished is finished, and the files of
    the last run are drawn again from its own generator and seed where they are missing."""
    slug = entry.slug
    history = history_of(contest, seeds)
    number = history[-1].number if history else 0
    home = seeds / slug
    if home.is_dir() and (home / f".{number + 1}.json").exists():
        return begin_challenge(
            entry, contest, number + 1, seeds, labels, tables, runner, now
        )
    if not history or (
        number == 1 and not runs.drawn(seeds, slug, contest.brought_first_run)
    ):
        return None  # none yet, or the run 1 this repository brought along
    record = read_record(home, f"{number}.json")
    labels_file = labels_of(contest, seeds, labels, number)
    pictures = tables / score.pictures_name(slug)
    files = record.get("files") or {}
    if (
        labels_file.is_file()
        and sha256(labels_file.read_bytes()) == files.get("labels")
        and pictures.is_file()
        and sha256(pictures.read_bytes()) == files.get("pictures")
    ):
        return None
    seed = seed_of(record, slug, number, f"{number}.json")
    archive, truth, _ = data_of_run(entry, record, seed, runner)
    if (sha256(archive), sha256(truth)) != (
        files.get("pictures"),
        files.get("labels"),
    ):
        raise Refused(
            f"{slug}/{number}.json: its generator and seed no longer give the files it names"
        )
    put_labels(labels_file, truth)
    if runs.current(history) is not None:
        put_pictures(tables, contest, archive)
    return history[-1]


def end_run(
    contest: Contest, seeds: Path, now: Callable[[], dt.datetime]
) -> int | None:
    """End the current run of *contest* without a next one (§47.3): its file in the history
    names the moment as `until`. Returns its number, or None where none is going."""
    going = runs.current(history_of(contest, seeds))
    if going is None:
        return None
    folder = seeds / contest.slug
    name = f"{going.number}.json"
    record = read_record(folder, name)
    moment = now().astimezone(dt.UTC).replace(microsecond=0)
    record["until"] = moment.isoformat()
    write_secret(folder / name, (json.dumps(record, indent=2) + "\n").encode())
    return going.number


def alike(drawn: challenge.Facts, kept: challenge.Facts) -> bool:
    """Whether a draw has the facts the entry keeps, but for the size of its training set: the
    pages and the contract are made from the entry's (§47.3)."""
    return replace(drawn, n_train=kept.n_train) == kept


def taken_slugs(folder: Path) -> frozenset[str]:
    return frozenset(
        competitions.code_slugs()
        | {found.slug for found in competitions.read_all(folder)[0]}
        | competitions.retired_slugs(folder)
    )


def create(
    folder: Path,
    fields: dict,
    runner: Runner,
    now: Callable[[], dt.datetime] = utc_now,
) -> str:
    """Make a new challenge from a request's fields, not public (§47.5): its generator is run
    with seed 0 first, and nothing is made where it fails. Returns what happened, one line.
    Raises Unsaved."""
    slug = fields.get("slug")
    try:
        checked_fields = challenge.request_fields(fields, new=True)
        challenge.slug_of(checked_fields["slug"], taken_slugs(folder))
    except Unfit as unfit:
        raise Unsaved(f"{slug}: not made ({unfit})") from None
    facts, illustration = tried(
        checked_fields["task"],
        checked_fields["size"],
        checked_fields["generator"],
        runner,
        checked_fields["slug"],
    )
    moment = now().astimezone(dt.UTC).replace(microsecond=0)
    made = replace(
        challenge.entry_of(checked_fields, moment.isoformat()),
        facts=facts,
        illustration=illustration,
    )
    competitions.write(folder, made)
    return f"{made.slug}: made, {made.task} {made.size}, not public"


def edit(
    folder: Path,
    slug: str,
    fields: dict,
    end: bool,
    seeds: Path,
    runner: Runner,
    now: Callable[[], dt.datetime] = utc_now,
) -> str:
    """Change a challenge's entry from a request's fields (§47.5). A new generator is run with
    seed 0 first and ends the current run, which the request has to say (*end*). The entry as it
    was is kept aside. Returns what happened, one line. Raises Unsaved."""
    before = competitions.entry(folder, slug)
    if before is None:
        raise Unsaved(f"{slug}: no such challenge")
    try:
        after = challenge.edited(before, fields)
    except Unfit as unfit:
        raise Unsaved(f"{slug}: not saved ({unfit})") from None
    contest = challenge.make(before)
    new_generator = after.generator != before.generator
    going = None
    if new_generator:
        if any(
            path.name.startswith(".") and path.name.endswith(".json")
            for path in (seeds / slug).glob(".*.json")
        ):
            raise Unsaved(f"{slug}: a run is being drawn, not saved; try again")
        going = runs.current(history_of(contest, seeds))
        if going is not None and not end:
            raise Unsaved(
                f"{slug}: not saved, run {going.number} is going; a new generator ends it, "
                "and the request did not say so"
            )
        facts, illustration = tried(
            after.task, after.size, after.generator, runner, slug
        )
        history = history_of(contest, seeds)
        if (
            history
            and before.facts is not None
            and challenge.contract_of(after.task, after.size, facts)
            != challenge.contract_of(before.task, before.size, before.facts)
        ):
            # The submissions of every run are scored again after each submission, under the
            # contract of today: one with another size of test set or another type of labels
            # would void them all (CLAUDE.md, "Was beißt" 30).
            raise Unsaved(
                f"{slug}: not saved, the new generator changes the format of a submission "
                f"({facts.n_test} test cases, labels {facts.y_dtype}); that needs a reset first"
            )
        after = replace(after, facts=facts, illustration=illustration)
    if after == before:
        return f"{slug}: nothing changed"
    _, stamp = stamp_of(now)
    competitions.keep_version(folder, slug, stamp)
    competitions.write(folder, after)
    ended = end_run(contest, seeds, now) if new_generator else None
    return f"{slug}: saved" + (f", run {ended} ended" if ended else "")


def report(
    tables: Path,
    name: str,
    slug: str,
    action: str,
    ok: bool,
    said: str,
    now: Callable[[], dt.datetime],
) -> None:
    """What became of a request, for the moderation page: the last REPORTED of them in
    `<tables>/requests.json`, newest first. Never a seed: what a run's draw says is its kind."""
    path = tables / REQUESTS
    try:
        earlier = json.loads(path.read_text(encoding="utf-8"))["results"]
        if not isinstance(earlier, list):
            earlier = []
    except (OSError, ValueError, KeyError, TypeError):
        earlier = []
    moment = now().astimezone(dt.UTC).replace(microsecond=0)
    results = [
        {
            "request": name.removesuffix(".json"),
            "competition": slug,
            "action": action,
            "at": moment.isoformat(),
            "ok": ok,
            "said": said[:6000],
        },
        *earlier,
    ][:REPORTED]
    score.publish_table(
        tables,
        REQUESTS,
        (
            json.dumps({"results": results}, indent=2, ensure_ascii=False)
            + "\n"
        ).encode("utf-8"),
    )


# What became of the last requests, next to the score tables (§47.5).
REQUESTS = "requests.json"
REPORTED = 30


def put_aside(contest: Contest, seeds: Path, labels: Path, stamp: str) -> None:
    """The history of *contest* and its labels, aside under *stamp*: nothing is deleted
    (§43.6). Seeds of a history put aside count as used ever after (used())."""
    slug = contest.slug
    home = seeds / slug
    if home.is_symlink():
        raise Refused(f"{slug}/ in the seed history is a link")
    if home.is_dir():
        aside = secret_dir(seeds / runs.RETIRED) / f"{slug}-{stamp}"
        if aside.exists():
            raise Refused(f"{slug}: a reset at this moment lies aside already")
        os.rename(home, aside)
    kept = (
        [
            path
            for path in labels.iterdir()
            if path.is_file()
            and not path.is_symlink()
            and (
                path.name == f"{slug}.csv" or runs.labels_name(path.name, slug)
            )
        ]
        if labels.is_dir()
        else []
    )
    if kept:
        shelf = secret_dir(secret_dir(labels / "retired") / f"{slug}-{stamp}")
        for path in kept:
            os.rename(path, shelf / path.name)


def stamp_of(now: Callable[[], dt.datetime]) -> tuple[dt.datetime, str]:
    moment = now().astimezone(dt.UTC).replace(microsecond=0)
    return moment, moment.strftime("%Y%m%dT%H%M%SZ")


def reset(
    contest: Contest,
    after: int,
    seeds: Path,
    labels: Path,
    tables: Path,
    board: Path,
    now: Callable[[], dt.datetime] = utc_now,
) -> bool:
    """Set *contest* back to no run (§43.6), if *after* is its current run: its history and its
    labels go aside under the moment, nothing is deleted, and a new history holds reset.json.
    The pictures go, next to the tables and from the board's tree; the scorer takes the pages
    that need a run after them. Returns False for a request that was overtaken."""
    slug = contest.slug
    history = history_of(contest, seeds)
    if (history[-1].number if history else 0) != after:
        return False
    moment, stamp = stamp_of(now)
    put_aside(contest, seeds, labels, stamp)
    folder = history_dir(seeds, slug)
    write_secret(
        folder / runs.RESET,
        (
            json.dumps(
                {"competition": slug, "reset": moment.isoformat()}, indent=2
            )
            + "\n"
        ).encode(),
    )
    training = contest.COMPETITION.training
    if training:
        (tables / score.pictures_name(slug)).unlink(missing_ok=True)
        (board / slug / training).unlink(missing_ok=True)
    return True


def delete(
    contest: Contest,
    folder: Path,
    seeds: Path,
    labels: Path,
    tables: Path,
    board: Path,
    now: Callable[[], dt.datetime] = utc_now,
) -> None:
    """Take a competition made on the moderation page off the list (§45): its definition, its
    history and its labels go aside under the moment, what the scorer made of it next to the
    tables goes (it is made from the rest), and its slug stays taken. Requires one that is not
    public: its pages are out of the board's tree already."""
    slug = contest.slug
    _, stamp = stamp_of(now)
    put_aside(contest, seeds, labels, stamp)
    competitions.retire(folder, slug, stamp)
    for name in [
        f"{slug}.json",
        score.pictures_name(slug),
        *(
            score.preview_name(slug, sheet)
            for sheet in sitelib.preview_names(contest.COMPETITION)
        ),
    ]:
        (tables / name).unlink(missing_ok=True)
    score.prune(board, slug, set())


def carry_out(
    requests: Path,
    seeds: Path,
    clone: Path,
    labels: Path,
    tables: Path,
    www: Path,
    board: Path,
    site: sitelib.Site | None = None,
    *,
    now: Callable[[], dt.datetime] = utc_now,
    folder: Path | None = None,
    runner: Runner = local_runner,
) -> tuple[list[str], bool]:
    """Complete what was left, carry out every request, then score. Returns what happened, one
    line each, and whether all of it went well. Holds the scorer's lock throughout: nobody
    writes the board while a run begins. *folder* holds the challenges made on the moderation
    page; without it, requests that need it are not carried out. *runner* calls a challenge's
    generator (§47.4)."""
    said: list[str] = []
    well = True
    changed = False
    # A competition whose last run is not whole gets no next one until it is.
    stuck: set[str] = set()
    with score.locked(tables) as held:
        runner = unlocked(runner, held)
        if folder is not None:
            moved = migrate(folder)
            changed = changed or bool(moved)
            said += moved
        for contest in competitions.every(folder):
            slug = contest.slug
            try:
                finished = complete_challenge(
                    entry_of(slug, folder),
                    contest,
                    seeds,
                    labels,
                    tables,
                    runner,
                    now,
                )
            except (Refused, OSError) as error:
                well = False
                stuck.add(slug)
                said.append(f"{slug}: not completed ({describe(error)})")
                continue
            if finished is not None:
                changed = True
                said.append(f"{slug}: run {finished.number} completed")
        # Made first, then switched, then drawn: one visit of the page can ask for all three.
        for name, record in sorted(
            draws.read_all(requests),
            key=lambda item: ORDER.get(
                (item[1] or {}).get("action", "draw"), len(ORDER)
            ),
        ):
            if record is None:
                draws.remove(requests, name)
                well = False
                said.append(f"{name}: not a request, removed unread")
                continue
            action = record.get("action")
            if action in ("create", "edit"):
                draws.remove(requests, name)
                slug = (
                    record["competition"]
                    if action == "edit"
                    else str(record["fields"].get("slug"))
                )
                if folder is None:
                    well = False
                    said.append(f"{name}: no place for challenges, removed")
                    continue
                try:
                    line = (
                        create(folder, record["fields"], runner, now)
                        if action == "create"
                        else edit(
                            folder,
                            slug,
                            record["fields"],
                            record["end"],
                            seeds,
                            runner,
                            now,
                        )
                    )
                except Unsaved as unsaved:
                    # Refused, and the page says why: the draw went well, unless the fault is
                    # this machine's (§47.12).
                    well = well and not unsaved.machine
                    said.append(unsaved.line)
                    report(tables, name, slug, action, False, unsaved.said, now)
                    continue
                except (Refused, Unfit, OSError) as error:
                    well = False
                    line = f"{slug}: not carried out ({describe(error)})"
                    said.append(line)
                    report(tables, name, slug, action, False, line, now)
                    continue
                changed = True
                said.append(line)
                report(tables, name, slug, action, True, line, now)
                continue
            slug = record["competition"]
            try:
                contest = contest_of(slug, folder)
            except Refused:
                draws.remove(requests, name)
                well = False
                said.append(f"{name}: no such competition, removed")
                continue
            if action == "public":
                draws.remove(requests, name)
                if folder is None:
                    well = False
                    said.append(
                        f"{slug}: no place for challenges, nothing switched"
                    )
                    continue
                competitions.published(folder, slug, record["public"])
                changed = True
                said.append(
                    f"{slug}: {'public' if record['public'] else 'not public'}"
                )
                continue
            if action == "delete":
                draws.remove(requests, name)
                if folder is None or slug in competitions.code_slugs():
                    well = False
                    said.append(
                        f"{slug}: comes with the repository, not deleted; a reset sets it back"
                    )
                    continue
                if contest.public:
                    well = False
                    said.append(
                        f"{slug}: public, not deleted; switch it off first"
                    )
                    continue
                try:
                    delete(contest, folder, seeds, labels, tables, board, now)
                except (Refused, Unfit, OSError) as error:
                    well = False
                    said.append(f"{slug}: not deleted ({describe(error)})")
                    continue
                changed = True
                said.append(f"{slug}: deleted, put aside")
                continue
            if action == "reset":
                try:
                    done = reset(
                        contest,
                        record["after"],
                        seeds,
                        labels,
                        tables,
                        board,
                        now,
                    )
                except (Refused, OSError) as error:
                    well = False
                    said.append(f"{slug}: not reset ({describe(error)})")
                    continue
                draws.remove(requests, name)
                if done:
                    changed = True
                    stuck.discard(slug)
                    said.append(f"{slug}: reset, no run")
                else:
                    said.append(
                        f"{slug}: reset after run {record['after']} overtaken, nothing done"
                    )
                continue
            after = record["after"]
            if slug in stuck:
                # The request stays: once the last run is whole, the next one is drawn.
                well = False
                said.append(
                    f"{slug}: no new run while run {after} is not whole"
                )
                continue
            try:
                made = draw(
                    contest,
                    after,
                    seeds,
                    labels,
                    tables,
                    chosen={
                        key: record[key]
                        for key in (*draws.SEEDS, draws.SEED)
                        if key in record
                    },
                    now=now,
                    folder=folder,
                    runner=runner,
                )
            except draws.Repeated:
                # Trying again would not help: the request goes, and nothing is drawn. A
                # refused request, and the page says why (§47.12).
                draws.remove(requests, name)
                said.append(
                    f"{slug}: request after run {after} names a seed that a run had before, "
                    "removed, nothing drawn"
                )
                if contest.origin == "challenge":
                    report(tables, name, slug, "draw", False, said[-1], now)
                continue
            except (Refused, OSError) as error:
                # The request stays: the next run tries again, and the page says it is waiting.
                well = False
                line = f"{slug}: no new run ({describe(error)})"
                said.append(line)
                if contest.origin == "challenge":
                    report(tables, name, slug, "draw", False, line, now)
                continue
            draws.remove(requests, name)
            if made is None:
                said.append(
                    f"{slug}: request after run {after} overtaken, nothing drawn"
                )
            else:
                changed = True
                said.append(f"{slug}: run {made.number} begins {made.since}")
                if contest.origin == "challenge":
                    report(tables, name, slug, "draw", True, said[-1], now)
        if changed:
            for slug, outcome in score.run(
                clone,
                labels,
                tables,
                www,
                board,
                site,
                seeds=seeds,
                folder=folder,
            ).items():
                if not isinstance(outcome, tuple):
                    well = False
                    said.append(f"{slug}: not scored ({outcome})")
    return said, well


# The order requests are carried out in, by their action.
ORDER = {
    "create": 0,
    "edit": 1,
    "public": 2,
    "reset": 3,
    "draw": 4,
    "delete": 5,
}


def describe(error: Exception) -> str:
    """What a failure may say: a refusal its own text (places and numbers), anything else its kind."""
    return (
        str(error)
        if isinstance(error, (Refused, Unfit))
        else type(error).__name__
    )


def main(argv: list[str] | None = None) -> int:
    """The command. Returns 0 if everything went well, otherwise 1."""
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    for name, text in (
        ("--draws", "where the moderation page leaves requests"),
        ("--seeds", "the seed history, <slug>/<n>.json; secret"),
        ("--clone", "the worker's clone of the submissions repository"),
        (
            "--labels",
            "directory of the hidden labels, <slug>.csv and <slug>.<n>.csv",
        ),
        ("--tables", "where the score tables go, <slug>.json"),
        ("--www", "where the site is served from; read for run 1's pictures"),
        (
            "--board",
            "the scorer's tree: pages, and the pictures of a public run",
        ),
    ):
        p.add_argument(name, type=Path, required=True, help=text)
    p.add_argument(
        "--competitions",
        type=Path,
        help="the challenges made on the moderation page, <slug>.json; this writes there",
    )
    where = p.add_mutually_exclusive_group()
    where.add_argument(
        "--generator",
        type=Path,
        help="the socket of the generator's own unit (§47.4); without it and without "
        "--generator-subprocess, no generator runs (§47.12)",
    )
    where.add_argument(
        "--generator-subprocess",
        action="store_true",
        help="run a challenge's generator as a subprocess of this one, without walls: for the "
        "local stack and the tests, never where this process reads the labels of others",
    )
    args = p.parse_args(argv)
    for place in (args.seeds, args.labels, args.tables, args.board):
        if not place.is_dir():
            print(
                f"service.draw: no directory {place.name}",
                file=sys.stderr,
                flush=True,
            )
            return 1
    try:
        said, well = carry_out(
            args.draws,
            args.seeds,
            args.clone,
            args.labels,
            args.tables,
            args.www,
            args.board,
            folder=args.competitions,
            runner=(
                socket_runner(args.generator)
                if args.generator is not None
                else local_runner
                if args.generator_subprocess
                else no_runner
            ),
        )
    except Exception as error:  # noqa: BLE001  (a traceback could quote a seed)
        print(
            f"service.draw: {type(error).__name__}", file=sys.stderr, flush=True
        )
        return 1
    for line in said:
        print(
            f"service.draw: {line}",
            file=sys.stdout if well else sys.stderr,
            flush=True,
        )
    return 0 if well else 1


if __name__ == "__main__":
    raise SystemExit(main())

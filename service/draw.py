"""Drawing a new run on the server (DEVELOPMENT_PLAN.md §40).

    uv run python -m service.draw --draws DIR --seeds DIR --clone DIR --labels DIR --tables DIR --www DIR --board DIR

A run is one draw of a competition's data: training pictures, test pictures and their hidden
classes, from two seeds. The owner asks for a new one on the moderation page, which leaves a
request (service/draws.py). This process runs as the scorer's user, the one that reads the
labels, and carries each request out:

1. two seeds: what the owner typed on the moderation page (§40.4), the rest 128 bits from the
   operating system (`secrets`). No page shows them, and no command line or shell history holds
   them. A seed that an earlier run had, as training or test seed, is not drawn: the request is
   removed (draws.Repeated), because a test seed that was once a training seed publishes the
   test pictures with their classes;
2. the seeds first, into a hidden file of the history (`<seeds>/<slug>/.<n>.json`): whatever goes
   wrong after this, the run can be drawn again from it;
3. the data, twice, compared (tools/make_data.py, the same generator and recipe as run 1);
4. the hidden labels into `<labels>/<slug>.<n>.csv`;
5. the run's file in the history, `<seeds>/<slug>/<n>.json`, with seeds, the moment it begins and
   the hashes of what was written. From this moment submissions count for the new run;
6. the pictures into the board's tree, `<board>/<slug>/data/<slug>.npz`, in one rename, where the
   web server takes them from;
7. the hidden file goes, and the scorer runs (service/score.py): every page that names the run or
   shows its pictures is written anew, and earlier submissions stand under "earlier runs".

Every run of this command first completes what an earlier one left half done: a hidden file of
the history without its run, a run without its labels or pictures. From the seeds it draws the
same data again; where a file is there and is not what its run's file names, it refuses.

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
from pathlib import Path

import build as site_build
import make_data
import sitelib
from sitelib import Run

from service import draws, runs, score

# The size of a run: what run 1 has, so that a run is a run, whichever it is.
TRAIN, TEST = make_data.TRAIN, make_data.TEST
# A seed: as many bits as make_data.py draws for run 1's test set.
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


def seeds_of(
    record: dict, slug: str, number: int, name: str
) -> tuple[int, int]:
    """The two seeds a file of the history names for run *number*, as numbers."""
    if record.get("competition") != slug or record.get("run") != number:
        raise Refused(f"{slug}/{name}: names another run")
    try:
        train, test = int(record["train_seed"]), int(record["test_seed"])
    except (KeyError, TypeError, ValueError):
        raise Refused(f"{slug}/{name}: holds no seeds") from None
    if not (0 <= train < 1 << BITS and 0 <= test < 1 << BITS):
        raise Refused(f"{slug}/{name}: seeds out of range")
    return train, test


Generate = Callable[[str, int, int, int, int], dict[str, bytes]]


def data_of(
    slug: str, train_seed: int, test_seed: int, generate: Generate
) -> tuple[bytes, bytes]:
    """The pictures (.npz) and the hidden labels of a run, drawn twice and compared: a seed is a
    recipe, and a recipe that gives two answers is no recipe (DEVELOPMENT_PLAN.md §16.3)."""
    first = generate(slug, TRAIN, TEST, train_seed, test_seed)
    second = generate(slug, TRAIN, TEST, train_seed, test_seed)
    if first != second:
        raise Refused(f"{slug}: two draws from the same seeds differ")
    return first[f"{slug}.npz"], first["ground_truth.csv"]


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


def put_pictures(board: Path, slug: str, content: bytes) -> bool:
    """The pictures of the current run into the board's tree, where the web server takes them
    from: in one rename, readable for it (score.publish())."""
    module = site_build.load_competition(slug)
    name = module.COMPETITION.training
    if not name:
        return False
    return score.publish(board, f"{slug}/{name}", content)


def complete(
    slug: str,
    seeds: Path,
    labels: Path,
    board: Path,
    *,
    generate: Generate | None = None,
    now: Callable[[], dt.datetime] = utc_now,
) -> Run | None:
    """Finish what an earlier draw left half done for *slug*, and return the run it finished, or
    None where nothing was left. Raises Refused where a file is there and is not what its run's
    file names. *generate* is make_data.generate() unless a test hands in another."""
    generate = generate or make_data.generate
    try:
        history = runs.history(seeds, slug)
    except runs.Broken as broken:
        raise Refused(f"seed history: {broken}") from None
    current = history[-1]
    folder = seeds / slug
    pending = f".{current.number + 1}.json"
    if folder.is_dir() and (folder / pending).exists():
        return begin(
            slug, current.number + 1, seeds, labels, board, generate, now
        )
    if current.number == 1:
        return None
    record = read_record(folder, f"{current.number}.json")
    labels_file = runs.labels_file(labels, slug, current.number)
    module = site_build.load_competition(slug)
    pictures = board / slug / (module.COMPETITION.training or "")
    files = record.get("files") or {}
    if (
        labels_file.is_file()
        and sha256(labels_file.read_bytes()) == files.get("labels")
        and (
            not module.COMPETITION.training
            or (
                pictures.is_file()
                and sha256(pictures.read_bytes()) == files.get("pictures")
            )
        )
    ):
        return None
    train_seed, test_seed = seeds_of(
        record, slug, current.number, f"{current.number}.json"
    )
    archive, truth = data_of(slug, train_seed, test_seed, generate)
    if (sha256(archive), sha256(truth)) != (
        files.get("pictures"),
        files.get("labels"),
    ):
        raise Refused(
            f"{slug}/{current.number}.json: the seeds no longer give the files it names"
        )
    put_labels(labels_file, truth)
    put_pictures(board, slug, archive)
    return current


def used(seeds: Path, slug: str) -> set[int]:
    """Every seed a run of *slug* had: training and test seeds of the history, and run 1's
    training seed from its manifest, which the server has for this (tools/app_files.py). Run 1's
    test seed is in the history once the owner has put it there (§40.3 Nr. 8)."""
    found: set[int] = set()
    try:
        files = runs.seed_files(seeds, slug)
    except runs.Broken as broken:
        raise Refused(f"seed history: {broken}") from None
    for record in files.values():
        for name in draws.SEEDS:
            try:
                found.add(int(record[name]))
            except (KeyError, TypeError, ValueError):
                pass  # run 1's file has no training seed
    manifest = make_data.ROOT / slug / "data" / "manifest.json"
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


def begin(
    slug: str,
    number: int,
    seeds: Path,
    labels: Path,
    board: Path,
    generate: Generate,
    now: Callable[[], dt.datetime],
    chosen: dict[str, str] | None = None,
) -> Run:
    """Draw run *number* of *slug* and let it begin: steps 2 to 6 of the module's text. The
    seeds come from the hidden file where an earlier draw left one, else from *chosen*, what the
    owner typed, and what is not typed is rolled here. Raises draws.Repeated for a seed that an
    earlier run had."""
    folder = history_dir(seeds, slug)
    hidden = f".{number}.json"
    if (folder / hidden).exists():
        record = read_record(folder, hidden)
    else:
        typed = {
            name: seed
            for name, seed in (chosen or {}).items()
            if name in draws.SEEDS and draws.typed(seed)
        }
        if len(typed) != len(chosen or {}):
            raise Refused(f"{slug}: a typed seed that is none")
        record = {
            "competition": slug,
            "run": number,
            "train_seed": typed.get("train_seed")
            or str(secrets.randbits(BITS)),
            "test_seed": typed.get("test_seed") or str(secrets.randbits(BITS)),
            # Which of the two the owner typed: whoever looks into the history later sees it.
            "typed": sorted(typed),
        }
        pair = {int(record["train_seed"]), int(record["test_seed"])}
        if len(pair) < 2 or pair & used(seeds, slug):
            raise draws.Repeated(f"{slug}: a seed that a run had before")
        write_secret(
            folder / hidden, (json.dumps(record, indent=2) + "\n").encode()
        )
    train_seed, test_seed = seeds_of(record, slug, number, hidden)
    archive, truth = data_of(slug, train_seed, test_seed, generate)
    put_labels(runs.labels_file(labels, slug, number), truth)

    generator = make_data.ROOT / slug / "generator.py"
    since = now().astimezone(dt.UTC).replace(microsecond=0)
    final = {
        **record,
        "since": since.isoformat(),
        # The recipe, as far as it is not the seeds: with these the run can be drawn again.
        "generator": sha256(generator.read_bytes()),
        "block": make_data.BLOCK,
        "train": TRAIN,
        "test": TEST,
        "files": {"pictures": sha256(archive), "labels": sha256(truth)},
    }
    # From here on the run has begun: submissions received from this moment count for it.
    write_secret(
        folder / f"{number}.json", (json.dumps(final, indent=2) + "\n").encode()
    )
    put_pictures(board, slug, archive)
    (folder / hidden).unlink()
    return Run(number, final["since"])


def draw(
    slug: str,
    after: int,
    seeds: Path,
    labels: Path,
    board: Path,
    *,
    chosen: dict[str, str] | None = None,
    generate: Generate | None = None,
    now: Callable[[], dt.datetime] = utc_now,
) -> Run | None:
    """Carry out a request for a new run of *slug*: run *after* + 1, if *after* is the current
    run, from the seeds the owner typed (*chosen*) and the rest rolled. Returns the new run, or
    None for a request that was overtaken. Raises draws.Repeated for a seed a run had before."""
    generate = generate or make_data.generate
    if slug not in site_build.COMPETITIONS:
        raise Refused(f"{slug}: no such competition")
    try:
        current = runs.history(seeds, slug)[-1].number
    except runs.Broken as broken:
        raise Refused(f"seed history: {broken}") from None
    if current != after:
        return None
    return begin(slug, after + 1, seeds, labels, board, generate, now, chosen)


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
    generate: Generate | None = None,
    now: Callable[[], dt.datetime] = utc_now,
) -> tuple[list[str], bool]:
    """Complete what was left, carry out every request, then score. Returns what happened, one
    line each, and whether all of it went well. Holds the scorer's lock throughout: nobody
    writes the board while a run begins."""
    said: list[str] = []
    well = True
    changed = False
    # A competition whose last run is not whole gets no next one until it is.
    stuck: set[str] = set()
    with score.locked(tables):
        for slug in site_build.COMPETITIONS:
            try:
                finished = complete(
                    slug, seeds, labels, board, generate=generate, now=now
                )
            except (Refused, OSError) as error:
                well = False
                stuck.add(slug)
                said.append(f"{slug}: not completed ({describe(error)})")
                continue
            if finished is not None:
                changed = True
                said.append(f"{slug}: run {finished.number} completed")
        for name, record in draws.read_all(requests):
            if record is None:
                draws.remove(requests, name)
                well = False
                said.append(f"{name}: not a request, removed unread")
                continue
            slug, after = record["competition"], record["after"]
            if slug not in site_build.COMPETITIONS:
                draws.remove(requests, name)
                well = False
                said.append(f"{name}: no such competition, removed")
                continue
            if slug in stuck:
                # The request stays: once the last run is whole, the next one is drawn.
                well = False
                said.append(
                    f"{slug}: no new run while run {after} is not whole"
                )
                continue
            try:
                made = draw(
                    slug,
                    after,
                    seeds,
                    labels,
                    board,
                    chosen={
                        name: record[name]
                        for name in draws.SEEDS
                        if name in record
                    },
                    generate=generate,
                    now=now,
                )
            except draws.Repeated:
                # Trying again would not help: the request goes, and nothing is drawn.
                draws.remove(requests, name)
                well = False
                said.append(
                    f"{slug}: request after run {after} names a seed that a run had before, "
                    "removed, nothing drawn"
                )
                continue
            except (Refused, OSError) as error:
                # The request stays: the next run tries again, and the page says it is waiting.
                well = False
                said.append(f"{slug}: no new run ({describe(error)})")
                continue
            draws.remove(requests, name)
            if made is None:
                said.append(
                    f"{slug}: request after run {after} overtaken, nothing drawn"
                )
            else:
                changed = True
                said.append(f"{slug}: run {made.number} begins {made.since}")
        if changed:
            for slug, outcome in score.run(
                clone, labels, tables, www, board, site, seeds=seeds
            ).items():
                if not isinstance(outcome, tuple):
                    well = False
                    said.append(f"{slug}: not scored ({outcome})")
    return said, well


def describe(error: Exception) -> str:
    """What a failure may say: a refusal its own text (places and numbers), anything else its kind."""
    return str(error) if isinstance(error, Refused) else type(error).__name__


def main(argv: list[str] | None = None) -> int:
    """The command. Returns 0 if everything went well, otherwise 1."""
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    for name, text in (
        ("--draws", "where the moderation page leaves requests for a new run"),
        ("--seeds", "the seed history, <slug>/<n>.json; secret"),
        ("--clone", "the worker's clone of the submissions repository"),
        (
            "--labels",
            "directory of the hidden labels, <slug>.csv and <slug>.<n>.csv",
        ),
        ("--tables", "where the score tables go, <slug>.json"),
        ("--www", "where the site is served from; read for run 1's pictures"),
        ("--board", "the scorer's tree: pages and the pictures of a later run"),
    ):
        p.add_argument(name, type=Path, required=True, help=text)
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

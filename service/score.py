"""The scorer: what lies in the worker's clone is scored against the hidden labels, and the
leaderboard is written anew (DEVELOPMENT_PLAN.md §24).

    uv run python -m service.score --clone DIR --labels DIR --tables DIR --www DIR --board DIR [--seeds DIR]

One run, for every competition:

1. read the submissions in the clone, the way the moderation page does (service/mod.py,
   read_clone): every name checked, links refused, each directory opened once;
2. say which run each belongs to, by the time it was received and the runs of the seed history
   (service/runs.py, DEVELOPMENT_PLAN.md §40); without a history there is run 1 alone;
3. score each against the labels of its run (`<labels>/<slug>.csv` for run 1,
   `<labels>/<slug>.<n>.csv` for a later one) and write the score table `<tables>/<slug>.json`;
4. render everything of the competition that changes with a score or a run (board_files() in
   its evaluate.py: its page in each language with a board per run, leaderboard.json, and the
   pages that name the current run or show its pictures) and put it into `<board>/<slug>/`,
   each file in one rename. That is a tree of the scorer's own: the web server takes these
   paths from it where a file lies there, and from the site otherwise. The pictures of run 1
   are read from the site itself (`<www>`), those of a later run from `<board>`, where the
   draw put them (service/draw.py).

Then, once for the site: the landing pages, which name the team in first place of each
competition, go into `<board>/` the same way (DEVELOPMENT_PLAN.md §32). Only after a run in
which every competition was scored, so that they never say less than the boards do.

**This is the one process on the server that reads the hidden labels.** It has no key and needs
no way out; the web process, the worker and the moderation page do not get to see them. What it
publishes is what the build would publish from the same table, with the same code (board_files()
in the competition's evaluate.py): two numbers per team, a rank, and for a rejected submission
the count behind the reason. No label leaves this process except through those numbers.

Nothing of a submission reaches the journal: a failure is reported by its kind.

A clone with something in it that is not a submission is not scored at all, like at the owner's
desk: scoring what a link leads to could score the label file itself.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import os
import sys
import time
from collections.abc import Generator
from pathlib import Path

import build as site_build
import numpy as np
import sitelib
from contest import Contest

from service import competitions, discard, mod, runs, scoring

# For the moderation page, which is another user of the same group: owner writes, group reads.
TABLE_MODE = 0o640
# What the web server serves, and the directories it has to walk through to get there.
PAGE_MODE = 0o644
DIR_MODE = 0o755


# What a run says about one competition: (submissions in the table, files that changed), or the
# reason why it was not scored.
Outcome = tuple[int, int] | str
# Under this name a run reports that the landing pages could not be written. No slug: a
# competition is a directory, and this is none.
HOME = "/"


class NotScored(Exception):
    """A run that wrote nothing for a competition. The text names no team and quotes no file."""


class Held:
    """The lock of locked(), as its holder has it."""

    def __init__(self, handle: int) -> None:
        self.handle = handle

    @contextlib.contextmanager
    def released(self) -> Generator[None]:
        """Let the others write for a while, and wait for the lock again after: the draw while
        a challenge's generator runs, which may take minutes (DEVELOPMENT_PLAN.md §47.12). Who
        holds the lock writes nothing meanwhile."""
        fcntl.flock(self.handle, fcntl.LOCK_UN)
        try:
            yield
        finally:
            fcntl.flock(self.handle, fcntl.LOCK_EX)


@contextlib.contextmanager
def locked(tables: Path) -> Generator[Held]:
    """One writer at a time: the scorer after the worker, and the draw of a new run, which
    scores when it is done, run as the same user and write the same files. Whoever comes
    second waits. The lock is a file in *tables*, the one place both write anyway."""
    handle = os.open(
        tables / ".lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600
    )
    try:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield Held(handle)
    finally:
        os.close(handle)


def pictures_name(slug: str) -> str:
    """Where the draw keeps the pictures of the current run of *slug*: next to the score
    tables, <slug>.npz, out of the web server's reach. The scorer publishes a copy where the
    competition is public (§43.7)."""
    return f"{slug}.npz"


def pictures_of(
    contest: Contest,
    number: int,
    www: Path,
    tables: Path,
    brought: bool = True,
) -> Path | None:
    """The file of the pictures of run *number*, or None for a competition without pictures:
    a run 1 the competition brought along lies in the site, every drawn run next to the
    tables."""
    name = contest.COMPETITION.training
    if not name:
        return None
    if number == 1 and brought:
        return www / contest.slug / name
    return tables / pictures_name(contest.slug)


def submissions(clone: Path, slug: str) -> list[mod.Entry]:
    """The submissions in the clone, or NotScored if something lies there that is none. The
    worker may be writing while this reads; so what looks wrong is looked at once more."""
    for attempt in range(2):
        entries = mod.read_clone(clone, slug)
        if all(entry.record for entry in entries):
            return entries
        if attempt == 0:
            time.sleep(2)
    odd = sum(1 for entry in entries if not entry.record)
    raise NotScored(
        f"{odd} place(s) under {slug}/submissions/ are not submissions as the service writes them"
    )


def publish(root: Path, rel: str, content: bytes) -> bool:
    """Put a file at *rel* below *root*, where the web server reads it, in one rename, so that
    nobody is served half a page. Requires *root* to exist: it is the role's, with the role's
    mode. Returns whether the file changed.

    Every directory on the way gets its mode set here, not by the umask: the service runs under
    one that would leave them closed to the web server, which is another user.
    """
    target = root / rel
    if target.is_file() and target.read_bytes() == content:
        return False
    folder = root
    for part in Path(rel).parts[:-1]:
        folder = folder / part
        folder.mkdir(exist_ok=True)
        if folder.stat().st_mode & 0o777 != DIR_MODE:
            folder.chmod(DIR_MODE)
    fresh = target.with_name(f".{target.name}.new")
    with open(fresh, "wb") as out:
        os.fchmod(out.fileno(), PAGE_MODE)
        out.write(content)
    os.replace(fresh, target)
    return True


def preview_name(slug: str, name: str) -> str:
    """Where the moderation page finds a preview sheet of *slug*: next to its score table, as
    <slug>.<sheet>, so that it can show a competition before the site does (§43.7)."""
    return f"{slug}.{name.rsplit('/', 1)[-1]}"


def prune(board: Path, slug: str, keep: set[str]) -> int:
    """Take every file below <board>/<slug>/ that is not in *keep* out of the board's tree:
    pages a competition has no more (no run after a reset, §43.6), or all of them where it is
    not public (§43.7). Never through a link. Returns how many went."""
    home = board / slug
    if home.is_symlink() or not home.is_dir():
        return 0
    gone = 0
    for path in sorted(home.rglob("*"), reverse=True):
        rel = path.relative_to(home).as_posix()
        if path.is_symlink() or path.is_file():
            if rel not in keep:
                path.unlink()
                gone += 1
        elif path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    if not keep and home.is_dir() and not any(home.iterdir()):
        home.rmdir()
    return gone


def score(
    slug: str | Contest,
    clone: Path,
    labels: Path,
    tables: Path,
    www: Path,
    board: Path,
    site: sitelib.Site,
    seeds: Path | None = None,
    folder: Path | None = None,
    discards: Path | None = None,
) -> tuple[int, int]:
    """Score one competition and write its table, its list of what the rule of §4.9 discards
    (into *discards*, where it is given: service/discard.py), and, where it is public, its
    board. Requires
    the labels of every run a submission belongs to and of the current one, the published
    pictures of the current run, and *tables* and *board* as existing directories; raises
    NotScored where one of these is missing, the seed history does not fit together, or the
    clone holds something that is no submission, and then nothing is written. Returns
    (submissions in the table, files that changed). A competition without a run (§43.6) scores
    nothing and has only the pages that need none."""
    contest = (
        slug if isinstance(slug, Contest) else competitions.find(folder, slug)
    )
    if contest is None:
        raise NotScored("no such competition")
    name = contest.slug
    try:
        history = runs.history(seeds, name, contest.brought_first_run)
    except runs.Broken as broken:
        raise NotScored(f"seed history: {broken}") from None
    brought = not runs.drawn(seeds, name, contest.brought_first_run)
    # The run that is going: none before the first, and none after one ended (§47.3).
    going = runs.current(history)
    current = going.number if going else 0

    def truth_of(number: int) -> np.ndarray:
        truth_file = runs.labels_file(labels, name, number, brought)
        if not truth_file.is_file():
            run = "" if number == 1 and brought else f", run {number}"
            raise NotScored(f"no labels for {name}{run}")
        return contest.load_ground_truth(truth_file)

    truths = {current: truth_of(current)} if current else {}
    # The two places to write to are the role's, made with the role's modes. A scorer that made
    # them itself would make them under its umask, closed to the page and the web server.
    places = [("tables", tables), ("board", board)]
    if discards is not None:
        places.append(("discards", discards))
    for place_name, place in places:
        if not place.is_dir():
            raise NotScored(f"no directory for the {place_name}")
    # Everything that can refuse comes before the first write: the clone must hold submissions
    # and nothing else, every run they belong to must have its labels, and the labels of the
    # current run must belong to its published pictures.
    entries = submissions(clone, name)
    belongs = [
        runs.run_of(history, entry.submission["received"]) for entry in entries
    ]
    for number in sorted(set(belongs) - set(truths) - {0}):
        truths[number] = truth_of(number)
    pictures = (
        pictures_of(contest, current, www, tables, brought) if current else None
    )
    n_test = contest.CONTRACT.rows
    n_train = 0
    if current:
        truth = truths[current]
        n_test = len(truth)
        n_train = contest.check_public_data(pictures, truth) if pictures else 0
    rows = [
        scoring.row(
            contest,
            entry.submission,
            entry.files["submission.csv"],
            truths[number],
            run=number,
        )
        for entry, number in zip(entries, belongs, strict=True)
        # A submission received before the first drawn run answers no test pictures (§43.6).
        if number
    ]
    table = tables / f"{name}.json"
    changed = int(
        scoring.write_table(table, contest, rows, mode=TABLE_MODE, runs=history)
    )
    if discards is not None:
        # What was received before the first run has no score and counts as rejected: the cap
        # is per team, and the newest of a team stays in any case (§43.6, §50).
        before = [
            {
                "key": entry.submission["key"],
                "id": entry.submission["id"],
                "submitted": entry.submission["received"],
                "valid": False,
                "run": 0,
            }
            for entry, number in zip(entries, belongs, strict=True)
            if not number
        ]
        changed += discard.write(discards, name, rows + before)
    # The preview sheets of the current run, for the moderation page (§43.7).
    sheets = contest.preview_files(pictures) if pictures else {}
    for sheet, content in sheets.items():
        changed += publish_table(tables, preview_name(name, sheet), content)

    if not contest.public:
        changed += prune(board, name, set())
        return len(rows), changed
    # The board, from the table as the build reads it: one definition of who is shown and how.
    results = contest.rank_runs(
        contest.for_the_board(contest.load_scores(table, n_test))
    )
    written = contest.board_files(
        results, n_test, site, n_train, history, pictures
    )
    training = contest.COMPETITION.training
    if (
        current
        and training
        and pictures is not None
        and not (current == 1 and brought)
    ):
        # The pictures of a drawn run, published from where the draw keeps them.
        written[training] = pictures.read_bytes()
    for rel, content in written.items():
        changed += publish(board, f"{name}/{rel}", content)
    keep = set(written)
    if current and training:
        # Those of a run 1 that was brought along lie in the site, which is this tree where the
        # scorer writes into the built one (tools/dev.py, the tests).
        keep.add(training)
    changed += prune(board, name, keep)
    return len(rows), changed


def publish_table(tables: Path, name: str, content: bytes) -> bool:
    """A file next to the score tables, for the moderation page: in one rename, readable for its
    group. Returns whether it changed."""
    target = tables / name
    if target.is_file() and target.read_bytes() == content:
        return False
    fresh = tables / f".{name}.new"
    with open(fresh, "wb") as out:
        os.fchmod(out.fileno(), TABLE_MODE)
        out.write(content)
    os.replace(fresh, target)
    return True


def first_place(contest: Contest, tables: Path) -> str | None:
    """The team that leads the current run of *contest*, by its score table as it lies in
    *tables* after a run, or None where no submission of that run is valid. The same reading as
    the board's: one team, its best."""
    table = tables / f"{contest.slug}.json"
    known = contest.runs_of(table)
    if runs.current(known) is None:
        return None
    results = contest.rank_runs(
        contest.for_the_board(contest.load_scores(table, contest.CONTRACT.rows))
    )
    return contest.leader(results, known[-1].number)


def publish_home(
    contests: list[Contest],
    tables: Path,
    board: Path,
    site: sitelib.Site,
    www: Path,
) -> int:
    """Write the landing pages into the board's tree, with every public competition of
    *contests* and who leads each. Returns how many files changed. What it publishes of a
    submission is the team's name in first place, which the competition's own page shows
    already."""
    public = [c for c in contests if c.public]
    leaders = {c.slug: name for c in public if (name := first_place(c, tables))}
    running = {
        c.slug
        for c in public
        if runs.current(c.runs_of(tables / f"{c.slug}.json")) is not None
    }
    changed = sum(
        publish(board, rel, content)
        for rel, content in site_build.home_files(
            site,
            leaders,
            competitions=[c.COMPETITION for c in public],
            running=running,
        ).items()
    )
    # The sitemap over what is served now, written after the landing pages it lists (§48.1).
    hidden = {c.slug for c in contests if not c.public}
    pages = served_pages(www, board, hidden)
    return changed + publish(
        board,
        site_build.SITEMAP,
        site_build.sitemap(site, pages).encode("utf-8"),
    )


def served_pages(www: Path, board: Path, hidden: set[str]) -> dict[str, str]:
    """Every page the web server answers with, by its path: from the board's tree where a file
    lies there, from the site otherwise, as Caddy does. Nothing below a competition that is not
    public (where the build still has its pages), and never through a link."""
    pages: dict[str, str] = {}
    for tree in (www, board):  # the board's second: it wins
        if tree.is_symlink() or not tree.is_dir():
            continue
        for top, dirs, files in os.walk(tree):
            here = Path(top)
            dirs[:] = sorted(d for d in dirs if not (here / d).is_symlink())
            for name in files:
                path = here / name
                rel = path.relative_to(tree).as_posix()
                if not name.endswith(".html") or path.is_symlink():
                    continue
                if rel.split("/", 1)[0] in hidden:
                    continue
                pages[rel] = path.read_text(encoding="utf-8")
    return pages


def run(
    clone: Path,
    labels: Path,
    tables: Path,
    www: Path,
    board: Path,
    site: sitelib.Site | None = None,
    seeds: Path | None = None,
    folder: Path | None = None,
    discards: Path | None = None,
) -> dict[str, Outcome]:
    """Score every competition, this repository's and those made on the moderation page
    (*folder*). Requires the worker's clone, the directory of the labels, the served site
    (read) and the two places to write to: *tables* and *board*; *seeds* is the seed history,
    where there is one. Returns per competition (submissions, files changed), or the reason it
    was not scored; it raises nothing, so that one competition does not hold up the next. The
    caller holds the lock (locked())."""
    site = site or sitelib.load_site()
    done: dict[str, Outcome] = {}
    contests = competitions.every(folder)
    for contest in contests:
        try:
            done[contest.slug] = score(
                contest,
                clone,
                labels,
                tables,
                www,
                board,
                site,
                seeds,
                folder,
                discards,
            )
        except NotScored as refusal:
            done[contest.slug] = str(refusal)
        except SystemExit as stop:
            # The evaluator's own refusals (a table of another size, labels it cannot read): they
            # name files and numbers, never a team.
            done[contest.slug] = (
                str(stop.code).splitlines()[0] if stop.code else "stopped"
            )
        except Exception as error:  # noqa: BLE001  (a traceback would quote what was submitted)
            done[contest.slug] = type(error).__name__
    if all(isinstance(outcome, tuple) for outcome in done.values()):
        try:
            publish_home(contests, tables, board, site, www)
        except (Exception, SystemExit) as error:  # noqa: BLE001  (a traceback would quote a team's name)
            done[HOME] = type(error).__name__
    return done


def main(argv: list[str] | None = None) -> int:
    """The command. Returns 0 if every competition was scored, otherwise 1."""
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    p.add_argument(
        "--clone",
        type=Path,
        required=True,
        help="the worker's clone of the submissions repository",
    )
    p.add_argument(
        "--labels",
        type=Path,
        required=True,
        help="directory with <slug>.csv, the hidden labels",
    )
    p.add_argument(
        "--tables",
        type=Path,
        required=True,
        help="where the score tables go, <slug>.json",
    )
    p.add_argument(
        "--www",
        type=Path,
        required=True,
        help="where the site is served from; read for the pictures",
    )
    p.add_argument(
        "--board",
        type=Path,
        required=True,
        help="where the board goes: <slug>/ with the pages",
    )
    p.add_argument(
        "--seeds",
        type=Path,
        help="the seed history, <slug>/<n>.json; without it there is run 1 alone",
    )
    p.add_argument(
        "--competitions",
        type=Path,
        help="the competitions made on the moderation page, <slug>.json (read)",
    )
    p.add_argument(
        "--discards",
        type=Path,
        help="where the lists of what the rule discards go, <slug>.json, for the worker",
    )
    args = p.parse_args(argv)
    if not args.tables.is_dir():
        print("service.score: no directory for the tables", file=sys.stderr)
        return 1
    with locked(args.tables):
        done = run(
            args.clone,
            args.labels,
            args.tables,
            args.www,
            args.board,
            seeds=args.seeds,
            folder=args.competitions,
            discards=args.discards,
        )
    failed = False
    for slug, result in done.items():
        if isinstance(result, tuple):
            print(
                f"service.score: {slug}: {result[0]} submission(s) scored, {result[1]} file(s) changed",
                flush=True,
            )
        else:
            failed = True
            print(
                f"service.score: {slug}: not scored ({result})",
                file=sys.stderr,
                flush=True,
            )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""The scorer: what lies in the worker's clone is scored against the hidden labels, and the
leaderboard is written anew (DEVELOPMENT_PLAN.md §24).

    uv run python -m service.score --clone DIR --labels DIR --tables DIR --www DIR --board DIR

One run, for every competition:

1. read the submissions in the clone, the way the moderation page does (service/mod.py,
   read_clone): every name checked, links refused, each directory opened once;
2. score each against `<labels>/<slug>.csv` and write the score table `<tables>/<slug>.json`;
3. render the competition's page in each language and its leaderboard.json from that table and
   put them into `<board>/<slug>/`, each in one rename. That is a tree of the scorer's own: the
   web server takes these paths from it where a file lies there, and from the site otherwise.
   The site itself (`<www>`) is only read, for the published pictures.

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
import os
import sys
import time
from pathlib import Path

import build as site_build
import sitelib

from service import mod, scoring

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


def score(
    slug: str,
    clone: Path,
    labels: Path,
    tables: Path,
    www: Path,
    board: Path,
    site: sitelib.Site,
) -> tuple[int, int]:
    """Score one competition and write its table and its board. Requires the labels as
    `<labels>/<slug>.csv`, the published pictures below *www*, and *tables* and *board* as
    existing directories; raises NotScored where one of these is missing or the clone holds
    something that is no submission, and then nothing is written. Returns (submissions in the
    table, files that changed)."""
    module = site_build.load_competition(slug)
    truth_file = labels / f"{slug}.csv"
    if not truth_file.is_file():
        raise NotScored(f"no labels for {slug}")
    # The two places to write to are the role's, made with the role's modes. A scorer that made
    # them itself would make them under its umask, closed to the page and the web server.
    for name, place in (("tables", tables), ("board", board)):
        if not place.is_dir():
            raise NotScored(f"no directory for the {name}")
    truth = module.load_ground_truth(truth_file)
    # Everything that can refuse comes before the first write: the labels must belong to the
    # published pictures, and the clone must hold submissions and nothing else.
    pictures = module.COMPETITION.training
    n_train = (
        module.check_public_data(www / slug / pictures, truth)
        if pictures
        else 0
    )
    rows = [
        scoring.row(
            module, entry.submission, entry.files["submission.csv"], truth
        )
        for entry in submissions(clone, slug)
    ]
    table = tables / f"{slug}.json"
    changed = int(scoring.write_table(table, module, rows, mode=TABLE_MODE))

    # The board, from the table as the build reads it: one definition of who is shown and how.
    results = module.rank(
        module.for_the_board(module.load_scores(table, len(truth)))
    )
    for rel, content in module.board_files(
        results, len(truth), site, n_train
    ).items():
        changed += publish(board, f"{slug}/{rel}", content)
    return len(rows), changed


def first_place(slug: str, tables: Path) -> str | None:
    """The team that leads *slug*, by its score table as it lies in *tables* after a run, or
    None where no submission is valid. The same reading as the board's: one team, its best."""
    module = site_build.load_competition(slug)
    table = tables / f"{slug}.json"
    results = module.rank(
        module.for_the_board(module.load_scores(table, module.CONTRACT.rows))
    )
    return module.leader(results)


def publish_home(
    slugs: list[str], tables: Path, board: Path, site: sitelib.Site
) -> int:
    """Write the landing pages into the board's tree, with who leads each of *slugs*. Returns
    how many files changed. What it publishes of a submission is the team's name in first
    place, which the competition's own page shows already."""
    leaders = {
        slug: name for slug in slugs if (name := first_place(slug, tables))
    }
    return sum(
        publish(board, rel, content)
        for rel, content in site_build.home_files(site, leaders).items()
    )


def run(
    clone: Path,
    labels: Path,
    tables: Path,
    www: Path,
    board: Path,
    site: sitelib.Site | None = None,
) -> dict[str, Outcome]:
    """Score every competition. Requires the worker's clone, the directory of the labels, the
    served site (read) and the two places to write to: *tables* and *board*. Returns per
    competition (submissions, files changed), or the reason it was not scored; it raises
    nothing, so that one competition does not hold up the next."""
    site = site or sitelib.load_site()
    done: dict[str, Outcome] = {}
    for slug in site_build.COMPETITIONS:
        try:
            done[slug] = score(slug, clone, labels, tables, www, board, site)
        except NotScored as refusal:
            done[slug] = str(refusal)
        except SystemExit as stop:
            # The evaluator's own refusals (a table of another size, labels it cannot read): they
            # name files and numbers, never a team.
            done[slug] = (
                str(stop.code).splitlines()[0] if stop.code else "stopped"
            )
        except Exception as error:  # noqa: BLE001  (a traceback would quote what was submitted)
            done[slug] = type(error).__name__
    if all(isinstance(outcome, tuple) for outcome in done.values()):
        try:
            publish_home(list(done), tables, board, site)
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
    args = p.parse_args(argv)
    done = run(args.clone, args.labels, args.tables, args.www, args.board)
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

"""The scorer (service/score.py, DEVELOPMENT_PLAN.md §24): what arrives is scored on the server,
and the leaderboard follows without anybody pressing anything.

Every repository here is a temporary one, and the labels are the tests' own.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import app_files
import build as build_module
import dev
import pytest
from conftest import turned
from sitelib import Site
from test_mod import SLUG, git, history, submit, three_teams
from test_workflow import Clock, predictions

from service import score, worker

BOARD = ("index.html", "en/index.html", "leaderboard.json")
# The landing pages: the scorer writes them too, because they name who leads (§32).
HOME = ("index.html", "en/index.html")


@pytest.fixture
def stack(
    tmp_path: Path,
    staging_site: Site,
    truth_file: Path,
    small_data: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> dev.Stack:
    """The whole path under one directory, with the built site as the place that is served."""
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "Moderation")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "moderation@example.invalid")
    empty = tmp_path / "no-flat-files"
    empty.mkdir()
    sources = {
        "ground_truth": {SLUG: truth_file},
        "submissions": {SLUG: empty},
        "training": {SLUG: small_data},
    }
    made = dev.Stack(
        tmp_path / "stack", staging_site, sources=sources, now=Clock()
    )
    made.rebuild()
    return made


def table(stack: dev.Stack) -> dict:
    return json.loads(
        (stack.base / "tables" / f"{SLUG}.json").read_text(encoding="utf-8")
    )


def ranked(stack: dev.Stack) -> list[tuple[str, int | None, float | None]]:
    """(team, rank, accuracy) as leaderboard.json in the served tree has them."""
    published = json.loads(
        (stack.dist / SLUG / "leaderboard.json").read_text(encoding="utf-8")
    )
    return [
        (r["participant"], r["rank"], r["accuracy"])
        for r in published["results"]
    ]


def test_what_arrives_is_scored_and_stands_on_the_board(
    stack: dev.Stack, labels: dict[int, int]
) -> None:
    submit(stack, "Ada", predictions(labels, 10))
    submit(stack, "Bob", predictions(labels, 40))
    assert ranked(stack) == []

    # The table, the three files of the board, the two preview sheets the moderation page
    # shows next to the table (§43.7), and the list of what the rule discards (§50).
    assert stack.score() == {SLUG: (2, 7)}

    rows = table(stack)
    assert rows["competition"] == SLUG and rows["n_test"] == len(labels)
    assert [(r["key"], r["valid"], r["accuracy"]) for r in rows["scored"]] == [
        ("ada", True, 0.95),
        ("bob", True, 0.8),
    ]
    assert ranked(stack) == [("Ada", 1, 0.95), ("Bob", 2, 0.8)]
    german = (stack.dist / SLUG / "index.html").read_text(encoding="utf-8")
    english = (stack.dist / SLUG / "en" / "index.html").read_text(
        encoding="utf-8"
    )
    assert "0,9500" in german and "0,8000" in german and "0.9500" in english


def test_a_teams_best_submission_is_the_one_on_the_board(
    stack: dev.Stack, labels: dict[int, int]
) -> None:
    for wrong in (40, 10, 30):
        submit(stack, "Ada", predictions(labels, wrong))
    stack.score()
    assert len(table(stack)["scored"]) == 3
    assert ranked(stack) == [("Ada", 1, 0.95)]


def test_a_second_run_changes_nothing(
    stack: dev.Stack, labels: dict[int, int]
) -> None:
    submit(stack, "Ada", predictions(labels, 10))
    stack.score()
    stamps = {
        name: (stack.dist / SLUG / name).stat().st_mtime_ns for name in BOARD
    }

    assert stack.score() == {SLUG: (1, 0)}
    assert {
        name: (stack.dist / SLUG / name).stat().st_mtime_ns for name in BOARD
    } == stamps


def test_the_scorer_writes_the_board_the_build_writes(
    stack: dev.Stack,
    labels: dict[int, int],
    tmp_path: Path,
    truth_file: Path,
    small_data: Path,
) -> None:
    """One definition of the board: the owner's build from the same table gives the same bytes."""
    submit(stack, "Ada", predictions(labels, 10))
    submit(stack, "Bob", predictions(labels, 40))
    stack.score()

    empty = tmp_path / "none"
    empty.mkdir()
    build_module.build(
        tmp_path / "built",
        stack.site,
        ground_truth={SLUG: truth_file},
        submissions={SLUG: empty},
        scores={SLUG: stack.base / "tables" / f"{SLUG}.json"},
        training={SLUG: small_data},
    )
    for name in BOARD:
        assert (stack.dist / SLUG / name).read_bytes() == (
            tmp_path / "built" / SLUG / name
        ).read_bytes(), name
    # Since the runs (§40) the board is more than the leaderboard: every page that names the
    # current run or shows its pictures, written by the scorer and by the build alike.
    names = build_module.load_competition(SLUG).board_names(stack.site)
    assert names[: len(BOARD)] == list(BOARD) and len(names) > len(BOARD)
    for name in names:
        assert (stack.dist / SLUG / name).read_bytes() == (
            tmp_path / "built" / SLUG / name
        ).read_bytes(), name
    # The landing pages name who leads, so the scorer writes them as well, and the same bytes.
    for name in HOME:
        page = (stack.dist / name).read_bytes()
        assert page == (tmp_path / "built" / name).read_bytes(), name
        assert "<strong>Ada</strong>" in page.decode("utf-8"), name
    # The list the server's role gets for its web server (tools/build.py --board-files).
    pictures = build_module.load_competition(SLUG).COMPETITION.training
    assert build_module.board_paths(stack.site) == [
        f"{SLUG}/{name}" for name in names
    ] + [f"{SLUG}/{pictures}", *HOME, "sitemap.xml"]


def test_an_erased_submission_leaves_table_and_board(
    stack: dev.Stack, labels: dict[int, int]
) -> None:
    ids = three_teams(stack, labels)
    stack.score()
    assert [team for team, _, _ in ranked(stack)] == ["Ada", "Cyd", "Bob"]

    (stack.requests / ("0" * 32 + ".json")).write_text(
        json.dumps({"competition": SLUG, "key": "bob", "id": ids["bob"]}),
        encoding="utf-8",
    )
    assert stack.work() == [] and len(history(stack.remote)) == 3
    stack.score()

    assert [row["key"] for row in table(stack)["scored"]] == ["ada", "cyd"]
    assert [team for team, _, _ in ranked(stack)] == ["Ada", "Cyd"]
    assert "Bob" not in (stack.dist / SLUG / "index.html").read_text(
        encoding="utf-8"
    )


def test_the_board_prints_the_shown_half_and_the_table_keeps_the_whole(
    stack: dev.Stack, labels: dict[int, int]
) -> None:
    """On the server as in the build: what is public carries the numbers of the shown half
    (DEVELOPMENT_PLAN.md §30). The number a team is ranked by stays in the scorer's own table,
    which is not served."""
    submit(stack, "Ada", turned(labels, hidden=400))
    submit(stack, "Bob", turned(labels, seen=100))
    stack.score()
    assert ranked(stack) == [("Bob", 1, 0.95), ("Ada", 2, 1.0)]
    rows = {row["team"]: row for row in table(stack)["scored"]}
    assert (rows["Ada"]["accuracy"], rows["Ada"]["shown_accuracy"]) == (
        0.9,
        1.0,
    )
    assert (rows["Bob"]["accuracy"], rows["Bob"]["shown_accuracy"]) == (
        0.975,
        0.95,
    )
    for name in BOARD:
        public = (stack.dist / SLUG / name).read_text(encoding="utf-8")
        assert (
            "0,9000" not in public
            and "0.9000" not in public
            and "0.975" not in public
        ), name
        assert '"accuracy": 0.9,' not in public, name


def test_no_label_is_in_anything_the_scorer_writes(
    stack: dev.Stack, labels: dict[int, int], truth_file: Path
) -> None:
    """What leaves the one process that reads the labels: two numbers per team and a rank."""
    submit(stack, "Ada", predictions(labels, 10))
    stack.score()
    needle = truth_file.read_bytes().strip()
    written = [
        stack.base / "tables" / f"{SLUG}.json",
        *(stack.dist / SLUG / name for name in BOARD),
    ]
    for path in written:
        assert needle not in path.read_bytes(), path.name
    row = table(stack)["scored"][0]
    assert set(row) == {
        "team", "key", "id", "commit", "submitted", "accuracy", "macro_f1", "shown_accuracy", "shown_macro_f1",
        "valid", "problems", "bytes", "run",
    }  # fmt: skip


def test_the_table_is_readable_for_the_group_and_the_pages_for_everybody(
    stack: dev.Stack, labels: dict[int, int], tmp_path: Path
) -> None:
    """Whatever the umask of the service: the table is for the moderation page's group, the
    pages and every directory the scorer made on the way to them are for the web server."""
    submit(stack, "Ada", predictions(labels, 10))
    stack.score()  # puts the labels where the stack keeps them
    tables, board = tmp_path / "tables", tmp_path / "board"
    tables.mkdir()
    board.mkdir(mode=0o750)  # the role's directory, with the role's mode
    old = os.umask(0o077)
    try:
        score.run(
            stack.base / "worker-clone",
            stack.base / "labels",
            tables,
            stack.dist,
            board,
            site=stack.site,
        )
    finally:
        os.umask(old)

    assert (tables / f"{SLUG}.json").stat().st_mode & 0o777 == score.TABLE_MODE
    assert all(
        (board / SLUG / name).stat().st_mode & 0o777 == score.PAGE_MODE
        for name in BOARD
    )
    assert {
        (board / SLUG / name).parent.stat().st_mode & 0o777 for name in BOARD
    } == {score.DIR_MODE}
    assert (
        board.stat().st_mode & 0o777 == 0o750
    )  # and the role's own is left alone


def test_a_clone_with_something_strange_in_it_is_not_scored(
    stack: dev.Stack,
    labels: dict[int, int],
    truth_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A link where a submission should lie could lead to the labels themselves, which would
    then be scored as somebody's flawless file."""
    monkeypatch.setattr(score.time, "sleep", lambda seconds: None)
    submit(stack, "Ada", predictions(labels, 10))
    stack.score()
    before = table(stack)
    home = {name: (stack.dist / name).read_bytes() for name in HOME}
    team = stack.base / "worker-clone" / SLUG / "submissions" / "mallory"
    team.mkdir()
    (team / "20261117T100900Z-abcdef").symlink_to(
        truth_file.parent, target_is_directory=True
    )

    outcome = stack.score()

    assert outcome == {
        SLUG: f"1 place(s) under {SLUG}/submissions/ are not submissions as the service writes them"
    }
    assert table(stack) == before and ranked(stack) == [("Ada", 1, 0.95)]
    # And the landing pages stay what they were: they never say less than the board does.
    assert home == {name: (stack.dist / name).read_bytes() for name in HOME}


def test_the_landing_pages_follow_the_first_place(
    stack: dev.Stack, labels: dict[int, int]
) -> None:
    """Nobody, then the first team, then the one that overtakes it: the landing pages name who
    leads after every run, in each language, and nobody while no submission is valid."""

    def leading() -> list[str]:
        found = []
        for name in HOME:
            page = (stack.dist / name).read_text(encoding="utf-8")
            found += re.findall(
                r'<span class="lead">[^<]*<strong>([^<]*)</strong>', page
            )
        return found

    stack.score()
    assert leading() == []
    submit(stack, "Ada", predictions(labels, 40))
    stack.score()
    assert leading() == ["Ada", "Ada"]
    submit(stack, "Bob", predictions(labels, 10))
    stack.score()
    assert leading() == ["Bob", "Bob"]


def test_without_labels_nothing_is_written(
    stack: dev.Stack, labels: dict[int, int], tmp_path: Path
) -> None:
    submit(stack, "Ada", predictions(labels, 10))
    clone, tables = stack.base / "worker-clone", tmp_path / "tables"
    (tmp_path / "no-labels").mkdir()

    outcome = score.run(
        clone,
        tmp_path / "no-labels",
        tables,
        stack.dist,
        tmp_path / "board",
        site=stack.site,
    )

    assert outcome == {SLUG: f"no labels for {SLUG}"} and ranked(stack) == []
    assert not tables.exists() and not (tmp_path / "board").exists()


def test_labels_for_another_test_set_stop_the_scorer(
    stack: dev.Stack, labels: dict[int, int], tmp_path: Path, truth_file: Path
) -> None:
    """The published pictures and the labels belong together: one row short, and nothing is
    written, because the board would rank against a test set nobody was given."""
    submit(stack, "Ada", predictions(labels, 10))
    short = tmp_path / "labels"
    short.mkdir()
    lines = truth_file.read_text(encoding="utf-8").splitlines()
    (short / f"{SLUG}.csv").write_text(
        "\n".join(lines[:-1]) + "\n", encoding="utf-8"
    )

    tables, board = tmp_path / "tables", tmp_path / "board"
    tables.mkdir()
    board.mkdir()
    outcome = score.run(
        stack.base / "worker-clone",
        short,
        tables,
        stack.dist,
        board,
        site=stack.site,
    )

    assert (
        isinstance(outcome[SLUG], str)
        and "is no file under the contract" in outcome[SLUG]
    )
    assert (
        ranked(stack) == []
        and list(tables.iterdir()) == []
        and list(board.iterdir()) == []
    )


def test_a_missing_place_to_write_to_is_refused_by_its_name(
    stack: dev.Stack, labels: dict[int, int], tmp_path: Path
) -> None:
    """The two directories are the role's. Made here, they would get the modes of the scorer's
    umask, and the page and the web server would stand in front of a closed door."""
    submit(stack, "Ada", predictions(labels, 10))
    stack.score()  # puts the labels where the stack keeps them
    clone, hidden = stack.base / "worker-clone", stack.base / "labels"
    tables, board = tmp_path / "tables", tmp_path / "board"

    assert score.run(
        clone, hidden, tables, stack.dist, board, site=stack.site
    ) == {SLUG: "no directory for the tables"}
    tables.mkdir()
    assert score.run(
        clone, hidden, tables, stack.dist, board, site=stack.site
    ) == {SLUG: "no directory for the board"}
    assert list(tables.iterdir()) == [] and not board.exists()


def test_the_command_fails_by_kind_and_names_no_team(
    stack: dev.Stack,
    labels: dict[int, int],
    tmp_path: Path,
    capfd: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(score.sitelib, "load_site", lambda: stack.site)
    submit(stack, "Geheimes Team", predictions(labels, 10))
    (tmp_path / "no-labels").mkdir()
    clone = stack.base / "worker-clone"
    for name in ("t", "board"):
        (tmp_path / name).mkdir()
    arguments = [
        "--clone",
        str(clone),
        "--tables",
        str(tmp_path / "t"),
        "--www",
        str(stack.dist),
    ]
    arguments += ["--board", str(tmp_path / "board")]

    assert (
        score.main([*arguments, "--labels", str(tmp_path / "no-labels")]) == 1
    )
    printed = capfd.readouterr()
    assert (
        printed.err
        == f"service.score: {SLUG}: not scored (no labels for {SLUG})\n"
        and printed.out == ""
    )

    stack.score()  # puts the labels where the stack keeps them
    assert score.main([*arguments, "--labels", str(stack.base / "labels")]) == 0
    printed = capfd.readouterr()
    # The table, every file of the board, and the preview sheets beside the table (§43.7).
    contest = build_module.load_competition(SLUG)
    changed = (
        len(contest.board_names(stack.site))
        + 1
        + len(score.sitelib.preview_names(contest.COMPETITION))
    )
    assert (
        printed.out
        == f"service.score: {SLUG}: 1 submission(s) scored, {changed} file(s) changed\n"
    )
    assert "geheimes" not in (printed.out + printed.err).lower()


RUNNER = """
import sys
for heavy in ("sklearn", "scipy", "pandas"):
    sys.modules[heavy] = None
from service import score
status = score.main(sys.argv[1:])
print("loaded:", sorted(m for m in sys.modules if m.split(".")[0] in ("sklearn", "scipy", "pandas", "pytest")))
raise SystemExit(status)
"""


def test_the_scorer_runs_from_the_shipped_files_with_polars_and_numpy_alone(
    stack: dev.Stack, labels: dict[int, int], tmp_path: Path
) -> None:
    """On the server there is no scikit-learn and no pandas, and of this repository only what
    tools/app_files.py names. The pictures it reads are the published ones, in the served tree;
    the board goes into a tree of its own, and the served one is left as it was."""
    submit(stack, "Ada", predictions(labels, 10))
    stack.score()  # puts the labels where the stack keeps them
    board = tmp_path / "board"
    for place in (board, tmp_path / "tables"):
        place.mkdir()
    served = {
        path: path.read_bytes()
        for path in stack.dist.rglob("*")
        if path.is_file()
    }
    shipped = tmp_path / "app"
    app_files.copy(shipped)
    (tmp_path / "runner.py").write_text(RUNNER, encoding="utf-8")
    arguments = [
        "--clone",
        stack.base / "worker-clone",
        "--labels",
        stack.base / "labels",
    ]
    arguments += [
        "--tables",
        tmp_path / "tables",
        "--www",
        stack.dist,
        "--board",
        board,
    ]
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("PYTHONPATH", "GROUND_TRUTH_PATH")
    }

    run = subprocess.run(
        [sys.executable, str(tmp_path / "runner.py"), *map(str, arguments)],
        cwd=shipped,
        env={**env, "PYTHONPATH": str(shipped), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert run.returncode == 0, run.stderr
    # The shipped scorer reads the shipped site.env, which may build more pages than the stack.
    names = build_module.load_competition(SLUG).board_names(
        score.sitelib.load_site(shipped / "site" / "site.env")
    )
    # The table, every file of the board, and the preview sheets beside the table (§43.7).
    sheets = len(
        score.sitelib.preview_names(
            build_module.load_competition(SLUG).COMPETITION
        )
    )
    assert (
        f"service.score: {SLUG}: 1 submission(s) scored, {len(names) + 1 + sheets} file(s) changed"
        in run.stdout
    )
    assert (
        "loaded: ['pandas', 'scipy', 'sklearn']" in run.stdout
    )  # there only as the None that blocks them
    assert sorted(
        path.relative_to(board).as_posix()
        for path in board.rglob("*")
        if path.is_file()
    ) == sorted([*(f"{SLUG}/{name}" for name in names), *HOME, "sitemap.xml"])
    published = json.loads(
        (board / SLUG / "leaderboard.json").read_text(encoding="utf-8")
    )
    assert [
        (r["participant"], r["rank"], r["accuracy"])
        for r in published["results"]
    ] == [("Ada", 1, 0.95)]
    assert {
        path: path.read_bytes()
        for path in stack.dist.rglob("*")
        if path.is_file()
    } == served


def test_the_worker_and_the_scorer_keep_their_hands_off_each_other(
    stack: dev.Stack, labels: dict[int, int]
) -> None:
    """The scorer reads the clone and writes elsewhere: after it ran, the clone is as git left it."""
    submit(stack, "Ada", predictions(labels, 10))
    clone = stack.base / "worker-clone"
    stack.score()
    assert git(clone, "status", "--porcelain") == ""
    assert worker.in_tree(clone) == {
        row["id"] for row in table(stack)["scored"]
    }
    shutil.rmtree(stack.base / "tables")
    # The table, and the two preview sheets beside it.
    assert stack.score() == {SLUG: (1, 3)}

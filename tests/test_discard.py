"""service/discard.py: the rule of §4.9 on the server (DEVELOPMENT_PLAN.md §50). The scorer
lists, the worker carries out, and the worker believes a list no more than a request."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import rules
from test_workflow import git, predictions, send, stack  # noqa: F401  (stack is a fixture)

from service import discard, worker

SLUG = "geomforms1"
TREE = f"submissions:{SLUG}/submissions"


def row(
    sid: str, accuracy: float | None, key: str = "ada", run: int = 1
) -> dict:
    return {
        "key": key,
        "id": f"202611{sid[:2]}T{sid[2:4]}0000Z-abcdef",
        "submitted": f"2026-11-{sid[:2]}T{sid[2:4]}:00:00+00:00",
        "valid": accuracy is not None,
        "accuracy": accuracy or 0.0,
        "macro_f1": accuracy or 0.0,
        "run": run,
    }


def short(r: dict) -> str:
    """Day and hour of a row of row(), as it was made."""
    return r["id"][6:8] + r["id"][9:11]


def dropped_ids(rows: list[dict]) -> list[str]:
    return [short(r) for r in discard.to_drop(rows)]


def test_a_team_keeps_its_four_best_and_its_newest() -> None:
    rows = [
        row("0101", 0.7),
        row("0102", 0.95),
        row("0103", 0.75),
        row("0104", 0.9),
        row("0105", 0.8),
        row("0106", 0.85),
        row("0107", 0.65),
        row("0101", 0.5, key="bob"),
    ]
    assert dropped_ids(rows) == ["0101", "0103"]
    # The newest among the four best: four stay.
    assert dropped_ids([*rows, row("0108", 1.0)]) == [
        "0101",
        "0103",
        "0105",
        "0107",
    ]


def test_a_rejected_one_goes_first_unless_it_is_the_newest() -> None:
    rows = [row(f"01{n:02d}", 0.5 + n / 100) for n in range(1, 5)]
    assert dropped_ids([*rows, row("0105", None), row("0106", 0.4)]) == ["0105"]
    assert dropped_ids([*rows, row("0105", 0.4), row("0106", None)]) == ["0105"]


def test_across_runs_the_later_run_comes_first_and_the_cap_holds_per_team() -> (
    None
):
    """Two runs are never ranked against each other (§40): the run going wins the places. And
    one received before the first run counts as rejected, so the cap is the team's in all."""
    old = [row(f"01{n:02d}", 0.9 + n / 100, run=1) for n in range(1, 5)]
    new = [row(f"02{n:02d}", 0.5 + n / 100, run=2) for n in range(1, 5)]
    before = row("0001", None, run=0)
    # Four in the run going, the newest among them: the better numbers of run 1 go.
    every = [before, *old, *new]
    assert dropped_ids(every) == ["0001", *(short(r) for r in old)]
    # Three in the run going: the best of run 1 keeps the fourth place.
    assert dropped_ids([before, *old, *new[:3]]) == [
        "0001",
        *(short(r) for r in old[:3]),
    ]
    assert len(every) - len(discard.to_drop(every)) <= rules.KEEP_PER_TEAM


def test_a_list_written_reads_back_and_is_written_once(tmp_path: Path) -> None:
    rows = [row(f"01{n:02d}", 0.5 + n / 100) for n in range(1, 8)]
    assert discard.write(tmp_path, SLUG, rows)
    assert not discard.write(tmp_path, SLUG, rows)
    written = tmp_path / f"{SLUG}.json"
    assert written.stat().st_mode & 0o777 == discard.MODE
    assert discard.parse(written.name, written.read_bytes()) == [
        (r["key"], r["id"]) for r in discard.to_drop(rows)
    ]


GOOD = {"key": "ada", "id": "20261101T120000Z-abcdef"}
HOSTILE_LISTS = {
    "another name": ("geomforms1.txt", {"competition": SLUG, "drop": [GOOD]}),
    "a name with a path": (
        "../geomforms1.json",
        {"competition": SLUG, "drop": [GOOD]},
    ),
    "a capital in the name": (
        "Geomforms1.json",
        {"competition": "Geomforms1", "drop": [GOOD]},
    ),
    "another competition inside": (
        "geomforms1.json",
        {"competition": "geomforms0", "drop": [GOOD]},
    ),
    "a field more": (
        "geomforms1.json",
        {"competition": SLUG, "drop": [GOOD], "erase": True},
    ),
    "drop is no list": ("geomforms1.json", {"competition": SLUG, "drop": GOOD}),
    "an entry with a field more": (
        "geomforms1.json",
        {"competition": SLUG, "drop": [{**GOOD, "path": "/etc"}]},
    ),
    "a key that is no key": (
        "geomforms1.json",
        {"competition": SLUG, "drop": [{**GOOD, "key": "../ada"}]},
    ),
    "a key that is no normal form": (
        "geomforms1.json",
        {"competition": SLUG, "drop": [{**GOOD, "key": "Ada"}]},
    ),
    "an id with a path": (
        "geomforms1.json",
        {"competition": SLUG, "drop": [{**GOOD, "id": "../../x"}]},
    ),
    "an id that is a number": (
        "geomforms1.json",
        {"competition": SLUG, "drop": [{**GOOD, "id": 20261101}]},
    ),
    "more entries than a competition holds": (
        "geomforms1.json",
        {"competition": SLUG, "drop": [GOOD] * (rules.STORED_MAX + 1)},
    ),
}


@pytest.mark.parametrize("case", sorted(HOSTILE_LISTS))
def test_what_is_no_list_is_refused(case: str) -> None:
    name, record = HOSTILE_LISTS[case]
    assert discard.parse(name, json.dumps(record).encode()) is None


@pytest.mark.parametrize(
    "data",
    [b"\xff\xfe", b"[" * 100_000, b"x" * (discard.MAX + 1), b"null", b""],
    ids=["not-utf8", "deep", "too-big", "null", "empty"],
)
def test_bytes_that_are_no_list_are_refused(data: bytes) -> None:
    assert discard.parse(f"{SLUG}.json", data) is None


def submissions_of(stack: Any) -> list[str]:  # noqa: F811
    return git(
        stack.remote, "ls-tree", "-d", "--name-only", f"{TREE}/ada"
    ).splitlines()


def three_from_ada(stack: Any, labels: dict[int, int]) -> list[str]:  # noqa: F811
    for wrong in (10, 20, 30):
        assert (
            send(
                stack,
                f"/{SLUG}/submit/",
                "Ada",
                [("submission", "s.csv", predictions(labels, wrong))],
            )[0]
            == 200
        )
    return sorted(submissions_of(stack))


def put_list(
    stack: Any,  # noqa: F811
    entries: list[dict],
    name: str = f"{SLUG}.json",
) -> None:
    competition = name.removesuffix(".json")
    (stack.discards / name).write_text(
        json.dumps({"competition": competition, "drop": entries})
    )


def test_the_worker_never_discards_the_newest_of_a_team_or_what_is_not_there(
    stack: Any,  # noqa: F811
    labels: dict[int, int],
) -> None:
    """A list that names the newest, an id the tree does not have, or the right ids under
    another competition: the worker keeps all of them and pushes nothing."""
    ids = three_from_ada(stack, labels)
    head = git(stack.remote, "rev-parse", "submissions")
    put_list(
        stack,
        [
            {"key": "ada", "id": ids[-1]},
            {"key": "ada", "id": "20200101T000000Z-000000"},
            {"key": "bob", "id": ids[0]},
        ],
    )
    put_list(stack, [{"key": "ada", "id": ids[0]}], name="geomforms0.json")
    stack.work()
    assert sorted(submissions_of(stack)) == ids
    assert git(stack.remote, "rev-parse", "submissions") == head


def test_the_worker_carries_out_a_list_and_reports_what_is_no_list(
    stack: Any,  # noqa: F811
    labels: dict[int, int],
    tmp_path: Path,
) -> None:
    """A link in place of a list, a directory, a list that does not parse: skipped, and the run
    ends with status 1 so that somebody looks; a good list beside them is carried out."""
    ids = three_from_ada(stack, labels)
    elsewhere = tmp_path / "list.json"
    elsewhere.write_text(
        json.dumps(
            {
                "competition": "geomforms0",
                "drop": [{"key": "ada", "id": ids[1]}],
            }
        )
    )
    (stack.discards / "geomforms0.json").symlink_to(elsewhere)
    (stack.discards / "area51.json").mkdir()
    (stack.discards / "formen1.json").write_text("{")
    put_list(stack, [{"key": "ada", "id": ids[0]}])
    assert worker.unreadable_lists(stack.discards) == [
        "area51.json",
        "formen1.json",
        "geomforms0.json",
    ]
    status = worker.main(
        [
            "--state",
            str(stack.store.queue.parent),
            "--clone",
            str(stack.base / "worker-clone"),
            "--remote",
            str(stack.remote),
            "--discards",
            str(stack.discards),
        ]
    )
    assert status == 1
    assert sorted(submissions_of(stack)) == ids[1:]
    # The scorer's directory is read and never written by the worker.
    assert sorted(p.name for p in stack.discards.iterdir()) == [
        "area51.json",
        "formen1.json",
        "geomforms0.json",
        f"{SLUG}.json",
    ]

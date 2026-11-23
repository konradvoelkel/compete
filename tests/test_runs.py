"""Runs (DEVELOPMENT_PLAN.md §40): a competition's data are drawn anew on the server, from seeds
it rolls or the owner types (§40.4); every submission counts for the run it was received in, and
each run is ranked on its own.

The draws here use a stand-in for the generator, which gives a set in no time; one test draws
with the real one, for a small training set.
"""

from __future__ import annotations

import datetime as dt
import fcntl
import json
import os
import random
import re
from pathlib import Path
from typing import Any

import app_files
import build as build_module
import challenge
import dev
import numpy as np
import pytest
from sitelib import Run, Site
from test_mod import SLUG, submit
from test_workflow import Clock, predictions

from service import draw, draws, mod, runs, score

MODULE = build_module.load_competition(SLUG)
PICTURES = MODULE.COMPETITION.training or ""


# geomforms1's generator (vorlagen/geomforms1, §47.6), which a run of it is drawn with.
GEOM_CODE = challenge.templates()["geomforms1"].fields["generator"]


def fake_arrays(seed: int) -> dict[str, np.ndarray]:
    """A draw of geomforms1 from *seed*, small and at once: six training pictures in a grey of
    the seed, the test pictures the contract asks for, the classes from the seed. Of the entry's
    facts but for the size of the training set, which a draw may have of its own."""
    rng = random.Random(seed)
    rows = MODULE.CONTRACT.rows
    return {
        "x_train": np.full((6, 32, 32), seed % 200, np.uint8),
        "y_train": np.array([0, 1, 0, 1, 0, 1], np.uint8),
        "x_test": np.zeros((rows, 32, 32), np.uint8),
        "y_test": np.array([rng.randrange(2) for _ in range(rows)], np.uint8),
    }


def fake_runner(code: str, seed: int) -> dict[str, np.ndarray]:
    """geomforms1's generator as fake_arrays(); every other one as it is, in its own process."""
    if code == GEOM_CODE:
        return fake_arrays(seed)
    return draw.local_runner(code, seed)


def fake_files(seed: int) -> tuple[bytes, bytes]:
    """The published file and the labels of fake_arrays(seed), as the draw writes them."""
    arrays = fake_arrays(seed)
    facts = challenge.facts_of(arrays, "exclusive", 2)
    return challenge.files_of(arrays, "exclusive", 2, facts)


@pytest.fixture
def stack(
    tmp_path: Path,
    staging_site: Site,
    truth_file: Path,
    small_data: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> dev.Stack:
    """The whole path, with the scorer's tree apart from the built one, as on the server."""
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
        tmp_path / "stack",
        staging_site,
        sources=sources,
        now=Clock(),
        own_board=True,
        runner=fake_runner,
    )
    made.rebuild()
    return made


def labels_of(path: Path) -> dict[int, int]:
    lines = path.read_text(encoding="utf-8").splitlines()[1:]
    return {int(i): int(c) for i, c in (line.split(",") for line in lines)}


def table(stack: dev.Stack) -> dict:
    return json.loads(
        (stack.base / "tables" / f"{SLUG}.json").read_text(encoding="utf-8")
    )


def seed_file(folder: Path, name: str, record: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(json.dumps(record), encoding="utf-8")


def later(number: int, since: str) -> dict:
    return {
        "competition": SLUG,
        "run": number,
        "since": since,
        "train_seed": "1",
        "test_seed": "2",
    }


# ------------------------------------------------------------------- history


def test_without_a_history_there_is_run_one(tmp_path: Path) -> None:
    assert runs.history(None, SLUG) == [Run(1)]
    assert runs.history(tmp_path, SLUG) == [Run(1)]
    # Run 1's own file, copied by hand: it has no beginning, and changes nothing.
    seed_file(
        tmp_path / SLUG,
        "1.json",
        {"competition": SLUG, "test_seed": "5", "ground_truth_sha256": "0"},
    )
    assert runs.history(tmp_path, SLUG) == [Run(1)]


def test_the_history_gives_the_runs_and_a_submission_its_run(
    tmp_path: Path,
) -> None:
    folder = tmp_path / SLUG
    seed_file(folder, "2.json", later(2, "2027-03-01T08:00:00+00:00"))
    seed_file(folder, "3.json", later(3, "2027-10-01T08:00:00+00:00"))
    # What the draw writes before a run begins is not a run.
    seed_file(folder, ".4.json", {"competition": SLUG, "run": 4})
    known = runs.history(tmp_path, SLUG)
    assert known == [
        Run(1),
        Run(2, "2027-03-01T08:00:00+00:00"),
        Run(3, "2027-10-01T08:00:00+00:00"),
    ]
    assert runs.run_of(known, "2026-11-19T12:07:00+00:00") == 1
    assert runs.run_of(known, "2027-03-01T07:59:59+00:00") == 1
    assert runs.run_of(known, "2027-03-01T08:00:00+00:00") == 2
    assert runs.run_of(known, "2027-12-24T18:00:00+00:00") == 3
    assert runs.labels_file(tmp_path, SLUG, 1) == tmp_path / f"{SLUG}.csv"
    assert runs.labels_file(tmp_path, SLUG, 3) == tmp_path / f"{SLUG}.3.csv"


BROKEN = {
    "a gap": [("3.json", later(3, "2027-03-01T08:00:00+00:00"))],
    "not in UTC": [("2.json", later(2, "2027-03-01T08:00:00+01:00"))],
    "no beginning": [("2.json", {**later(2, ""), "since": None})],
    "no moment": [("2.json", later(2, "im März"))],
    "begins before the one before": [
        ("2.json", later(2, "2027-03-01T08:00:00+00:00")),
        ("3.json", later(3, "2027-02-01T08:00:00+00:00")),
    ],
    "run 1 with a beginning": [
        ("1.json", {"competition": SLUG, "since": "2026-11-01T00:00:00+00:00"})
    ],
    "another competition": [
        (
            "2.json",
            {**later(2, "2027-03-01T08:00:00+00:00"), "competition": "x"},
        )
    ],
    "another run": [("2.json", later(3, "2027-03-01T08:00:00+00:00"))],
    "another name": [("2.json.bak", later(2, "2027-03-01T08:00:00+00:00"))],
    "a leading zero": [("02.json", later(2, "2027-03-01T08:00:00+00:00"))],
    "no object": [("2.json", [1, 2])],
}


@pytest.mark.parametrize("files", BROKEN.values(), ids=BROKEN.keys())
def test_a_history_that_does_not_fit_together_is_refused(
    tmp_path: Path, files: list[tuple[str, Any]]
) -> None:
    for name, record in files:
        seed_file(tmp_path / SLUG, name, record)
    with pytest.raises(runs.Broken):
        runs.history(tmp_path, SLUG)


def test_the_history_is_read_without_following_a_link(tmp_path: Path) -> None:
    secret = tmp_path / "elsewhere.json"
    secret.write_text(
        json.dumps(later(2, "2027-03-01T08:00:00+00:00")), "utf-8"
    )
    (tmp_path / SLUG).mkdir()
    (tmp_path / SLUG / "2.json").symlink_to(secret)
    with pytest.raises(runs.Broken):
        runs.history(tmp_path, SLUG)
    (tmp_path / SLUG / "2.json").unlink()
    (tmp_path / SLUG / "2.json").mkdir()
    with pytest.raises(runs.Broken):
        runs.history(tmp_path, SLUG)
    (tmp_path / SLUG / "2.json").rmdir()
    (tmp_path / SLUG / "2.json").write_bytes(b" " * (runs.MAX + 1))
    with pytest.raises(runs.Broken):
        runs.history(tmp_path, SLUG)
    # The competition's directory itself must not be a link either.
    other = tmp_path / "other"
    other.mkdir()
    (tmp_path / SLUG / "2.json").unlink()
    (tmp_path / SLUG).rmdir()
    (tmp_path / SLUG).symlink_to(other)
    with pytest.raises(runs.Broken):
        runs.history(tmp_path, SLUG)


# ---------------------------------------------------------------- a new run


def test_a_new_run_ranks_on_its_own_and_earlier_submissions_stay_below(
    stack: dev.Stack, labels: dict[int, int]
) -> None:
    submit(stack, "Ada", predictions(labels, 10))
    stack.score()
    made = stack.draw(SLUG, 1)
    assert made is not None and made.number == 2 and made.since
    second = labels_of(stack.base / "labels" / f"{SLUG}.2.csv")
    assert second != labels
    submit(stack, "Bob", predictions(second, 40))
    submit(stack, "Cyd", predictions(second, 20))
    stack.score()

    # Each submission against the labels of its run: Ada's numbers did not move.
    rows = {row["team"]: row for row in table(stack)["scored"]}
    assert {team: row["run"] for team, row in rows.items()} == {
        "Ada": 1,
        "Bob": 2,
        "Cyd": 2,
    }
    assert (rows["Ada"]["accuracy"], rows["Bob"]["accuracy"]) == (0.95, 0.8)
    # The table names the runs by number and beginning, never by seed.
    assert table(stack)["runs"] == [
        {"run": 1, "since": None},
        {"run": 2, "since": made.since},
    ]

    board = stack.board / SLUG
    published = json.loads((board / "leaderboard.json").read_text("utf-8"))
    assert published["run"] == 2
    assert [
        (r["participant"], r["run"], r["rank"]) for r in published["results"]
    ] == [("Cyd", 2, 1), ("Bob", 2, 2), ("Ada", 1, 1)]
    page = (board / "index.html").read_text(encoding="utf-8")
    current, earlier = page.split("Frühere Durchläufe")
    assert "Durchlauf 2, seit" in current and "Durchlauf 1, bis" in earlier
    assert "Cyd" in current and "Bob" in current and "Ada" not in current
    assert "Ada" in earlier and "Bob" not in earlier
    english = (board / "en" / "index.html").read_text(encoding="utf-8")
    assert "Earlier runs" in english and "Run 2, since" in english
    # The landing page names who leads the current run.
    assert "<strong>Cyd</strong>" in (stack.board / "index.html").read_text(
        "utf-8"
    )
    # Every page that names the run, and the pictures of the run, from the scorer's tree.
    for rel in ("data/index.html", "submit/index.html", "en/data/index.html"):
        text = (board / rel).read_text(encoding="utf-8")
        assert re.search(r"(Durchlauf|run) 2\b", text), rel
    drawn, _ = fake_files(seed_of(stack, 2))
    assert (board / PICTURES).read_bytes() == drawn
    # The built tree is left as it was: run 1's pictures, served where the board has none.
    assert (stack.dist / SLUG / PICTURES).read_bytes() != drawn


def seed_of(stack: dev.Stack, number: int) -> int:
    record = json.loads(
        (stack.seeds / SLUG / f"{number}.json").read_text("utf-8")
    )
    return int(record["seed"])


def test_the_seeds_are_drawn_kept_secret_and_never_published(
    stack: dev.Stack, labels: dict[int, int]
) -> None:
    submit(stack, "Ada", predictions(labels, 10))
    made = stack.draw(SLUG, 1)
    assert made is not None
    path = stack.seeds / SLUG / "2.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    assert set(record) == {
        "competition", "run", "since", "seed", "typed", "generator", "generator_sha256",
        "facts", "files",
    }  # fmt: skip
    # One seed (§47.3), drawn by the operating system: nobody chose it. With it the generator
    # it was drawn with, word for word.
    assert record["typed"] is False and record["generator"] == GEOM_CODE
    seed = seed_of(stack, 2)
    assert seed > 1 << 64
    assert path.stat().st_mode & 0o777 == draw.SECRET_MODE
    assert (stack.seeds / SLUG).stat().st_mode & 0o777 == draw.SECRET_DIR_MODE
    labels_file = stack.base / "labels" / f"{SLUG}.2.csv"
    assert labels_file.stat().st_mode & 0o777 == draw.SECRET_MODE
    # No seed and no label leaves for anything that is served or read by another user.
    needles = [str(seed).encode(), labels_file.read_bytes().strip()]
    served = [p for p in stack.board.rglob("*") if p.is_file()]
    served += [stack.base / "tables" / f"{SLUG}.json"]
    for found in served:
        content = found.read_bytes()
        for needle in needles:
            assert needle not in content, found
    # Nothing is left half written in the history.
    assert sorted(p.name for p in (stack.seeds / SLUG).iterdir()) == ["2.json"]


# Seeds as the owner may type them (§40.4): twenty digits and more, below 2**128.
TRAIN_SEED = "12345678901234567890123"
TEST_SEED = "98765432109876543210987"
# A training seed of a run of before §47, which had two (§40).
LEGACY_SEED = "31415926535897932384626"


def run_one_training_seed() -> str:
    manifest = build_module.ROOT / SLUG / "data" / "manifest.json"
    return str(json.loads(manifest.read_text("utf-8"))["train"]["seed"])


def test_a_typed_seed_is_drawn_marked_and_never_published(
    stack: dev.Stack,
) -> None:
    made = stack.draw(SLUG, 1, chosen={"seed": TRAIN_SEED})
    assert made is not None
    record = json.loads(
        (stack.seeds / SLUG / "2.json").read_text(encoding="utf-8")
    )
    assert (record["seed"], record["typed"]) == (TRAIN_SEED, True)
    served = [p for p in stack.board.rglob("*") if p.is_file()]
    served += [stack.base / "tables" / f"{SLUG}.json"]
    for found in served:
        assert TRAIN_SEED.encode() not in found.read_bytes(), found
    # Two seeds are the way of runs of before §47; a run of a challenge has one.
    with pytest.raises(draw.Refused):
        stack.draw(SLUG, 2, chosen={"train_seed": TEST_SEED})


@pytest.mark.parametrize(
    "seed",
    [TRAIN_SEED, run_one_training_seed(), LEGACY_SEED],
    ids=[
        "an earlier run's",
        "run 1's training seed",
        "a seed of a run of before §47",
    ],
)
def test_a_seed_that_a_run_had_is_not_drawn(
    stack: dev.Stack, seed: str
) -> None:
    assert stack.draw(SLUG, 1, chosen={"seed": TRAIN_SEED})
    # A run of before §47, drawn from two seeds: its seeds count as well.
    seed_file(
        stack.seeds / SLUG,
        "3.json",
        {**later(3, "2100-01-01T00:00:00+00:00"), "train_seed": LEGACY_SEED},
    )
    with pytest.raises(draws.Repeated):
        stack.draw(SLUG, 3, chosen={"seed": seed})
    # Nothing was begun or kept for it.
    assert [run.number for run in runs.history(stack.seeds, SLUG)] == [1, 2, 3]
    assert sorted(p.name for p in (stack.seeds / SLUG).iterdir()) == [
        "2.json",
        "3.json",
    ]


def test_a_request_with_a_used_seed_is_removed_and_draws_nothing(
    stack: dev.Stack,
) -> None:
    stack.score()
    requests = stack.draws
    requests.mkdir(exist_ok=True)
    assert draws.ask(requests, SLUG, 1, {"seed": run_one_training_seed()})
    said, well = draw.carry_out(
        requests,
        stack.seeds,
        stack.base / "worker-clone",
        stack.base / "labels",
        stack.base / "tables",
        stack.dist,
        stack.board,
        stack.site,
        runner=fake_runner,
    )
    # Refused, and the moderation page says why: the draw itself went well (§47.12).
    assert well
    assert said == [
        f"{SLUG}: request after run 1 names a seed that a run had before, removed, nothing drawn"
    ]
    assert list(requests.iterdir()) == []
    assert runs.history(stack.seeds, SLUG) == [Run(1)]
    [result] = json.loads(
        (stack.base / "tables" / draw.REQUESTS).read_text("utf-8")
    )["results"]
    assert result["action"] == "draw" and result["ok"] is False
    assert result["said"] == said[0]


def test_a_request_that_was_overtaken_draws_nothing(stack: dev.Stack) -> None:
    assert stack.draw(SLUG, 1) is not None
    assert stack.draw(SLUG, 1) is None
    assert runs.history(stack.seeds, SLUG)[-1].number == 2
    assert stack.draw(SLUG, 2) is not None
    assert [run.number for run in runs.history(stack.seeds, SLUG)] == [1, 2, 3]


def test_the_real_generator_gives_the_same_set_twice(tmp_path: Path) -> None:
    """The one draw of geomforms1 here with its generator itself, in its own process: a small
    training set, the test set its facts name, twice the same. What it gives passes the gates of
    the published file."""
    small = GEOM_CODE.replace(
        "TRAIN, TEST = 16384, 4000", "TRAIN, TEST = 64, 4000"
    )
    assert small != GEOM_CODE
    arrays = draw.drawn_twice(small, 11, draw.local_runner, SLUG)
    facts = challenge.facts_of(arrays, "exclusive", 2)
    entry = MODULE.CONTRACT
    assert facts.n_test == entry.rows
    archive, truth = challenge.files_of(arrays, "exclusive", 2, facts)
    pictures = tmp_path / Path(PICTURES).name
    pictures.write_bytes(archive)
    (tmp_path / "truth.csv").write_bytes(truth)
    found = MODULE.load_ground_truth(tmp_path / "truth.csv")
    assert MODULE.check_public_data(pictures, found) == 64


# ------------------------------------------------------------ the draw itself


def test_requests_are_carried_out_and_what_is_none_is_removed(
    stack: dev.Stack, labels: dict[int, int]
) -> None:
    submit(stack, "Ada", predictions(labels, 10))
    stack.score()
    requests = stack.draws
    requests.mkdir(exist_ok=True)
    assert draws.ask(requests, SLUG, 1) is True
    assert draws.ask(requests, SLUG, 1) is False  # the same one waits already
    assert draws.asked(requests) == [{"competition": SLUG, "after": 1}]
    (requests / ("a" * 32 + ".json")).write_text(
        '{"competition": "geomforms1"}', "utf-8"
    )
    (requests / "notes.txt").write_text("hallo", "utf-8")
    (requests / ("b" * 32 + ".json")).write_text(
        json.dumps({"competition": "nirgends", "after": 1}), "utf-8"
    )

    said, well = draw.carry_out(
        requests,
        stack.seeds,
        stack.base / "worker-clone",
        stack.base / "labels",
        stack.base / "tables",
        stack.dist,
        stack.board,
        stack.site,
        runner=fake_runner,
        now=lambda: dt.datetime(2027, 3, 1, 8, tzinfo=dt.UTC),
    )

    assert not well
    assert f"{SLUG}: run 2 begins 2027-03-01T08:00:00+00:00" in said
    assert any("not a request, removed unread" in line for line in said)
    assert any("no such competition, removed" in line for line in said)
    assert list(requests.iterdir()) == []
    # The draw scored behind it: the board says run 2, Ada stands under the earlier runs.
    assert table(stack)["runs"][-1] == {
        "run": 2,
        "since": "2027-03-01T08:00:00+00:00",
    }
    page = (stack.board / SLUG / "index.html").read_text(encoding="utf-8")
    assert "Ada" in page.split("Frühere Durchläufe")[1]
    # Nothing of a seed in what it says.
    assert str(seed_of(stack, 2)) not in "\n".join(said)


# The fields of a challenge as a request carries them: a template's, made smaller.
TEMPLATE = challenge.templates()["leer"]
FIELDS: dict[str, Any] = {
    "slug": "leer9",
    "task": TEMPLATE.task,
    "size": TEMPLATE.size,
    **TEMPLATE.fields,
    "class_names": {
        lang: list(names)
        for lang, names in TEMPLATE.fields["class_names"].items()
    },
}
EDITED = {name: FIELDS[name] for name in challenge.EDITABLE}
HOSTILE = {
    "a field more": {"competition": SLUG, "after": 1, "salt": 5},
    # §47.3: a challenge's run has one seed, typed like the others.
    "one seed as a number": {"competition": SLUG, "after": 1, "seed": 10**25},
    "one seed too short": {"competition": SLUG, "after": 1, "seed": "1" * 19},
    "one seed and two": {
        "competition": SLUG,
        "after": 1,
        "seed": "2" * 20,
        "train_seed": TRAIN_SEED,
    },
    "a seed as a number": {
        "competition": SLUG,
        "after": 1,
        "test_seed": 10**25,
    },
    "a short seed": {"competition": SLUG, "after": 1, "test_seed": "1" * 19},
    "a leading zero": {
        "competition": SLUG,
        "after": 1,
        "test_seed": "0" + "1" * 20,
    },
    "a seed too big": {
        "competition": SLUG,
        "after": 1,
        "test_seed": str(1 << 128),
    },
    "a space": {"competition": SLUG, "after": 1, "train_seed": " " + "1" * 20},
    "a sign": {"competition": SLUG, "after": 1, "train_seed": "+" + "1" * 20},
    "a seed twice": {
        "competition": SLUG,
        "after": 1,
        "train_seed": TRAIN_SEED,
        "test_seed": TRAIN_SEED,
    },  # fmt: skip
    "a field less": {"competition": SLUG},
    "true for a run": {"competition": SLUG, "after": True},
    "a run as text": {"competition": SLUG, "after": "1"},
    "a run below 0": {"competition": SLUG, "after": -1},
    "a run too far": {"competition": SLUG, "after": draws.LAST},
    "a path for a slug": {"competition": "../geomforms1", "after": 1},
    "a list": [SLUG, 1],
    # The requests of §43.6 and §43.7.
    "an action nobody knows": {"action": "rename", "competition": SLUG},
    "a reset with seeds": {
        "action": "reset",
        "competition": SLUG,
        "after": 1,
        "train_seed": TRAIN_SEED,
    },
    "a reset without a run": {"action": "reset", "competition": SLUG},
    "a switch as text": {
        "action": "public",
        "competition": SLUG,
        "public": "1",
    },
    "a switch with a run": {
        "action": "public",
        "competition": SLUG,
        "public": True,
        "after": 1,
    },
    "a switch for a path": {
        "action": "public",
        "competition": "../x",
        "public": True,
    },
    "a delete with a run": {
        "action": "delete",
        "competition": SLUG,
        "after": 1,
    },
    "a delete of a path": {"action": "delete", "competition": "../x"},
    "a delete without a name": {"action": "delete"},
    # §47: a challenge is made from its fields and changed by those its page may change.
    "a challenge already public": {
        "action": "create",
        "fields": {**FIELDS, "public": True},
    },
    "a challenge with facts": {
        "action": "create",
        "fields": {**FIELDS, "facts": {"n_train": 1}},
    },
    "a challenge of no task": {
        "action": "create",
        "fields": {**FIELDS, "task": "malen"},
    },
    "a classification of one class": {
        "action": "create",
        "fields": {
            **FIELDS,
            "size": 1,
            "class_names": {"de": ["a"], "en": ["a"]},
        },
    },
    "a challenge with a seed": {
        "action": "create",
        "fields": {**FIELDS, "seed": TRAIN_SEED},
    },
    "a challenge with a reserved slug": {
        "action": "create",
        "fields": {**FIELDS, "slug": "assets"},
    },
    "a title of two lines": {
        "action": "create",
        "fields": {**FIELDS, "title": {"de": "A\nB", "en": "A"}},
    },
    "a generator that is no Python": {
        "action": "create",
        "fields": {**FIELDS, "generator": "def generate(seed):\n  return {"},
    },
    "a generator without generate": {
        "action": "create",
        "fields": {**FIELDS, "generator": "def draw(seed):\n    return {}\n"},
    },
    "an example without predict": {
        "action": "create",
        "fields": {**FIELDS, "example": "def train(x, y):\n    pass\n"},
    },
    "a generator too long": {
        "action": "create",
        "fields": {**FIELDS, "generator": FIELDS["generator"] + "#" * 100_001},
    },
    "a change of the task": {
        "action": "edit",
        "competition": SLUG,
        "fields": {**EDITED, "task": "regression"},
        "end": False,
    },
    "a change without its box": {
        "action": "edit",
        "competition": SLUG,
        "fields": EDITED,
    },
    "a change with its box as text": {
        "action": "edit",
        "competition": SLUG,
        "fields": EDITED,
        "end": "1",
    },
    "a change of a path": {
        "action": "edit",
        "competition": "../x",
        "fields": EDITED,
        "end": False,
    },
    "a change of class names as text": {
        "action": "edit",
        "competition": SLUG,
        "fields": {**EDITED, "class_names": {"de": "a\nb"}},
        "end": False,
    },
}


@pytest.mark.parametrize("record", HOSTILE.values(), ids=HOSTILE.keys())
def test_a_request_is_fields_of_a_known_shape(
    record: Any, tmp_path: Path
) -> None:
    assert not draws.valid(record)
    assert draws.parse(json.dumps(record).encode()) is None
    if isinstance(record, dict) and draws.NEEDED <= set(record) <= {
        *draws.NEEDED,
        *draws.SEEDS,
        draws.SEED,
    }:
        seeds = {
            name: record[name]
            for name in (*draws.SEEDS, draws.SEED)
            if name in record
        }
        with pytest.raises(ValueError):
            draws.ask(tmp_path, record["competition"], record["after"], seeds)
        assert list(tmp_path.iterdir()) == []


def test_the_largest_seeds_fit_a_request(tmp_path: Path) -> None:
    largest = str((1 << 128) - 1)
    assert len(largest) == draws.LONGEST
    seeds = {"train_seed": largest, "test_seed": "1" + "0" * 19}
    slug = "z" * 40
    assert draws.ask(tmp_path, slug, draws.LAST - 1, seeds)
    assert draws.asked(tmp_path) == [
        {"competition": slug, "after": draws.LAST - 1, **seeds}
    ]
    # A second request for the same run waits behind the first, whatever its seeds.
    assert not draws.ask(tmp_path, slug, draws.LAST - 1)


def test_an_interrupted_draw_is_completed_from_its_seed(
    stack: dev.Stack,
) -> None:
    def failing(code: str, seed: int) -> dict:
        raise MemoryError

    stack.runner = failing
    with pytest.raises(MemoryError):
        stack.draw(SLUG, 1)
    # Seed and generator were kept before anything was drawn; the run has not begun.
    hidden = stack.seeds / SLUG / ".2.json"
    kept = json.loads(hidden.read_text(encoding="utf-8"))
    assert kept["generator"] == GEOM_CODE
    assert runs.history(stack.seeds, SLUG) == [Run(1)]

    def complete(runner: Any = fake_runner) -> Run | None:
        return draw.complete_challenge(
            draw.entry_of(SLUG, stack.competitions),
            MODULE,
            stack.seeds,
            stack.base / "labels",
            stack.base / "tables",
            runner,
            lambda: dt.datetime(2027, 3, 1, 8, tzinfo=dt.UTC),
        )

    finished = complete()
    assert finished == Run(2, "2027-03-01T08:00:00+00:00")
    assert seed_of(stack, 2) == int(kept["seed"])
    assert not hidden.exists()

    # A run that has begun and lost its files gets the same files back from its seed and its
    # own generator.
    labels_file = stack.base / "labels" / f"{SLUG}.2.csv"
    # Kept next to the tables (§43.7), where the scorer takes them from.
    pictures = stack.base / "tables" / f"{SLUG}.npz"
    before = (labels_file.read_bytes(), pictures.read_bytes())
    labels_file.unlink()
    pictures.unlink()
    assert complete() == finished
    assert (labels_file.read_bytes(), pictures.read_bytes()) == before
    # Whole: nothing to do.
    assert complete() is None
    # Labels that are not what the seed gives are not overwritten.
    labels_file.write_bytes(before[0].replace(b",0\n", b",1\n", 1))
    with pytest.raises(draw.Refused):
        complete()
    assert labels_file.read_bytes() != before[0]
    # A run of before §47 holds no generator: its files are what there is.
    labels_file.write_bytes(before[0])
    record = json.loads((stack.seeds / SLUG / "2.json").read_text("utf-8"))
    del record["generator"]
    (stack.seeds / SLUG / "2.json").write_text(json.dumps(record), "utf-8")
    assert complete() is None
    labels_file.unlink()
    with pytest.raises(draw.Refused, match="without its generator"):
        complete()


def test_the_command_says_kinds_and_places_and_never_a_seed(
    stack: dev.Stack,
    capfd: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(draw, "local_runner", fake_runner)
    monkeypatch.setattr(score.sitelib, "load_site", lambda: stack.site)
    requests = stack.draws
    requests.mkdir(exist_ok=True)
    stack.score()
    draws.ask(requests, SLUG, 1)
    arguments = [
        "--draws", requests, "--seeds", stack.seeds, "--clone", stack.base / "worker-clone",
        "--labels", stack.base / "labels", "--tables", stack.base / "tables",
        "--www", stack.dist, "--board", stack.board, "--generator-subprocess",
    ]  # fmt: skip
    assert draw.main([str(a) for a in arguments]) == 0
    printed = capfd.readouterr()
    assert re.fullmatch(
        rf"service\.draw: {SLUG}: run 2 begins \S+\n", printed.out
    ), printed.out
    assert printed.err == ""
    assert str(seed_of(stack, 2)) not in printed.out
    # A place that is missing: said by its name, nothing done.
    assert (
        draw.main(
            [
                *map(str, arguments[:-2]),
                str(stack.base / "nowhere"),
                "--generator-subprocess",
            ]
        )
        == 1
    )
    assert capfd.readouterr().err == "service.draw: no directory nowhere\n"


def test_without_a_place_for_the_generator_none_runs(
    stack: dev.Stack,
    capfd: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fail closed (§47.12): named neither the generator's socket nor --generator-subprocess, the
    command runs no generator, since it runs as the user that reads every label. The run waits
    in its hidden file and the request stays; the next command with a place for the generator
    draws it."""
    called: list[int] = []

    def counted(code: str, seed: int) -> dict[str, np.ndarray]:
        called.append(seed)
        return fake_runner(code, seed)

    monkeypatch.setattr(draw, "local_runner", counted)
    monkeypatch.setattr(score.sitelib, "load_site", lambda: stack.site)
    requests = stack.draws
    requests.mkdir(exist_ok=True)
    stack.score()
    draws.ask(requests, SLUG, 1)
    arguments = [
        "--draws", requests, "--seeds", stack.seeds, "--clone", stack.base / "worker-clone",
        "--labels", stack.base / "labels", "--tables", stack.base / "tables",
        "--www", stack.dist, "--board", stack.board,
    ]  # fmt: skip
    assert draw.main([str(a) for a in arguments]) == 1
    assert called == []
    assert capfd.readouterr().err == (
        f"service.draw: {SLUG}: no new run ({SLUG}: the generator failed (unit))\n"
    )
    assert runs.history(stack.seeds, SLUG) == [Run(1)]
    assert draws.asked(requests) == [{"competition": SLUG, "after": 1}]
    # Both places at once: refused before anything is read.
    with pytest.raises(SystemExit):
        draw.main(
            [str(a) for a in arguments]
            + ["--generator", "x.sock", "--generator-subprocess"]
        )
    capfd.readouterr()
    assert draw.main([*map(str, arguments), "--generator-subprocess"]) == 0
    assert len(called) == 2
    assert [run.number for run in runs.history(stack.seeds, SLUG)] == [1, 2]
    assert draws.asked(requests) == []


def test_the_draw_lets_go_of_the_lock_while_the_generator_runs(
    stack: dev.Stack,
) -> None:
    """A generator may take ten minutes, twice; the scorer after a submission waits for the lock
    for two (found in the VM on 2026-11-23, §47.12). While the generator runs, the lock is free;
    before and after it, the draw holds it."""
    tables = stack.base / "tables"
    stack.score()
    requests = stack.draws
    requests.mkdir(exist_ok=True)
    assert draws.ask(requests, SLUG, 1)

    def free() -> bool:
        handle = os.open(tables / ".lock", os.O_RDWR)
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        finally:
            os.close(handle)
        return True

    seen: list[bool] = []

    def runner(code: str, seed: int) -> dict[str, np.ndarray]:
        seen.append(free())
        return fake_runner(code, seed)

    said, well = draw.carry_out(
        requests,
        stack.seeds,
        stack.base / "worker-clone",
        stack.base / "labels",
        tables,
        stack.dist,
        stack.board,
        stack.site,
        runner=runner,
    )
    assert well, said
    assert seen == [True, True]
    with score.locked(tables) as held:
        assert not free()
        with held.released():
            assert free()
        assert not free()
    assert free()


# ------------------------------------------------------- the moderation page


def page_with_requests(stack: dev.Stack, requests: Path) -> mod.Mod:
    tables = {SLUG: stack.base / "tables" / f"{SLUG}.json"}
    return mod.Mod(
        stack.base / "worker-clone",
        stack.site,
        scores=tables,
        draws=requests,
        scored_here=True,
    )


def press(page: mod.Mod, **fields: str) -> mod.Answer | None:
    sent = {"token": page.token, "action": "draw", **fields}
    return page.post(SLUG, {name: [value] for name, value in sent.items()})


def test_the_page_asks_for_a_new_run_only_with_the_box_ticked_and_the_run_unchanged(
    stack: dev.Stack, labels: dict[int, int]
) -> None:
    submit(stack, "Ada", predictions(labels, 10))
    stack.score()
    requests = stack.draws
    requests.mkdir(exist_ok=True)
    page = page_with_requests(stack, requests)
    listing = page.get(SLUG, {})
    assert listing is not None
    assert "Durchläufe" in listing.html and "Durchlauf 1" in listing.html
    assert '<input type="hidden" name="after" value="1">' in listing.html
    assert 'name="confirm" type="checkbox" value="1" required' in listing.html
    assert "Durchlauf 2 beginnen" in listing.html
    assert page.headers is mod.ACTING

    unticked = press(page, after="1")
    assert unticked is not None and "Das Häkchen fehlte" in unticked.html
    stale = press(page, after="2", confirm="1")
    assert stale is not None and "anderer Durchlauf" in stale.html
    assert draws.asked(requests) == []
    # A field the form does not have, or a token of another process: no answer.
    assert press(page, after="1", confirm="1", train_seed="5") is None
    assert page.post(
        SLUG,
        {"token": ["x"], "action": ["draw"], "after": ["1"], "confirm": ["1"]},
    ) == mod.Answer(403, "")

    asked = press(page, after="1", confirm="1")
    assert asked is not None and "Angefordert: Durchlauf 2" in asked.html
    assert draws.asked(requests) == [{"competition": SLUG, "after": 1}]
    again = page.get(SLUG, {})
    assert again is not None
    assert (
        "Durchlauf 2 ist angefordert" in again.html
        and 'name="after"' not in again.html
    )
    twice = press(page, after="1", confirm="1")
    assert twice is not None and "schon angefordert" in twice.html


def test_the_page_takes_a_typed_seed_and_never_says_it_back(
    stack: dev.Stack,
) -> None:
    stack.score()
    requests = stack.draws
    requests.mkdir(exist_ok=True)
    page = page_with_requests(stack, requests)
    listing = page.get(SLUG, {})
    assert listing is not None
    # One field: a run of a challenge has one seed (§47.3).
    field = re.search(r'<input id="seed" name="seed"[^>]*>', listing.html)
    assert field is not None
    assert 'autocomplete="off"' in field.group(0)
    assert f'pattern="{draws.TYPED.pattern}"' in field.group(0)
    assert "value=" not in field.group(0)
    assert 'name="train_seed"' not in listing.html

    # An empty field is rolled: the request carries no seed.
    blank = press(page, after="1", confirm="1", seed="")
    assert blank is not None and "Angefordert: Durchlauf 2" in blank.html
    assert draws.asked(requests) == [{"competition": SLUG, "after": 1}]
    for name, _ in draws.read_all(requests):
        draws.remove(requests, name)

    short = "1" * (draws.DIGITS - 1)
    for wrong in (short, " " + TEST_SEED, "0" + TEST_SEED[1:], str(1 << 128)):
        answer = press(page, after="1", confirm="1", seed=wrong)
        assert (
            answer is not None
            and "Nichts angefordert: Ein Seed ist" in answer.html
        )
        assert wrong.strip() not in answer.html
    # Two seeds are not what its form has.
    assert press(page, after="1", confirm="1", train_seed=TEST_SEED) is None
    assert draws.asked(requests) == []

    asked = press(page, after="1", confirm="1", seed=TEST_SEED)
    assert asked is not None and "Angefordert: Durchlauf 2" in asked.html
    assert TEST_SEED not in asked.html
    assert draws.asked(requests) == [
        {"competition": SLUG, "after": 1, "seed": TEST_SEED}
    ]
    # The request is the one place the page puts it; the draw takes it from there.
    said, well = draw.carry_out(
        requests,
        stack.seeds,
        stack.base / "worker-clone",
        stack.base / "labels",
        stack.base / "tables",
        stack.dist,
        stack.board,
        stack.site,
        runner=fake_runner,
    )
    assert well, said
    assert seed_of(stack, 2) == int(TEST_SEED)
    shown = page.get(SLUG, {})
    assert shown is not None and TEST_SEED not in shown.html


def test_a_page_without_a_place_for_requests_has_no_form(
    stack: dev.Stack,
) -> None:
    stack.score()
    page = mod.Mod(stack.base / "worker-clone", stack.site, scored_here=True)
    listing = page.get(SLUG, {})
    assert listing is not None and "Durchläufe" in listing.html
    assert 'value="draw"' not in listing.html and page.headers is mod.READING
    assert press(page, after="1", confirm="1") is None


def test_the_desk_of_the_local_stand_draws_at_once(
    stack: dev.Stack, labels: dict[int, int]
) -> None:
    submit(stack, "Ada", predictions(labels, 10))
    stack.score()
    page = stack.moderation_page()
    shown = page.get(SLUG, {})
    assert shown is not None and 'value="draw"' in shown.html
    done = press(page, after="1", confirm="1")
    assert done is not None and "Durchlauf 2 hat begonnen" in done.html
    after = page.get(SLUG, {})
    assert after is not None and 'name="after" value="2"' in after.html
    # The desk scores against run 1 only, so after a new run it refuses.
    with pytest.raises(SystemExit):
        dev.StackDesk(stack).run(SLUG, prune=False)
    # A typed seed goes to the draw; one that a run had says so at once, and nothing is drawn.
    typed = press(page, after="2", confirm="1", seed=TRAIN_SEED)
    assert typed is not None and "Durchlauf 3 hat begonnen" in typed.html
    assert seed_of(stack, 3) == int(TRAIN_SEED)
    again = press(page, after="3", confirm="1", seed=TRAIN_SEED)
    assert again is not None and "Nichts gezogen" in again.html
    assert TRAIN_SEED not in again.html
    assert runs.history(stack.seeds, SLUG)[-1].number == 3


# ------------------------------------------------------------- what ships


def test_no_seed_goes_to_the_server(tmp_path: Path) -> None:
    listed = app_files.files()
    for rel in ("service/draw.py", "service/draws.py", "service/runs.py"):
        assert rel in listed, rel
    # Its entry and the templates (§47.6); its old generator and make_data.py no more, since no
    # run of it is drawn with them again.
    assert (
        f"{SLUG}/entry.json" in listed
        and "vorlagen/geomforms1/generator.py" in listed
    )
    assert (
        f"{SLUG}/generator.py" not in listed
        and "tools/make_data.py" not in listed
    )
    # Run 1's manifest, for its training seed (§40.4); the hidden test seed is not in it.
    assert f"{SLUG}/data/manifest.json" in listed
    assert not any("seed" in rel for rel in listed)
    assert app_files.problems() == []

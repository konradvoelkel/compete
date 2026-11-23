"""The three kinds of task of §47.2: an exclusive classification, an inclusive one (each of k
classes there or not) and a regression with d values. How a file of each is scored, which half
of it is shown, what the page shows a participant to run and to score at home, and what a model
gets and returns in the browser (web/harness.py).

What a file is, and that the validator says the same, is held in tests/test_contract.py and
tests/test_parity.py.
"""

from __future__ import annotations

import dataclasses
import subprocess
import sys
from pathlib import Path

import build as build_module
import numpy as np
import pytest
import sitelib
from conftest import HARNESS, IN_PYODIDE, ended, run_model
from contest import Contest
from contract import Contract

SINCE = "2026-11-23T20:00:00+00:00"


def contest_of(contract: Contract, pixels: str = "uint8") -> Contest:
    """geomforms1's competition object under another contract: the scoring and the pages depend
    on the contract alone."""
    ev = build_module.load_competition("geomforms1")
    return dataclasses.replace(
        ev,
        COMPETITION=dataclasses.replace(
            ev.COMPETITION, contract=contract, pixels=pixels
        ),
    )


def test_an_inclusive_classification_is_scored_entry_by_entry() -> None:
    """Hamming accuracy (the share of right entries) first, then macro F1 over the classes,
    each class's F1 counting 1 as the class being there; held against scikit-learn. A class
    nobody has and nobody predicts scores 0, as zero_division=0 counts it."""
    from sklearn.metrics import f1_score

    rng = np.random.default_rng(47)
    rows, k = 200, 4
    contract = Contract.inclusive(rows=rows, classes=k)
    contest = contest_of(contract)
    truth_rows = rng.integers(0, 2, (rows, k))
    truth_rows[:, 3] = 0
    truth = contract.values(contract.write(truth_rows.tolist()))
    pred_rows = np.where(
        rng.random((rows, k)) < 0.2, 1 - truth_rows, truth_rows
    )
    pred_rows[:, 3] = 0
    res = contest.score_bytes(
        contract.write(pred_rows.tolist()), truth, "Team", SINCE
    )
    assert [m.key for m in contest.metrics] == ["hamming", "macro_f1"]
    assert res.valid and res.higher == (True, True)
    assert res.score == pytest.approx(float((pred_rows == truth_rows).mean()))
    assert res.score2 == pytest.approx(
        f1_score(truth_rows, pred_rows, average="macro", zero_division=0)
    )
    half = contest.shown_half(truth)
    assert half.shape == (rows,) and int(half.sum()) == rows // 2
    assert res.shown_score == pytest.approx(
        float((pred_rows[half] == truth_rows[half]).mean())
    )
    row = contest.as_json(res)
    assert row["hamming"] == res.shown_score and "accuracy" not in row


def test_a_regression_with_two_values_is_scored_over_all_of_them() -> None:
    """MSE and MAE over every value: what scikit-learn's mean over the outputs gives, since
    each output has as many values. In float64, as the labels' type says."""
    from sklearn.metrics import mean_absolute_error, mean_squared_error

    rng = np.random.default_rng(48)
    rows = 120
    contract = Contract.regression(rows=rows, targets=2, dtype="float64")
    contest = contest_of(contract)
    exact = rng.normal(0, 1e3, (rows, 2))
    truth = contract.values(contract.write(exact.tolist()))
    guessed = exact + rng.normal(0, 7, (rows, 2))
    res = contest.score_bytes(
        contract.write(guessed.tolist()), truth, "Team", SINCE
    )
    written = contract.values(contract.write(guessed.tolist()))
    assert [m.key for m in contest.metrics] == ["mse", "mae"]
    assert res.higher == (False, False)
    assert res.score == pytest.approx(
        mean_squared_error(truth, written), rel=1e-12
    )
    assert res.score2 == pytest.approx(
        mean_absolute_error(truth, written), rel=1e-12
    )


def test_the_shown_half_of_rows_follows_from_every_entry() -> None:
    """Rows of labels give a half like single labels do: exactly half the cases, and another
    half when one entry of one row changes."""
    rng = np.random.default_rng(49)
    contest = contest_of(Contract.inclusive(rows=101, classes=3))
    truth = rng.integers(0, 2, (101, 3))
    half = contest.shown_half(truth)
    assert half.shape == (101,) and int(half.sum()) == 50
    other = truth.copy()
    other[17, 2] = 1 - other[17, 2]
    assert contest.shown_half(other).tolist() != half.tolist()


CONTRACTS = {
    "inclusive": Contract.inclusive(rows=4000, classes=3),
    "two_values": Contract.regression(rows=4000, targets=2),
    "float16": Contract.regression(rows=4000, dtype="float16"),
}


@pytest.mark.parametrize("name", sorted(CONTRACTS))
@pytest.mark.parametrize("pixels", ["uint8", "float32"])
def test_the_shown_lines_are_the_harnesss_own_for_every_kind(
    name: str, pixels: str
) -> None:
    """The page says "with these lines" (§34): every line that hands something to the model,
    and the one that writes a row, stands in web/harness.py, for each kind of task and for
    pictures as for other data (only bytes are divided by 255)."""

    def flat(text: str) -> str:
        return " ".join(text.replace("(\n", "( ").split())

    harness = flat(HARNESS.read_text(encoding="utf-8"))
    contract = CONTRACTS[name]
    script = sitelib.run_script(contest_of(contract, pixels).COMPETITION)
    handed = [
        line.strip() for line in script.splitlines() if "torch.tensor(" in line
    ]
    assert len(handed) == 3
    for line in handed:
        if "y_train" in line:
            line = line.replace('.astype("float32"))', ".astype(y_dtype))")
        else:
            line = line.replace('"float32"', "X_DTYPE").replace(
                "/ 255)", "/ X_SCALE)"
            )
        assert flat(line) in harness, line
    assert ("/ 255)" in script) == (pixels == "uint8")
    # The row is written the way the harness writes it.
    start = script.index("stream.writelines(")
    written = flat(script[start:])
    assert written.removesuffix(")") in harness


@pytest.mark.parametrize("name", sorted(CONTRACTS))
def test_the_shown_score_script_prints_the_first_metric(
    name: str, tmp_path: Path
) -> None:
    """The five lines of "How your code is evaluated" (§34) print what the leaderboard ranks
    by: Hamming accuracy for an inclusive classification, MSE for a regression."""
    rng = np.random.default_rng(50)
    contract = CONTRACTS[name]
    contest = contest_of(contract)
    shape = (
        (contract.rows,)
        if contract.width == 1
        else (contract.rows, contract.width)
    )
    if contract.value_key == "label":
        exact = rng.integers(0, 2, shape)
        guessed = np.where(rng.random(shape) < 0.3, 1 - exact, exact)
    else:
        exact = rng.normal(0, 100, shape).astype(np.float16).astype(np.float64)
        guessed = exact + rng.normal(0, 3, shape)
    truth_file = contract.write(exact.tolist())
    submission = contract.write(guessed.tolist())
    (tmp_path / sitelib.LABELS_NAME).write_bytes(truth_file)
    (tmp_path / sitelib.PREDICTIONS_NAME).write_bytes(submission)
    (tmp_path / sitelib.SCORE_NAME).write_text(
        sitelib.score_script(contest.COMPETITION), encoding="utf-8"
    )
    printed = subprocess.run(
        [sys.executable, sitelib.SCORE_NAME],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    res = contest.score_bytes(
        submission, contract.values(truth_file), "Team", SINCE
    )
    assert float(printed) == pytest.approx(res.score, rel=1e-6)


def pictures_of(
    path: Path, x: np.ndarray, y: np.ndarray, test: np.ndarray
) -> Path:
    np.savez(path, x_train=x, y_train=y, x_test=test)
    return path


INCLUSIVE_MODEL = b"""import torch


def train(x, y):
    global k
    assert x.dtype == torch.float32 and float(x.max()) <= 1.0
    assert y.dtype == torch.float32 and tuple(y.shape) == (len(x), 3)
    k = y.shape[1]


def predict(x):
    return (torch.arange(len(x) * k).reshape(len(x), k) % 2).long()
"""


@IN_PYODIDE
def test_an_inclusive_model_gets_rows_of_labels_and_returns_rows(
    tmp_path: Path,
) -> None:
    """y as rows of 0 and 1 in float32, what a loss on each class takes; predict() returns
    whole numbers in rows of k, and the harness writes them as k columns."""
    rng = np.random.default_rng(51)
    rows = 10
    pictures = pictures_of(
        tmp_path / "data.npz",
        rng.integers(0, 256, (20, 8, 8), dtype=np.uint8),
        rng.integers(0, 2, (20, 3), dtype=np.uint8),
        rng.integers(0, 256, (rows, 8, 8), dtype=np.uint8),
    )
    contract = Contract.inclusive(rows=rows, classes=3)
    done = run_model(
        INCLUSIVE_MODEL, tmp_path / "work", pictures, contract.header
    )
    assert done.returncode == 0, done.stderr
    data = (tmp_path / "work" / "submission.csv").read_bytes()
    assert contract.check(data) == []
    assert contract.values(data).tolist() == [
        [(3 * row + at) % 2 for at in range(3)] for row in range(rows)
    ]
    # One class per picture is not what this contract takes: said, not bent into rows.
    flat_model = INCLUSIVE_MODEL.replace(
        b".reshape(len(x), k) % 2).long()", b"[: len(x)] % 2).long()"
    )
    done = run_model(flat_model, tmp_path / "flat", pictures, contract.header)
    assert done.returncode == 1
    assert ended(done) == {
        "ok": False,
        "kind": "shape",
        "got": f"({rows},)",
        "want": f"({rows}, 3)",
    }


TWO_VALUES_MODEL = b"""import torch


def train(x, y):
    global mean
    # Data that is not bytes comes as it is: not divided by 255.
    assert x.dtype == torch.float32 and float(x.max()) > 100
    assert y.dtype == torch.float32 and tuple(y.shape) == (len(x), 2)
    mean = y.mean(dim=0)


def predict(x):
    return mean.repeat(len(x), 1)
"""


@IN_PYODIDE
def test_a_regression_with_two_values_on_data_that_is_not_pictures(
    tmp_path: Path,
) -> None:
    rng = np.random.default_rng(52)
    rows = 6
    y = rng.normal(0, 10, (30, 2)).astype(np.float32)
    pictures = pictures_of(
        tmp_path / "data.npz",
        rng.uniform(0, 1000, (30, 5)).astype(np.float32),
        y,
        rng.uniform(0, 1000, (rows, 5)).astype(np.float32),
    )
    contract = Contract.regression(rows=rows, targets=2)
    done = run_model(
        TWO_VALUES_MODEL, tmp_path / "work", pictures, contract.header
    )
    assert done.returncode == 0, done.stderr
    data = (tmp_path / "work" / "submission.csv").read_bytes()
    assert contract.check(data) == []
    assert contract.values(data) == pytest.approx(
        np.tile(y.mean(axis=0), (rows, 1)), rel=1e-5
    )

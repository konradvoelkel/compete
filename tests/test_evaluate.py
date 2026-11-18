"""Scoring, ranking and rendering of geomforms1/evaluate.py."""

from __future__ import annotations

import random

import pytest
from conftest import write_csv


def oracle(truth: dict[str, str], pred: dict[str, str]) -> tuple[float, float]:
    """Accuracy and macro F1 from the definitions, with no code shared with scikit-learn."""
    n = len(truth)
    accuracy = sum(pred[i] == truth[i] for i in truth) / n
    f1s = []
    for cls in ("triangle", "square"):
        tp = sum(pred[i] == cls and truth[i] == cls for i in truth)
        fp = sum(pred[i] == cls and truth[i] != cls for i in truth)
        fn = sum(pred[i] != cls and truth[i] == cls for i in truth)
        f1s.append(2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0.0)
    return accuracy, sum(f1s) / 2


@pytest.mark.parametrize("seed", range(12))
def test_scores_match_the_oracle(ev, tmp_path, truth_file, labels, seed):
    rng = random.Random(seed)
    # From "always the same class" to "nearly perfect", so the never-predicted-class branch is in.
    p_square = rng.choice([0.0, 0.1, 0.5, 0.9, 1.0])
    flip = rng.random() < 0.5
    pred = {}
    for i, label in labels.items():
        guess = "square" if rng.random() < p_square else "triangle"
        pred[i] = label if (flip and rng.random() < 0.8) else guess
    rows = list(pred.items())
    rng.shuffle(rows)  # row order must not matter
    res = ev.score_submission(write_csv(tmp_path / "s.csv", rows), ev.load_ground_truth(truth_file))
    assert res.valid, res.errors
    accuracy, macro_f1 = oracle(labels, pred)
    assert res.accuracy == pytest.approx(accuracy, abs=1e-12)
    assert res.macro_f1 == pytest.approx(macro_f1, abs=1e-12)
    # A second oracle that nobody here wrote. The evaluator itself counts without scikit-learn,
    # because the scorer on the server has only pandas.
    metrics = pytest.importorskip("sklearn.metrics")
    order = list(labels)
    truth, said = [labels[i] for i in order], [pred[i] for i in order]
    assert res.accuracy == pytest.approx(metrics.accuracy_score(truth, said), abs=1e-12)
    wanted = metrics.f1_score(truth, said, average="macro", labels=["triangle", "square"], zero_division=0)
    assert res.macro_f1 == pytest.approx(wanted, abs=1e-12)
    # Scored from the bytes it gives the same result as from the file.
    from_bytes = ev.score_bytes((tmp_path / "s.csv").read_bytes(), ev.load_ground_truth(truth_file), "x", "2026-01-01")
    assert (from_bytes.accuracy, from_bytes.macro_f1, from_bytes.valid) == (res.accuracy, res.macro_f1, True)


def test_the_evaluator_does_not_load_scikit_learn(ev):
    """The scorer on the server runs with pandas alone; a later import at the top of evaluate.py
    or inside scoring would break it there and nowhere else (tests/test_deploy.py runs it so)."""
    import ast
    import inspect

    tree = ast.parse(inspect.getsource(ev))
    names = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert not any(name.split(".")[0] in ("sklearn", "scipy") for name in names)


def test_perfect_and_inverted(ev, tmp_path, truth_file, labels):
    truth = ev.load_ground_truth(truth_file)
    perfect = ev.score_submission(write_csv(tmp_path / "p.csv", labels.items()), truth)
    other = {"triangle": "square", "square": "triangle"}
    inverted = ev.score_submission(write_csv(tmp_path / "i.csv", ((i, other[x]) for i, x in labels.items())), truth)
    assert (perfect.accuracy, perfect.macro_f1) == (1.0, 1.0)
    assert (inverted.accuracy, inverted.macro_f1) == (0.0, 0.0)


def test_numeric_aliases_bom_and_case(ev, tmp_path, truth_file, labels):
    number = {"triangle": "0", "square": "1"}
    path = tmp_path / "n.csv"
    body = "".join(f" {i} , {number[x]} \r\n" for i, x in labels.items())
    path.write_bytes(("﻿ID,Label\r\n" + body).encode("utf-8"))
    res = ev.score_submission(path, ev.load_ground_truth(truth_file))
    assert res.valid, res.errors
    assert res.accuracy == 1.0


@pytest.mark.parametrize(
    ("name", "content", "expected"),
    [
        ("no_header", "0,triangle\n1,square\n", "missing column"),
        ("semicolon", "id;label\n0;triangle\n", "missing column"),
        ("empty", "", "could not parse"),
        ("latin1", b"id,label\n0,tri\xe4ngle\n", "could not parse"),
    ],
)
def test_unreadable_files_are_rejected(ev, tmp_path, truth_file, name, content, expected):
    path = tmp_path / f"{name}.csv"
    path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    res = ev.score_submission(path, ev.load_ground_truth(truth_file))
    assert not res.valid
    assert expected in "; ".join(res.errors)
    assert res.accuracy is None and res.rank is None


def test_row_problems_are_counted(ev, tmp_path, truth_file, labels):
    rows = list(labels.items())
    rows[0] = (rows[1][0], rows[0][1])  # one id twice, so another one is missing
    rows[2] = ("9999", "square")  # unknown id, and its own id is missing
    rows[3] = (rows[3][0], "circle")
    rows[4] = (rows[4][0], "1.0")
    rows[5] = (rows[5][0], "")
    res = ev.score_submission(write_csv(tmp_path / "bad.csv", rows), ev.load_ground_truth(truth_file))
    assert res.errors == ["1 duplicate id(s)", "2 test id(s) missing", "1 unknown id(s)", "3 invalid/empty label(s)"]


def test_ranking_shares_ranks_and_orders_ties_by_time(ev):
    def result(name, accuracy, f1, time, problems=()):
        return ev.Result(name, f"{name}.csv", time, accuracy, f1, problems=list(problems))

    ranked = ev.rank(
        [
            result("late", 0.9, 0.9, "2026-11-03T00:00:00+00:00"),
            result("broken", None, None, "2026-11-01T00:00:00+00:00", [ev.Problem("err.columns", {"columns": "id"})]),
            result("early", 0.9, 0.9, "2026-11-02T00:00:00+00:00"),
            result("best", 0.95, 0.5, "2026-11-09T00:00:00+00:00"),
            result("f1wins", 0.8, 0.8, "2026-11-05T00:00:00+00:00"),
            result("f1loses", 0.8, 0.7, "2026-11-01T00:00:00+00:00"),
        ]
    )
    assert [(r.participant, r.rank) for r in ranked] == [
        ("best", 1),
        ("early", 2),
        ("late", 2),
        ("f1wins", 4),
        ("f1loses", 5),
        ("broken", None),
    ]


HOSTILE = "<img src=x onerror=alert(1)>&\"'<script>"


def test_file_names_are_escaped_in_the_page(ev, tmp_path, truth_file, labels, staging_site):
    truth = ev.load_ground_truth(truth_file)
    good = ev.score_submission(write_csv(tmp_path / f"{HOSTILE}.csv", labels.items()), truth)
    bad = ev.score_submission(write_csv(tmp_path / f"x{HOSTILE}.csv", [("0", "circle")]), truth)
    assert good.valid and not bad.valid
    ranked = ev.rank([good, bad])
    for lang in ev.COMPETITION["languages"]:
        html = ev.render_page(ranked, len(truth), staging_site, lang)
        # The page has no script and no image of its own, so any such tag would be the file name's.
        assert "<script" not in html and "<img" not in html, lang
        assert html.count("&lt;img src=x onerror=alert(1)&gt;&amp;&quot;&#x27;&lt;script&gt;") == 2, lang


def test_sample_must_match_the_test_ids(ev, tmp_path, truth_file, labels):
    truth = ev.load_ground_truth(truth_file)
    ids = list(labels)
    ev.check_public_sample(write_csv(tmp_path / "ok.csv", ((i, "triangle") for i in ids)), truth)
    with pytest.raises(SystemExit, match="ids differ"):
        ev.check_public_sample(write_csv(tmp_path / "short.csv", ((i, "triangle") for i in ids[1:])), truth)
    with pytest.raises(SystemExit, match="ids differ"):
        ev.check_public_sample(write_csv(tmp_path / "dup.csv", ((i, "triangle") for i in [*ids, ids[0]])), truth)


def test_sample_must_not_carry_the_answers(ev, tmp_path, truth_file, labels):
    truth = ev.load_ground_truth(truth_file)
    with pytest.raises(SystemExit, match="one constant"):
        ev.check_public_sample(write_csv(tmp_path / "leak.csv", labels.items()), truth)
    with pytest.raises(SystemExit, match="one constant"):
        ev.check_public_sample(write_csv(tmp_path / "junk.csv", ((i, "?") for i in labels)), truth)


def test_submission_time_is_the_last_commit_not_the_mtime(ev, tmp_path):
    """A fresh checkout gives every file the checkout time as mtime; the commit time is what counts."""
    import os
    import subprocess

    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
    }

    def git(*args, date=None):
        dated = {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date} if date else {}
        subprocess.run(["git", *args], cwd=tmp_path, env={**env, **dated}, check=True, capture_output=True)

    git("init", "-q", "-b", "main")
    first, second = tmp_path / "first.csv", tmp_path / "second.csv"
    first.write_text("id,label\n")
    git("add", "first.csv")
    git("commit", "-q", "-m", "first", date="2026-10-01T10:00:00+00:00")
    first.write_text("id,label\n0,square\n")
    second.write_text("id,label\n")
    git("add", ".")
    git("commit", "-q", "-m", "second", date="2026-10-05T12:30:00+02:00")
    untracked = tmp_path / "untracked.csv"
    untracked.write_text("id,label\n")
    os.utime(untracked, (1_700_000_000, 1_700_000_000))

    assert ev.submission_time(first).isoformat() == "2026-10-05T10:30:00+00:00"
    assert ev.submission_time(second).isoformat() == "2026-10-05T10:30:00+00:00"
    assert ev.submission_time(untracked).timestamp() == 1_700_000_000


def test_each_page_speaks_its_own_language(ev, tmp_path, truth_file, labels, staging_site):
    truth = ev.load_ground_truth(truth_file)
    rows = list(labels.items())
    rows[0] = (rows[0][0], "circle")
    results = ev.rank(
        [
            ev.score_submission(write_csv(tmp_path / "ada.csv", labels.items()), truth),
            ev.score_submission(write_csv(tmp_path / "bad.csv", rows), truth),
            ev.score_submission(write_csv(tmp_path / "semi.csv", [], header="id;label"), truth),
        ]
    )
    german = ev.render_page(results, len(truth), staging_site, "de")
    english = ev.render_page(results, len(truth), staging_site, "en")

    assert '<html lang="de">' in german and '<html lang="en">' in english
    assert ">1,0000<" in german and ">1.0000<" not in german
    assert ">1.0000<" in english and ">1,0000<" not in english
    assert "1 ungültige oder leere Label(s)" in german and "Spalte(n) fehlen: id, label" in german
    assert "1 invalid/empty label(s)" in english and "missing column(s): id, label" in english
    assert "invalid/empty" not in german and "ungültige" not in english
    # The course keeps its German name, and the English page says which language that is.
    assert '<span lang="de">Einführung in Deep Learning' in english
    assert '<span lang="de">' not in german
    # leaderboard.json and the console stay English whatever the page says.
    assert results[1].errors == ["1 invalid/empty label(s)"]

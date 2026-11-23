"""Scoring, ranking and rendering of geomforms1/evaluate.py."""

from __future__ import annotations

import random
import re
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest
from conftest import ROOT, turned, write_csv
from contest import Result
from sitelib import Problem, Site


def oracle(truth: dict[int, int], pred: dict[int, int]) -> tuple[float, float]:
    """Accuracy and macro F1 from the definitions, with no code shared with scikit-learn."""
    n = len(truth)
    accuracy = sum(pred[i] == truth[i] for i in truth) / n
    f1s = []
    for cls in (0, 1):
        tp = sum(pred[i] == cls and truth[i] == cls for i in truth)
        fp = sum(pred[i] == cls and truth[i] != cls for i in truth)
        fn = sum(pred[i] != cls and truth[i] == cls for i in truth)
        f1s.append(2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0.0)
    return accuracy, sum(f1s) / 2


@pytest.mark.parametrize("seed", range(12))
def test_scores_match_the_oracle(
    ev: ModuleType,
    tmp_path: Path,
    truth_file: Path,
    labels: dict[int, int],
    seed: Any,
) -> None:
    rng = random.Random(seed)
    # From "always the same class" to "nearly perfect", so the never-predicted-class branch is in.
    p_one = rng.choice([0.0, 0.1, 0.5, 0.9, 1.0])
    flip = rng.random() < 0.5
    pred = {}
    for i, label in labels.items():
        guess = 1 if rng.random() < p_one else 0
        pred[i] = label if (flip and rng.random() < 0.8) else guess
    rows = list(pred.items())
    rng.shuffle(rows)  # row order must not matter
    res = ev.score_submission(
        write_csv(tmp_path / "s.csv", rows), ev.load_ground_truth(truth_file)
    )
    assert res.valid, res.errors
    accuracy, macro_f1 = oracle(labels, pred)
    assert res.score == pytest.approx(accuracy, abs=1e-12)
    assert res.score2 == pytest.approx(macro_f1, abs=1e-12)
    # A second oracle that nobody here wrote. The evaluator itself counts without scikit-learn,
    # because the scorer on the server has only polars and numpy.
    metrics = pytest.importorskip("sklearn.metrics")
    order = list(labels)
    truth, said = [labels[i] for i in order], [pred[i] for i in order]
    assert res.score == pytest.approx(
        metrics.accuracy_score(truth, said), abs=1e-12
    )
    wanted = metrics.f1_score(
        truth, said, average="macro", labels=[0, 1], zero_division=0
    )
    assert res.score2 == pytest.approx(wanted, abs=1e-12)
    # Scored from the bytes it gives the same result as from the file.
    from_bytes = ev.score_bytes(
        (tmp_path / "s.csv").read_bytes(),
        ev.load_ground_truth(truth_file),
        "x",
        "2026-01-01",
    )
    assert (from_bytes.score, from_bytes.score2, from_bytes.valid) == (
        res.score,
        res.score2,
        True,
    )


@pytest.mark.parametrize(
    "source",
    ["geomforms1/evaluate.py", "tools/contest.py", "tools/challenge.py"],
)
def test_the_evaluator_does_not_load_scikit_learn(source: str) -> None:
    """The scorer on the server runs with polars and numpy alone; a later import at the top of evaluate.py,
    of the scoring every competition shares (tools/contest.py) or of a kind would break it there and
    nowhere else (tests/test_deploy.py runs it so)."""
    import ast

    tree = ast.parse((ROOT / source).read_text(encoding="utf-8"))
    names = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    names |= {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
    }
    assert not any(name.split(".")[0] in ("sklearn", "scipy") for name in names)


def test_perfect_and_inverted(
    ev: ModuleType, tmp_path: Path, truth_file: Path, labels: dict[int, int]
) -> None:
    truth = ev.load_ground_truth(truth_file)
    perfect = ev.score_submission(
        write_csv(tmp_path / "p.csv", labels.items()), truth
    )
    inverted = ev.score_submission(
        write_csv(tmp_path / "i.csv", ((i, 1 - x) for i, x in labels.items())),
        truth,
    )
    assert (perfect.score, perfect.score2) == (1.0, 1.0)
    assert (inverted.score, inverted.score2) == (0.0, 0.0)


def test_line_ends_and_order_are_free(
    ev: ModuleType, tmp_path: Path, truth_file: Path, labels: dict[int, int]
) -> None:
    """The two things the contract leaves open: LF or CRLF, and the order of the lines."""
    truth = ev.load_ground_truth(truth_file)
    rows = list(labels.items())
    random.Random(3).shuffle(rows)
    path = tmp_path / "n.csv"
    path.write_bytes(
        ("index,class\r\n" + "".join(f"{i},{x}\r\n" for i, x in rows))
        .encode("utf-8")
        .removesuffix(b"\r\n")
    )
    res = ev.score_submission(path, truth)
    assert res.valid, res.errors
    assert res.score == 1.0


def body(labels: dict[int, int]) -> str:
    return "index,class\n" + "".join(f"{i},{x}\n" for i, x in labels.items())


@pytest.mark.parametrize(
    ("name", "spoil", "expected"),
    [
        # Each of these was a valid submission before 2026-11-18.
        (
            "class_words",
            lambda t: t.replace(",0\n", ",triangle\n").replace(
                ",1\n", ",square\n"
            ),
            "err.class",
        ),
        (
            "old_header",
            lambda t: t.replace("index,class", "id,label", 1),
            "err.header",
        ),
        (
            "upper_case_header",
            lambda t: t.replace("index,class", "Index,Class", 1),
            "err.header",
        ),
        ("byte_order_mark", lambda t: "\ufeff" + t, "err.bom"),
        ("spaces", lambda t: t.replace("\n7,", "\n 7 , ", 1), "err.line"),
        ("quotes", lambda t: t.replace("\n7,", '\n"7",', 1), "err.line"),
        (
            "further_column",
            lambda t: t.replace("\n7,", "\n7,7,", 1),
            "err.line",
        ),
        ("blank_line_at_the_end", lambda t: t + "\n", "err.rows"),
        (
            "float_class",
            lambda t: t.replace("\n7,0\n", "\n7,0.0\n").replace(
                "\n7,1\n", "\n7,1.0\n"
            ),
            "err.class",
        ),
        ("leading_zero", lambda t: t.replace("\n7,", "\n07,", 1), "err.line"),
    ],
)
def test_nothing_is_corrected_silently(
    ev: ModuleType,
    tmp_path: Path,
    truth_file: Path,
    labels: dict[int, int],
    name: Any,
    spoil: Any,
    expected: Any,
) -> None:
    path = tmp_path / f"{name}.csv"
    path.write_bytes(spoil(body(labels)).encode("utf-8"))
    res = ev.score_submission(path, ev.load_ground_truth(truth_file))
    assert not res.valid and expected in [p.key for p in res.problems], (
        res.errors
    )
    assert res.score is None and res.score2 is None


@pytest.mark.parametrize(
    ("name", "content", "expected"),
    [
        (
            "no_header",
            "0,0\n1,1\n",
            "the first line is not exactly index,class",
        ),
        (
            "semicolon",
            "index;class\n0;0\n",
            "the first line is not exactly index,class",
        ),
        ("empty", "", "the file is empty"),
        ("latin1", b"index,class\n0,\xe4\n", "the file is not UTF-8"),
        (
            "utf16",
            "index,class\n0,0\n".encode("utf-16"),
            "the file is not UTF-8",
        ),
    ],
)
def test_unreadable_files_are_rejected(
    ev: ModuleType,
    tmp_path: Path,
    truth_file: Path,
    name: Any,
    content: Any,
    expected: Any,
) -> None:
    path = tmp_path / f"{name}.csv"
    path.write_bytes(
        content if isinstance(content, bytes) else content.encode("utf-8")
    )
    res = ev.score_submission(path, ev.load_ground_truth(truth_file))
    assert not res.valid
    assert expected in "; ".join(res.errors)
    assert res.score is None and res.rank is None


def test_row_problems_are_counted(
    ev: ModuleType, tmp_path: Path, truth_file: Path, labels: dict[int, int]
) -> None:
    rows: list[tuple[object, object]] = list(labels.items())
    rows[0] = (
        rows[1][0],
        rows[0][1],
    )  # one index twice, so another one is missing
    rows[2] = (9999, 1)  # no such test case, and its own index is missing
    rows[3] = (rows[3][0], "circle")
    rows[4] = (rows[4][0], "1.0")
    rows[5] = (rows[5][0], "")
    res = ev.score_submission(
        write_csv(tmp_path / "bad.csv", rows), ev.load_ground_truth(truth_file)
    )
    assert res.errors == [
        "3 line(s) with a class that is not a whole number from 0 to 1 (first: line 5)",
        f"1 line(s) with an index outside 0 to {len(labels) - 1} (first: line 4)",
        "1 line(s) repeat an index (first: line 3)",
        "2 indices missing (the smallest: 0)",
    ]


def test_the_labels_are_a_file_under_the_contract_too(
    ev: ModuleType, tmp_path: Path, truth_file: Path, labels: dict[int, int]
) -> None:
    """The hidden labels are the submission that is right everywhere. A file in the format of
    before, or one row short, ends the program with the file's name and no label."""
    assert ev.load_ground_truth(truth_file).tolist() == list(labels.values())
    old = tmp_path / "old.csv"
    old.write_text(
        "id,label\n"
        + "".join(
            f"{i},{('triangle', 'square')[x]}\n" for i, x in labels.items()
        )
    )
    with pytest.raises(
        SystemExit,
        match=r"(?s)old\.csv is no file under the contract .*--redraw DIR, then --install DIR",
    ):
        ev.load_ground_truth(old)
    short = tmp_path / "short.csv"
    short.write_text(body(dict(list(labels.items())[:-1])))
    with pytest.raises(
        SystemExit, match="short.csv is no file under the contract"
    ) as refused:
        ev.load_ground_truth(short)
    assert "instead of exactly" in str(refused.value) and "triangle" not in str(
        refused.value
    )


def test_a_score_table_of_another_contract_is_not_read(
    ev: ModuleType, tmp_path: Path
) -> None:
    """A row that was valid when the classes were words is not valid now: such a table has to be
    scored again, it is not shown."""
    import json

    table = tmp_path / "scores.json"
    rows = ev.CONTRACT.rows
    table.write_text(
        json.dumps({"competition": "geomforms1", "n_test": rows, "scored": []}),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="Score again"):
        ev.load_scores(table, rows)
    current = {
        "competition": "geomforms1",
        "n_test": rows,
        "contract": ev.CONTRACT.as_json(),
        "scored": [],
    }
    # Nor one from before the leaderboard showed half of the test set: its rows lack those numbers.
    table.write_text(json.dumps(current), encoding="utf-8")
    with pytest.raises(SystemExit, match="Score again"):
        ev.load_scores(table, rows)
    table.write_text(
        json.dumps(current | {"shown": rows // 2}), encoding="utf-8"
    )
    assert ev.load_scores(table, rows) == []


# ------------------------------------------------- the shown half (DEVELOPMENT_PLAN.md §30)


def test_the_shown_half_is_exactly_half_and_follows_from_the_labels_alone(
    ev: ModuleType, labels: dict[int, int]
) -> None:
    """Which test cases the leaderboard counts on is not written down anywhere: the labels give
    it, the same wherever they are scored. Other labels give another half."""
    truth = np.array(list(labels.values()))
    half = ev.shown_half(truth)
    assert len(half) == len(truth) and int(half.sum()) == len(truth) // 2
    other = list(labels.values())
    other[0] = 1 - other[0]
    assert ev.shown_half(np.array(other)).tolist() != half.tolist()
    # Not the first half, not every second case: nothing one could guess from the index.
    assert half.tolist() != [i < len(truth) // 2 for i in range(len(truth))]
    assert half.tolist() != [i % 2 == 0 for i in range(len(truth))]


def test_the_shown_half_is_the_one_of_before_the_labels_came_as_arrays(
    ev: ModuleType, labels: dict[int, int]
) -> None:
    """Until §47 the labels came as a polars series, and the half was hashed from its values as
    Python prints them. A run scored then keeps its half: a class and a float32 value are spelt
    as they were, so no number on a page moves and no hidden case comes into view."""
    import hashlib

    import polars as pl

    def before(series: pl.Series) -> list[bool]:
        secret = hashlib.sha256(
            ",".join(str(label) for label in series.to_list()).encode("ascii")
        ).digest()
        by_hash = sorted(
            range(len(series)),
            key=lambda index: hashlib.sha256(
                secret + str(index).encode("ascii")
            ).digest(),
        )
        chosen = set(by_hash[: len(series) // 2])
        return [index in chosen for index in range(len(series))]

    classes = list(labels.values())
    assert ev.shown_half(np.array(classes)).tolist() == before(
        pl.Series(classes)
    )
    rng = np.random.default_rng(47)
    values = (
        rng.uniform(60, 220, 501) * rng.choice([1, -1e-3, 1e5], 501)
    ).astype(np.float32)
    assert ev.shown_half(values).tolist() == before(
        pl.Series(values.tolist(), dtype=pl.Float32)
    )


def test_the_shown_numbers_are_those_of_the_half_and_the_rank_follows_the_whole(
    ev: ModuleType, labels: dict[int, int], truth_file: Path
) -> None:
    """The owner's answer to label probing (2026-11-18): the leaderboard prints accuracy on half
    of the test set and ranks by accuracy on all of it. Here one submission is flawless on the
    shown half and worse overall than another that shows its mistakes."""
    from sklearn.metrics import accuracy_score, f1_score

    truth = ev.load_ground_truth(truth_file)
    half = ev.shown_half(truth).tolist()
    shows_none = ev.score_bytes(
        turned(labels, hidden=400), truth, "Hidden", "2026-11-18T10:00:00+00:00"
    )
    shows_all = ev.score_bytes(
        turned(labels, seen=100), truth, "Seen", "2026-11-18T11:00:00+00:00"
    )
    assert (shows_none.shown_score, shows_none.score) == (1.0, 0.9)
    assert (shows_all.shown_score, shows_all.score) == (0.95, 0.975)
    ranked = ev.rank([shows_none, shows_all])
    assert [(r.participant, r.rank) for r in ranked] == [
        ("Seen", 1),
        ("Hidden", 2),
    ]
    # The public row carries the numbers of the half, and the oracle agrees with both counts.
    assert [ev.as_json(r)["accuracy"] for r in ranked] == [0.95, 1.0]
    predicted = ev.CONTRACT.values(turned(labels, seen=100, hidden=30)).tolist()
    mixed = ev.score_bytes(
        turned(labels, seen=100, hidden=30),
        truth,
        "Mixed",
        "2026-11-18T12:00:00+00:00",
    )
    seen_truth = [
        t for t, mask in zip(truth.tolist(), half, strict=True) if mask
    ]
    seen_pred = [p for p, mask in zip(predicted, half, strict=True) if mask]
    assert mixed.shown_score == pytest.approx(
        accuracy_score(seen_truth, seen_pred)
    )
    assert mixed.shown_score2 == pytest.approx(
        f1_score(seen_truth, seen_pred, average="macro")
    )
    assert mixed.score == pytest.approx(
        accuracy_score(truth.tolist(), predicted)
    )


def test_a_label_of_the_other_half_moves_no_number_on_the_page(
    ev: ModuleType, labels: dict[int, int], truth_file: Path, staging_site: Site
) -> None:
    """What probing needs is a number that moves when one answer changes. Changing answers to
    cases outside the shown half moves nothing a page or leaderboard.json prints: the same row,
    the same page, to the byte. (The rank can still move, against other teams.)"""
    truth = ev.load_ground_truth(truth_file)
    pages = []
    for hidden in (0, 1, 37):
        result = ev.score_bytes(
            turned(labels, seen=20, hidden=hidden),
            truth,
            "Team",
            "2026-11-18T10:00:00+00:00",
        )
        files = ev.board_files(ev.rank([result]), len(truth), staging_site)
        pages.append(files)
        assert result.score == 1 - (20 + hidden) / len(truth)
    assert pages[0] == pages[1] == pages[2]
    page = pages[0]["index.html"].decode("utf-8")
    assert (
        "0,9900" in page and str(len(truth) // 2) in page
    )  # 20 of 2 000 shown cases are wrong


def test_ranking_shares_ranks_and_orders_ties_by_time(ev: ModuleType) -> None:
    def result(
        name: Any, accuracy: Any, f1: Any, time: Any, problems: Any = ()
    ) -> Any:
        return Result(
            name, f"{name}.csv", time, accuracy, f1, problems=list(problems)
        )

    ranked = ev.rank(
        [
            result("late", 0.9, 0.9, "2026-11-03T00:00:00+00:00"),
            result(
                "broken",
                None,
                None,
                "2026-11-01T00:00:00+00:00",
                [Problem("err.empty")],
            ),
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


def test_file_names_are_escaped_in_the_page(
    ev: ModuleType,
    tmp_path: Path,
    truth_file: Path,
    labels: dict[int, int],
    staging_site: Site,
) -> None:
    truth = ev.load_ground_truth(truth_file)
    good = ev.score_submission(
        write_csv(tmp_path / f"{HOSTILE}.csv", labels.items()), truth
    )
    bad = ev.score_submission(
        write_csv(tmp_path / f"x{HOSTILE}.csv", [("0", "circle")]), truth
    )
    assert good.valid and not bad.valid
    ranked = ev.rank([good, bad])
    for lang in ev.COMPETITION.languages:
        html = ev.render_page(ranked, len(truth), staging_site, lang)
        # The page has no script, and its only pictures are the preview sheets: any other such
        # tag would be the file name's.
        assert "<script" not in html and "onerror=alert(1)>" not in html, lang
        assert all(
            tag.startswith('<img src="/geomforms1/data/preview-')
            for tag in re.findall(r"<img\b[^>]*>", html)
        ), lang
        assert (
            html.count(
                "&lt;img src=x onerror=alert(1)&gt;&amp;&quot;&#x27;&lt;script&gt;"
            )
            == 2
        ), lang


def test_the_sample_must_be_a_valid_submission(
    ev: ModuleType, tmp_path: Path, labels: dict[int, int]
) -> None:
    ids = list(labels)
    ev.check_public_sample(
        write_csv(tmp_path / "ok.csv", ((i, 0) for i in ids))
    )
    with pytest.raises(SystemExit, match="no valid submission"):
        ev.check_public_sample(
            write_csv(tmp_path / "short.csv", ((i, 0) for i in ids[1:]))
        )
    with pytest.raises(SystemExit, match="no valid submission"):
        ev.check_public_sample(
            write_csv(tmp_path / "dup.csv", ((i, 0) for i in [*ids, ids[0]]))
        )
    with pytest.raises(SystemExit, match="no valid submission"):
        ev.check_public_sample(
            write_csv(
                tmp_path / "words.csv",
                ((i, "triangle") for i in ids),
                header="id,label",
            )
        )


def test_sample_must_not_carry_the_answers(
    ev: ModuleType, tmp_path: Path, labels: dict[int, int]
) -> None:
    with pytest.raises(SystemExit, match="one constant"):
        ev.check_public_sample(write_csv(tmp_path / "leak.csv", labels.items()))


def test_submission_time_is_the_last_commit_not_the_mtime(
    ev: ModuleType, tmp_path: Path
) -> None:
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

    def git(*args: Any, date: Any = None) -> None:
        dated = (
            {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
            if date
            else {}
        )
        subprocess.run(
            ["git", *args],
            cwd=tmp_path,
            env={**env, **dated},
            check=True,
            capture_output=True,
        )

    git("init", "-q", "-b", "main")
    first, second = tmp_path / "first.csv", tmp_path / "second.csv"
    first.write_text("index,class\n")
    git("add", "first.csv")
    git("commit", "-q", "-m", "first", date="2026-10-01T10:00:00+00:00")
    first.write_text("index,class\n0,1\n")
    second.write_text("index,class\n")
    git("add", ".")
    git("commit", "-q", "-m", "second", date="2026-10-05T12:30:00+02:00")
    untracked = tmp_path / "untracked.csv"
    untracked.write_text("index,class\n")
    os.utime(untracked, (1_700_000_000, 1_700_000_000))

    assert ev.submission_time(first).isoformat() == "2026-10-05T10:30:00+00:00"
    assert ev.submission_time(second).isoformat() == "2026-10-05T10:30:00+00:00"
    assert ev.submission_time(untracked).timestamp() == 1_700_000_000


def test_each_page_speaks_its_own_language(
    ev: ModuleType,
    tmp_path: Path,
    truth_file: Path,
    labels: dict[int, int],
    staging_site: Site,
) -> None:
    truth = ev.load_ground_truth(truth_file)
    rows: list[tuple[int, object]] = list(labels.items())
    rows[0] = (rows[0][0], "circle")
    results = ev.rank(
        [
            ev.score_submission(
                write_csv(tmp_path / "ada.csv", labels.items()), truth
            ),
            ev.score_submission(write_csv(tmp_path / "bad.csv", rows), truth),
            ev.score_submission(
                write_csv(tmp_path / "semi.csv", [], header="index;class"),
                truth,
            ),
        ]
    )
    german = ev.render_page(results, len(truth), staging_site, "de")
    english = ev.render_page(results, len(truth), staging_site, "en")

    assert '<html lang="de">' in german and '<html lang="en">' in english
    assert ">1,0000<" in german and ">1.0000<" not in german
    assert ">1.0000<" in english and ">1,0000<" not in english
    assert (
        "1 Zeile(n) mit einer Klasse" in german
        and "die erste Zeile ist nicht genau index,class" in german
    )
    assert (
        "1 line(s) with a class" in english
        and "the first line is not exactly index,class" in english
    )
    assert "line(s)" not in german and "Zeile(n)" not in english
    # The course keeps its German name, and the English page says which language that is.
    assert '<span lang="de">Einführung in Deep Learning' in english
    assert '<span lang="de">' not in german
    # leaderboard.json and the console stay English whatever the page says.
    assert results[1].errors == [
        "1 line(s) with a class that is not a whole number from 0 to 1 (first: line 2)"
    ]

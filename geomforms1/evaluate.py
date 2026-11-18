#!/usr/bin/env python3
"""Evaluate all submissions for the *geomforms1* competition and render the leaderboard.

Usage
-----
    python geomforms1/evaluate.py [--ground-truth PATH] [--submissions DIR] [--out DIR]

The ground-truth path can also be set via the environment variable ``GROUND_TRUTH_PATH``.
The hidden labels are git-ignored and never part of the built site.

Two sources feed the leaderboard (DEVELOPMENT_PLAN.md §19): the score table that
``tools/moderate.py`` writes from the submissions repository (``data/scores.json``), and, as the
fallback by hand, flat files ``submissions/<name>.csv`` scored right here. A team appears once,
with its best submission.

Outputs (in ``dist/geomforms1/`` by default)
--------------------------------------------
* ``index.html``                   – leaderboard page in the competition's first language
* ``<lang>/index.html``            – the same page in every further language
* ``check/index.html``             – the check page, once per language (DEVELOPMENT_PLAN.md §18)
* ``submit/index.html``            – the submit form, once per language (§19)
* ``leaderboard.json``             – the same results in machine-readable form
* ``data/sample_submission.csv``   – the public format example

The whole site (stylesheet, landing page, legal pages) is assembled by ``tools/build.py``,
which calls :func:`build` here. The output is deterministic (no "built at" timestamp), so a
rebuild only changes the tree when the results actually change.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import io
import json
import os
import subprocess
import sys
import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))

from sitelib import (  # noqa: E402
    ROOT,
    Competition,
    Problem,
    Site,
    check_page,
    check_paths,
    competition_paths,
    esc,
    fmt_number,
    home_path,
    in_language,
    load_site,
    mark,
    options,
    page,
    submit_page,
    submit_paths,
    t,
)

COMPETITION: Competition = {
    "slug": "geomforms1",
    # The languages of this competition's page. The first sits at /geomforms1/, every further
    # one at /geomforms1/<lang>/. A single language is fine. title, summary and TEXT need an
    # entry for each language named here; tests/test_i18n.py checks that.
    "languages": ("de", "en"),
    "title": {"de": "Dreiecke gegen Quadrate", "en": "Triangles vs. Squares"},
    "summary": {
        "de": "Binäre Bildklassifikation. Metrik: Accuracy.",
        "en": "Binary image classification. Metric: accuracy.",
    },
    # The course's own name. It stays German on every page and is marked as such.
    "course": "Einführung in Deep Learning – HHU Düsseldorf",
    "course_lang": "de",
    # The public pictures, as a path below this directory: training pictures with their labels and
    # the test pictures without. The build ships the file and the page offers it; None would make
    # the page say that there is none yet. Drawn by tools/make_data.py (DEVELOPMENT_PLAN.md §21).
    "training": "data/geomforms1.npz",
}

# The task and the file format, per language. Trusted HTML; {n_test} and {n_train} are filled in. How to get
# the data and how to submit is not said here: that is the same for every competition and comes
# from sitelib.options(). The shared words of the leaderboard (headings, columns, problems) live
# in sitelib.STRINGS.
TEXT = {
    "de": """<h2>Aufgabe</h2>
<p>Ordne jedes der {n_test} Testbilder einer der beiden Klassen
<code>triangle</code> oder <code>square</code> zu. Gewertet wird nach <strong>Accuracy</strong>;
bei Gleichstand entscheidet Macro-F1, danach die frühere Abgabe.</p>

<h2>Die Bilder</h2>
<p>Jedes Bild zeigt ein Dreieck oder ein Quadrat, 32&nbsp;×&nbsp;32 Pixel in Graustufen. Im Bild liegen
außerdem mehrere Kreise, manche hinter der Form und manche davor, und der Kontrast ist von Bild zu
Bild verschieden stark verringert. Manche Formen sind fast ganz verdeckt: Alles richtig zu haben
ist praktisch ausgeschlossen.</p>
<p>Die Datei <code>geomforms1.npz</code> enthält {n_train} Trainingsbilder mit Labels und die
{n_test} Testbilder ohne Labels, alle als <code>uint8</code> von 0 bis 255. Mit NumPy:</p>
<pre>import numpy as np

data = np.load("geomforms1.npz")
x_train = data["x_train"]
y_train = data["y_train"]
x_test = data["x_test"]</pre>
<p>In <code>y_train</code> steht 0 für <code>triangle</code> und 1 für <code>square</code>. Die Zeile
<code>i</code> von <code>x_test</code> ist das Testbild mit der <code>id</code>&nbsp;<code>i</code>.</p>

<h2>Format der Abgabe</h2>
<p>Eine CSV-Datei mit den Spalten <code>id</code> und <code>label</code>, eine Zeile je Testbild:</p>
<pre>id,label
0,triangle
1,square
…</pre>
<p>Die Labels schreibst du als <code>triangle</code>/<code>square</code> oder als <code>0</code>/<code>1</code>
(0&nbsp;=&nbsp;triangle, 1&nbsp;=&nbsp;square). Mit polars:
<code>df.write_csv("submission.csv")</code>.</p>""",
    "en": """<h2>Task</h2>
<p>Classify each of the {n_test} test images as
<code>triangle</code> or <code>square</code>. Submissions are ranked by
<strong>accuracy</strong>; ties are broken by macro F1 and then by submission time.</p>

<h2>The images</h2>
<p>Each image shows a triangle or a square, 32&nbsp;×&nbsp;32 pixels in grey. There are several
circles in it as well, some behind the shape and some in front of it, and the contrast is reduced
by a different amount from image to image. Some shapes are almost entirely covered: getting
everything right is practically out of reach.</p>
<p>The file <code>geomforms1.npz</code> holds {n_train} training images with labels and the
{n_test} test images without labels, all as <code>uint8</code> from 0 to 255. With NumPy:</p>
<pre>import numpy as np

data = np.load("geomforms1.npz")
x_train = data["x_train"]
y_train = data["y_train"]
x_test = data["x_test"]</pre>
<p>In <code>y_train</code>, 0 stands for <code>triangle</code> and 1 for <code>square</code>. Row
<code>i</code> of <code>x_test</code> is the test image with the <code>id</code>&nbsp;<code>i</code>.</p>

<h2>Format of a submission</h2>
<p>A CSV file with the columns <code>id</code> and <code>label</code>, one row per test image:</p>
<pre>id,label
0,triangle
1,square
…</pre>
<p>Labels may be written as <code>triangle</code>/<code>square</code> or <code>0</code>/<code>1</code>
(0&nbsp;=&nbsp;triangle, 1&nbsp;=&nbsp;square). With polars:
<code>df.write_csv("submission.csv")</code>.</p>""",
}

# Canonical classes; numeric aliases are accepted (0 = triangle, 1 = square).
CLASSES = ("triangle", "square")
ALIASES = {"0": "triangle", "1": "square"}

SAMPLE = HERE / "data" / "sample_submission.csv"
# What the published file of pictures holds, and nothing else.
DATA_ARRAYS = ("x_train", "y_train", "x_test")
# Written by tools/moderate.py, read by build(): one row per scored submission of a team.
SCORES = HERE / "data" / "scores.json"


@dataclass
class Result:
    participant: str
    file: str
    submitted: str  # ISO 8601, UTC
    accuracy: float | None = None
    macro_f1: float | None = None
    rank: int | None = None
    problems: list[Problem] = field(default_factory=list)
    # What makes two results the same team: the normalised team name, or the file's own name.
    team: str = ""
    # Only for rows of the score table: the submission's id and its commit in the submissions repository.
    submission: str = ""
    commit: str = ""
    size: int = 0

    def __post_init__(self) -> None:
        self.team = self.team or self.participant

    @property
    def valid(self) -> bool:
        return not self.problems

    @property
    def scores(self) -> tuple[float, float]:
        """(accuracy, macro F1) of a scored submission. A rejected one has none, and asking it
        raises ValueError: whoever ranks or shows scores has sorted those out first."""
        if self.accuracy is None or self.macro_f1 is None:
            raise ValueError("a submission that was not scored has no scores")
        return self.accuracy, self.macro_f1

    @property
    def order(self) -> tuple[float, float, str]:
        """The sort key of the ranking: accuracy ↓, macro F1 ↓, the earlier submission first."""
        accuracy, macro_f1 = self.scores
        return -accuracy, -macro_f1, self.submitted

    @property
    def errors(self) -> list[str]:
        """The problems in English, for the console and leaderboard.json."""
        return [p.text("en") for p in self.problems]

    def as_json(self) -> dict:
        return {
            "participant": self.participant,
            "file": self.file,
            "submitted": self.submitted,
            "accuracy": self.accuracy,
            "macro_f1": self.macro_f1,
            "rank": self.rank,
            "errors": self.errors,
            "valid": self.valid,
        }


# --------------------------------------------------------------------------- IO


# The class of each test picture by its id, in the order of the file it was read from.
Labels = dict[str, str]
# Where a CSV comes from: a file, or the bytes a reader has already checked.
Source = Path | BinaryIO
# One caller reads at a time. polars starts a further thread for every caller that reads at the
# same moment (measured: 32 callers, up to 31 threads more), and a process on the server may
# only have so many tasks (DEVELOPMENT_PLAN.md §24.10). Reading a submission takes two
# milliseconds, so nobody waits long.
READING = threading.Lock()


def read_label_csv(source: Source) -> pl.DataFrame:
    """Read a CSV as it stands: every field a string, nothing guessed.

    The column names come back stripped and in lower case. Rows without any content are left
    out: a blank line, also at the end of the file, is not a row. (polars reads a blank line as
    a row of empty fields, so a line of nothing but commas counts as blank too.)

    Raises whatever polars raises for a file that is no CSV, and ValueError for two columns of
    the same name.
    """
    with READING:
        frame = pl.read_csv(source, infer_schema=False, empty_string_is_null=False, encoding="utf8")
        names = [name.strip().lower() for name in frame.columns]
        if len(set(names)) != len(names):
            raise ValueError("two columns of the same name")
        frame = frame.rename(dict(zip(frame.columns, names, strict=True))).fill_null("")
        return frame.filter(pl.any_horizontal(pl.all().str.len_chars() > 0))


def normalized(frame: pl.DataFrame) -> pl.DataFrame:
    """The columns id and label as they are compared: the id stripped, the label stripped, in
    lower case, and a number turned into its class (ALIASES). Needs both columns."""
    return frame.with_columns(
        pl.col("id").str.strip_chars(),
        pl.col("label").str.strip_chars().str.to_lowercase().replace(ALIASES),
    )


def submission_time(path: Path) -> dt.datetime:
    """Time of the last git commit touching *path*; falls back to mtime.

    In a fresh checkout every file's mtime is the checkout time, so the
    commit timestamp is the only meaningful "submitted at" value.
    """
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%ct", "--", path.name],
            cwd=path.parent,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        if out:
            return dt.datetime.fromtimestamp(int(out), tz=dt.UTC)
    except (OSError, subprocess.CalledProcessError, ValueError):
        pass
    return dt.datetime.fromtimestamp(path.stat().st_mtime, tz=dt.UTC)


def default_ground_truth() -> Path:
    return Path(os.environ.get("GROUND_TRUTH_PATH", HERE / "data" / "ground_truth.csv"))


# --------------------------------------------------------------------- scoring


def load_ground_truth(path: Path) -> Labels:
    """The hidden labels: the class of each test picture, by id.

    Ends the program with a message if the file is missing, lacks a column, names an id twice or
    carries a label that is no class. The message names the file and never a label.
    """
    if not path.is_file():
        sys.exit(
            f"[evaluate] ground truth not found: {path}\n"
            "  Set GROUND_TRUTH_PATH or pass --ground-truth. In a checkout without the hidden labels:\n"
            "  uv run python tools/placeholder_data.py"
        )
    frame = read_label_csv(path)
    missing = {"id", "label"} - set(frame.columns)
    if missing:
        sys.exit(f"[evaluate] ground truth is missing columns: {sorted(missing)}")
    frame = normalized(frame)
    if frame["id"].n_unique() != frame.height:
        sys.exit("[evaluate] ground truth contains duplicate ids")
    bad = set(frame["label"].to_list()) - set(CLASSES)
    if bad:
        sys.exit(f"[evaluate] ground truth contains unknown labels: {sorted(bad)}")
    return dict(zip(frame["id"].to_list(), frame["label"].to_list(), strict=True))


def check_public_sample(sample_path: Path, truth: Mapping[str, str]) -> None:
    """The sample submission is published, and students validate their ids against it.

    Two gates, both about the one file that sits next to the hidden labels:
    * its ids must be exactly the test ids, or every correct submission fails the validator;
    * it must carry one constant label. A sample produced by copying the ground truth
      and forgetting to blank the labels would publish the answers.

    Ends the program with a message if either does not hold.
    """
    if not sample_path.is_file():
        sys.exit(f"[evaluate] sample submission not found: {sample_path}")
    sample = read_label_csv(sample_path)
    missing = {"id", "label"} - set(sample.columns)
    if missing:
        sys.exit(f"[evaluate] sample submission is missing columns: {sorted(missing)}")
    sample = normalized(sample)
    ids = sample["id"].to_list()
    if len(set(ids)) != len(ids) or set(ids) != set(truth):
        sys.exit(
            f"[evaluate] {sample_path.name}: ids differ from the ground truth "
            f"({len(set(ids) - set(truth))} unknown, {len(set(truth) - set(ids))} missing)"
        )
    labels = set(sample["label"].to_list())
    if len(labels) != 1 or not labels <= set(CLASSES):
        sys.exit(
            f"[evaluate] {sample_path.name} must carry one constant, valid label; found {sorted(labels)[:5]}.\n"
            "  It is public. Varying labels there could be the hidden answers."
        )


def check_public_data(path: Path, truth: Mapping[str, str]) -> int:
    """The file of pictures is published, and its test pictures are what a submission answers.

    Three gates, and the number of training pictures as the result:
    * it holds the three arrays and no fourth: one more could be the answers;
    * it has one test picture for each id, and the ids are the row numbers, or a submission cannot
      say which picture it means;
    * where a manifest lies next to it (tools/make_data.py), it is the file the manifest names.
      A seed is a recipe, the generated file is the truth.
    """
    if not path.is_file():
        sys.exit(f"[evaluate] the file of pictures is missing: {path}\n  uv run python tools/make_data.py --help")
    with np.load(path, allow_pickle=False) as archive:
        if tuple(sorted(archive.files)) != tuple(sorted(DATA_ARRAYS)):
            sys.exit(f"[evaluate] {path.name}: holds {sorted(archive.files)}, published are only {list(DATA_ARRAYS)}")
        n_train, n_labels, n_test = (archive[name].shape[0] for name in DATA_ARRAYS)
    if n_train != n_labels:
        sys.exit(f"[evaluate] {path.name}: {n_train} training pictures, {n_labels} labels")
    if set(truth) != {str(i) for i in range(n_test)}:
        sys.exit(
            f"[evaluate] {path.name}: {n_test} test pictures, but the ids of the ground truth are not "
            f"0 to {n_test - 1} ({len(truth)} of them)"
        )
    manifest = path.with_name("manifest.json")
    if manifest.is_file():
        named = json.loads(manifest.read_text(encoding="utf-8"))["files"].get(path.name, {}).get("sha256")
        if hashlib.sha256(path.read_bytes()).hexdigest() != named:
            sys.exit(f"[evaluate] {path.name} is not the file {manifest.name} names")
    return n_train


def sample_ids(sample_path: Path = SAMPLE) -> list[str]:
    """The test ids, from the public sample submission. They are no secret, so the service can
    check a file's shape without ever holding a label (DEVELOPMENT_PLAN.md §15.6.1)."""
    return read_label_csv(sample_path)["id"].str.strip_chars().to_list()


def check_submission(source: Source, ids: Iterable[str]) -> tuple[Labels | None, list[Problem]]:
    """Everything about a submission that needs no label: readable, the two columns, the ids, the
    label words. Returns the predictions (id -> class) of a file without problems, else None and
    what is wrong with it, all of it at once.

    This is the one definition of "valid" on the Python side. scored() uses it with the ground
    truth's ids, the service with the sample's; tests/test_parity.py holds it against the
    validator students run.
    """
    try:
        frame = read_label_csv(source)
    except Exception as exc:  # noqa: BLE001  (whatever a file that is no CSV can raise: its kind is the answer)
        return None, [Problem("err.parse", {"detail": type(exc).__name__})]

    missing = {"id", "label"} - set(frame.columns)
    if missing:
        return None, [Problem("err.columns", {"columns": ", ".join(sorted(missing))})]

    frame = normalized(frame)
    given = frame["id"].to_list()
    expected = set(ids)
    counts = {
        "err.duplicate": len(given) - len(set(given)),
        "err.missing": len(expected - set(given)),
        "err.unknown": len(set(given) - expected),
        "err.label": frame.select((~pl.col("label").is_in(CLASSES)).sum()).item(),
    }
    problems = [Problem(key, {"n": n}) for key, n in counts.items() if n]
    if problems:
        return None, problems
    return dict(zip(given, frame["label"].to_list(), strict=True)), []


def macro_f1(truth: Mapping[str, str], pred: Mapping[str, str]) -> float:
    """The mean of the two classes' F1, for predictions that name every id of *truth*.

    A class that is never predicted and never true scores 0, as scikit-learn's
    f1_score(average="macro", zero_division=0) does.
    """
    scores = []
    for cls in CLASSES:
        hit = sum(1 for i, label in truth.items() if label == cls and pred[i] == cls)
        said = sum(1 for label in pred.values() if label == cls)
        there = sum(1 for label in truth.values() if label == cls)
        scores.append(2 * hit / (said + there) if said + there else 0.0)
    return sum(scores) / len(scores)


def scored(res: Result, source: Source, truth: Mapping[str, str]) -> Result:
    """Fill *res* from a CSV against the hidden labels and return it.

    The two numbers are counted here, without scikit-learn: the scorer on the server
    (service/score.py) runs with polars and numpy alone (service/requirements.txt).
    scikit-learn stays an oracle the tests hold these counts against (tests/test_evaluate.py).
    """
    pred, res.problems = check_submission(source, truth)
    if pred is None:
        return res
    res.accuracy = sum(1 for i, label in truth.items() if pred[i] == label) / len(truth)
    res.macro_f1 = macro_f1(truth, pred)
    return res


def score_submission(path: Path, truth: Mapping[str, str], participant: str = "", submitted: str = "") -> Result:
    """Score one file. *participant* and *submitted* come from the submission's own record where
    there is one (tools/moderate.py); a flat file is named by its stem and timed by its commit."""
    res = Result(
        participant=participant or path.stem,
        file=path.name,
        submitted=submitted or submission_time(path).isoformat(timespec="seconds"),
    )
    return scored(res, path, truth)


def score_bytes(data: bytes, truth: Mapping[str, str], participant: str, submitted: str) -> Result:
    """Score a submission's CSV as it was read: from its bytes, never from a path a second time
    (the reader of the clone has checked the bytes, not what a path leads to later)."""
    return scored(Result(participant=participant, file="submission.csv", submitted=submitted), io.BytesIO(data), truth)


def rank(results: list[Result]) -> list[Result]:
    """Sort valid results (accuracy ↓, F1 ↓, earlier submission first).

    Ranks use standard competition ranking ("1224"): equal scores share a rank.
    Invalid submissions are appended unranked.
    """
    valid = sorted((r for r in results if r.valid), key=lambda r: r.order)
    prev, prev_rank = None, 0
    for i, r in enumerate(valid, start=1):
        key = tuple(round(score, 12) for score in r.scores)
        r.rank = prev_rank if key == prev else i
        prev, prev_rank = key, r.rank
    invalid = sorted((r for r in results if not r.valid), key=lambda r: r.participant)
    return valid + invalid


def for_the_board(results: list[Result]) -> list[Result]:
    """What a team shows on the page: its best valid submission, and its newest one if that one
    was rejected, so the reason stays readable (DEVELOPMENT_PLAN.md §4.9). A flat file is a team
    of its own, so nothing changes for the way by hand."""
    teams: dict[str, list[Result]] = {}
    for r in results:
        teams.setdefault(r.team, []).append(r)
    shown = []
    for group in teams.values():
        valid = [r for r in group if r.valid]
        if valid:
            shown.append(min(valid, key=lambda r: r.order))
        newest = max(group, key=lambda r: r.submitted)
        if not newest.valid:
            shown.append(newest)
    return shown


def load_scores(path: Path, n_test: int) -> list[Result]:
    """The rows of the score table as results. The table was scored elsewhere, so the one thing
    checked here is that it was scored against a test set of the same size."""
    if not path.is_file():
        return []
    table = json.loads(path.read_text(encoding="utf-8"))
    if table.get("competition") != COMPETITION["slug"] or table.get("n_test") != n_test:
        sys.exit(
            f"[evaluate] {path.name} belongs to {table.get('competition')!r} with {table.get('n_test')} test ids, "
            f"this is {COMPETITION['slug']!r} with {n_test}.\n  Score again: uv run python tools/moderate.py"
        )
    return [
        Result(
            participant=row["team"],
            file="submission.csv",
            submitted=row["submitted"],
            accuracy=row["accuracy"],
            macro_f1=row["macro_f1"],
            problems=[Problem(p["key"], p["params"]) for p in row["problems"]],
            team=row["key"],
            submission=row["id"],
            commit=row["commit"],
            size=row["bytes"],
        )
        for row in table["scored"]
    ]


# ------------------------------------------------------------------------ HTML


def fmt_time(iso: str, lang: str = "en") -> str:
    moment = dt.datetime.fromisoformat(iso).astimezone(dt.UTC)
    return moment.strftime(t(lang, "time"))


def render_page(results: list[Result], n_test: int, site: Site, lang: str, n_train: int = 0) -> str:
    valid = [r for r in results if r.valid]
    invalid = [r for r in results if not r.valid]
    c = COMPETITION
    paths = competition_paths(c["slug"], c["languages"])

    def th(key: str, css: str = "") -> str:
        return f"<th{f' class="{css}"' if css else ''}>{esc(t(lang, key))}</th>"

    if valid:
        rows = "\n".join(
            f"<tr{' class="top1"' if r.rank == 1 else ''}>"
            f'<td class="rank">{r.rank}</td>'
            f'<td class="name">{esc(r.participant)}</td>'
            f'<td class="num">{fmt_number(lang, r.scores[0])}</td>'
            f'<td class="num">{fmt_number(lang, r.scores[1])}</td>'
            f'<td class="when"><time datetime="{esc(r.submitted)}">{esc(fmt_time(r.submitted, lang))}</time></td>'
            "</tr>"
            for r in valid
        )
        head = "<th>#</th>" + th("col.name") + th("col.accuracy", "num") + th("col.f1", "num")
        head += th("col.submitted", "when")
        board = f'<div class="card"><table><thead><tr>{head}</tr></thead><tbody>\n{rows}\n</tbody></table></div>'
    else:
        board = f'<div class="card"><p class="empty">{esc(t(lang, "board.empty"))}</p></div>'

    invalid_html = ""
    if invalid:
        rows = "\n".join(
            f'<tr><td class="name">{esc(r.participant)}</td><td class="when">{esc(fmt_time(r.submitted, lang))}</td>'
            f'<td class="err">{esc("; ".join(p.text(lang) for p in r.problems))}</td></tr>'
            for r in invalid
        )
        head = th("col.name") + th("col.submitted", "when") + th("col.problem")
        invalid_html = (
            f"<h2>{esc(t(lang, 'rejected.heading'))}</h2>"
            f'<div class="card"><table><thead><tr>{head}</tr></thead><tbody>\n{rows}\n</tbody></table></div>'
        )

    last = max((r.submitted for r in results), default=None)
    updated = esc(t(lang, "last", time=fmt_time(last, lang)) if last else t(lang, "none"))

    body = f"""<header>
<p><a href="{home_path(lang)}">{esc(site.host)}</a> / {esc(c["slug"])}</p>
<h1>{mark()}{esc(c["title"][lang])}</h1>
<p>{in_language(c["course"], c["course_lang"], lang)}</p>
</header>

{options(site, competition=c, lang=lang)}

<h2>{esc(t(lang, "board.heading"))}</h2>
{board}
{invalid_html}

{TEXT[lang].format(n_test=n_test, n_train=n_train)}"""

    return page(
        site,
        lang=lang,
        path=paths[lang],
        alternates=paths,
        title=t(lang, "board.title", title=c["title"][lang]),
        description=t(lang, "board.description", title=c["title"][lang], course=c["course"]),
        body=body,
        footer=updated,
    )


# ----------------------------------------------------------------------- build


def board_names() -> list[str]:
    """The files of the board, by their paths below the competition's directory: its page in
    each language and leaderboard.json."""
    slug = COMPETITION["slug"]
    pages = competition_paths(slug, COMPETITION["languages"]).values()
    return [f"{path.removeprefix(f'/{slug}/')}index.html" for path in pages] + ["leaderboard.json"]


def board_files(results: list[Result], n_test: int, site: Site, n_train: int = 0) -> dict[str, bytes]:
    """What changes when a score changes: the competition's page in each language and
    leaderboard.json, by their paths below the competition's directory.

    The build writes them with everything else. On the server the scorer writes exactly these
    again after every submission, into a tree of its own, and the web server prefers that tree
    for these paths (DEVELOPMENT_PLAN.md §24).
    """
    slug = COMPETITION["slug"]
    files = {}
    for lang, path in competition_paths(slug, COMPETITION["languages"]).items():
        rel = f"{path.removeprefix(f'/{slug}/')}index.html"
        files[rel] = render_page(results, n_test, site, lang, n_train).encode("utf-8")
    payload = {"competition": slug, "n_test": n_test, "results": [r.as_json() for r in results]}
    files["leaderboard.json"] = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    return files


def build(
    out_dir: Path,
    site: Site,
    ground_truth: Path | None = None,
    submissions: Path | None = None,
    sample: Path | None = None,
    scores: Path | None = None,
    training: Path | None = None,
) -> tuple[list[Result], list[Path]]:
    """Score the flat files, read the score table, and write this competition's part of the site
    into *out_dir*.

    Returns the ranked results and the files written.
    """
    truth = load_ground_truth(ground_truth or default_ground_truth())
    sample = sample or SAMPLE
    check_public_sample(sample, truth)
    pictures = COMPETITION["training"]
    if training and not pictures:
        raise ValueError("build(): pictures were given, but the competition names no place for them")
    training = training or (HERE / pictures if pictures else None)
    n_train = check_public_data(training, truth) if training else 0
    files = sorted((submissions or HERE / "submissions").glob("*.csv"))
    scored = [score_submission(f, truth) for f in files] + load_scores(scores or SCORES, len(truth))
    results = rank(for_the_board(scored))

    written = []
    slug = COMPETITION["slug"]
    for rel, content in board_files(results, len(truth), site, n_train).items():
        target = out_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        written.append(target)

    sample_url = f"/{slug}/data/sample_submission.csv"
    for lang, path in check_paths(slug, COMPETITION["languages"]).items():
        target = out_dir / path.removeprefix(f"/{slug}/") / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            check_page(site, competition=COMPETITION, lang=lang, n_test=len(truth), sample_url=sample_url),
            encoding="utf-8",
        )
        written.append(target)

    for lang, path in submit_paths(slug, COMPETITION["languages"]).items() if site.submit else ():
        target = out_dir / path.removeprefix(f"/{slug}/") / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            submit_page(site, competition=COMPETITION, lang=lang, n_test=len(truth), sample_url=sample_url),
            encoding="utf-8",
        )
        written.append(target)

    public_sample = out_dir / "data" / "sample_submission.csv"
    public_sample.parent.mkdir(parents=True, exist_ok=True)
    public_sample.write_bytes(sample.read_bytes())
    written.append(public_sample)
    if training and pictures:
        public_data = out_dir / pictures
        public_data.parent.mkdir(parents=True, exist_ok=True)
        public_data.write_bytes(training.read_bytes())
        written.append(public_data)
    return results, written


def report(results: list[Result]) -> None:
    n_valid = sum(r.valid for r in results)
    print(f"[evaluate] {COMPETITION['slug']}: {len(results)} submission(s), {n_valid} valid")
    for r in results:
        if r.valid:
            print(f"  #{r.rank:<3} {r.participant:<30} acc={r.accuracy:.4f} f1={r.macro_f1:.4f}")
        else:
            print(f"  ---  {r.participant:<30} REJECTED: {'; '.join(r.errors)}")


# ------------------------------------------------------------------------ main


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--ground-truth", type=Path, default=default_ground_truth())
    p.add_argument("--submissions", type=Path, default=HERE / "submissions")
    p.add_argument("--out", type=Path, default=ROOT / "dist" / COMPETITION["slug"], help="output directory")
    args = p.parse_args(argv)

    results, _ = build(args.out, load_site(), args.ground_truth, args.submissions)
    report(results)
    print(f"[evaluate] -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

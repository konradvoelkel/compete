#!/usr/bin/env python3
"""Evaluate all submissions for the *geomforms1* competition and render the leaderboard.

Usage
-----
    python geomforms1/evaluate.py [--ground-truth PATH] [--submissions DIR] [--out DIR]

The ground-truth path can also be set via the environment variable ``GROUND_TRUTH_PATH``.
The hidden labels are git-ignored and never part of the built site.

The leaderboard that is seen is written on the server, by service/score.py with the code of
this file, after every submission (DEVELOPMENT_PLAN.md §24). What a build writes is the fallback
under it: flat files ``submissions/<name>.csv`` scored right here, and a score table only where
the caller names one (the local stand of tools/dev.py). A team appears once, with its best
submission, shown with its scores on half of the test set and ranked by all of it (§30).

Outputs (in ``dist/geomforms1/`` by default)
--------------------------------------------
* ``index.html``                   – leaderboard page in the competition's first language
* ``<lang>/index.html``            – the same page in every further language
* ``check/index.html``             – the check page, once per language (DEVELOPMENT_PLAN.md §18)
* ``submit/index.html``            – the submit form, once per language (§19)
* ``leaderboard.json``             – the same results in machine-readable form
* ``data/index.html``              – the data page, once per language: preview, format, browser
* ``data/preview-<class>.png``     – the first training pictures of each class, for a quick look
* ``data/sample_submission.csv``   – the public format example

The whole site (stylesheet, landing page, legal pages) is assembled by ``tools/build.py``,
which calls :func:`build` here. The output is deterministic (no "built at" timestamp), so a
rebuild only changes the tree when the results actually change.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import polars as pl

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))

from contract import Contract  # noqa: E402
from sitelib import (  # noqa: E402
    PICTURE_ARRAYS,
    PREVIEW_COLUMNS,
    PREVIEW_ROWS,
    ROOT,
    Competition,
    DataLicense,
    Problem,
    Run,
    Site,
    check_page,
    check_paths,
    competition_paths,
    crumbs,
    data_name,
    data_page,
    data_paths,
    develop_page,
    develop_paths,
    develops,
    esc,
    fmt_number,
    format_section,
    home_path,
    in_language,
    load_site,
    mark,
    options,
    page,
    preview_names,
    preview_sheet,
    submit_page,
    submit_paths,
    t,
)

# What the classes stand for, by their number. Only words for people: no file a participant
# sends or gets carries them.
CLASS_NAMES = ("triangle", "square")

COMPETITION = Competition(
    slug="geomforms1",
    # The languages of this competition's page. The first sits at /geomforms1/, every further
    # one at /geomforms1/<lang>/. A single language is fine. title, summary and TEXT need an
    # entry for each language named here; tests/test_i18n.py checks that.
    languages=("de", "en"),
    title={"de": "Dreiecke gegen Quadrate", "en": "Triangles vs. Squares"},
    summary={
        "de": "Binäre Bildklassifikation. Metrik: Accuracy.",
        "en": "Binary image classification. Metric: accuracy.",
    },
    # The course's own name. It stays German on every page and is marked as such.
    course="Einführung in Deep Learning – HHU Düsseldorf",
    course_lang="de",
    # The public pictures, as a path below this directory: training pictures with their labels and
    # the test pictures without. The build ships the file and the page offers it; None would make
    # the page say that there is none yet. Drawn by tools/make_data.py (DEVELOPMENT_PLAN.md §21).
    training="data/geomforms1.npz",
    # What a submission file is (tools/contract.py): one line for each test picture, its index and
    # its class, 0 or 1. The pages describe this contract, the service and the scorer check
    # against it, and CONTRACTS in tools/validate.js carries the same numbers (a test holds them
    # together). Whoever changes it voids every earlier submission and score table.
    contract=Contract.classification(rows=4000, classes=2),
    # The smallest valid model, per language as a path below this directory: train(x, y) and
    # predict(x) as the page "Develop" calls them (web/harness.py, DEVELOPMENT_PLAN.md §27). The
    # page shows it and puts it into its editor. One model, its sentences in each language; a
    # test holds the code of the two together and runs both.
    example={"de": "examples/nullen.py", "en": "examples/zeros.py"},
    # The classes in words, for the preview and the data page.
    class_names={"de": ("Dreieck", "Quadrat"), "en": CLASS_NAMES},
    # One picture: 32 rows of 32 pixels. check_public_data() holds the published file to it.
    picture=(32, 32),
    # The licence of the pictures (Konrad, 2026-11-20: "CC-BY 4.0"). The data page names it and
    # its holder and marks the set up as a Dataset (DEVELOPMENT_PLAN.md §41).
    data_license=DataLicense(
        name="CC BY 4.0",
        url="https://creativecommons.org/licenses/by/4.0/",
        holder="Konrad Völkel",
    ),
)
CONTRACT = COMPETITION.contract

# What a picture shows, per language: one paragraph, said on the competition's page and on its
# data page. Trusted HTML.
PICTURES = {
    "de": """<p>Jedes Bild zeigt ein Dreieck oder ein Quadrat, 32&nbsp;×&nbsp;32 Pixel in Graustufen. Im Bild liegen
außerdem mehrere Kreise, manche hinter der Form und manche davor, und der Kontrast ist von Bild zu
Bild verschieden stark verringert. Manche Formen sind fast ganz verdeckt: Alles richtig zu haben
ist praktisch ausgeschlossen.</p>""",
    "en": """<p>Each image shows a triangle or a square, 32&nbsp;×&nbsp;32 pixels in grey. There are several
circles in it as well, some behind the shape and some in front of it, and the contrast is reduced
by a different amount from image to image. Some shapes are almost entirely covered: getting
everything right is practically out of reach.</p>""",
}

# The task, per language. Trusted HTML; {n_test} is filled in, {pictures} is the paragraph
# above, {data} the address of the data page, {name} the name the file of pictures is saved
# under (sitelib.data_name(), with the run), and {format} is the contract of the file in
# words, the same section for every competition (sitelib.format_section()). How to get the data
# and how to submit is not said here either: that comes from sitelib.options(). The shared
# words of the leaderboard (headings, columns, problems) live in sitelib.STRINGS.
TEXT = {
    "de": """<h2>Aufgabe</h2>
<p>Sage für jedes der {n_test} Testbilder voraus, ob es ein Dreieck zeigt (Klasse <code>0</code>)
oder ein Quadrat (Klasse <code>1</code>). Gewertet wird nach <strong>Accuracy</strong> auf allen
Testbildern; bei Gleichstand entscheidet Macro-F1, danach die frühere Abgabe. Die Bestenliste zeigt
beide Zahlen nur für die Hälfte der Testbilder.</p>

<h2>Die Bilder</h2>
{pictures}
<p>Wie die Datei <code>{name}</code> aufgebaut ist und wie du sie liest, steht auf der Seite
<a href="{data}">Daten</a>. Dort kannst du auch alle Bilder durchblättern.</p>

{format}

<h2>Die Datei schreiben</h2>
<p>Ist <code>pred</code> deine Vorhersage für jedes Testbild, in der Reihenfolge von
<code>x_test</code> und als ganze Zahlen, dann schreibt polars die Datei so:</p>
<pre tabindex="0"><code>import polars as pl

pl.DataFrame({{"index": range(len(pred)), "class": pred}}).write_csv("submission.csv")</code></pre>
<p>Gibt dein Modell Wahrscheinlichkeiten aus, entscheide dich vorher: In der Datei stehen nur
<code>0</code> und <code>1</code>, kein <code>0.0</code>, kein <code>0.73</code>, kein
<code>True</code> und kein Wort.</p>""",
    "en": """<h2>Task</h2>
<p>Predict for each of the {n_test} test images whether it shows a triangle (class <code>0</code>)
or a square (class <code>1</code>). Submissions are ranked by
<strong>accuracy</strong> on all test images; ties are broken by macro F1 and then by submission
time. The leaderboard shows both numbers for half of the test images only.</p>

<h2>The images</h2>
{pictures}
<p>How the file <code>{name}</code> is built and how to read it is on the page
<a href="{data}">Data</a>. There you can page through all images, too.</p>

{format}

<h2>Writing the file</h2>
<p>If <code>pred</code> is your prediction for every test image, in the order of
<code>x_test</code> and as whole numbers, polars writes the file like this:</p>
<pre tabindex="0"><code>import polars as pl

pl.DataFrame({{"index": range(len(pred)), "class": pred}}).write_csv("submission.csv")</code></pre>
<p>If your model puts out probabilities, decide first: the file holds only
<code>0</code> and <code>1</code>, no <code>0.0</code>, no <code>0.73</code>, no
<code>True</code> and no word.</p>""",
}

# The file of pictures, per language, for the data page. Trusted HTML; {pictures} is the
# paragraph above, {n_train} and {n_test} are filled in, and {name} as in TEXT.
DATA_TEXT = {
    "de": """<h2>Die Bilder</h2>
{pictures}

<h2 id="format">Format der Datei</h2>
<p><code>{name}</code> ist ein NumPy-Archiv: eine ZIP-Datei, in der jedes Feld als eigene
<code>.npy</code>-Datei liegt. <code>np.load</code> öffnet sie, und jedes Feld kommt als Array heraus:</p>
<pre tabindex="0"><code>import numpy as np

data = np.load("{name}")
x_train = data["x_train"]  # ({n_train}, 32, 32), uint8
y_train = data["y_train"]  # ({n_train},), uint8
x_test = data["x_test"]  # ({n_test}, 32, 32), uint8</code></pre>
<ul>
<li><code>x_train</code> sind die {n_train} Trainingsbilder. <code>x_train[i]</code> ist ein Bild aus
32 Zeilen und 32 Spalten; jeder Eintrag ist ein Grauwert von <code>0</code> (schwarz) bis
<code>255</code> (weiß).</li>
<li><code>y_train</code> sind ihre Labels, eines je Bild: <code>0</code> für ein Dreieck und
<code>1</code> für ein Quadrat, genau wie in der Abgabe. Beide Klassen kommen gleich oft vor.</li>
<li><code>x_test</code> sind die {n_test} Testbilder, aufgebaut wie <code>x_train</code>. Labels dazu
gibt es nicht. <code>x_test[i]</code> ist der Testfall mit dem <code>index</code>&nbsp;<code>i</code>
der Abgabe.</li>
</ul>
<p>Alle drei Felder sind <code>uint8</code>. Ein Netz rechnet mit Kommazahlen: Wandle die Bilder
vorher um und teile sie durch 255.</p>""",
    "en": """<h2>The images</h2>
{pictures}

<h2 id="format">Format of the file</h2>
<p><code>{name}</code> is a NumPy archive: a ZIP file that holds each array as a
<code>.npy</code> file of its own. <code>np.load</code> opens it, and each array comes out of it:</p>
<pre tabindex="0"><code>import numpy as np

data = np.load("{name}")
x_train = data["x_train"]  # ({n_train}, 32, 32), uint8
y_train = data["y_train"]  # ({n_train},), uint8
x_test = data["x_test"]  # ({n_test}, 32, 32), uint8</code></pre>
<ul>
<li><code>x_train</code> are the {n_train} training images. <code>x_train[i]</code> is one image of
32 rows and 32 columns; each entry is a grey value from <code>0</code> (black) to
<code>255</code> (white).</li>
<li><code>y_train</code> are their labels, one for each image: <code>0</code> for a triangle and
<code>1</code> for a square, exactly as in a submission. Both classes occur equally often.</li>
<li><code>x_test</code> are the {n_test} test images, built like <code>x_train</code>. There are no
labels for them. <code>x_test[i]</code> is the test case with the <code>index</code>&nbsp;<code>i</code>
of a submission.</li>
</ul>
<p>All three arrays are <code>uint8</code>. A network computes with floating-point numbers: convert
the images first and divide them by 255.</p>""",
}

SAMPLE = HERE / "data" / "sample_submission.csv"
# What the published file of pictures holds, and nothing else.
DATA_ARRAYS = PICTURE_ARRAYS
# Written by tools/moderate.py, read by build(): one row per scored submission of a team.
SCORES = HERE / "data" / "scores.json"


@dataclass
class Result:
    participant: str
    file: str
    submitted: str  # ISO 8601, UTC
    # Counted on the whole test set: what a submission is ranked by, and never shown.
    accuracy: float | None = None
    macro_f1: float | None = None
    # Counted on the half of the test set that shown_half() picks: what the leaderboard prints.
    shown_accuracy: float | None = None
    shown_macro_f1: float | None = None
    rank: int | None = None
    problems: list[Problem] = field(default_factory=list)
    # What makes two results the same team: the normalised team name, or the file's own name.
    team: str = ""
    # Only for rows of the score table: the submission's id and its commit in the submissions repository.
    submission: str = ""
    commit: str = ""
    size: int = 0
    # The run whose test pictures the submission answers (DEVELOPMENT_PLAN.md §40).
    run: int = 1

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
    def shown(self) -> tuple[float, float]:
        """(accuracy, macro F1) on the shown half of the test set: the numbers of the
        leaderboard. Raises ValueError for a submission that was not scored, like scores."""
        if self.shown_accuracy is None or self.shown_macro_f1 is None:
            raise ValueError("a submission that was not scored has no scores")
        return self.shown_accuracy, self.shown_macro_f1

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
        """The row of leaderboard.json: public, so its two numbers are those of the shown
        half. What a submission scores on the whole test set leaves the scorer only as a rank."""
        return {
            "participant": self.participant,
            "file": self.file,
            "submitted": self.submitted,
            "accuracy": self.shown_accuracy,
            "macro_f1": self.shown_macro_f1,
            "rank": self.rank,
            "errors": self.errors,
            "valid": self.valid,
            "run": self.run,
        }


# --------------------------------------------------------------------------- IO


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
    return Path(
        os.environ.get("GROUND_TRUTH_PATH", HERE / "data" / "ground_truth.csv")
    )


# --------------------------------------------------------------------- scoring


def load_ground_truth(path: Path, contract: Contract = CONTRACT) -> pl.Series:
    """The hidden labels: the class of each test picture, element i for the picture with index i.

    They are a file under the competition's own contract, the submission that is right
    everywhere. Ends the program with a message if the file is missing or is no such file. The
    message names the file and what is wrong with its form, never a label.
    """
    if not path.is_file():
        sys.exit(
            f"[evaluate] ground truth not found: {path}\n"
            "  Set GROUND_TRUTH_PATH or pass --ground-truth. In a checkout without the hidden labels:\n"
            "  uv run python tools/placeholder_data.py"
        )
    data = path.read_bytes()
    problems = contract.check(data)
    if problems:
        said = "; ".join(p.text("en") for p in problems)
        old = (
            "\n  It is written in the format of before 2026-11-18 (id,label with class names). Draw the set again"
            "\n  with its own recipe and put it in place: tools/make_data.py --redraw DIR, then --install DIR"
            if data.startswith(b"id,label")
            else ""
        )
        sys.exit(
            f"[evaluate] {path.name} is no file under the contract "
            f"({contract.header}, {contract.rows} test cases): {said}{old}"
        )
    return contract.values(data)


def check_public_sample(
    sample_path: Path, contract: Contract = CONTRACT
) -> None:
    """The sample submission is published as the example of the format.

    Two gates, both about the one file that sits next to the hidden labels:
    * it must be a valid file under the contract, or the example teaches the wrong format;
    * it must carry one constant prediction. A sample produced by copying the ground truth
      and forgetting to blank it would publish the answers.

    Ends the program with a message if either does not hold.
    """
    if not sample_path.is_file():
        sys.exit(f"[evaluate] sample submission not found: {sample_path}")
    data = sample_path.read_bytes()
    problems = contract.check(data)
    if problems:
        sys.exit(
            f"[evaluate] {sample_path.name} is no valid submission: "
            + "; ".join(p.text("en") for p in problems)
        )
    if contract.values(data).n_unique() != 1:
        sys.exit(
            f"[evaluate] {sample_path.name} must carry one constant prediction.\n"
            "  It is public. Varying predictions there could be the hidden answers."
        )


def check_public_data(path: Path, truth: pl.Series) -> int:
    """The file of pictures is published, and its test pictures are what a submission answers.

    Four gates, and the number of training pictures as the result:
    * it holds the three arrays and no fourth: one more could be the answers;
    * it has one test picture for each label, and the index is the row number, or a submission
      cannot say which picture it means;
    * its pictures have the size the competition names (COMPETITION.picture): the pages say
      it, and the preview is cut to it;
    * where a manifest lies next to it (tools/make_data.py), it is the file the manifest names.
      A seed is a recipe, the generated file is the truth.
    """
    if not path.is_file():
        sys.exit(
            f"[evaluate] the file of pictures is missing: {path}\n  uv run python tools/make_data.py --help"
        )
    with np.load(path, allow_pickle=False) as archive:
        if tuple(sorted(archive.files)) != tuple(sorted(DATA_ARRAYS)):
            sys.exit(
                f"[evaluate] {path.name}: holds {sorted(archive.files)}, published are only {list(DATA_ARRAYS)}"
            )
        n_train, n_labels, n_test = (
            archive[name].shape[0] for name in DATA_ARRAYS
        )
        sizes = {
            tuple(archive[name].shape[1:])
            for name in (DATA_ARRAYS[0], DATA_ARRAYS[2])
        }
    if COMPETITION.picture and sizes != {COMPETITION.picture}:
        sys.exit(
            f"[evaluate] {path.name}: pictures of {sorted(sizes)}, the competition names {COMPETITION.picture}"
        )
    if n_train != n_labels:
        sys.exit(
            f"[evaluate] {path.name}: {n_train} training pictures, {n_labels} labels"
        )
    if n_test != len(truth):
        sys.exit(
            f"[evaluate] {path.name}: {n_test} test pictures, but the ground truth has {len(truth)} labels"
        )
    manifest = path.with_name("manifest.json")
    if manifest.is_file():
        named = (
            json.loads(manifest.read_text(encoding="utf-8"))["files"]
            .get(path.name, {})
            .get("sha256")
        )
        if hashlib.sha256(path.read_bytes()).hexdigest() != named:
            sys.exit(
                f"[evaluate] {path.name} is not the file {manifest.name} names"
            )
    return n_train


def check_submission(data: bytes) -> list[Problem]:
    """Everything that is wrong with a submission's CSV, all of it at once; nothing, if it is
    valid. No label is needed for it: the contract says what a file is.

    This is the one definition of "valid" on the Python side (tools/contract.py). The service
    asks it for every upload, scored() before it scores, and tests/test_parity.py holds it
    against the validator students run.
    """
    return CONTRACT.check(data)


def macro_f1(
    truth: pl.Series, pred: pl.Series, classes: int = CONTRACT.classes
) -> float:
    """The mean of the classes' F1, for predictions and labels by index.

    A class that is never predicted and never true scores 0, as scikit-learn's
    f1_score(average="macro", zero_division=0) does.
    """
    scores = []
    for cls in range(classes):
        hit = int(((truth == cls) & (pred == cls)).sum())
        said = int((pred == cls).sum())
        there = int((truth == cls).sum())
        scores.append(2 * hit / (said + there) if said + there else 0.0)
    return sum(scores) / len(scores)


def shown_half(truth: pl.Series) -> pl.Series:
    """Which test cases the leaderboard's numbers are counted on: exactly half of them
    (DEVELOPMENT_PLAN.md §30; the owner's answer to label probing, 2026-11-18). A submission is
    ranked by all test cases, but shown with its scores on this half only, so that a number on
    the page says nothing about the other half.

    The half is picked by a hash of the labels themselves: the same labels give the same half
    wherever they are scored, in whatever spelling their file is written, and nobody without
    the labels can say which cases are in it. Returns a mask, True for a shown case.
    """
    secret = hashlib.sha256(
        ",".join(str(label) for label in truth.to_list()).encode("ascii")
    ).digest()
    by_hash = sorted(
        range(len(truth)),
        key=lambda index: hashlib.sha256(
            secret + str(index).encode("ascii")
        ).digest(),
    )
    chosen = set(by_hash[: len(truth) // 2])
    return pl.Series(
        [index in chosen for index in range(len(truth))], dtype=pl.Boolean
    )


def scored(res: Result, data: bytes, truth: pl.Series) -> Result:
    """Fill *res* from a CSV against the hidden labels and return it.

    The two numbers are counted here, without scikit-learn: the scorer on the server
    (service/score.py) runs with polars and numpy alone (service/requirements.txt).
    scikit-learn stays an oracle the tests hold these counts against (tests/test_evaluate.py).
    """
    res.problems = check_submission(data)
    if res.problems:
        return res
    pred = CONTRACT.values(data)
    res.accuracy = int((pred == truth).sum()) / len(truth)
    res.macro_f1 = macro_f1(truth, pred)
    half = shown_half(truth)
    seen_truth, seen_pred = truth.filter(half), pred.filter(half)
    res.shown_accuracy = int((seen_pred == seen_truth).sum()) / len(seen_truth)
    res.shown_macro_f1 = macro_f1(seen_truth, seen_pred)
    return res


def score_submission(
    path: Path, truth: pl.Series, participant: str = "", submitted: str = ""
) -> Result:
    """Score one file. *participant* and *submitted* come from the submission's own record where
    there is one (tools/moderate.py); a flat file is named by its stem and timed by its commit."""
    res = Result(
        participant=participant or path.stem,
        file=path.name,
        submitted=submitted
        or submission_time(path).isoformat(timespec="seconds"),
    )
    return scored(res, path.read_bytes(), truth)


def score_bytes(
    data: bytes, truth: pl.Series, participant: str, submitted: str
) -> Result:
    """Score a submission's CSV as it was read: from its bytes, never from a path a second time
    (the reader of the clone has checked the bytes, not what a path leads to later)."""
    return scored(
        Result(
            participant=participant, file="submission.csv", submitted=submitted
        ),
        data,
        truth,
    )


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
    invalid = sorted(
        (r for r in results if not r.valid), key=lambda r: r.participant
    )
    return valid + invalid


def leader(results: list[Result], run: int | None = None) -> str | None:
    """The team in first place among ranked *results* of the current run (*run*, or the latest
    any result is of), by the name it gave itself, or None while nobody has a valid submission
    there. The landing page says it next to the competition."""
    current = (
        run if run is not None else max((r.run for r in results), default=1)
    )
    return next(
        (r.participant for r in results if r.rank == 1 and r.run == current),
        None,
    )


def rank_runs(results: list[Result]) -> list[Result]:
    """rank() within each run: results of different runs answered different test pictures and
    are not compared. Ordered by run, newest first."""
    ranked: list[Result] = []
    for number in sorted({r.run for r in results}, reverse=True):
        ranked += rank([r for r in results if r.run == number])
    return ranked


def for_the_board(results: list[Result]) -> list[Result]:
    """What a team shows on the page: its best valid submission, and its newest one if that one
    was rejected, so the reason stays readable (DEVELOPMENT_PLAN.md §4.9). A flat file is a team
    of its own, so nothing changes for the way by hand."""
    # A team in each run: what it did on earlier data stays there and does not count now.
    teams: dict[tuple[str, int], list[Result]] = {}
    for r in results:
        teams.setdefault((r.team, r.run), []).append(r)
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
    checked here is that it was scored for this competition under the contract of today: a row
    that was valid under another one is not valid now."""
    if not path.is_file():
        return []
    table = json.loads(path.read_text(encoding="utf-8"))
    ours = (COMPETITION.slug, n_test, CONTRACT.as_json(), n_test // 2)
    if (
        table.get("competition"),
        table.get("n_test"),
        table.get("contract"),
        # A table from before the shown half has no such numbers in its rows.
        table.get("shown"),
    ) != ours:
        sys.exit(
            f"[evaluate] {path.name} was scored for {table.get('competition')!r} with {table.get('n_test')} test "
            f"cases ({table.get('shown')} of them shown) under the contract {table.get('contract')}; this is "
            f"{COMPETITION.slug!r} with {n_test} ({n_test // 2} shown) under {CONTRACT.as_json()}.\n  Score again."
        )
    return [
        Result(
            participant=row["team"],
            file="submission.csv",
            submitted=row["submitted"],
            accuracy=row["accuracy"],
            macro_f1=row["macro_f1"],
            shown_accuracy=row["shown_accuracy"],
            shown_macro_f1=row["shown_macro_f1"],
            problems=[Problem(p["key"], p["params"]) for p in row["problems"]],
            team=row["key"],
            submission=row["id"],
            commit=row["commit"],
            size=row["bytes"],
            # A table from before the runs (§40) knows only run 1.
            run=row.get("run", 1),
        )
        for row in table["scored"]
    ]


def runs_of(path: Path | None) -> list[Run]:
    """The runs the score table names, oldest first; run 1 alone where it names none or there
    is no table. The scorer writes them there from the seed history (service/runs.py), so that
    the moderation page can say them without reading the history."""
    if path is None or not path.is_file():
        return [Run()]
    # A table that is none names no runs: the moderation page still answers (read_table() in
    # service/mod.py reads it the same way).
    try:
        named = json.loads(path.read_text(encoding="utf-8")).get("runs") or []
        found = [Run(int(item["run"]), item["since"]) for item in named]
    except (ValueError, AttributeError, KeyError, TypeError):
        return [Run()]
    if any(
        not (run.since is None or isinstance(run.since, str)) for run in found
    ):
        return [Run()]
    return found or [Run()]


# ------------------------------------------------------------------------ HTML


def fmt_time(iso: str, lang: str = "en") -> str:
    moment = dt.datetime.fromisoformat(iso).astimezone(dt.UTC)
    return moment.strftime(t(lang, "time"))


def render_page(
    results: list[Result],
    n_test: int,
    site: Site,
    lang: str,
    n_train: int = 0,
    runs: list[Run] | None = None,
) -> str:
    """The competition's page in one language. *runs* are the competition's runs, oldest first
    (run 1 alone by default): the board of the current one comes first, every earlier one
    follows on its own, newest first (DEVELOPMENT_PLAN.md §40)."""
    runs = runs or [Run()]
    current = runs[-1]
    valid = [r for r in results if r.valid and r.run == current.number]
    invalid = [r for r in results if not r.valid and r.run == current.number]
    c = COMPETITION
    paths = competition_paths(c.slug, c.languages)

    def th(key: str, css: str = "") -> str:
        return f'<th scope="col"{f' class="{css}"' if css else ""}>{esc(t(lang, key))}</th>'

    def card(named: str, head: str, rows: str) -> str:
        """A table in its box. The box scrolls sideways where the page is narrow, so the keyboard
        reaches it, and it is named by the heading above it (DEVELOPMENT_PLAN.md §42.3 Nr. 8)."""
        return (
            f'<div class="card" role="region" tabindex="0" aria-labelledby="{named}">'
            f"<table><thead><tr>{head}</tr></thead><tbody>\n{rows}\n</tbody></table></div>"
        )

    def table(rows_of: list[Result], named: str) -> str:
        if not rows_of:
            return f'<div class="card"><p class="empty">{esc(t(lang, "board.empty"))}</p></div>'
        rows = "\n".join(
            f"<tr{' class="top1"' if r.rank == 1 else ''}>"
            f'<td class="rank">{r.rank}</td>'
            f'<th scope="row" class="name">{esc(r.participant)}</th>'
            f'<td class="num">{fmt_number(lang, r.shown[0])}</td>'
            f'<td class="num">{fmt_number(lang, r.shown[1])}</td>'
            f'<td class="when"><time datetime="{esc(r.submitted)}">{esc(fmt_time(r.submitted, lang))}</time></td>'
            "</tr>"
            for r in rows_of
        )
        head = (
            '<th scope="col">#</th>'
            + th("col.name")
            + th("col.accuracy", "num")
            + th("col.f1", "num")
        )
        head += th("col.submitted", "when")
        return card(named, head, rows)

    board = table(valid, "board")
    which = (
        t(
            lang,
            "draw.current.since",
            n=current.number,
            since=fmt_time(current.since, lang),
        )
        if current.since
        else t(lang, "draw.current", n=current.number)
    )

    earlier_html = ""
    if len(runs) > 1:
        parts = [
            f"<h2>{esc(t(lang, 'draw.earlier'))}</h2>",
            f'<p class="hint">{esc(t(lang, "draw.earlier.note"))}</p>',
        ]
        for place in range(len(runs) - 2, -1, -1):
            run, after = runs[place], runs[place + 1]
            until = fmt_time(after.since or "", lang)
            span = (
                t(
                    lang,
                    "draw.span",
                    n=run.number,
                    since=fmt_time(run.since, lang),
                    until=until,
                )
                if run.since
                else t(lang, "draw.span.first", n=run.number, until=until)
            )
            mine = [r for r in results if r.valid and r.run == run.number]
            named = f"run-{run.number}"
            parts += [f'<h3 id="{named}">{esc(span)}</h3>', table(mine, named)]
        earlier_html = "\n".join(parts)

    invalid_html = ""
    if invalid:
        rows = "\n".join(
            f'<tr><th scope="row" class="name">{esc(r.participant)}</th><td class="when">{esc(fmt_time(r.submitted, lang))}</td>'
            f'<td class="err">{esc("; ".join(p.text(lang) for p in r.problems))}</td></tr>'
            for r in invalid
        )
        head = th("col.name") + th("col.submitted", "when") + th("col.problem")
        invalid_html = (
            f'<h2 id="rejected">{esc(t(lang, "rejected.heading"))}</h2>'
            + card("rejected", head, rows)
        )

    last = max((r.submitted for r in results), default=None)
    updated = esc(
        t(lang, "last", time=fmt_time(last, lang)) if last else t(lang, "none")
    )

    body = f"""<header>
{crumbs(lang, [(home_path(lang), site.host)], (paths[lang], c.slug))}
<h1>{mark()}{esc(c.title[lang])}</h1>
<p>{in_language(c.course, c.course_lang, lang)}</p>
</header>

{options(site, competition=c, lang=lang, n_train=n_train, run=current)}

<h2 id="board">{esc(t(lang, "board.heading"))}</h2>
<p class="hint">{esc(which)}</p>
{board}
<p class="hint">{esc(t(lang, "board.note", shown=n_test // 2, all=n_test))}</p>
{invalid_html}
{earlier_html}

{TEXT[lang].format(n_test=n_test, pictures=PICTURES[lang], data=data_paths(c.slug, c.languages)[lang], name=data_name(c, current), format=format_section(CONTRACT, lang))}"""

    return page(
        site,
        lang=lang,
        path=paths[lang],
        alternates=paths,
        title=t(lang, "board.title", title=c.title[lang]),
        description=t(
            lang, "board.description", title=c.title[lang], course=c.course
        ),
        body=body,
        footer=updated,
    )


# ----------------------------------------------------------------------- build


def board_names(site: Site) -> list[str]:
    """The files of the board, by their paths below the competition's directory: everything
    that changes with a score or with a run (DEVELOPMENT_PLAN.md §24, §40). The page in each
    language and leaderboard.json; the submit and develop pages, which name the run; and the
    data pages and preview sheets, which show its pictures."""
    slug = COMPETITION.slug
    langs = COMPETITION.languages

    def pages(paths: dict[str, str]) -> list[str]:
        return [
            f"{p.removeprefix(f'/{slug}/')}index.html" for p in paths.values()
        ]

    names = pages(competition_paths(slug, langs)) + ["leaderboard.json"]
    if site.submit:
        names += pages(submit_paths(slug, langs))
    if COMPETITION.example and develops(site, COMPETITION):
        names += pages(develop_paths(slug, langs))
    if COMPETITION.training:
        names += pages(data_paths(slug, langs)) + preview_names(COMPETITION)
    return names


def board_files(
    results: list[Result],
    n_test: int,
    site: Site,
    n_train: int = 0,
    runs: list[Run] | None = None,
    pictures: Path | None = None,
) -> dict[str, bytes]:
    """Every file of board_names(), by its path below the competition's directory. *results*
    are ranked within their runs (rank_runs()), *runs* oldest first, *pictures* the file of the
    current run's pictures (the data pages and previews come from it, and there are none without).

    The build writes them for run 1 with everything else. On the server the scorer writes
    exactly these again after every submission and every new run, into a tree of its own, and
    the web server prefers that tree for these paths (DEVELOPMENT_PLAN.md §24, §40).
    """
    runs = runs or [Run()]
    current = runs[-1]
    slug = COMPETITION.slug
    langs = COMPETITION.languages

    def rel_of(path: str) -> str:
        return f"{path.removeprefix(f'/{slug}/')}index.html"

    files = {}
    for lang, path in competition_paths(slug, langs).items():
        files[rel_of(path)] = render_page(
            results, n_test, site, lang, n_train, runs
        ).encode("utf-8")
    payload = {
        "competition": slug,
        "n_test": n_test,
        # How many of them the two numbers of a row are counted on (shown_half()).
        "n_shown": n_test // 2,
        "run": current.number,
        "results": [r.as_json() for r in results],
    }
    files["leaderboard.json"] = (
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    ).encode("utf-8")
    if site.submit:
        for lang, path in submit_paths(slug, langs).items():
            files[rel_of(path)] = submit_page(
                site, competition=COMPETITION, lang=lang, run=current
            ).encode("utf-8")
    examples = COMPETITION.example
    if examples and develops(site, COMPETITION):
        for lang, path in develop_paths(slug, langs).items():
            source = (HERE / examples[lang]).read_text(encoding="utf-8")
            files[rel_of(path)] = develop_page(
                site,
                competition=COMPETITION,
                lang=lang,
                example=source,
                run=current,
            ).encode("utf-8")
    if pictures is not None and COMPETITION.training:
        files.update(preview_files(pictures))
        size = pictures.stat().st_size
        for lang, path in data_paths(slug, langs).items():
            about = DATA_TEXT[lang].format(
                pictures=PICTURES[lang],
                n_train=n_train,
                n_test=n_test,
                name=data_name(COMPETITION, current),
            )
            files[rel_of(path)] = data_page(
                site,
                competition=COMPETITION,
                lang=lang,
                about=about,
                n_train=n_train,
                size=size,
                run=current,
            ).encode("utf-8")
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
    check_public_sample(sample)
    pictures = COMPETITION.training
    if training and not pictures:
        raise ValueError(
            "build(): pictures were given, but the competition names no place for them"
        )
    training = training or (HERE / pictures if pictures else None)
    n_train = check_public_data(training, truth) if training else 0
    files = sorted((submissions or HERE / "submissions").glob("*.csv"))
    # A score table only where the caller names one (the local stand, the tests). The
    # repository's own data/scores.json is no source any more: nothing is scored at the owner's
    # desk since 2026-11-18, the scorer on the server writes the leaderboard that is seen, and
    # what this build writes is the fallback under it, which then carries no team's name.
    scored = [score_submission(f, truth) for f in files]
    scored += load_scores(scores, len(truth)) if scores else []
    results = rank_runs(for_the_board(scored))

    written = []
    slug = COMPETITION.slug
    # Run 1: the build knows no other. On the server the scorer writes the same files for the
    # current run, with this same code (§40).
    board = board_files(
        results,
        len(truth),
        site,
        n_train,
        [Run()],
        training if pictures else None,
    )
    for rel, content in board.items():
        target = out_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        written.append(target)

    for lang, path in check_paths(slug, COMPETITION.languages).items():
        target = out_dir / path.removeprefix(f"/{slug}/") / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            check_page(site, competition=COMPETITION, lang=lang),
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


def card_pictures(training: Path, count: int = 12) -> list[bytes]:
    """Training pictures for the sharing card, the classes taking turns: the first of class 0,
    the first of class 1, the second of class 0, and so on, up to *count*. Only training
    pictures, whose labels are published anyway. Requires the file to have passed
    check_public_data()."""
    with np.load(training, allow_pickle=False) as archive:
        x_train, y_train = archive[DATA_ARRAYS[0]], archive[DATA_ARRAYS[1]]
    classes = CONTRACT.classes or 1
    per_class = [
        list(x_train[y_train == cls]) if CONTRACT.classes else list(x_train)
        for cls in range(classes)
    ]
    chosen: list[bytes] = []
    for place in range(count):
        mine = per_class[place % classes]
        index = place // classes
        if index < len(mine):
            chosen.append(mine[index].astype(np.uint8).tobytes())
    return chosen[:count]


def preview_files(training: Path) -> dict[str, bytes]:
    """The preview sheets, by their paths below the competition's directory: for each class
    its first training pictures in the order of the file *training*, as a PNG. Only training
    pictures are shown, with the labels that are published anyway. Requires the file to have
    passed check_public_data()."""
    names = preview_names(COMPETITION)
    if not names or not COMPETITION.picture:
        return {}
    shown = PREVIEW_COLUMNS * PREVIEW_ROWS
    with np.load(training, allow_pickle=False) as archive:
        x_train, y_train = archive[DATA_ARRAYS[0]], archive[DATA_ARRAYS[1]]
    sheets = {}
    for cls, name in enumerate(names):
        mine = x_train[y_train == cls] if CONTRACT.classes else x_train
        sheets[name] = preview_sheet(
            [picture.astype(np.uint8).tobytes() for picture in mine[:shown]],
            COMPETITION.picture,
        )
    return sheets


def report(results: list[Result]) -> None:
    n_valid = sum(r.valid for r in results)
    print(
        f"[evaluate] {COMPETITION.slug}: {len(results)} submission(s), {n_valid} valid"
    )
    for r in results:
        if r.valid:
            print(
                f"  #{r.rank:<3} {r.participant:<30} acc={r.shown[0]:.4f} f1={r.shown[1]:.4f} (shown half)"
            )
        else:
            print(f"  ---  {r.participant:<30} REJECTED: {'; '.join(r.errors)}")


# ------------------------------------------------------------------------ main


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--ground-truth", type=Path, default=default_ground_truth())
    p.add_argument("--submissions", type=Path, default=HERE / "submissions")
    p.add_argument(
        "--out",
        type=Path,
        default=ROOT / "dist" / COMPETITION.slug,
        help="output directory",
    )
    args = p.parse_args(argv)

    results, _ = build(
        args.out, load_site(), args.ground_truth, args.submissions
    )
    report(results)
    print(f"[evaluate] -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

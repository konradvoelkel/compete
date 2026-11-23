#!/usr/bin/env python3
"""The *geomforms1* competition: triangles against squares, with circles in the way.

Usage
-----
    python geomforms1/evaluate.py [--ground-truth PATH] [--submissions DIR] [--out DIR]

What this file says is the competition itself: its contract, its texts in each language, its
example model and its generator. Scoring, ranking and the pages are the same for every
competition and live in tools/contest.py (DEVELOPMENT_PLAN.md §43.7); CONTEST below is this
competition as an object of that class, and every name of it (COMPETITION, load_ground_truth(),
board_files(), ...) is reachable as a name of this module, as before.

The hidden labels are git-ignored and never part of the built site. On the server every run is
drawn by service/draw.py and scored by service/score.py with this code; the build writes the
fallback under it (§43.6).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))

from contest import Contest  # noqa: E402
from contract import Contract  # noqa: E402
from sitelib import ROOT, Competition, DataLicense, load_site  # noqa: E402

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


def generate(
    train: int, test: int, train_seed: int, test_seed: int
) -> tuple[bytes, bytes]:
    """One run: the pictures as .npz and the hidden labels, drawn with this competition's own
    generator (generator.py, frozen while a set is installed) by tools/make_data.py."""
    import make_data  # imports tools/build.py, which loads this file: so only when drawing

    files = make_data.generate(
        COMPETITION.slug, train, test, train_seed, test_seed
    )
    return files[f"{COMPETITION.slug}.npz"], files["ground_truth.csv"]


CONTEST = Contest(
    COMPETITION=COMPETITION,
    PICTURES=PICTURES,
    TEXT=TEXT,
    DATA_TEXT=DATA_TEXT,
    HERE=HERE,
    examples={
        lang: (HERE / name).read_text(encoding="utf-8")
        for lang, name in (COMPETITION.example or {}).items()
    },
    generate=generate,
    recipe=(HERE / "generator.py",),
    # Its first run came with the repository, until the owner resets it on the moderation page
    # (§43.6): service/runs.py knows by the seed history whether that happened.
    brought_first_run=True,
)


def __getattr__(name: str) -> Any:
    """Every name of the competition object as a name of this module: load_ground_truth(),
    board_files(), Result, ... (PEP 562)."""
    return getattr(CONTEST, name)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    p.add_argument(
        "--ground-truth", type=Path, default=CONTEST.default_ground_truth()
    )
    p.add_argument("--submissions", type=Path, default=HERE / "submissions")
    p.add_argument(
        "--training",
        type=Path,
        default=HERE / "data" / "geomforms1.npz",
        help="the pictures of run 1 (the set that came with the repository)",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=ROOT / "dist" / COMPETITION.slug,
        help="output directory",
    )
    args = p.parse_args(argv)

    results, _ = CONTEST.build(
        args.out,
        load_site(),
        args.ground_truth,
        args.submissions,
        training=args.training,
    )
    CONTEST.report(results)
    print(f"[evaluate] -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

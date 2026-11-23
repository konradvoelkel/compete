"""Kinds of competition, and the competitions made from them on the moderation page
(DEVELOPMENT_PLAN.md §43.7).

A kind is code: what its pictures are (tools/shapes.py draws them), what a submission predicts
(the contract), its texts in each language and its example model. A competition of a kind is
data: a Definition with its slug, its parameters and its titles, made on the moderation page and
kept on the server as one small JSON file (service/competitions.py). make() turns a definition
into the same Contest object a competition of this repository is (tools/contest.py), and from
there on nothing tells the two apart but where they came from.

Two kinds, from the owner's wish of 2026-11-23:

* "formen": which shape a picture shows, two or three of triangle, square and circle; with or
  without circles in the way, with or without faded contrast. The beginners' competition is
  all three shapes, nothing in the way, full contrast.
* "flaeche": a regression, the area of the triangle in px^2, with or without circles in the way
  and faded contrast. The area is that of the whole triangle as drawn, also where a circle lies
  in front of it.

No seed and no label is part of a definition.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import shapes
from contest import Contest
from contract import Contract
from sitelib import ROOT, Competition, DataLicense

# Where the kinds keep their files: the example models.
HOME = ROOT / "kinds"
# The size of a run, as geomforms1's (tools/make_data.py; DEVELOPMENT_PLAN.md §40.2 Nr. 4).
TRAIN, TEST = 16384, 4000
PICTURE = (32, 32)
COURSE = "Einführung in Deep Learning – HHU Düsseldorf"
LICENSE = DataLicense(
    name="CC BY 4.0",
    url="https://creativecommons.org/licenses/by/4.0/",
    holder="Konrad Völkel",
)
# A slug from the moderation page: lower-case letters and digits, starting with a letter, three
# to twenty-four of them. Not one the site uses for itself.
SLUG = re.compile(r"[a-z][a-z0-9]{2,23}")
RESERVED = frozenset(
    {"api", "assets", "pyodide", "tools", "impressum", "datenschutz", "mod"}
    | {"nutzungsbedingungen", "ueber", "about", "imprint", "privacy", "favicon"}
)
# Titles and short texts: one line, a sensible length, no markup (they are escaped anyway).
TITLE_MAX = 80
SUMMARY_MAX = 200
LANGS = ("de", "en")

NAMES = {
    "de": {
        shapes.TRIANGLE: "Dreieck",
        shapes.SQUARE: "Quadrat",
        shapes.CIRCLE: "Kreis",
    },
    "en": {
        shapes.TRIANGLE: "triangle",
        shapes.SQUARE: "square",
        shapes.CIRCLE: "circle",
    },
}
# The shape with its article, for the task: "ein Dreieck", "a triangle".
WITH_ARTICLE = {
    "de": {
        shapes.TRIANGLE: "ein Dreieck",
        shapes.SQUARE: "ein Quadrat",
        shapes.CIRCLE: "einen Kreis",
    },
    "en": {
        shapes.TRIANGLE: "a triangle",
        shapes.SQUARE: "a square",
        shapes.CIRCLE: "a circle",
    },
}
OR = {"de": "oder", "en": "or"}


class Unfit(ValueError):
    """A definition or its parameters are not what a kind takes. The text says which field."""


@dataclass(frozen=True)
class Definition:
    """A competition made on the moderation page, as it is kept: what it is, what it is called,
    and whether the site shows it. Never a seed, never a label."""

    slug: str
    kind: str
    params: dict
    title: dict[str, str]
    summary: dict[str, str] = field(default_factory=dict)
    public: bool = False
    created: str = ""

    def as_json(self) -> dict:
        return {
            "slug": self.slug,
            "kind": self.kind,
            "params": self.params,
            "title": self.title,
            "summary": self.summary,
            "public": self.public,
            "created": self.created,
        }


def listed(words: list[str], lang: str) -> str:
    """ "a, b or c" in *lang*."""
    if len(words) == 1:
        return words[0]
    return ", ".join(words[:-1]) + f" {OR[lang]} " + words[-1]


def npz_bytes(arrays: dict[str, np.ndarray]) -> bytes:
    """The file of pictures, byte for byte the same for the same arrays (tools/make_data.py)."""
    import make_data  # imports tools/build.py, which imports this file: so only when drawing

    return make_data.npz_bytes(arrays)


def flag(params: dict, name: str) -> bool:
    value = params.get(name, False)
    if not isinstance(value, bool):
        raise Unfit(f"{name}: yes or no")
    return value


def pictures_text(lang: str, said: str, distractors: bool, faded: bool) -> str:
    """The paragraph that says what a picture shows (trusted HTML)."""
    if lang == "de":
        parts = [
            f"Jedes Bild zeigt {said}, 32&nbsp;×&nbsp;32 Pixel in Graustufen."
        ]
        if distractors:
            parts.append(
                "Im Bild liegen außerdem mehrere Kreise, manche hinter der Form und manche davor, "
                "in denselben Grautönen wie die Form."
            )
        if faded:
            parts.append(
                "Der Kontrast ist von Bild zu Bild verschieden stark verringert."
            )
        if not distractors and not faded:
            parts.append(
                "Sonst liegt nichts im Bild: Die Form ist immer ganz zu sehen, als Umriss oder "
                "gefüllt, hell auf dunkel oder dunkel auf hell."
            )
    else:
        parts = [f"Each image shows {said}, 32&nbsp;×&nbsp;32 pixels in grey."]
        if distractors:
            parts.append(
                "There are several circles in it as well, some behind the shape and some in front "
                "of it, in the same greys as the shape."
            )
        if faded:
            parts.append(
                "The contrast is reduced by a different amount from image to image."
            )
        if not distractors and not faded:
            parts.append(
                "Nothing else is in the image: the shape is always entirely visible, as an "
                "outline or filled, light on dark or dark on light."
            )
    return "<p>" + "\n".join(parts) + "</p>"


DATA_TEXT = {
    "de": """<h2>Die Bilder</h2>
{{pictures}}

<h2 id="format">Format der Datei</h2>
<p><code>{{name}}</code> ist ein NumPy-Archiv: eine ZIP-Datei, in der jedes Feld als eigene
<code>.npy</code>-Datei liegt. <code>np.load</code> öffnet sie, und jedes Feld kommt als Array heraus:</p>
<pre tabindex="0"><code>import numpy as np

data = np.load("{{name}}")
x_train = data["x_train"]  # ({{n_train}}, 32, 32), uint8
y_train = data["y_train"]  # ({{n_train}},), {ytype}
x_test = data["x_test"]  # ({{n_test}}, 32, 32), uint8</code></pre>
<ul>
<li><code>x_train</code> sind die {{n_train}} Trainingsbilder. <code>x_train[i]</code> ist ein Bild aus
32 Zeilen und 32 Spalten; jeder Eintrag ist ein Grauwert von <code>0</code> (schwarz) bis
<code>255</code> (weiß).</li>
<li><code>y_train</code> sind ihre Labels, eines je Bild: {labels}</li>
<li><code>x_test</code> sind die {{n_test}} Testbilder, aufgebaut wie <code>x_train</code>. Labels dazu
gibt es nicht. <code>x_test[i]</code> ist der Testfall mit dem <code>index</code>&nbsp;<code>i</code>
der Abgabe.</li>
</ul>
<p>Die Bilder sind <code>uint8</code>. Ein Netz rechnet mit Kommazahlen: Wandle die Bilder
vorher um und teile sie durch 255.</p>""",
    "en": """<h2>The images</h2>
{{pictures}}

<h2 id="format">Format of the file</h2>
<p><code>{{name}}</code> is a NumPy archive: a ZIP file that holds each array as a
<code>.npy</code> file of its own. <code>np.load</code> opens it, and each array comes out of it:</p>
<pre tabindex="0"><code>import numpy as np

data = np.load("{{name}}")
x_train = data["x_train"]  # ({{n_train}}, 32, 32), uint8
y_train = data["y_train"]  # ({{n_train}},), {ytype}
x_test = data["x_test"]  # ({{n_test}}, 32, 32), uint8</code></pre>
<ul>
<li><code>x_train</code> are the {{n_train}} training images. <code>x_train[i]</code> is one image of
32 rows and 32 columns; each entry is a grey value from <code>0</code> (black) to
<code>255</code> (white).</li>
<li><code>y_train</code> are their labels, one for each image: {labels}</li>
<li><code>x_test</code> are the {{n_test}} test images, built like <code>x_train</code>. There are no
labels for them. <code>x_test[i]</code> is the test case with the <code>index</code>&nbsp;<code>i</code>
of a submission.</li>
</ul>
<p>The images are <code>uint8</code>. A network computes with floating-point numbers: convert
the images first and divide them by 255.</p>""",
}

TASK_HEAD = {
    "de": """<h2>Die Bilder</h2>
{pictures}
<p>Wie die Datei <code>{name}</code> aufgebaut ist und wie du sie liest, steht auf der Seite
<a href="{data}">Daten</a>. Dort kannst du auch alle Bilder durchblättern.</p>

{format}
""",
    "en": """<h2>The images</h2>
{pictures}
<p>How the file <code>{name}</code> is built and how to read it is on the page
<a href="{data}">Data</a>. There you can page through all images, too.</p>

{format}
""",
}


def escaped(text: str) -> str:
    """*text* as part of a template that str.format() fills later: braces doubled."""
    return text.replace("{", "{{").replace("}", "}}")


@dataclass(frozen=True)
class Kind:
    """One kind of competition: its name, what the moderation page calls it, and the three
    things that make a competition of it from its parameters."""

    name: str
    label: str
    check: Callable[[dict], dict]
    contract: Callable[[dict], Contract]
    texts: Callable[[dict], tuple[dict, dict, dict, dict, dict]]
    generate: Callable[
        [dict], Callable[[int, int, int, int], tuple[bytes, bytes]]
    ]
    examples: dict[str, str]


# ------------------------------------------------------------------------ formen


def check_formen(params: dict) -> dict:
    """The parameters of a classification of shapes, as they are kept: the shapes in the order
    of SHAPES, at least two of them; circles in the way and faded contrast, each yes or no."""
    chosen = params.get("formen")
    if not isinstance(chosen, list) or not all(
        isinstance(shape, str) for shape in chosen
    ):
        raise Unfit("formen: a list of shapes")
    if len(set(chosen)) != len(chosen) or not set(chosen) <= set(shapes.SHAPES):
        raise Unfit(f"formen: some of {', '.join(shapes.SHAPES)}, each once")
    if len(chosen) < 2:
        raise Unfit("formen: at least two")
    extra = set(params) - {"formen", "stoerkreise", "kontrast"}
    if extra:
        raise Unfit(f"unknown parameters: {', '.join(sorted(extra))}")
    return {
        "formen": [shape for shape in shapes.SHAPES if shape in chosen],
        "stoerkreise": flag(params, "stoerkreise"),
        "kontrast": flag(params, "kontrast"),
    }


def contract_formen(params: dict) -> Contract:
    return Contract.classification(rows=TEST, classes=len(params["formen"]))


def texts_formen(params: dict) -> tuple[dict, dict, dict, dict, dict]:
    """PICTURES, TEXT, DATA_TEXT, the summary and the class names, per language."""
    chosen = params["formen"]
    k = len(chosen)
    pictures, text, data_text, summary, names = {}, {}, {}, {}, {}
    for lang in LANGS:
        names[lang] = tuple(NAMES[lang][shape] for shape in chosen)
        said = listed([WITH_ARTICLE[lang][shape] for shape in chosen], lang)
        pictures[lang] = pictures_text(
            lang, said, params["stoerkreise"], params["kontrast"]
        )
        classes = listed(
            [
                f"{WITH_ARTICLE[lang][shape]} ({'Klasse' if lang == 'de' else 'class'} <code>{number}</code>)"
                for number, shape in enumerate(chosen)
            ],
            lang,
        )
        top = k - 1
        if lang == "de":
            task = f"""<h2>Aufgabe</h2>
<p>Sage für jedes der {{n_test}} Testbilder voraus, welche Form es zeigt: {escaped(classes)}.
Gewertet wird nach <strong>Accuracy</strong> auf allen Testbildern; bei Gleichstand entscheidet
Macro-F1, danach die frühere Abgabe. Die Bestenliste zeigt beide Zahlen nur für die Hälfte der
Testbilder.</p>

"""
            tail = f"""
<h2>Die Datei schreiben</h2>
<p>Ist <code>pred</code> deine Vorhersage für jedes Testbild, in der Reihenfolge von
<code>x_test</code> und als ganze Zahlen, dann schreibt polars die Datei so:</p>
<pre tabindex="0"><code>import polars as pl

pl.DataFrame({{{{"index": range(len(pred)), "class": pred}}}}).write_csv("submission.csv")</code></pre>
<p>Gibt dein Modell Wahrscheinlichkeiten aus, entscheide dich vorher: In der Datei stehen nur
die ganzen Zahlen von <code>0</code> bis <code>{top}</code>, kein <code>0.0</code>, kein
<code>0.73</code>, kein <code>True</code> und kein Wort.</p>"""
            labels = (
                listed(
                    [
                        f"<code>{number}</code> für {WITH_ARTICLE[lang][shape]}"
                        for number, shape in enumerate(chosen)
                    ],
                    lang,
                )
                + ", genau wie in der Abgabe. Alle Klassen kommen gleich oft vor (bis auf eins)."
            )
            summary[lang] = (
                f"Bildklassifikation mit {k} Klassen. Metrik: Accuracy."
            )
        else:
            task = f"""<h2>Task</h2>
<p>Predict for each of the {{n_test}} test images which shape it shows: {escaped(classes)}.
Submissions are ranked by <strong>accuracy</strong> on all test images; ties are broken by
macro F1 and then by submission time. The leaderboard shows both numbers for half of the test
images only.</p>

"""
            tail = f"""
<h2>Writing the file</h2>
<p>If <code>pred</code> is your prediction for every test image, in the order of
<code>x_test</code> and as whole numbers, polars writes the file like this:</p>
<pre tabindex="0"><code>import polars as pl

pl.DataFrame({{{{"index": range(len(pred)), "class": pred}}}}).write_csv("submission.csv")</code></pre>
<p>If your model puts out probabilities, decide first: the file holds only the whole numbers
from <code>0</code> to <code>{top}</code>, no <code>0.0</code>, no <code>0.73</code>, no
<code>True</code> and no word.</p>"""
            labels = (
                listed(
                    [
                        f"<code>{number}</code> for {WITH_ARTICLE[lang][shape]}"
                        for number, shape in enumerate(chosen)
                    ],
                    lang,
                )
                + ", exactly as in a submission. All classes occur equally often (to within one)."
            )
            summary[lang] = (
                f"Image classification with {k} classes. Metric: accuracy."
            )
        text[lang] = task + TASK_HEAD[lang] + tail
        data_text[lang] = DATA_TEXT[lang].format(
            ytype="uint8", labels=escaped(labels)
        )
    return pictures, text, data_text, summary, names


def generate_formen(
    params: dict,
) -> Callable[[int, int, int, int], tuple[bytes, bytes]]:
    chosen = tuple(params["formen"])

    def generate(
        train: int, test: int, train_seed: int, test_seed: int
    ) -> tuple[bytes, bytes]:
        x_train, y_train, _ = shapes.draw(
            train_seed, train, chosen, params["stoerkreise"], params["kontrast"]
        )
        x_test, y_test, _ = shapes.draw(
            test_seed, test, chosen, params["stoerkreise"], params["kontrast"]
        )
        archive = npz_bytes(
            {
                "x_train": x_train,
                "y_train": y_train.astype(np.uint8),
                "x_test": x_test,
            }
        )
        contract = Contract.classification(rows=test, classes=len(chosen))
        return archive, contract.write(int(c) for c in y_test)

    return generate


# ----------------------------------------------------------------------- flaeche


def check_flaeche(params: dict) -> dict:
    """The parameters of the area of a triangle: circles in the way and faded contrast."""
    extra = set(params) - {"stoerkreise", "kontrast"}
    if extra:
        raise Unfit(f"unknown parameters: {', '.join(sorted(extra))}")
    return {
        "stoerkreise": flag(params, "stoerkreise"),
        "kontrast": flag(params, "kontrast"),
    }


def contract_flaeche(params: dict) -> Contract:  # noqa: ARG001  (one contract for all)
    return Contract.regression(rows=TEST)


def texts_flaeche(params: dict) -> tuple[dict, dict, dict, dict, dict]:
    config = shapes.Config()
    low, high = int(config.area_min), int(config.area_max)
    pictures, text, data_text, summary = {}, {}, {}, {}
    for lang in LANGS:
        pictures[lang] = pictures_text(
            lang,
            WITH_ARTICLE[lang][shapes.TRIANGLE],
            params["stoerkreise"],
            params["kontrast"],
        )
        if lang == "de":
            whole = (
                " Gemeint ist das ganze Dreieck, wie es gezeichnet wurde, auch wo ein Kreis davor liegt."
                if params["stoerkreise"]
                else ""
            )
            task = f"""<h2>Aufgabe</h2>
<p>Schätze für jedes der {{n_test}} Testbilder den Flächeninhalt des Dreiecks, in Pixeln² (ein
Pixel ist ein Quadrat der Seitenlänge 1). Die Flächen liegen gleichverteilt zwischen
{low} und {high}.{whole} Gewertet wird nach <strong>RMSE</strong> auf allen Testbildern, der Wurzel
aus dem mittleren quadratischen Fehler: kleiner ist besser. Bei Gleichstand entscheidet der MAE,
der mittlere absolute Fehler, danach die frühere Abgabe. Die Bestenliste zeigt beide Zahlen nur für
die Hälfte der Testbilder.</p>

"""
            tail = """
<h2>Die Datei schreiben</h2>
<p>Ist <code>pred</code> deine Vorhersage für jedes Testbild, in der Reihenfolge von
<code>x_test</code> und als Kommazahlen, dann schreibt polars die Datei so:</p>
<pre tabindex="0"><code>import polars as pl

pl.DataFrame({{"index": range(len(pred)), "target": pred}}).write_csv("submission.csv")</code></pre>
<p>Jeder Wert ist eine endliche Zahl mit Punkt als Dezimaltrennzeichen: kein <code>nan</code>,
kein <code>inf</code> und kein Komma.</p>"""
            labels = (
                "der Flächeninhalt des Dreiecks in Pixeln², als <code>float32</code>, "
                "genau wie in der Abgabe."
            )
            summary[lang] = (
                "Regression: den Flächeninhalt des Dreiecks schätzen. Metrik: RMSE."
            )
        else:
            whole = (
                " What counts is the whole triangle as it was drawn, also where a circle lies in front of it."
                if params["stoerkreise"]
                else ""
            )
            task = f"""<h2>Task</h2>
<p>Estimate for each of the {{n_test}} test images the area of the triangle, in pixels² (a pixel
is a square of side 1). The areas are uniform between {low} and {high}.{whole} Submissions are
ranked by <strong>RMSE</strong> on all test images, the root of the mean squared error: smaller
is better. Ties are broken by the MAE, the mean absolute error, and then by submission time. The
leaderboard shows both numbers for half of the test images only.</p>

"""
            tail = """
<h2>Writing the file</h2>
<p>If <code>pred</code> is your prediction for every test image, in the order of
<code>x_test</code> and as floating-point numbers, polars writes the file like this:</p>
<pre tabindex="0"><code>import polars as pl

pl.DataFrame({{"index": range(len(pred)), "target": pred}}).write_csv("submission.csv")</code></pre>
<p>Every value is a finite number with a point as decimal separator: no <code>nan</code>, no
<code>inf</code> and no comma.</p>"""
            labels = (
                "the area of the triangle in pixels², as <code>float32</code>, "
                "exactly as in a submission."
            )
            summary[lang] = (
                "Regression: estimate the area of the triangle. Metric: RMSE."
            )
        text[lang] = task + TASK_HEAD[lang] + tail
        data_text[lang] = DATA_TEXT[lang].format(
            ytype="float32", labels=escaped(labels)
        )
    return pictures, text, data_text, summary, {}


def generate_flaeche(
    params: dict,
) -> Callable[[int, int, int, int], tuple[bytes, bytes]]:
    def generate(
        train: int, test: int, train_seed: int, test_seed: int
    ) -> tuple[bytes, bytes]:
        one = (shapes.TRIANGLE,)
        x_train, _, area_train = shapes.draw(
            train_seed, train, one, params["stoerkreise"], params["kontrast"]
        )
        x_test, _, area_test = shapes.draw(
            test_seed, test, one, params["stoerkreise"], params["kontrast"]
        )
        archive = npz_bytes(
            {
                "x_train": x_train,
                "y_train": area_train.astype(np.float32),
                "x_test": x_test,
            }
        )
        contract = Contract.regression(rows=test)
        return archive, contract.write(
            float(value) for value in area_test.astype(np.float32)
        )

    return generate


KINDS = {
    "formen": Kind(
        name="formen",
        label="Formen erkennen (Klassifikation)",
        check=check_formen,
        contract=contract_formen,
        texts=texts_formen,
        generate=generate_formen,
        examples={"de": "examples/nullen.py", "en": "examples/zeros.py"},
    ),
    "flaeche": Kind(
        name="flaeche",
        label="Flächeninhalt schätzen (Regression)",
        check=check_flaeche,
        contract=contract_flaeche,
        texts=texts_flaeche,
        generate=generate_flaeche,
        examples={"de": "examples/mittelwert.py", "en": "examples/mean.py"},
    ),
}


def checked(record: dict, taken: frozenset[str] = frozenset()) -> Definition:
    """A definition as it may be kept, from what a request or a file says: every field checked,
    the parameters as the kind keeps them. *taken* are slugs that exist already. Raises Unfit
    with the field that is wrong."""
    if not isinstance(record, dict):
        raise Unfit("not a definition")
    extra = set(record) - {
        "slug",
        "kind",
        "params",
        "title",
        "summary",
        "public",
        "created",
    }
    if extra:
        raise Unfit(f"unknown fields: {', '.join(sorted(extra))}")
    slug = record.get("slug")
    if not isinstance(slug, str) or not SLUG.fullmatch(slug):
        raise Unfit(
            "slug: 3 to 24 lower-case letters and digits, a letter first"
        )
    if slug in RESERVED or slug in taken:
        raise Unfit("slug: taken")
    kind = KINDS.get(record.get("kind", ""))
    if kind is None:
        raise Unfit(f"kind: one of {', '.join(KINDS)}")
    params = record.get("params")
    if not isinstance(params, dict):
        raise Unfit("params: an object")
    params = kind.check(params)
    titles: dict[str, dict[str, str]] = {}
    for name, longest, needed in (
        ("title", TITLE_MAX, True),
        ("summary", SUMMARY_MAX, False),
    ):
        given = record.get(name, {})
        if not isinstance(given, dict) or set(given) - set(LANGS):
            raise Unfit(f"{name}: one text per language ({', '.join(LANGS)})")
        found = {}
        for lang in LANGS:
            text = given.get(lang, "")
            if not isinstance(text, str):
                raise Unfit(f"{name}: text")
            if text != text.strip() or "\n" in text or "\r" in text:
                raise Unfit(f"{name}: one line, without spaces at its ends")
            if len(text) > longest or (needed and not text):
                raise Unfit(f"{name}: 1 to {longest} characters")
            if any(ord(c) < 32 or 0x7F <= ord(c) < 0xA0 for c in text):
                raise Unfit(f"{name}: no control characters")
            if text:
                found[lang] = text
        titles[name] = found
    public = record.get("public", False)
    if not isinstance(public, bool):
        raise Unfit("public: yes or no")
    created = record.get("created", "")
    if not isinstance(created, str):
        raise Unfit("created: a moment")
    if created:
        try:
            moment = dt.datetime.fromisoformat(created)
        except ValueError:
            raise Unfit("created: a moment") from None
        if moment.utcoffset() != dt.timedelta(0):
            raise Unfit("created: in UTC")
    return Definition(
        slug=slug,
        kind=kind.name,
        params=params,
        title=titles["title"],
        summary=titles["summary"],
        public=public,
        created=created,
    )


def make(definition: Definition) -> Contest:
    """The competition of *definition* as the object every competition is. Requires a
    definition that checked() returned."""
    kind = KINDS[definition.kind]
    params = kind.check(definition.params)
    pictures, text, data_text, summary, names = kind.texts(params)
    competition = Competition(
        slug=definition.slug,
        languages=LANGS,
        title=dict(definition.title),
        summary={
            lang: definition.summary.get(lang) or summary[lang]
            for lang in LANGS
        },
        course=COURSE,
        course_lang="de",
        training=f"data/{definition.slug}.npz",
        contract=kind.contract(params),
        example=kind.examples,
        class_names=names or None,
        picture=PICTURE,
        data_license=LICENSE,
    )
    return Contest(
        COMPETITION=competition,
        PICTURES=pictures,
        TEXT=text,
        DATA_TEXT=data_text,
        HERE=HOME,
        examples={
            lang: (HOME / name).read_text(encoding="utf-8")
            for lang, name in kind.examples.items()
        },
        sample_file=None,
        generate=kind.generate(params),
        recipe=(ROOT / "tools" / "shapes.py",),
        brought_first_run=False,
        public=definition.public,
        origin="moderation",
        kind=kind.name,
        params=params,
    )


def example_path(kind: str, lang: str) -> Path:
    return HOME / KINDS[kind].examples[lang]

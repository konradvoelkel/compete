"""Challenges: competitions made on the moderation page from a generator, a task and an example
(DEVELOPMENT_PLAN.md §47; the owner's wish of 2026-11-23).

A challenge is one file on the server (service/competitions.py), an Entry:

* fixed once it is made: its slug, its task and the task's number: "exclusive" with k classes
  (one per case), "inclusive" with k classes (each there or not), "regression" with d values;
* its generator: Python with numpy, a function generate(seed) returning the four arrays
  x_train, y_train, x_test, y_test. Changing it ends the current run (service/draw.py);
* its example model (train(x, y), predict(x), §27), its texts in each language, its class
  names, and whether the site shows it;
* what the draw found when it last ran the generator, with seed 0, which no run has: the facts
  of its data (sizes, shapes, number types) and the pictures of its sharing card. Only the draw
  writes these, after running the generator in a process of its own (service/generate.py); the
  web process, the moderation page and the scorer only read them, and none of them runs the
  generator (§47.4).

Everything else is derived from these: the contract a submission is checked against (the size of
the test set, the columns, the labels' float type), the metrics (tools/contest.py, METRICS), what
a model gets in the browser (web/harness.py) and the text of every page. No seed and no label is
part of an entry.
"""

from __future__ import annotations

import ast
import base64
import binascii
import datetime as dt
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from contest import CARD_PICTURES, Contest, npz_bytes
from contract import FLOATS, WIDTH_MAX, Contract, Kind
from sitelib import ROOT, Competition, DataLicense, esc

# Where the templates lie: one directory each, with vorlage.json, generator.py and beispiel.py.
TEMPLATES = ROOT / "vorlagen"
COURSE = "Einführung in Deep Learning – HHU Düsseldorf"
LICENSE = DataLicense(
    name="CC BY 4.0",
    url="https://creativecommons.org/licenses/by/4.0/",
    holder="Konrad Völkel",
)
LANGS = ("de", "en")
# A slug from the moderation page: lower-case letters and digits, starting with a letter, three
# to twenty-four of them. Not one the site uses for itself.
SLUG = re.compile(r"[a-z][a-z0-9]{2,23}")
RESERVED = frozenset(
    {"api", "assets", "pyodide", "tools", "impressum", "datenschutz", "mod"}
    | {"nutzungsbedingungen", "ueber", "about", "imprint", "privacy", "favicon"}
)
TITLE_MAX = 80
SUMMARY_MAX = 200
DESCRIPTION_MAX = 4_000
CLASS_NAME_MAX = 40
# A generator or an example, in bytes of UTF-8.
CODE_MAX = 100_000
# The four arrays of one draw together, in bytes (§47.8 Nr. 7).
DATA_MAX = 50_000_000
# The tasks, by the names entries and requests use, and the contract each makes.
TASKS = {
    "exclusive": Kind.CLASSIFICATION,
    "inclusive": Kind.INCLUSIVE,
    "regression": Kind.REGRESSION,
}
# What generate() returns, and what of it is published.
ARRAYS = ("x_train", "y_train", "x_test", "y_test")
PUBLIC = ("x_train", "y_train", "x_test")
INTEGERS = ("uint8", "uint16", "uint32", "int8", "int16", "int32", "int64")
X_TYPES = (*INTEGERS, *FLOATS)
# The seed of the sharing card and of the check when a generator is saved: no run has it, since
# a typed seed has at least twenty digits and a rolled one 128 bits.
ILLUSTRATION_SEED = 0
# How many axes a case of x may have: a picture has two, a coloured one three.
X_AXES = 4
# The fields of an entry: fixed when it is made, changed on its page, and what the draw finds.
FIXED = ("slug", "task", "size")
EDITABLE = (
    "generator",
    "example",
    "title",
    "summary",
    "description",
    "class_names",
)
DERIVED = ("facts", "illustration")
STATE = ("public", "created", "brought_first_run")


class Unfit(ValueError):
    """An entry, a request or a generator's output is not what a challenge takes. The text names
    the field or the array."""


@dataclass(frozen=True)
class Facts:
    """What a generator draws, as the draw found it with seed 0: the same for every seed, or a
    draw refuses the run (service/draw.py)."""

    n_train: int
    n_test: int
    x_shape: tuple[int, ...]
    x_dtype: str
    y_dtype: str

    def as_json(self) -> dict:
        return {
            "n_train": self.n_train,
            "n_test": self.n_test,
            "x_shape": list(self.x_shape),
            "x_dtype": self.x_dtype,
            "y_dtype": self.y_dtype,
        }

    @classmethod
    def from_json(cls, record: object) -> Facts:
        if not isinstance(record, dict) or set(record) != {
            "n_train",
            "n_test",
            "x_shape",
            "x_dtype",
            "y_dtype",
        }:
            raise Unfit("facts: not the facts of a draw")
        n_train, n_test, shape = (
            record["n_train"],
            record["n_test"],
            record["x_shape"],
        )
        if not (
            type(n_train) is int
            and type(n_test) is int
            and 1 <= n_train
            and 1 <= n_test < 10**9
            and isinstance(shape, list)
            and len(shape) < X_AXES
            and all(type(n) is int and n >= 1 for n in shape)
            and record["x_dtype"] in X_TYPES
            and record["y_dtype"] in (*INTEGERS, "bool", *FLOATS)
        ):
            raise Unfit("facts: not the facts of a draw")
        return cls(
            n_train, n_test, tuple(shape), record["x_dtype"], record["y_dtype"]
        )

    @property
    def picture(self) -> tuple[int, int] | None:
        """Height and width where each case of x is a picture: bytes, two axes."""
        if self.x_dtype == "uint8" and len(self.x_shape) == 2:
            return (self.x_shape[0], self.x_shape[1])
        return None


@dataclass(frozen=True)
class Entry:
    """A challenge as it is kept. Never a seed, never a label."""

    slug: str
    task: str
    size: int
    generator: str
    example: str
    title: dict[str, str]
    summary: dict[str, str] = field(default_factory=dict)
    description: dict[str, str] = field(default_factory=dict)
    class_names: dict[str, tuple[str, ...]] = field(default_factory=dict)
    public: bool = False
    created: str = ""
    facts: Facts | None = None
    illustration: tuple[bytes, ...] = ()
    # Whether its run 1 came with the repository (geomforms1, §43.6, §47.6): then run 1 has no
    # file in the history and its labels lie where they always lay, until it is reset. Only an
    # entry of the repository says so; no request can.
    brought_first_run: bool = False

    @property
    def kind(self) -> Kind:
        return TASKS[self.task]

    def contract(self) -> Contract:
        """The contract of a submission, from the task and the facts of the generator's draw.
        Requires facts."""
        if self.facts is None:
            raise Unfit(f"{self.slug}: no facts yet, the generator has not run")
        return contract_of(self.task, self.size, self.facts)

    def editable(self) -> dict:
        """The fields its page may change, as a request carries them."""
        return {
            "generator": self.generator,
            "example": self.example,
            "title": dict(self.title),
            "summary": dict(self.summary),
            "description": dict(self.description),
            "class_names": {
                lang: list(names) for lang, names in self.class_names.items()
            },
        }

    def as_json(self) -> dict:
        return {
            "slug": self.slug,
            "task": self.task,
            "size": self.size,
            **self.editable(),
            "public": self.public,
            "created": self.created,
            "facts": None if self.facts is None else self.facts.as_json(),
            "illustration": [
                base64.b64encode(picture).decode("ascii")
                for picture in self.illustration
            ],
            "brought_first_run": self.brought_first_run,
        }


def contract_of(task: str, size: int, facts: Facts) -> Contract:
    kind = TASKS[task]
    if kind is Kind.CLASSIFICATION:
        return Contract.classification(rows=facts.n_test, classes=size)
    if kind is Kind.INCLUSIVE:
        return Contract.inclusive(rows=facts.n_test, classes=size)
    return Contract.regression(
        rows=facts.n_test, targets=size, dtype=facts.y_dtype
    )


# ------------------------------------------------------------------ checking the fields


def control_free(text: str, allowed: str = "") -> bool:
    return not any(
        (ord(c) < 32 or 0x7F <= ord(c) < 0xA0) and c not in allowed
        for c in text
    )


def one_line(value: object, name: str, longest: int, needed: bool) -> str:
    if not isinstance(value, str):
        raise Unfit(f"{name}: text")
    if value != value.strip() or "\n" in value or "\r" in value:
        raise Unfit(f"{name}: one line, without spaces at its ends")
    if len(value) > longest or (needed and not value):
        raise Unfit(f"{name}: 1 to {longest} characters")
    if not control_free(value):
        raise Unfit(f"{name}: no control characters")
    return value


def per_language(
    value: object, name: str, check: Callable[[object, str], object]
) -> dict:
    """One value per language, each checked; a language may be missing where *check* allows
    it to be empty, and is then left out."""
    if not isinstance(value, dict) or set(value) - set(LANGS):
        raise Unfit(f"{name}: one per language ({', '.join(LANGS)})")
    found = {}
    for lang in LANGS:
        checked_value = check(value.get(lang, ""), f"{name}.{lang}")
        if checked_value:
            found[lang] = checked_value
    return found


def paragraphs(value: object, name: str) -> str:
    """Plain text in paragraphs (§47.8 Nr. 6): line breaks are its only markup. A line ends
    with LF; whoever sends a form turns CRLF into LF first."""
    if not isinstance(value, str):
        raise Unfit(f"{name}: text")
    if len(value) > DESCRIPTION_MAX:
        raise Unfit(f"{name}: at most {DESCRIPTION_MAX} characters")
    if value != value.strip() or not control_free(value, "\n"):
        raise Unfit(f"{name}: plain text, without spaces at its ends")
    return value


def code(value: object, name: str, functions: tuple[str, ...]) -> str:
    """A Python file: at most CODE_MAX bytes, LF line ends, and defining each of *functions* at
    its top level. It is parsed, never run, here."""
    if not isinstance(value, str):
        raise Unfit(f"{name}: text")
    if len(value.encode("utf-8")) > CODE_MAX:
        raise Unfit(f"{name}: at most {CODE_MAX} bytes")
    if not control_free(value, "\n\t"):
        raise Unfit(f"{name}: no control characters, lines end with LF")
    try:
        tree = ast.parse(value, filename=f"{name}.py")
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        line = getattr(error, "lineno", None)
        raise Unfit(
            f"{name}: not Python"
            + (f" (line {line})" if isinstance(line, int) else "")
        ) from None
    defined = {
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    }
    missing = [function for function in functions if function not in defined]
    if missing:
        raise Unfit(f"{name}: no function {', '.join(missing)}")
    return value


def task_and_size(task: object, size: object) -> tuple[str, int]:
    if not isinstance(task, str) or task not in TASKS:
        raise Unfit(f"task: one of {', '.join(TASKS)}")
    least = 1 if task == "regression" else 2
    if type(size) is not int or not least <= size <= WIDTH_MAX:
        what = "values" if task == "regression" else "classes"
        raise Unfit(f"size: {least} to {WIDTH_MAX} {what}")
    return task, size


def names_of(value: object, task: str, size: int) -> dict[str, tuple[str, ...]]:
    """The class names of a classification, *size* per language; none for a regression."""
    if task == "regression":
        if value not in ({}, None):
            raise Unfit("class_names: a regression has no classes")
        return {}
    if not isinstance(value, dict) or set(value) != set(LANGS):
        raise Unfit(
            f"class_names: {size} names per language ({', '.join(LANGS)})"
        )
    found = {}
    for lang in LANGS:
        names = value[lang]
        if not isinstance(names, list | tuple) or len(names) != size:
            raise Unfit(f"class_names.{lang}: {size} names")
        found[lang] = tuple(
            one_line(name, f"class_names.{lang}", CLASS_NAME_MAX, True)
            for name in names
        )
    return found


def fields_of(record: dict, task: str, size: int) -> dict:
    """The fields of EDITABLE in *record*, checked."""
    return {
        "generator": code(record.get("generator"), "generator", ("generate",)),
        "example": code(record.get("example"), "example", ("train", "predict")),
        "title": per_language(
            record.get("title"),
            "title",
            lambda value, name: one_line(value, name, TITLE_MAX, True),
        ),
        "summary": per_language(
            record.get("summary", {}),
            "summary",
            lambda value, name: one_line(value, name, SUMMARY_MAX, False),
        ),
        "description": per_language(
            record.get("description", {}), "description", paragraphs
        ),
        "class_names": names_of(record.get("class_names", {}), task, size),
    }


def slug_of(value: object, taken: frozenset[str]) -> str:
    if not isinstance(value, str) or not SLUG.fullmatch(value):
        raise Unfit(
            "slug: 3 to 24 lower-case letters and digits, a letter first"
        )
    if value in RESERVED or value in taken:
        raise Unfit("slug: taken")
    return value


def request_fields(record: object, new: bool) -> dict:
    """What a request of the moderation page may carry for an entry, checked: for a new one
    (*new*) the fixed fields and the editable ones, for an existing one the editable ones. Whether
    a slug is free only the draw can say. Raises Unfit."""
    if not isinstance(record, dict):
        raise Unfit("not the fields of a challenge")
    allowed = set(EDITABLE) | (set(FIXED) if new else set())
    extra = set(record) - allowed
    if extra:
        raise Unfit(f"unknown fields: {', '.join(sorted(extra))}")
    if new:
        slug_of(record.get("slug"), frozenset())
        task, size = task_and_size(record.get("task"), record.get("size"))
        return {
            "slug": record["slug"],
            "task": task,
            "size": size,
            **fields_of(record, task, size),
        }
    if set(record) != set(EDITABLE):
        raise Unfit(f"the fields {', '.join(EDITABLE)}")
    # The class names are counted against the task, which only the entry knows: here their
    # form, in the draw their number (edited()).
    found = fields_of({**record, "class_names": {}}, "regression", 1)
    names = record["class_names"]
    if not isinstance(names, dict) or set(names) - set(LANGS):
        raise Unfit("class_names: names per language")
    for lang, listed_names in names.items():
        if not isinstance(listed_names, list | tuple):
            raise Unfit(f"class_names.{lang}: a list of names")
        for name in listed_names:
            one_line(name, f"class_names.{lang}", CLASS_NAME_MAX, True)
    return {**found, "class_names": names}


def checked(record: object, taken: frozenset[str] = frozenset()) -> Entry:
    """An entry as it may be kept, from what a file says: every field checked. *taken* are slugs
    that exist already. Raises Unfit with the field that is wrong."""
    if not isinstance(record, dict):
        raise Unfit("not an entry")
    extra = set(record) - {*FIXED, *EDITABLE, *DERIVED, *STATE}
    if extra:
        raise Unfit(f"unknown fields: {', '.join(sorted(extra))}")
    slug = slug_of(record.get("slug"), taken)
    task, size = task_and_size(record.get("task"), record.get("size"))
    fields = fields_of(record, task, size)
    public = record.get("public", False)
    if not isinstance(public, bool):
        raise Unfit("public: yes or no")
    brought = record.get("brought_first_run", False)
    if not isinstance(brought, bool):
        raise Unfit("brought_first_run: yes or no")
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
    facts_record = record.get("facts")
    facts = None if facts_record is None else Facts.from_json(facts_record)
    pictures = record.get("illustration", [])
    if not isinstance(pictures, list) or len(pictures) > CARD_PICTURES:
        raise Unfit(f"illustration: at most {CARD_PICTURES} pictures")
    try:
        illustration = tuple(
            base64.b64decode(picture, validate=True) for picture in pictures
        )
    except (binascii.Error, TypeError, ValueError):
        raise Unfit("illustration: pictures in base64") from None
    if illustration and (
        facts is None
        or facts.picture is None
        or any(
            len(picture) != facts.picture[0] * facts.picture[1]
            for picture in illustration
        )
    ):
        raise Unfit("illustration: pictures of the size the facts name")
    if public and facts is None:
        raise Unfit("public: not without facts")
    if facts is not None:
        contract_of(task, size, facts)  # the facts fit the task
    return Entry(
        slug=slug,
        task=task,
        size=size,
        public=public,
        created=created,
        facts=facts,
        illustration=illustration,
        brought_first_run=brought,
        **fields,
    )


# ----------------------------------------------------------- what a generator draws


def facts_of(arrays: dict[str, np.ndarray], task: str, size: int) -> Facts:
    """The facts of a draw, where it is one a challenge of *task* and *size* takes (§47.2).
    Raises Unfit, with the array, where it is not."""
    if set(arrays) != set(ARRAYS):
        raise Unfit(
            "generate() returns exactly x_train, y_train, x_test, y_test, not "
            + ", ".join(sorted(arrays))
        )
    for name in ARRAYS:
        if not isinstance(arrays[name], np.ndarray):
            raise Unfit(f"{name}: not a numpy array")
    if sum(arrays[name].nbytes for name in ARRAYS) > DATA_MAX:
        raise Unfit(f"the four arrays take more than {DATA_MAX} bytes")
    x_train, y_train = arrays["x_train"], arrays["y_train"]
    x_test, y_test = arrays["x_test"], arrays["y_test"]
    for name in ("x_train", "x_test"):
        x = arrays[name]
        if x.dtype.name not in X_TYPES:
            raise Unfit(
                f"{name}: of type {x.dtype}, not one of {', '.join(X_TYPES)}"
            )
        if not 2 <= x.ndim <= X_AXES:
            raise Unfit(
                f"{name}: of shape {x.shape}, not (n, ...) with 1 to {X_AXES - 1} more axes"
            )
        if x.dtype.kind == "f" and not np.isfinite(x).all():
            raise Unfit(f"{name}: not finite everywhere")
    if x_test.dtype != x_train.dtype or x_test.shape[1:] != x_train.shape[1:]:
        raise Unfit("x_test: not of the type and shape of x_train")
    n_train, n_test = len(x_train), len(x_test)
    if n_train < 1 or not 1 <= n_test < 10**9:
        raise Unfit("x_train and x_test: at least one case each")
    if len(y_train) != n_train or len(y_test) != n_test:
        raise Unfit(
            "y_train and y_test: one label per case of x_train and x_test"
        )
    if y_test.dtype != y_train.dtype:
        raise Unfit("y_test: not of the type of y_train")
    kind = TASKS[task]
    for name in ("y_train", "y_test"):
        y = arrays[name]
        if kind is Kind.CLASSIFICATION:
            if y.dtype.name not in INTEGERS or y.ndim != 1:
                raise Unfit(
                    f"{name}: whole numbers of shape (n,), not {y.dtype} {y.shape}"
                )
            if len(y) and (int(y.min()) < 0 or int(y.max()) >= size):
                raise Unfit(f"{name}: classes from 0 to {size - 1}")
        elif kind is Kind.INCLUSIVE:
            if y.dtype.name not in (*INTEGERS, "bool") or y.shape[1:] != (
                size,
            ):
                raise Unfit(
                    f"{name}: 0 and 1 of shape (n, {size}), not {y.dtype} {y.shape}"
                )
            if not np.isin(y, (0, 1)).all():
                raise Unfit(f"{name}: only 0 and 1")
        else:
            rows = n_train if name == "y_train" else n_test
            wanted: tuple[int, ...] = (rows,) if size == 1 else (rows, size)
            if y.dtype.name not in FLOATS or y.shape != wanted:
                raise Unfit(
                    f"{name}: floats of shape {wanted}, not {y.dtype} {y.shape}"
                )
            if not np.isfinite(y).all():
                raise Unfit(f"{name}: not finite everywhere")
    return Facts(
        n_train=n_train,
        n_test=n_test,
        x_shape=tuple(int(n) for n in x_train.shape[1:]),
        x_dtype=x_train.dtype.name,
        y_dtype=y_train.dtype.name,
    )


def files_of(
    arrays: dict[str, np.ndarray], task: str, size: int, facts: Facts
) -> tuple[bytes, bytes]:
    """The published file of a draw (.npz, the same bytes for the same arrays) and the hidden
    labels, a file under the contract (§25). Requires arrays that facts_of() gave *facts*."""
    archive = npz_bytes({name: arrays[name] for name in PUBLIC})
    contract = contract_of(task, size, facts)
    y_test = arrays["y_test"]
    if contract.kind is Kind.REGRESSION:
        labels = contract.write(y_test.astype(np.float64).tolist())
    else:
        labels = contract.write(y_test.astype(np.int64).tolist())
    return archive, labels


def illustration_of(
    arrays: dict[str, np.ndarray], task: str, facts: Facts
) -> tuple[bytes, ...]:
    """The pictures of the sharing card: training pictures of the draw with seed 0, the classes
    taking turns where there are classes of their own. None where the cases are no pictures."""
    if facts.picture is None:
        return ()
    x_train, y_train = arrays["x_train"], arrays["y_train"]
    if TASKS[task] is Kind.CLASSIFICATION:
        groups = [list(x_train[y_train == cls]) for cls in np.unique(y_train)]
    else:
        groups = [list(x_train)]
    chosen: list[bytes] = []
    place = 0
    while len(chosen) < CARD_PICTURES and any(
        place // len(groups) < len(group) for group in groups
    ):
        group = groups[place % len(groups)]
        index = place // len(groups)
        if index < len(group):
            chosen.append(group[index].astype(np.uint8).tobytes())
        place += 1
    return tuple(chosen)


# ------------------------------------------------------------------------- the texts


def escaped(text: str) -> str:
    """*text* as part of a template that str.format() fills later: braces doubled."""
    return text.replace("{", "{{").replace("}", "}}")


def listed(words: list[str], lang: str) -> str:
    """ "a, b or c" in *lang*."""
    if len(words) == 1:
        return words[0]
    return (
        ", ".join(words[:-1])
        + (" oder " if lang == "de" else " or ")
        + words[-1]
    )


UNITS = {
    # (plural, accusative "for each ...", the name in "x_test[i] is the test ...")
    ("de", True): ("Testbilder", "jedes Testbild", "Trainingsbilder", "Bild"),
    ("de", False): (
        "Testfälle",
        "jeden Testfall",
        "Trainingsbeispiele",
        "Beispiel",
    ),
    ("en", True): (
        "test images",
        "every test image",
        "training images",
        "image",
    ),
    ("en", False): (
        "test cases",
        "every test case",
        "training examples",
        "example",
    ),
}


def described(entry: Entry, lang: str) -> str:
    """What the author says about the data, in paragraphs (trusted HTML, every word escaped)."""
    text = entry.description.get(lang) or entry.description.get(
        "de" if lang == "en" else "en", ""
    )
    return "\n".join(
        f"<p>{esc(part.strip())}</p>"
        for part in re.split(r"\n\s*\n", text)
        if part.strip()
    )


def class_list(entry: Entry, lang: str) -> str:
    word = "Klasse" if lang == "de" else "class"
    return listed(
        [
            f"{esc(name)} ({word} <code>{number}</code>)"
            for number, name in enumerate(entry.class_names[lang])
        ],
        lang,
    )


def task_text(entry: Entry, lang: str, picture: bool) -> str:
    """The section "Task" of the competition's page, with {n_test} left for the page."""
    plural, each, _, _ = UNITS[(lang, picture)]
    kind = entry.kind
    if lang == "de":
        if kind is Kind.CLASSIFICATION:
            said = (
                f"Sage für jedes der {{n_test}} {plural} voraus, zu welcher Klasse es gehört: "
                f"{escaped(class_list(entry, lang))}. Gewertet wird nach <strong>Accuracy</strong> "
                f"auf allen {plural}n; bei Gleichstand entscheidet Macro-F1, danach die frühere Abgabe."
            )
        elif kind is Kind.INCLUSIVE:
            said = (
                f"Sage für jedes der {{n_test}} {plural} voraus, welche der {entry.size} Klassen es "
                f"hat, keine, eine oder mehrere: {escaped(class_list(entry, lang))}. Gewertet wird "
                f"nach <strong>Hamming-Accuracy</strong> auf allen {plural}n, dem Anteil der Einträge, "
                "die stimmen; bei Gleichstand entscheidet Macro-F1 über die Klassen, danach die "
                "frühere Abgabe."
            )
        else:
            values = (
                "den Wert" if entry.size == 1 else f"die {entry.size} Werte"
            )
            said = (
                f"Sage für {each} {values} voraus, für alle {{n_test}}. Gewertet wird nach "
                f"<strong>MSE</strong> auf allen {plural}n, dem mittleren quadratischen Fehler: "
                "kleiner ist besser. Bei Gleichstand entscheidet der MAE, der mittlere absolute "
                "Fehler, danach die frühere Abgabe."
            )
        return (
            f"<h2>Aufgabe</h2>\n<p>{said} Die Bestenliste zeigt beide Zahlen nur für die Hälfte "
            f"der {plural}.</p>\n\n"
        )
    if kind is Kind.CLASSIFICATION:
        said = (
            f"Predict for each of the {{n_test}} {plural} which class it belongs to: "
            f"{escaped(class_list(entry, lang))}. Submissions are ranked by "
            f"<strong>accuracy</strong> on all {plural}; ties are broken by macro F1 and then by "
            "submission time."
        )
    elif kind is Kind.INCLUSIVE:
        said = (
            f"Predict for each of the {{n_test}} {plural} which of the {entry.size} classes it has, "
            f"none, one or several: {escaped(class_list(entry, lang))}. Submissions are ranked by "
            f"<strong>Hamming accuracy</strong> on all {plural}, the share of entries that are "
            "right; ties are broken by macro F1 over the classes and then by submission time."
        )
    else:
        values = "the value" if entry.size == 1 else f"the {entry.size} values"
        said = (
            f"Predict {values} of {each}, all {{n_test}} of them. Submissions are ranked by "
            f"<strong>MSE</strong> on all {plural}, the mean squared error: smaller is better. "
            "Ties are broken by the MAE, the mean absolute error, and then by submission time."
        )
    return (
        f"<h2>Task</h2>\n<p>{said} The leaderboard shows both numbers for half of the "
        f"{plural} only.</p>\n\n"
    )


def whole_numbers(size: int, lang: str) -> str:
    """The classes a file may hold, in words: "0 oder 1" for two, else "von 0 bis k − 1"."""
    if size == 2:
        return {
            "de": "<code>0</code> oder <code>1</code>",
            "en": "<code>0</code> or <code>1</code>",
        }[lang]
    return {
        "de": f"die ganzen Zahlen von <code>0</code> bis <code>{size - 1}</code>",
        "en": f"the whole numbers from <code>0</code> to <code>{size - 1}</code>",
    }[lang]


def writing_text(
    entry: Entry, contract: Contract, lang: str, picture: bool
) -> str:
    """The section "Writing the file": how polars writes a file of this contract."""
    _, each, _, _ = UNITS[(lang, picture)]
    if contract.width == 1:
        frame = f'{{{{"index": range(len(pred)), "{contract.column}": pred}}}}'
    else:
        frame = (
            f'{{{{"index": range(len(pred)), **{{{{f"{contract.column}_{{{{i}}}}": pred[:, i] '
            f"for i in range({contract.width})}}}}}}}}"
        )
    snippet = (
        "import polars as pl\n\n"
        f'pl.DataFrame({frame}).write_csv("submission.csv")'
    )
    kind = entry.kind
    if lang == "de":
        shape = (
            "als ganze Zahlen"
            if kind is Kind.CLASSIFICATION
            else (
                f"als Zeilen aus {contract.width} Einträgen 0 oder 1"
                if kind is Kind.INCLUSIVE
                else (
                    "als Kommazahlen"
                    if contract.width == 1
                    else f"als Zeilen aus {contract.width} Kommazahlen"
                )
            )
        )
        if kind is Kind.CLASSIFICATION:
            rule = (
                "Gibt dein Modell Wahrscheinlichkeiten aus, entscheide dich vorher: In der Datei "
                f"stehen nur {whole_numbers(entry.size, 'de')}, kein <code>0.0</code>, kein "
                "<code>0.73</code>, kein <code>True</code> und kein Wort."
            )
        elif kind is Kind.INCLUSIVE:
            rule = (
                "Gibt dein Modell Wahrscheinlichkeiten aus, entscheide dich vorher, etwa mit "
                "<code>(prob &gt; 0.5)</code>: In jeder Klassenspalte steht <code>0</code> oder "
                "<code>1</code>, kein <code>0.0</code>, kein <code>True</code> und kein Wort."
            )
        else:
            rule = (
                "Jeder Wert ist eine endliche Zahl mit Punkt als Dezimaltrennzeichen, endlich auch als "
                f"<code>{contract.dtype}</code>: kein <code>nan</code>, kein <code>inf</code> und "
                "kein Komma."
            )
        return (
            "\n<h2>Die Datei schreiben</h2>\n"
            f"<p>Ist <code>pred</code> deine Vorhersage für {each}, in der Reihenfolge von "
            f"<code>x_test</code> und {shape}, dann schreibt polars die Datei so:</p>\n"
            f'<pre tabindex="0"><code>{snippet}</code></pre>\n<p>{rule}</p>'
        )
    shape = (
        "as whole numbers"
        if kind is Kind.CLASSIFICATION
        else (
            f"as rows of {contract.width} entries 0 or 1"
            if kind is Kind.INCLUSIVE
            else (
                "as floating-point numbers"
                if contract.width == 1
                else f"as rows of {contract.width} floating-point numbers"
            )
        )
    )
    if kind is Kind.CLASSIFICATION:
        rule = (
            "If your model puts out probabilities, decide first: the file holds only "
            f"{whole_numbers(entry.size, 'en')}, no <code>0.0</code>, no <code>0.73</code>, no "
            "<code>True</code> and no word."
        )
    elif kind is Kind.INCLUSIVE:
        rule = (
            "If your model puts out probabilities, decide first, for instance with "
            "<code>(prob &gt; 0.5)</code>: each class column holds <code>0</code> or "
            "<code>1</code>, no <code>0.0</code>, no <code>True</code> and no word."
        )
    else:
        rule = (
            "Every value is a finite number with a point as decimal separator, finite also as a "
            f"<code>{contract.dtype}</code>: no <code>nan</code>, no <code>inf</code> and no comma."
        )
    return (
        "\n<h2>Writing the file</h2>\n"
        f"<p>If <code>pred</code> is your prediction for {each}, in the order of "
        f"<code>x_test</code> and {shape}, polars writes the file like this:</p>\n"
        f'<pre tabindex="0"><code>{snippet}</code></pre>\n<p>{rule}</p>'
    )


def head_text(lang: str, picture: bool) -> str:
    """Between task and format: what the data are ({pictures}) and where the file is described."""
    if lang == "de":
        return (
            f"<h2>{'Die Bilder' if picture else 'Die Daten'}</h2>\n{{pictures}}\n"
            "<p>Wie die Datei <code>{name}</code> aufgebaut ist und wie du sie liest, steht auf der "
            'Seite <a href="{data}">Daten</a>.'
            + (
                " Dort kannst du auch alle Bilder durchblättern."
                if picture
                else ""
            )
            + "</p>\n\n{format}\n"
        )
    return (
        f"<h2>{'The images' if picture else 'The data'}</h2>\n{{pictures}}\n"
        "<p>How the file <code>{name}</code> is built and how to read it is on the page "
        '<a href="{data}">Data</a>.'
        + (" There you can page through all images, too." if picture else "")
        + "</p>\n\n{format}\n"
    )


def labels_said(
    entry: Entry, contract: Contract, lang: str, picture: bool
) -> str:
    """What y_train holds, for the data page."""
    unit = UNITS[(lang, picture)][3]
    kind = entry.kind
    if kind is Kind.CLASSIFICATION:
        names = listed(
            [
                f"<code>{number}</code> {'für' if lang == 'de' else 'for'} {esc(name)}"
                for number, name in enumerate(entry.class_names[lang])
            ],
            lang,
        )
        return (
            f"ihre Klassen, eine je {unit}: {names}, genau wie in der Abgabe."
            if lang == "de"
            else f"their classes, one per {unit}: {names}, exactly as in a submission."
        )
    if kind is Kind.INCLUSIVE:
        names = ", ".join(esc(name) for name in entry.class_names[lang])
        return (
            f"ihre Klassen, je {unit} eine Zeile aus {entry.size} Einträgen <code>0</code> oder "
            f"<code>1</code>, in dieser Reihenfolge: {names}. Genau so stehen sie in der Abgabe, "
            f"in den Spalten <code>{contract.columns[0]}</code> bis <code>{contract.columns[-1]}</code>."
            if lang == "de"
            else f"their classes, one row of {entry.size} entries <code>0</code> or <code>1</code> "
            f"per {unit}, in this order: {names}. A submission has them just so, in the columns "
            f"<code>{contract.columns[0]}</code> to <code>{contract.columns[-1]}</code>."
        )
    many = entry.size > 1
    if lang == "de":
        return (
            f"ihre Werte, {'je ' + unit + ' eine Zeile aus ' + str(entry.size) if many else 'einer je ' + unit}, "
            f"als <code>{contract.dtype}</code>, genau wie in der Abgabe."
        )
    return (
        f"their values, {'one row of ' + str(entry.size) + ' per ' + unit if many else 'one per ' + unit}, "
        f"as <code>{contract.dtype}</code>, exactly as in a submission."
    )


def data_text(entry: Entry, contract: Contract, lang: str) -> str:
    """The data page's section on the file, with {pictures}, {name}, {n_train} and {n_test}
    left for the page."""
    facts = entry.facts
    assert facts is not None
    picture = facts.picture is not None
    shape = "".join(f", {n}" for n in facts.x_shape)
    y_shape = (
        f"({{n_train}}, {entry.size})"
        if (entry.kind is Kind.INCLUSIVE or contract.width > 1)
        else "({n_train},)"
    )
    code_block = (
        '<pre tabindex="0"><code>import numpy as np\n\n'
        'data = np.load("{name}")\n'
        f'x_train = data["x_train"]  # ({{n_train}}{shape}), {facts.x_dtype}\n'
        f'y_train = data["y_train"]  # {y_shape}, {facts.y_dtype}\n'
        f'x_test = data["x_test"]  # ({{n_test}}{shape}), {facts.x_dtype}</code></pre>'
    )
    plural, _, training, unit = UNITS[(lang, picture)]
    said = escaped(labels_said(entry, contract, lang, picture))
    if lang == "de":
        if picture:
            height, width = facts.picture or (0, 0)
            x_said = (
                f"<code>x_train</code> sind die {{n_train}} Trainingsbilder. <code>x_train[i]</code> "
                f"ist ein Bild aus {height} Zeilen und {width} Spalten; jeder Eintrag ist ein Grauwert "
                "von <code>0</code> (schwarz) bis <code>255</code> (weiß)."
            )
            tail = (
                "<p>Die Bilder sind <code>uint8</code>. Ein Netz rechnet mit Kommazahlen: Wandle die "
                "Bilder vorher um und teile sie durch 255.</p>"
            )
        else:
            x_said = (
                f"<code>x_train</code> sind die {{n_train}} {training}, jedes ein Array der Form "
                f"<code>({', '.join(str(n) for n in facts.x_shape)}{',' if len(facts.x_shape) == 1 else ''})</code> "
                f"vom Typ <code>{facts.x_dtype}</code>."
            )
            tail = ""
        return (
            f"<h2>{'Die Bilder' if picture else 'Die Daten'}</h2>\n{{pictures}}\n\n"
            '<h2 id="format">Format der Datei</h2>\n'
            "<p><code>{name}</code> ist ein NumPy-Archiv: eine ZIP-Datei, in der jedes Feld als "
            "eigene <code>.npy</code>-Datei liegt. <code>np.load</code> öffnet sie, und jedes Feld "
            f"kommt als Array heraus:</p>\n{code_block}\n<ul>\n<li>{x_said}</li>\n"
            f"<li><code>y_train</code> sind {said}</li>\n"
            f"<li><code>x_test</code> sind die {{n_test}} {plural}, aufgebaut wie "
            "<code>x_train</code>. Labels dazu gibt es nicht. <code>x_test[i]</code> ist der "
            f"Testfall mit dem <code>index</code>&nbsp;<code>i</code> der Abgabe.</li>\n</ul>\n{tail}"
        )
    if picture:
        height, width = facts.picture or (0, 0)
        x_said = (
            "<code>x_train</code> are the {n_train} training images. <code>x_train[i]</code> is "
            f"one image of {height} rows and {width} columns; each entry is a grey value from "
            "<code>0</code> (black) to <code>255</code> (white)."
        )
        tail = (
            "<p>The images are <code>uint8</code>. A network computes with floating-point "
            "numbers: convert the images first and divide them by 255.</p>"
        )
    else:
        x_said = (
            f"<code>x_train</code> are the {{n_train}} {training}, each an array of shape "
            f"<code>({', '.join(str(n) for n in facts.x_shape)}{',' if len(facts.x_shape) == 1 else ''})</code> "
            f"of type <code>{facts.x_dtype}</code>."
        )
        tail = ""
    return (
        f"<h2>{'The images' if picture else 'The data'}</h2>\n{{pictures}}\n\n"
        '<h2 id="format">Format of the file</h2>\n'
        "<p><code>{name}</code> is a NumPy archive: a ZIP file that holds each array as a "
        "<code>.npy</code> file of its own. <code>np.load</code> opens it, and each array comes "
        f"out of it:</p>\n{code_block}\n<ul>\n<li>{x_said}</li>\n"
        f"<li><code>y_train</code> are {said}</li>\n"
        f"<li><code>x_test</code> are the {{n_test}} {plural}, built like <code>x_train</code>. "
        "There are no labels for them. <code>x_test[i]</code> is the test case with the "
        f"<code>index</code>&nbsp;<code>i</code> of a submission.</li>\n</ul>\n{tail}"
    )


def default_summary(entry: Entry, lang: str) -> str:
    picture = entry.facts is not None and entry.facts.picture is not None
    kind = entry.kind
    if lang == "de":
        what = "Bildklassifikation" if picture else "Klassifikation"
        if kind is Kind.CLASSIFICATION:
            return f"{what} mit {entry.size} Klassen. Metrik: Accuracy."
        if kind is Kind.INCLUSIVE:
            return f"{what} mit {entry.size} Klassen, mehrere je Fall. Metrik: Hamming-Accuracy."
        return f"Regression mit {entry.size} {'Wert' if entry.size == 1 else 'Werten'}. Metrik: MSE."
    what = "Image classification" if picture else "Classification"
    if kind is Kind.CLASSIFICATION:
        return f"{what} with {entry.size} classes. Metric: accuracy."
    if kind is Kind.INCLUSIVE:
        return f"{what} with {entry.size} classes, several per case. Metric: Hamming accuracy."
    return f"Regression with {entry.size} {'value' if entry.size == 1 else 'values'}. Metric: MSE."


def make(entry: Entry, home: Path | None = None) -> Contest:
    """The challenge as the object every competition is (tools/contest.py). Requires facts: a
    challenge whose generator never ran has no contract, and no page. *home* is its directory in
    this repository, where it has one (geomforms1: its pictures of run 1, its sample)."""
    facts = entry.facts
    if facts is None:
        raise Unfit(f"{entry.slug}: no facts yet, the generator has not run")
    contract = entry.contract()
    picture = facts.picture is not None
    competition = Competition(
        slug=entry.slug,
        languages=LANGS,
        title={
            lang: entry.title.get(lang) or entry.title["de"] for lang in LANGS
        },
        summary={
            lang: entry.summary.get(lang) or default_summary(entry, lang)
            for lang in LANGS
        },
        course=COURSE,
        course_lang="de",
        training=f"data/{entry.slug}.npz",
        contract=contract,
        example={lang: "model.py" for lang in LANGS},
        class_names=entry.class_names or None,
        picture=facts.picture,
        data_license=LICENSE,
        pixels=facts.x_dtype,
        example_minimal=False,
    )
    return Contest(
        COMPETITION=competition,
        PICTURES={
            lang: described(entry, lang)
            or (
                "<p>"
                + ("Ohne Beschreibung." if lang == "de" else "Not described.")
                + "</p>"
            )
            for lang in LANGS
        },
        TEXT={
            lang: task_text(entry, lang, picture)
            + head_text(lang, picture)
            + writing_text(entry, contract, lang, picture)
            for lang in LANGS
        },
        DATA_TEXT={lang: data_text(entry, contract, lang) for lang in LANGS},
        HERE=home or TEMPLATES,
        examples={lang: entry.example for lang in LANGS},
        sample_file=None,
        generate=None,
        recipe=(),
        brought_first_run=entry.brought_first_run,
        public=entry.public,
        origin="challenge",
        kind=entry.task,
        illustrated=entry.illustration,
    )


# ------------------------------------------------------------------------ templates


@dataclass(frozen=True)
class Template:
    """What "new" on the moderation page fills the form with (§47.5)."""

    name: str
    label: str
    task: str
    size: int
    fields: dict


def templates() -> dict[str, Template]:
    """The templates of the repository, by name: every one checked like a request."""
    found = {}
    for folder in sorted(TEMPLATES.iterdir()):
        if not (folder / "vorlage.json").is_file():
            continue
        said = json.loads((folder / "vorlage.json").read_text(encoding="utf-8"))
        record = {
            "slug": "vorlage",
            "task": said["task"],
            "size": said["size"],
            "generator": (folder / "generator.py").read_text(encoding="utf-8"),
            "example": (folder / "beispiel.py").read_text(encoding="utf-8"),
            **{
                name: said[name]
                for name in ("title", "summary", "description", "class_names")
                if name in said
            },
        }
        fields = request_fields(record, new=True)
        found[folder.name] = Template(
            name=folder.name,
            label=said["label"],
            task=fields["task"],
            size=fields["size"],
            fields={name: fields[name] for name in EDITABLE},
        )
    return found


def edited(entry: Entry, fields: dict) -> Entry:
    """*entry* with the EDITABLE *fields* of a request, checked against its task. The facts
    stay those of its generator; whoever changes the generator draws them anew."""
    checked_fields = fields_of(fields, entry.task, entry.size)
    return replace(entry, **checked_fields)


def entry_of(fields: dict, created: str) -> Entry:
    """A new entry from the fields of a request (request_fields(new=True)): not public, without
    facts until its generator ran."""
    return Entry(
        slug=fields["slug"],
        task=fields["task"],
        size=fields["size"],
        created=created,
        **{name: fields[name] for name in EDITABLE},
    )


def json_bytes(entry: Entry) -> bytes:
    return (
        json.dumps(entry.as_json(), indent=2, ensure_ascii=False) + "\n"
    ).encode("utf-8")


def template_path(name: str) -> Path:
    return TEMPLATES / name


# The file that makes a directory of this repository a challenge (§47.6): its slug, the template
# its fields come from, and what an entry holds beyond them.
REPO_ENTRY = "entry.json"


def repo_entry(home: Path) -> Entry:
    """The challenge of this repository in *home* (geomforms1): the fields of its template, and
    from its entry.json slug, switch, run 1 and the facts of seed 0. The draw keeps it in the
    directory of the challenges once (service/draw.py, migrate()); from then on that one is it."""
    said = json.loads((home / REPO_ENTRY).read_text(encoding="utf-8"))
    template = templates()[said.pop("template")]
    return checked(
        {
            **said,
            "task": template.task,
            "size": template.size,
            **{
                name: (
                    {lang: list(names) for lang, names in value.items()}
                    if name == "class_names"
                    else value
                )
                for name, value in template.fields.items()
            },
        }
    )

"""A challenge (DEVELOPMENT_PLAN.md §47): its entry and every field of it checked, what its
generator draws and what is derived from that, the process the generator runs in, the end of a
run, and the pages of each kind of task.

The way through the moderation page and the draw is in tests/test_competitions.py.
"""

from __future__ import annotations

import dataclasses
import io
import json
import socket
import threading
from pathlib import Path
from typing import Any

import challenge
import numpy as np
import pytest
import sitelib
from challenge import Unfit
from conftest import (
    AREA,
    BEGINNERS,
    IN_PYODIDE,
    SMALL,
    drawn_template,
    entry_of,
    made,
    run_model,
    small_generator,
)
from sitelib import Run

from service import generate, runs

SINCE = "2026-11-23T20:00:00+00:00"


# ------------------------------------------------------------------ the templates


@pytest.mark.parametrize("name", sorted(challenge.templates()))
def test_every_template_draws_what_its_task_takes(name: str) -> None:
    """A template is a request's fields that pass, and its generator, made small, draws arrays
    whose facts fit its task: the moderation page offers nothing that the draw would refuse."""
    template = challenge.templates()[name]
    assert challenge.request_fields(
        {
            "slug": "probe1",
            "task": template.task,
            "size": template.size,
            **template.fields,
        },
        new=True,
    )
    facts = challenge.facts_of(
        drawn_template(name), template.task, template.size
    )
    assert (facts.n_train, facts.n_test) == SMALL
    assert facts.picture is not None


def test_a_template_draws_the_same_for_the_same_seed_and_else_not() -> None:
    code = small_generator("formen")
    first, again = generate.call(code, 7), generate.call(code, 7)
    other = generate.call(code, 8)
    for name in challenge.ARRAYS:
        assert np.array_equal(first[name], again[name])
    assert not np.array_equal(first["x_test"], other["x_test"])
    # Training and test set from two streams of one seed: not the same pictures.
    assert not np.array_equal(first["x_train"][:30], first["x_test"])


# ------------------------------------------------------------------- the entry


def record_of(**changed: Any) -> dict:
    return {**entry_of(BEGINNERS).as_json(), **changed}


HOSTILE_ENTRIES = {
    "a field more": record_of(seed=5),
    "a slug with a capital": record_of(slug="Formen1"),
    "a reserved slug": record_of(slug="mod"),
    "no task": record_of(task="sorting"),
    "one class": record_of(size=1),
    "too many classes": record_of(size=challenge.WIDTH_MAX + 1),
    "a size as text": record_of(size="3"),
    "two names for three classes": record_of(
        class_names={"de": ["a", "b"], "en": ["a", "b"]}
    ),
    "names in one language": record_of(class_names={"de": ["a", "b", "c"]}),
    "a name of two lines": record_of(
        class_names={"de": ["a\nb", "b", "c"], "en": ["a", "b", "c"]}
    ),
    "a generator that is no Python": record_of(generator="def generate(:"),
    "a generator without generate": record_of(generator="x = 1\n"),
    "generate inside a class": record_of(
        generator="class A:\n    def generate(seed):\n        pass\n"
    ),
    "an example without train": record_of(
        example="def predict(x):\n    pass\n"
    ),
    "CR in code": record_of(generator="def generate(seed):\r\n    pass\r\n"),
    "a NUL in code": record_of(generator="def generate(seed):\n    pass\n\x00"),
    "code too long": record_of(
        generator="def generate(seed):\n    pass\n" + "#" * challenge.CODE_MAX
    ),
    "a title too long": record_of(
        title={"de": "x" * (challenge.TITLE_MAX + 1), "en": "x"}
    ),
    "no German title": record_of(title={"en": "x"}),
    "a title in French": record_of(title={"de": "x", "en": "x", "fr": "x"}),
    "a description with CR": record_of(description={"de": "a\r\nb"}),
    "a description too long": record_of(
        description={"de": "x" * (challenge.DESCRIPTION_MAX + 1)}
    ),
    "public as text": record_of(public="yes"),
    "a moment not in UTC": record_of(created="2026-11-23T12:00:00+01:00"),
    "facts of another shape": record_of(facts={"n_train": 1}),
    "facts with a test set of none": record_of(
        facts={**entry_of(BEGINNERS).as_json()["facts"], "n_test": 0}
    ),
    "public without facts": record_of(public=True, facts=None, illustration=[]),
    "a picture not in base64": record_of(illustration=["!!"]),
    "a picture of the wrong size": record_of(illustration=["AAAA"]),
    "too many pictures": record_of(
        illustration=entry_of(BEGINNERS).as_json()["illustration"] * 2
    ),
}


@pytest.mark.parametrize(
    "record", HOSTILE_ENTRIES.values(), ids=HOSTILE_ENTRIES.keys()
)
def test_an_entry_is_every_field_checked(record: dict) -> None:
    with pytest.raises(Unfit):
        challenge.checked(record)


def test_an_entry_goes_through_json_unchanged() -> None:
    for spec in (BEGINNERS, AREA):
        entry = entry_of(spec)
        assert (
            challenge.checked(json.loads(challenge.json_bytes(entry))) == entry
        )
    assert challenge.checked(
        record_of(slug="formen1"), taken=frozenset()
    ) == entry_of(BEGINNERS)
    with pytest.raises(Unfit, match="slug: taken"):
        challenge.checked(record_of(), taken=frozenset({"formen1"}))


def test_a_change_takes_the_editable_fields_and_keeps_the_rest() -> None:
    entry = entry_of(BEGINNERS)
    fields = entry.editable()
    changed = challenge.edited(entry, {**fields, "summary": {"de": "Neu."}})
    assert changed.summary == {"de": "Neu."} and changed.facts == entry.facts
    assert (changed.slug, changed.task, changed.size) == (
        entry.slug,
        entry.task,
        entry.size,
    )
    with pytest.raises(Unfit, match="class_names.de: 3 names"):
        challenge.edited(
            entry, {**fields, "class_names": {"de": ["a"], "en": ["a"]}}
        )
    with pytest.raises(Unfit, match="unknown fields: task"):
        challenge.request_fields({**fields, "task": "regression"}, new=False)


# ------------------------------------------------------- what a generator draws


def arrays(**changed: Any) -> dict[str, Any]:
    rng = np.random.default_rng(1)
    found: dict[str, Any] = {
        "x_train": rng.integers(0, 256, (10, 4, 4), dtype=np.uint8),
        "y_train": rng.integers(0, 3, 10).astype(np.uint8),
        "x_test": rng.integers(0, 256, (5, 4, 4), dtype=np.uint8),
        "y_test": rng.integers(0, 3, 5).astype(np.uint8),
    }
    found.update(changed)
    return {name: value for name, value in found.items() if value is not None}


UNFIT_DRAWS = {
    "an array missing": (arrays(y_test=None), "exclusive", 3),
    "an array more": (arrays(z=np.zeros(1)), "exclusive", 3),
    "a list": (arrays(y_test=[0, 1, 2, 0, 1]), "exclusive", 3),
    "x of complex numbers": (
        arrays(x_train=np.zeros((10, 4), complex)),
        "exclusive",
        3,
    ),
    "x with one axis": (
        arrays(x_train=np.zeros(10), x_test=np.zeros(5)),
        "exclusive",
        3,
    ),
    "x not finite": (
        arrays(
            x_train=np.full((10, 4), np.nan, np.float32),
            x_test=np.zeros((5, 4), np.float32),
        ),
        "exclusive",
        3,
    ),
    "x_test of another shape": (
        arrays(x_test=np.zeros((5, 4, 3), np.uint8)),
        "exclusive",
        3,
    ),
    "a label for each but one": (
        arrays(y_train=np.zeros(9, np.uint8)),
        "exclusive",
        3,
    ),
    "a class too far": (arrays(y_test=np.full(5, 3, np.uint8)), "exclusive", 3),
    "classes as floats": (
        arrays(
            y_train=np.zeros(10, np.float32), y_test=np.zeros(5, np.float32)
        ),
        "exclusive",
        3,
    ),
    "y of two types": (arrays(y_test=np.zeros(5, np.int64)), "exclusive", 3),
    "rows that are not 0 and 1": (
        arrays(
            y_train=np.full((10, 3), 2, np.uint8),
            y_test=np.zeros((5, 3), np.uint8),
        ),
        "inclusive",
        3,
    ),
    "rows too short": (
        arrays(
            y_train=np.zeros((10, 2), np.uint8),
            y_test=np.zeros((5, 2), np.uint8),
        ),
        "inclusive",
        3,
    ),
    "values as whole numbers": (arrays(), "regression", 1),
    "values not finite": (
        arrays(
            y_train=np.full(10, np.inf, np.float32),
            y_test=np.zeros(5, np.float32),
        ),
        "regression",
        1,
    ),
    "one value where there are two": (
        arrays(
            y_train=np.zeros(10, np.float32), y_test=np.zeros(5, np.float32)
        ),
        "regression",
        2,
    ),
    "too much": (
        arrays(x_train=np.zeros((10, challenge.DATA_MAX // 10 + 1), np.uint8)),
        "exclusive",
        3,
    ),
}


@pytest.mark.parametrize("case", UNFIT_DRAWS.values(), ids=UNFIT_DRAWS.keys())
def test_a_draw_the_task_does_not_take_is_said_by_its_array(
    case: tuple[dict, str, int],
) -> None:
    found, task, size = case
    with pytest.raises(Unfit):
        challenge.facts_of(found, task, size)


def test_the_facts_and_files_of_a_draw() -> None:
    """The published file holds the three public arrays and nothing more; the hidden labels are
    a file under the contract the facts give, the test labels themselves."""
    found = arrays()
    facts = challenge.facts_of(found, "exclusive", 3)
    assert facts == challenge.Facts(10, 5, (4, 4), "uint8", "uint8")
    archive, labels = challenge.files_of(found, "exclusive", 3, facts)
    with np.load(io.BytesIO(archive)) as published:
        assert sorted(published.files) == ["x_test", "x_train", "y_train"]
    contract = challenge.contract_of("exclusive", 3, facts)
    assert contract.values(labels).tolist() == found["y_test"].tolist()
    # An inclusive draw in booleans, and a regression of two values in float16.
    rows = arrays(
        y_train=np.zeros((10, 2), bool), y_test=np.eye(5, 2, dtype=bool)
    )
    facts = challenge.facts_of(rows, "inclusive", 2)
    _, labels = challenge.files_of(rows, "inclusive", 2, facts)
    assert challenge.contract_of("inclusive", 2, facts).values(
        labels
    ).tolist() == (np.eye(5, 2, dtype=int).tolist())
    values = arrays(
        y_train=np.full((10, 2), 0.1, np.float16),
        y_test=np.full((5, 2), 65504, np.float16),
    )
    facts = challenge.facts_of(values, "regression", 2)
    contract = challenge.contract_of("regression", 2, facts)
    assert (
        contract.dtype == "float16"
        and contract.header == "index,target_0,target_1"
    )
    _, labels = challenge.files_of(values, "regression", 2, facts)
    assert contract.values(labels).tolist() == [[65504.0, 65504.0]] * 5
    # Pictures for the card only where the cases are pictures: bytes of two axes.
    pictures = challenge.facts_of(found, "exclusive", 3)
    assert len(challenge.illustration_of(found, "exclusive", pictures)) == 9
    numbers = arrays(
        x_train=np.zeros((10, 4, 4), np.float32),
        x_test=np.zeros((5, 4, 4), np.float32),
    )
    facts = challenge.facts_of(numbers, "exclusive", 3)
    assert facts.picture is None
    assert challenge.illustration_of(numbers, "exclusive", facts) == ()


# ------------------------------------------------------------ the generator's process


def test_the_process_answers_with_the_arrays_or_with_what_went_wrong() -> None:
    printing = (
        "import numpy as np\nimport dataclasses\n\n"
        "@dataclasses.dataclass\nclass C:\n    n: int = 3\n\n"
        "def generate(seed):\n    print('hello')\n"
        "    x = np.zeros((C().n, 2), np.uint8)\n"
        "    return {'x_train': x, 'y_train': x[:, 0], 'x_test': x, 'y_test': x[:, 0]}\n"
    )
    found = generate.call(printing, 1)
    assert sorted(found) == sorted(challenge.ARRAYS) and found[
        "x_train"
    ].shape == (3, 2)
    for code, kind in (
        ("def generate(seed):\n    return 1 / 0\n", "ZeroDivisionError"),
        ("def generate(seed):\n    return [1]\n", "shape"),
        (
            "import numpy as np\ndef generate(seed):\n"
            "    x = np.array(['a'])\n"
            "    return {'x_train': x, 'y_train': x, 'x_test': x, 'y_test': x}\n",
            "shape",
        ),
        ("x = (\n", "SyntaxError"),
        ("import sys\ndef generate(seed):\n    sys.exit(3)\n", "SystemExit"),
    ):
        with pytest.raises(generate.Failed) as failed:
            generate.call(code, 1)
        assert failed.value.kind == kind, code
    with pytest.raises(generate.Failed) as slow:
        generate.call(
            "import time\ndef generate(seed):\n    time.sleep(5)\n",
            1,
            seconds=0.5,
        )
    assert slow.value.kind == "time"


@pytest.mark.parametrize(
    "answer",
    [
        b"",
        b"not json\n",
        b'{"ok": true, "bytes": 10}\nshort',
        b'{"ok": true, "bytes": "3"}\nabc',
        b'{"ok": false}\n',
        b"[1]\n",
    ],
)
def test_an_answer_that_is_none_is_said_as_such(answer: bytes) -> None:
    with pytest.raises(generate.Failed):
        generate.answer_of(answer)


def test_the_process_answers_over_a_socket(tmp_path: Path) -> None:
    """On the server the draw reaches the generator's unit over a socket (§47.4): the same
    request, the same answer."""
    path = tmp_path / "generate.sock"
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(str(path))
    listener.listen(1)

    def serve_once() -> None:
        connection, _ = listener.accept()
        with (
            connection,
            connection.makefile("rb") as source,
            connection.makefile("wb") as out,
        ):
            generate.serve(source, out)

    server = threading.Thread(target=serve_once)
    server.start()
    try:
        found = generate.call(small_generator("leer"), 3, socket_path=path)
    finally:
        server.join(10)
        listener.close()
    expected = drawn_template("leer", 3)
    assert all(
        np.array_equal(found[name], expected[name]) for name in challenge.ARRAYS
    )


# ---------------------------------------------------------------- a run that ended


def test_a_run_ends_without_a_next_one(tmp_path: Path) -> None:
    seeds = tmp_path / "seeds"
    (seeds / "leer1").mkdir(parents=True)

    def kept(number: int, **fields: Any) -> None:
        record = {
            "competition": "leer1",
            "run": number,
            "seed": "1" * 20,
            **fields,
        }
        (seeds / "leer1" / f"{number}.json").write_text(json.dumps(record))

    kept(
        1, since="2026-11-23T10:00:00+00:00", until="2026-11-23T11:00:00+00:00"
    )
    history = runs.history(seeds, "leer1", False)
    assert history == [
        Run(1, "2026-11-23T10:00:00+00:00", "2026-11-23T11:00:00+00:00")
    ]
    assert runs.current(history) is None
    assert runs.run_of(history, "2026-11-23T10:30:00+00:00") == 1
    assert runs.run_of(history, "2026-11-23T11:00:00+00:00") == 0
    kept(2, since="2026-11-23T12:00:00+00:00")
    history = runs.history(seeds, "leer1", False)
    assert runs.current(history) == history[1]
    assert runs.run_of(history, "2026-11-23T11:30:00+00:00") == 0
    assert runs.run_of(history, "2026-11-23T12:30:00+00:00") == 2
    for broken in (
        {"until": "2026-11-23T09:00:00+00:00"},  # before it began
        {"until": "2026-11-23T13:00:00+00:00"},  # after the next began
        {"until": "soon"},
        {"until": "2026-11-23T11:00:00+01:00"},
    ):
        kept(1, since="2026-11-23T10:00:00+00:00", **broken)
        with pytest.raises(runs.Broken):
            runs.history(seeds, "leer1", False)


# -------------------------------------------------------------------- the pages


INCLUSIVE = """import numpy as np

TRAIN, TEST = 40, 20


def generate(seed: int) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    x = rng.integers(0, 256, size=(TRAIN + TEST, 8, 8), dtype=np.uint8)
    y = np.stack([x.mean(axis=(1, 2)) > 127.5, x[:, 0, 0] > 127], axis=1)
    return {
        "x_train": x[:TRAIN],
        "y_train": y[:TRAIN],
        "x_test": x[TRAIN:],
        "y_test": y[TRAIN:],
    }
"""


def inclusive_entry() -> challenge.Entry:
    found = generate.call(INCLUSIVE, 0)
    facts = challenge.facts_of(found, "inclusive", 2)
    template = challenge.templates()["leer"]
    fields: dict[str, Any] = {**template.fields, "generator": INCLUSIVE}
    return challenge.Entry(
        slug="zwei1",
        task="inclusive",
        size=2,
        **fields,
        facts=facts,
        illustration=challenge.illustration_of(found, "inclusive", facts),
    )


def test_the_pages_of_an_inclusive_challenge_speak_of_rows(
    staging_site: sitelib.Site, tmp_path: Path
) -> None:
    """Task, file, data and develop page from the task and the facts alone (§47.2): k columns
    of 0 and 1, Hamming accuracy, y as rows of float32, predict returning rows."""
    contest = challenge.make(inclusive_entry())
    contract = contest.CONTRACT
    assert contract.header == "index,class_0,class_1" and contract.rows == 20
    found = generate.call(INCLUSIVE, 5)
    pictures = tmp_path / "zwei1.npz"
    archive, _ = challenge.files_of(
        found, "inclusive", 2, contest_facts(contest)
    )
    pictures.write_bytes(archive)
    site = dataclasses.replace(staging_site, submit=True, pyodide=True)
    files = contest.board_files([], 20, site, 40, [Run(1, SINCE)], pictures)
    for lang, page in (("de", "index.html"), ("en", "en/index.html")):
        text = files[page].decode()
        assert "Hamming" in text, lang
        assert "index,class_0,class_1" in text, lang
        assert 'f"class_{i}": pred[:, i] for i in range(2)' in text, lang
    data = files["data/index.html"].decode()
    assert "(40, 2), bool" in data and "dunkel, hell" in data
    develop = files["develop/index.html"].decode()
    assert sitelib.t("de", "develop.how.example.given") in develop
    assert "der Form <code>(n, 2)</code> aus <code>y_train</code>" in develop
    assert "<code>float32</code> der Form" in develop
    # The sentence the script says when predict returns another shape: rows.
    assert "eine Zeile aus Nullen und Einsen je Testbild" in develop
    # The sheets of an inclusive challenge: its pictures, not split by class.
    assert contest.preview_files(pictures)


def contest_facts(contest: Any) -> challenge.Facts:
    entry = inclusive_entry()
    assert entry.facts is not None and contest.slug == entry.slug
    return entry.facts


def test_the_pages_of_a_regression_challenge_name_its_type(
    staging_site: sitelib.Site,
) -> None:
    contest = made(AREA)
    site = dataclasses.replace(staging_site, submit=True, pyodide=True)
    files = contest.board_files([], SMALL[1], site, 0, [], None)
    text = files["index.html"].decode()
    assert "<strong>MSE</strong>" in text and "als <code>float32</code>" in text
    assert "Der Wert ist der Flächeninhalt des Dreiecks" in text
    assert contest.COMPETITION.summary["de"].endswith("Metrik: MSE.")


def test_what_the_author_writes_is_escaped_and_braces_are_braces() -> None:
    entry = dataclasses.replace(
        entry_of(BEGINNERS),
        description={
            "de": "<b>fett</b> {n_test}\n\nZweiter Absatz.",
            "en": "x",
        },
        class_names={"de": ("<i>", "{0}", "}"), "en": ("a", "b", "c")},
        title={"de": "<Titel>", "en": "T"},
    )
    contest = challenge.make(entry)
    text = contest.TEXT["de"].format(
        n_test=4,
        pictures=contest.PICTURES["de"],
        data="/d/",
        name="f.npz",
        format="",
    )
    assert "&lt;i&gt; (Klasse <code>0</code>)" in text and "{0} (Klasse" in text
    assert "<b>" not in contest.PICTURES["de"]
    assert (
        "<p>&lt;b&gt;fett&lt;/b&gt; {n_test}</p>\n<p>Zweiter Absatz.</p>"
        in (contest.PICTURES["de"])
    )


@IN_PYODIDE
@pytest.mark.parametrize("name", sorted(challenge.templates()))
def test_every_templates_example_makes_a_valid_file(
    name: str, tmp_path: Path
) -> None:
    """The example of a template runs in the browser on its data and writes a file the
    contract takes (§47.5)."""
    template = challenge.templates()[name]
    found = drawn_template(name)
    facts = challenge.facts_of(found, template.task, template.size)
    archive, _ = challenge.files_of(found, template.task, template.size, facts)
    pictures = tmp_path / "data.npz"
    pictures.write_bytes(archive)
    contract = challenge.contract_of(template.task, template.size, facts)
    done = run_model(
        template.fields["example"].encode("utf-8"),
        tmp_path / "work",
        pictures,
        contract.header,
    )
    assert done.returncode == 0, done.stderr
    assert (
        contract.check((tmp_path / "work" / "submission.csv").read_bytes())
        == []
    )


# ------------------------------------------------------------------- geomforms1 (§47.6)


def test_geomforms1_draws_with_the_lines_of_its_frozen_generator() -> None:
    """The template of geomforms1 holds geomforms1/generator.py word for word, the sampler its
    run 1 was drawn with; only the blocks and generate(seed) come after it."""
    frozen = (sitelib.ROOT / "geomforms1" / "generator.py").read_text("utf-8")
    body = frozen[frozen.index('"""', 3) + 3 :].strip()
    template = challenge.templates()["geomforms1"].fields["generator"]
    assert body in template
    assert template.index(body) < template.index("def generate(seed: int)")


def test_the_entry_of_geomforms1_holds_the_facts_of_its_generator() -> None:
    """entry.json keeps what the draw would find with seed 0: the facts and the card's
    pictures. Drawn here once, in full."""
    entry = challenge.repo_entry(sitelib.ROOT / "geomforms1")
    assert (entry.slug, entry.task, entry.size) == (
        "geomforms1",
        "exclusive",
        2,
    )
    assert entry.public and entry.brought_first_run
    found = generate.call(entry.generator, challenge.ILLUSTRATION_SEED)
    facts = challenge.facts_of(found, entry.task, entry.size)
    assert facts == entry.facts
    assert (
        challenge.illustration_of(found, entry.task, facts)
        == entry.illustration
    )
    # Its contract is the one every submission so far was checked against.
    assert entry.contract() == challenge.Contract.classification(
        rows=4000, classes=2
    )

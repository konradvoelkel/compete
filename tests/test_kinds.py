"""Kinds of competition and the competitions made of them (DEVELOPMENT_PLAN.md §43.7):
the definition a moderation page may keep, the generator, the recipe, the scores of a
regression, the pages, and the example models in Pyodide."""

from __future__ import annotations

import hashlib
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import polars as pl
import pytest
import shapes
import sitelib
from conftest import AREA, BEGINNERS, IN_PYODIDE, ended, made, run_model
from contract import Kind
from sitelib import Run

import kinds

KIND_HOME = sitelib.ROOT / "kinds"
SINCE = "2026-11-23T10:00:00+00:00"


def small(contest: kinds.Contest, rows: int) -> kinds.Contest:
    """*contest* with a test set of *rows* cases: a draw that is quick."""
    competition = contest.COMPETITION
    return replace(
        contest,
        COMPETITION=replace(
            competition, contract=replace(competition.contract, rows=rows)
        ),
    )


def drawn(
    contest: kinds.Contest, tmp_path: Path, train: int = 60, test: int = 30
) -> tuple[kinds.Contest, Path, pl.Series]:
    """A small run of *contest*: the contest cut to its size, the pictures, the labels."""
    assert contest.generate is not None
    archive, labels = contest.generate(train, test, 11, 12)
    cut = small(contest, test)
    tmp_path.mkdir(parents=True, exist_ok=True)
    pictures = tmp_path / f"{contest.slug}.npz"
    pictures.write_bytes(archive)
    (tmp_path / "labels.csv").write_bytes(labels)
    return cut, pictures, cut.load_ground_truth(tmp_path / "labels.csv")


# ------------------------------------------------------------------ definitions


def test_a_definition_is_kept_as_its_kind_keeps_it() -> None:
    definition = kinds.checked(
        {
            **BEGINNERS,
            "params": {"formen": ["kreis", "dreieck", "quadrat"]},
        }
    )
    # In the order of the classes, and what was not said is no.
    assert definition.params == {
        "formen": ["dreieck", "quadrat", "kreis"],
        "stoerkreise": False,
        "kontrast": False,
    }
    assert definition.public is False and definition.summary == {}
    assert kinds.checked(definition.as_json()) == definition


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ({"slug": "Formen"}, "slug"),
        ({"slug": "f1"}, "slug"),
        ({"slug": "1formen"}, "slug"),
        ({"slug": "geomforms1"}, "taken"),
        ({"slug": "impressum"}, "taken"),
        ({"kind": "zeichnen"}, "kind"),
        ({"params": {"formen": ["dreieck"]}}, "at least two"),
        ({"params": {"formen": ["dreieck", "dreieck"]}}, "each once"),
        ({"params": {"formen": ["dreieck", "stern"]}}, "formen"),
        ({"params": {"formen": ["dreieck", "kreis"], "seed": 3}}, "unknown"),
        (
            {"params": {"formen": ["dreieck", "kreis"], "kontrast": "ja"}},
            "yes or no",
        ),
        ({"title": {"de": "A"}}, "title"),
        ({"title": {"de": " A", "en": "A"}}, "one line"),
        ({"title": {"de": "A\u0007", "en": "A"}}, "control"),
        ({"title": {"de": "A" * 81, "en": "A"}}, "title"),
        ({"title": {"de": "A", "en": "A", "fr": "A"}}, "title"),
        ({"summary": {"de": "x" * 201}}, "summary"),
        ({"public": 1}, "public"),
        ({"created": "2026-11-23T10:00:00+01:00"}, "UTC"),
        ({"labels": "0,1"}, "unknown fields"),
    ],
)
def test_a_definition_that_is_none_says_which_field(
    change: dict, said: str
) -> None:
    with pytest.raises(kinds.Unfit, match=said):
        kinds.checked({**BEGINNERS, **change}, taken=frozenset({"geomforms1"}))


def test_the_regression_takes_no_shapes() -> None:
    with pytest.raises(kinds.Unfit, match="unknown"):
        kinds.checked({**AREA, "params": {"formen": ["dreieck", "kreis"]}})


# -------------------------------------------------------------------- generator


@pytest.mark.parametrize("distractors", [False, True])
@pytest.mark.parametrize("faded", [False, True])
def test_the_generator_is_a_recipe_and_balances_the_classes(
    distractors: bool, faded: bool
) -> None:
    every = shapes.SHAPES
    x, y, area = shapes.draw(5, 300, every, distractors, faded)
    again = shapes.draw(5, 300, every, distractors, faded)
    assert all(
        np.array_equal(a, b) for a, b in zip((x, y, area), again, strict=True)
    )
    assert x.shape == (300, 32, 32) and x.dtype == np.uint8
    assert np.bincount(y).tolist() == [100, 100, 100]
    config = shapes.Config()
    assert config.area_min <= area.min() and area.max() <= config.area_max
    # Another seed, other pictures.
    assert not np.array_equal(
        x, shapes.draw(6, 300, every, distractors, faded)[0]
    )


def test_without_disturbance_the_ink_follows_the_area() -> None:
    """Nothing in the way and full contrast: the shape is all there is, so the pixels that
    differ from the ground grow with the area (the beginners' competition)."""
    x, _, area = shapes.draw(9, 200, shapes.SHAPES, False, False)
    ground = x[:, 0, 0].astype(int)
    filled = np.abs(x.astype(int) - ground[:, None, None]).sum(axis=(1, 2))
    # Outlines and fillings differ, so only the order is compared, and only roughly.
    assert np.corrcoef(area, filled)[0, 1] > 0.3


def test_a_triangle_has_the_area_that_is_said() -> None:
    cfg = shapes.Config()
    rng = np.random.default_rng(3)
    area = rng.uniform(cfg.area_min, cfg.area_max, 50)
    for shape in (shapes.TRIANGLE, shapes.SQUARE):
        poly = shapes.outline(cfg, rng, shape, area)
        assert np.allclose(shapes.polygon_area(poly), area)


def test_the_recipe_of_each_kind_is_pinned() -> None:
    """A changed line of tools/shapes.py or of a kind's draw changes every run drawn from it:
    whoever changes one changes these hashes on purpose (a seed is a recipe, §16.3)."""
    pinned = {
        "formen1": (
            "601bddaac19a238a46441bffd6e3336ce656354e1f80c057499a85ccfeb69716",
            "15c1f25ee6c1470fb91625513a6561e76626bf5371c1c680c8295d50253d6a7b",
        ),
        "flaeche1": (
            "15ecd16fe814b25f226cea742408a33d0b009eb5f5d0be20021df2866d62c9a9",
            "3637ffd0ff1509df78264107f37c754a541222e234d370fa1869dd63c7812472",
        ),
    }
    for definition in (BEGINNERS, AREA):
        contest = made(definition)
        assert contest.generate is not None
        archive, labels = contest.generate(48, 12, 101, 202)
        assert (
            hashlib.sha256(archive).hexdigest(),
            hashlib.sha256(labels).hexdigest(),
        ) == pinned[definition["slug"]]


# ------------------------------------------------------------- the competition


def test_a_run_of_each_kind_passes_the_gates_of_the_published_file(
    tmp_path: Path,
) -> None:
    for definition, column, classes in (
        (BEGINNERS, "class", 3),
        (AREA, "target", 0),
    ):
        contest = made(definition)
        assert contest.CONTRACT.column == column
        assert contest.CONTRACT.classes == classes
        assert contest.origin == "moderation" and not contest.public
        cut, pictures, truth = drawn(contest, tmp_path / definition["slug"])
        assert cut.check_public_data(pictures, truth) == 60
        with np.load(pictures) as archive:
            y_train = archive["y_train"]
        if classes:
            assert y_train.dtype == np.uint8 and set(y_train) == {0, 1, 2}
        else:
            assert y_train.dtype == np.float32
            assert truth.dtype == pl.Float32


def test_a_regression_is_ranked_by_rmse_and_shown_on_half(
    tmp_path: Path,
) -> None:
    """RMSE first, MAE next, smaller is better; counted without scikit-learn and held against
    it here."""
    from sklearn.metrics import mean_absolute_error, mean_squared_error

    cut, _, truth = drawn(made(AREA), tmp_path, test=40)
    rng = np.random.default_rng(1)
    close = truth.to_numpy() + rng.normal(0, 5, len(truth))
    far = truth.to_numpy() + rng.normal(0, 30, len(truth))
    results = []
    for name, values in (("far", far), ("close", close)):
        data = cut.CONTRACT.write(float(v) for v in values.astype(np.float32))
        res = cut.score_bytes(data, truth, name, SINCE)
        # In float64, as the scorer counts: float32 squares lose digits.
        written = cut.CONTRACT.values(data).to_numpy().astype(np.float64)
        exact = truth.to_numpy().astype(np.float64)
        assert res.score == pytest.approx(
            math.sqrt(mean_squared_error(exact, written)), rel=1e-12
        )
        assert res.score2 == pytest.approx(
            mean_absolute_error(exact, written), rel=1e-12
        )
        results.append(res)
    ranked = cut.rank(results)
    assert [r.participant for r in ranked] == ["close", "far"]
    assert [m.key for m in cut.metrics] == ["rmse", "mae"]
    row = cut.as_json(ranked[0])
    assert set(row) >= {"rmse", "mae"} and "accuracy" not in row
    assert row["rmse"] == ranked[0].shown_score != ranked[0].score


def test_the_sample_is_one_constant_value_under_the_contract() -> None:
    for definition in (BEGINNERS, AREA):
        contest = made(definition)
        data = contest.sample_bytes()
        assert contest.CONTRACT.check(data) == []
        assert contest.CONTRACT.values(data).n_unique() == 1


@pytest.mark.parametrize(
    "definition", [BEGINNERS, AREA], ids=["formen", "flaeche"]
)
def test_every_page_of_a_run_speaks_both_languages_of_its_kind(
    definition: dict, tmp_path: Path, staging_site: sitelib.Site
) -> None:
    cut, pictures, truth = drawn(made(definition), tmp_path)
    site = replace(staging_site, pyodide=True)
    files = cut.board_files([], len(truth), site, 60, [Run(1, SINCE)], pictures)
    pages = {rel for rel in files if rel.endswith(".html")}
    assert pages == {
        f"{prefix}{page}index.html"
        for prefix in ("", "en/")
        for page in ("", "check/", "data/", "develop/", "submit/")
    }
    for rel in pages:
        text = files[rel].decode("utf-8")
        # Every placeholder of the kind's texts is filled ({name} is one the scripts of a
        # page fill themselves, from its data-* attributes).
        for left in (
            "{n_test}",
            "{pictures}",
            "{data}",
            "{format}",
            "{n_train}",
        ):
            assert left not in text, (rel, left)
    german, english = (
        files["index.html"].decode(),
        files["en/index.html"].decode(),
    )
    if cut.CONTRACT.classes:
        assert "einen Kreis (Klasse <code>2</code>)" in german
        assert "a circle (class <code>2</code>)" in english
        assert "Sonst liegt nichts im Bild" in german
    else:
        assert "<strong>RMSE</strong>" in german and "RMSE" in english
        assert "Störkreise" not in german  # the word is the moderation page's
        assert "auch wo ein Kreis davor liegt" in german
        develop = files["develop/index.html"].decode()
        assert "Kommazahlen" in develop and "float32" in develop
        assert "((pred - truth) ** 2).mean() ** 0.5" in develop
    assert f"{cut.slug}-run1.npz" in german


def test_without_a_run_a_competition_has_its_page_its_check_and_nothing_to_hand_in(
    staging_site: sitelib.Site,
) -> None:
    contest = made(AREA)
    files = contest.board_files(
        [], contest.CONTRACT.rows, staging_site, 0, [], None
    )
    assert sorted(files) == [
        "check/index.html",
        "data/sample_submission.csv",
        "en/check/index.html",
        "en/index.html",
        "index.html",
        "leaderboard.json",
        "og-card-de.png",
        "og-card-en.png",
    ]
    page = files["index.html"].decode()
    assert sitelib.t("de", "draw.none") in page
    # No way to pages there are not: no data page, no form, no file of pictures to fetch.
    for gone in (
        'href="/flaeche1/submit/"',
        'href="/flaeche1/data/"',
        'href="/flaeche1/data/flaeche1.npz"',
    ):
        assert gone not in page, gone


# --------------------------------------------------------------- example models


@IN_PYODIDE
@pytest.mark.parametrize("lang", ["de", "en"])
def test_the_regression_example_predicts_the_mean_and_writes_a_valid_file(
    lang: str, tmp_path: Path
) -> None:
    cut, pictures, truth = drawn(made(AREA), tmp_path)
    example = kinds.example_path("flaeche", lang).read_bytes()
    done = run_model(example, tmp_path / "work", pictures, cut.CONTRACT.header)
    assert done.returncode == 0, done.stderr
    data = (tmp_path / "work" / "submission.csv").read_bytes()
    assert cut.CONTRACT.check(data) == []
    with np.load(pictures) as archive:
        mean = float(np.float32(archive["y_train"].astype(np.float32).mean()))
    assert cut.CONTRACT.values(data).to_list() == pytest.approx(
        [mean] * len(truth), rel=1e-6
    )


@IN_PYODIDE
def test_a_regression_refuses_whole_numbers(tmp_path: Path) -> None:
    cut, pictures, _ = drawn(made(AREA), tmp_path)
    source = (
        b"import torch\n\ndef train(x, y):\n    pass\n\n"
        b"def predict(x):\n    return torch.full((len(x),), 140, dtype=torch.long)\n"
    )
    done = run_model(source, tmp_path / "work", pictures, cut.CONTRACT.header)
    assert done.returncode == 1
    assert ended(done) == {"ok": False, "kind": "dtype", "got": "int64"}


@IN_PYODIDE
def test_the_classification_example_writes_class_zero_for_three_shapes(
    tmp_path: Path,
) -> None:
    cut, pictures, truth = drawn(made(BEGINNERS), tmp_path)
    example = kinds.example_path("formen", "de").read_bytes()
    done = run_model(example, tmp_path / "work", pictures, cut.CONTRACT.header)
    assert done.returncode == 0, done.stderr
    data = (tmp_path / "work" / "submission.csv").read_bytes()
    assert cut.CONTRACT.check(data) == []
    assert set(cut.CONTRACT.values(data).to_list()) == {0}
    assert cut.CONTRACT.kind is Kind.CLASSIFICATION and len(truth) == 30


def test_the_kinds_example_files_are_where_their_kind_says() -> None:
    for kind in kinds.KINDS.values():
        for lang, name in kind.examples.items():
            assert (KIND_HOME / name).is_file(), (kind.name, lang)

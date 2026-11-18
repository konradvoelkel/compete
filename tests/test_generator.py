"""The generator of geomforms1: what it draws, and that its knobs do what their names say.

No test pins the bytes of a seed. A seed is a recipe (DEVELOPMENT_PLAN.md §16.3): the floating
point behind it may differ between machines, and what counts is the generated file.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
from dataclasses import replace
from types import ModuleType
from typing import Any

import numpy as np
import pytest
from conftest import ROOT

SOURCE = ROOT / "geomforms1" / "generator.py"


@pytest.fixture(scope="module")
def gen() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "geomforms1_generator", SOURCE
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # A dataclass looks its own module up while it is being defined.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def plain(gen: ModuleType) -> Any:
    """The distribution without what this version adds: no circles, full contrast."""
    return gen.Config(
        circles_min=0, circles_max=0, contrast_min=1.0, contrast_max=1.0
    )


def rng(seed: Any = 0) -> Any:
    return np.random.default_rng(seed)


def test_a_batch_has_the_promised_shape_and_both_classes_in_halves(
    gen: ModuleType,
) -> None:
    x, y = gen.sample_batch(gen.Config(), rng(), 101)
    assert (
        x.shape == (101, 32, 32)
        and x.dtype == np.float32
        and y.dtype == np.int64
    )
    assert 0.0 <= x.min() and x.max() <= 1.0
    assert (y == gen.TRIANGLE).sum() == 50 and (y == gen.SQUARE).sum() == 51
    # In random order, not one class after the other.
    assert len(set(y[:20].tolist())) == 2


def test_the_classes_are_the_evaluators(
    gen: ModuleType, ev: ModuleType
) -> None:
    """The numbers a submission carries are the generator's own, and the page says what they
    stand for."""
    assert (ev.CLASS_NAMES[gen.TRIANGLE], ev.CLASS_NAMES[gen.SQUARE]) == (
        "triangle",
        "square",
    )
    assert ev.CONTRACT.classes == len(ev.CLASS_NAMES) == 2
    assert (
        "Dreieck zeigt (Klasse <code>0</code>)" in ev.TEXT["de"]
        and "triangle (class <code>0</code>)" in ev.TEXT["en"]
    )
    assert (
        "Quadrat (Klasse <code>1</code>)" in ev.TEXT["de"]
        and "square (class <code>1</code>)" in ev.TEXT["en"]
    )


def test_the_same_seed_gives_the_same_pictures_and_another_seed_others(
    gen: ModuleType,
) -> None:
    first = gen.sample_batch(gen.Config(), rng(5), 64)
    again = gen.sample_batch(gen.Config(), rng(5), 64)
    other = gen.sample_batch(gen.Config(), rng(6), 64)
    assert (
        first[0].tobytes() == again[0].tobytes()
        and first[1].tobytes() == again[1].tobytes()
    )
    assert first[0].tobytes() != other[0].tobytes()


def test_it_needs_nothing_but_numpy() -> None:
    """No ML in this repository: the generator renders, it does not learn."""
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert imported == {"__future__", "dataclasses", "numpy"}


def test_a_polygon_has_the_area_that_was_drawn_and_its_class_shape(
    gen: ModuleType,
) -> None:
    cfg = gen.Config()
    for cls, corners in ((gen.TRIANGLE, 3), (gen.SQUARE, 4)):
        poly, area = gen.sample_polygons(cfg, rng(1), 500, cls)
        assert poly.shape == (500, corners, 2)
        x, y = poly[..., 0], poly[..., 1]
        signed = 0.5 * np.sum(
            x * np.roll(y, -1, -1) - np.roll(x, -1, -1) * y, axis=-1
        )
        # Counter-clockwise, with exactly the area drawn, centred on the centroid.
        assert (
            np.allclose(signed, area)
            and (cfg.area_min <= area).all()
            and (area <= cfg.area_max).all()
        )
        assert np.allclose(poly.mean(axis=1), 0.0, atol=1e-9)
        edges = np.roll(poly, -1, axis=1) - poly
        lengths = np.linalg.norm(edges, axis=-1)
        cos = -np.sum(edges * np.roll(edges, 1, axis=1), axis=-1) / (
            lengths * np.roll(lengths, 1, axis=1)
        )
        angles = np.degrees(np.arccos(np.clip(cos, -1.0, 1.0)))
        if cls == gen.SQUARE:
            assert np.allclose(angles, 90.0) and np.allclose(
                lengths, lengths[:, :1]
            )
        else:
            assert angles.min() >= cfg.min_angle_deg - 1e-6 and np.allclose(
                angles.sum(axis=1), 180.0
            )


def test_without_circles_the_whole_shape_is_visible(
    gen: ModuleType, plain: Any
) -> None:
    _, _, drawn = gen.sample_batch(plain, rng(), 200, details=True)
    assert (drawn["circles"] == 0).all() and np.allclose(drawn["visible"], 1.0)


def test_circles_behind_the_shape_cover_nothing_of_it(gen: ModuleType) -> None:
    _, _, drawn = gen.sample_batch(
        replace(gen.Config(), p_front=0.0), rng(), 200, details=True
    )
    assert (drawn["circles"] >= 1).all() and np.allclose(drawn["visible"], 1.0)


def test_circles_in_front_cover_the_shape_and_nothing_promises_it_stays_readable(
    gen: ModuleType,
) -> None:
    cfg = gen.Config()
    assert cfg.min_visible == 0.0
    _, _, drawn = gen.sample_batch(cfg, rng(), 2000, details=True)
    assert (
        cfg.circles_min <= drawn["circles"].min()
        and drawn["circles"].max() <= cfg.circles_max
    )
    assert set(np.unique(drawn["circles"])) == set(
        range(cfg.circles_min, cfg.circles_max + 1)
    )
    # Some shapes are mostly hidden. That is what makes a perfect score next to impossible.
    assert (drawn["visible"] < 0.5).any() and (drawn["visible"] > 0.99).any()


def test_min_visible_is_kept_when_it_is_asked_for(gen: ModuleType) -> None:
    _, _, drawn = gen.sample_batch(
        replace(gen.Config(), min_visible=0.6), rng(), 500, details=True
    )
    assert drawn["visible"].min() >= 0.6


def test_a_circle_in_front_hides_the_shape_and_one_behind_does_not(
    gen: ModuleType, plain: Any
) -> None:
    """One filled circle larger than the picture: in front nothing else is left, behind it is
    only another ground."""
    huge = replace(
        plain,
        circles_min=1,
        circles_max=1,
        radius_min=100.0,
        radius_max=100.0,
        p_filled=1.0,
    )
    front, _, drawn_front = gen.sample_batch(
        replace(huge, p_front=1.0), rng(3), 100, details=True
    )
    behind, _, drawn_behind = gen.sample_batch(
        replace(huge, p_front=0.0), rng(3), 100, details=True
    )
    assert np.allclose(drawn_front["visible"], 0.0) and np.allclose(
        drawn_behind["visible"], 1.0
    )
    assert all(len(np.unique(picture)) == 1 for picture in gen.to_uint8(front))
    assert all(len(np.unique(picture)) > 1 for picture in gen.to_uint8(behind))


def test_the_contrast_factor_bounds_the_range_of_a_picture(
    gen: ModuleType,
) -> None:
    cfg = replace(gen.Config(), contrast_min=0.05, contrast_max=0.05)
    x, _, drawn = gen.sample_batch(cfg, rng(), 200, details=True)
    spread = x.reshape(200, -1).max(axis=1) - x.reshape(200, -1).min(axis=1)
    assert np.allclose(drawn["contrast"], 0.05) and spread.max() <= 0.05 + 1e-6
    # Published as 256 grey levels, such a picture keeps only a handful of them.
    levels = [len(np.unique(picture)) for picture in gen.to_uint8(x)]
    assert max(levels) <= 14


def test_the_details_belong_to_the_pictures_they_are_returned_with(
    gen: ModuleType,
) -> None:
    """The batch is shuffled at the end; what was drawn has to be shuffled with it."""
    x, _, drawn = gen.sample_batch(gen.Config(), rng(2), 400, details=True)
    spread = x.reshape(400, -1).max(axis=1) - x.reshape(400, -1).min(axis=1)
    assert (spread <= drawn["contrast"] + 1e-6).all()
    # The factor is a tight bound for most pictures, so a wrong order would break the line above.
    assert np.corrcoef(spread, drawn["contrast"])[0, 1] > 0.8


def test_to_uint8_keeps_the_ends_of_the_scale(gen: ModuleType) -> None:
    out = gen.to_uint8(np.array([0.0, 0.5, 1.0], dtype=np.float32))
    assert out.dtype == np.uint8 and out.tolist() == [0, 128, 255]

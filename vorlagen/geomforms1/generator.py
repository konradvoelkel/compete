"""Triangles against squares, with circles in the way (geomforms1; DEVELOPMENT_PLAN.md §21, §47.6).

The template "geomforms1" of the moderation page, and the generator geomforms1 draws its runs
with since it is a challenge. The lines from `class Config` to `to_uint8` are geomforms1/generator.py
word for word, the sampler its run 1 was drawn with (§21); below them, the blocks of
tools/make_data.py and generate(seed), which draws the training and the test set from two
streams of one seed. Run 1 and 2 were drawn from two seeds; a run from this file has one.

Only numpy. A seed is a recipe: every line that draws a random number, every field of Config and
BLOCK change every future draw. Changing this file ends the current run.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

TRIANGLE, SQUARE = 0, 1


@dataclass(frozen=True)
class Config:
    """Everything that fixes the distribution."""

    size: int = 32
    # Area in px^2, uniform and the same for both classes: counting ink must not give the class away.
    area_min: float = 60.0
    area_max: float = 220.0
    # Smallest inner angle of a triangle; without it there are slivers that read as a stroke.
    min_angle_deg: float = 28.0
    stroke_min: float = 0.8
    stroke_max: float = 2.2
    p_filled: float = 0.5
    bg_max: float = 0.25
    min_contrast: float = 0.35
    margin: float = 1.0
    # Circles. Their number is uniform between the two bounds, the centre uniform over the picture.
    # Three to eight, six in ten of them in front: the owner's choice among the measured variants
    # (DEVELOPMENT_PLAN.md §21.3). More circles add pictures a better network can still read;
    # larger ones in front mostly add pictures nobody can.
    circles_min: int = 3
    circles_max: int = 8
    radius_min: float = 2.0
    radius_max: float = 9.0
    # The share of circles drawn over the shape; the others lie behind it.
    p_front: float = 0.6
    # The share of the shape's ink that the circles in front must leave uncovered. 0: no promise.
    min_visible: float = 0.0
    # The factor the finished picture's contrast is multiplied with, uniform between the bounds.
    contrast_min: float = 0.1
    contrast_max: float = 1.0


def _ccw(poly: np.ndarray) -> np.ndarray:
    """Order the corners counter-clockwise (by the sign of the area)."""
    x, y = poly[..., 0], poly[..., 1]
    twice_area = np.sum(x * np.roll(y, -1, axis=-1) - np.roll(x, -1, axis=-1) * y, axis=-1)
    out = poly.copy()
    out[twice_area < 0] = out[twice_area < 0, ::-1]
    return out


def _scale_to_area(poly: np.ndarray, target: np.ndarray) -> np.ndarray:
    x, y = poly[..., 0], poly[..., 1]
    area = 0.5 * np.abs(np.sum(x * np.roll(y, -1, -1) - np.roll(x, -1, -1) * y, axis=-1))
    return poly * (np.sqrt(target / area))[:, None, None]


def sample_polygons(cfg: Config, rng: np.random.Generator, n: int, cls: int) -> tuple[np.ndarray, np.ndarray]:
    """Corners (n, k, 2), centred on the centroid, with the area that was drawn.

    Drawn are the parameters, not corner points: rotation uniform, area uniform. Two uniform
    points in the picture would not give a uniform direction of the edges.
    """
    area = rng.uniform(cfg.area_min, cfg.area_max, size=n)
    phi = rng.uniform(0, 2 * np.pi, size=n)
    if cls == SQUARE:
        angles = phi[:, None] + np.arange(4) * (np.pi / 2) + np.pi / 4
        radius = np.sqrt(area / 2.0)[:, None]
    else:
        # A triangle lies on its circumcircle and is fixed by three arcs that add up to 360
        # degrees. The inner angle at a corner is half the arc opposite, so min_angle_deg
        # becomes a smallest arc.
        arc_min = 2 * cfg.min_angle_deg
        arcs = np.deg2rad(arc_min + (360.0 - 3 * arc_min) * rng.dirichlet(np.ones(3), size=n))
        angles = phi[:, None] + np.cumsum(arcs, axis=1)
        radius = np.ones((n, 1))
    poly = np.stack([radius * np.cos(angles), radius * np.sin(angles)], axis=-1)
    poly = _scale_to_area(poly, area)
    return _ccw(poly - poly.mean(axis=1, keepdims=True)), area


def _sdf_polygon(poly: np.ndarray, grid: np.ndarray) -> np.ndarray:
    """Signed distance to a convex, counter-clockwise polygon, (B, G). Negative inside."""
    a, b = poly, np.roll(poly, -1, axis=1)
    e = b - a
    w = grid[None, None, :, :] - a[:, :, None, :]
    t = np.clip(np.sum(w * e[:, :, None, :], -1) / np.sum(e * e, -1)[:, :, None], 0.0, 1.0)
    dist = np.linalg.norm(w - t[..., None] * e[:, :, None, :], axis=-1).min(axis=1)
    cross = e[:, :, None, 0] * w[..., 1] - e[:, :, None, 1] * w[..., 0]
    return np.where(np.all(cross >= 0.0, axis=1), -dist, dist)


def _sdf_circle(centre: np.ndarray, radius: np.ndarray, grid: np.ndarray) -> np.ndarray:
    """Signed distance to a circle, (B, G). Negative inside."""
    return np.linalg.norm(grid[None, :, :] - centre[:, None, :], axis=-1) - radius[:, None]


def _ink(sdf: np.ndarray, filled: np.ndarray, stroke: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """How much of each pixel the inside and the outline cover, antialiased over one pixel."""
    inside = np.where(filled[:, None], np.clip(0.5 - sdf, 0.0, 1.0), 0.0)
    band = np.clip(0.5 - (np.abs(sdf) - stroke[:, None] / 2.0), 0.0, 1.0)
    return inside, band


def _paint(img: np.ndarray, inside: np.ndarray, band: np.ndarray, c_fill: np.ndarray, c_stroke: np.ndarray):
    img = img * (1 - inside) + c_fill[:, None] * inside
    return img * (1 - band) + c_stroke[:, None] * band


def _greys(cfg: Config, rng: np.random.Generator, c_bg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Outline and filling of one figure, set off from the ground by at least min_contrast."""
    delta = cfg.min_contrast + rng.random(c_bg.shape) * (1.0 - cfg.min_contrast) * 0.9
    c_stroke = np.where(c_bg > 0.5, c_bg - delta, c_bg + delta)
    c_fill = c_bg + (c_stroke - c_bg) * rng.uniform(0.35, 1.0, size=c_bg.shape)
    return c_stroke, c_fill


def _circles(cfg: Config, rng: np.random.Generator, c_bg: np.ndarray) -> dict[str, np.ndarray]:
    """circles_max circles for each picture; `active` says which of them are drawn."""
    m, k = len(c_bg), cfg.circles_max
    count = rng.integers(cfg.circles_min, cfg.circles_max + 1, size=m)
    c_stroke, c_fill = _greys(cfg, rng, np.repeat(c_bg[:, None], k, axis=1))
    return {
        "count": count,
        "active": np.arange(k)[None, :] < count[:, None],
        "centre": rng.uniform(0.0, cfg.size, size=(m, k, 2)),
        "radius": rng.uniform(cfg.radius_min, cfg.radius_max, size=(m, k)),
        "front": rng.random((m, k)) < cfg.p_front,
        "filled": rng.random((m, k)) < cfg.p_filled,
        "stroke": rng.uniform(cfg.stroke_min, cfg.stroke_max, size=(m, k)),
        "c_stroke": c_stroke,
        "c_fill": c_fill,
    }


def _circle_ink(circles: dict[str, np.ndarray], j: int, grid: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    sdf = _sdf_circle(circles["centre"][:, j], circles["radius"][:, j], grid)
    inside, band = _ink(sdf, circles["filled"][:, j], circles["stroke"][:, j])
    drawn = circles["active"][:, j, None]
    return inside * drawn, band * drawn


def _visible(shape_ink: np.ndarray, circles: dict[str, np.ndarray], grid: np.ndarray) -> np.ndarray:
    """The share of the shape's ink that no circle in front covers."""
    free = np.ones_like(shape_ink)
    for j in range(circles["active"].shape[1]):
        inside, band = _circle_ink(circles, j, grid)
        free *= 1.0 - np.maximum(inside, band) * circles["front"][:, j, None]
    return (shape_ink * free).sum(axis=1) / shape_ink.sum(axis=1)


def sample_batch(cfg: Config, rng: np.random.Generator, n: int, details: bool = False):
    """n pictures with labels, the classes 50:50 and in random order.

    Returns x as float32 (n, size, size) in [0, 1] and y as int64. With details=True a third
    value follows: what was drawn for each picture (area, number of circles, the share of the
    shape left visible, the contrast factor).
    """
    coords = np.arange(cfg.size) + 0.5
    gx, gy = np.meshgrid(coords, coords)
    grid = np.stack([gx.ravel(), gy.ravel()], axis=-1)

    images, labels, drawn = [], [], []
    for cls, m in ((TRIANGLE, n // 2), (SQUARE, n - n // 2)):
        if m == 0:
            continue
        poly, area = sample_polygons(cfg, rng, m, cls)

        # The position is uniform over all places where the shape lies inside the picture.
        # What fits nowhere is drawn again.
        def bounds(p):
            return cfg.margin - p.min(axis=1), cfg.size - cfg.margin - p.max(axis=1)

        lo, hi = bounds(poly)
        fits = np.all(hi > lo, axis=1)
        while not fits.all():
            poly[~fits], area[~fits] = sample_polygons(cfg, rng, int((~fits).sum()), cls)
            lo, hi = bounds(poly)
            fits = np.all(hi > lo, axis=1)
        centre = lo + rng.random((m, 2)) * (hi - lo)

        stroke = rng.uniform(cfg.stroke_min, cfg.stroke_max, size=m)
        filled = rng.random(m) < cfg.p_filled
        c_bg = rng.uniform(0.0, cfg.bg_max, size=m)
        # Half of them inverted: light ground, dark shape. Polarity must not be a cue.
        c_bg = np.where(rng.random(m) < 0.5, 1.0 - c_bg, c_bg)
        c_stroke, c_fill = _greys(cfg, rng, c_bg)
        inside, band = _ink(_sdf_polygon(poly + centre[:, None, :], grid), filled, stroke)

        circles = _circles(cfg, rng, c_bg)
        visible = _visible(np.maximum(inside, band), circles, grid)
        again = visible < cfg.min_visible
        while again.any():
            fresh = _circles(cfg, rng, c_bg[again])
            for key, value in fresh.items():
                circles[key][again] = value
            visible = _visible(np.maximum(inside, band), circles, grid)
            again = visible < cfg.min_visible

        img = np.repeat(c_bg[:, None], grid.shape[0], axis=1)
        for front in (False, True):
            if front:
                img = _paint(img, inside, band, c_fill, c_stroke)
            for j in range(cfg.circles_max):
                layer = (circles["front"][:, j] == front)[:, None]
                c_inside, c_band = _circle_ink(circles, j, grid)
                img = _paint(img, c_inside * layer, c_band * layer, circles["c_fill"][:, j], circles["c_stroke"][:, j])

        # Contrast, turned down around a grey of its own for each picture: the brightness that
        # remains says nothing about the class.
        factor = rng.uniform(cfg.contrast_min, cfg.contrast_max, size=m)
        pivot = rng.random(m)
        img = pivot[:, None] + factor[:, None] * (img - pivot[:, None])

        images.append(np.clip(img, 0.0, 1.0).reshape(-1, cfg.size, cfg.size).astype(np.float32))
        labels.append(np.full(m, cls, dtype=np.int64))
        drawn.append({"area": area, "circles": circles["count"], "visible": visible, "contrast": factor})

    x, y = np.concatenate(images), np.concatenate(labels)
    order = rng.permutation(len(y))
    if not details:
        return x[order], y[order]
    return x[order], y[order], {key: np.concatenate([d[key] for d in drawn])[order] for key in drawn[0]}


def to_uint8(x: np.ndarray) -> np.ndarray:
    """The pictures as they are published: 256 grey levels."""
    return np.rint(x * 255.0).astype(np.uint8)


# Pictures are drawn in blocks of this size, as tools/make_data.py did: part of the recipe.
BLOCK = 2048
TRAIN, TEST = 16384, 4000


def draw(seed: object, n: int) -> tuple[np.ndarray, np.ndarray]:
    """n pictures as uint8 and their classes, drawn in blocks."""
    config = Config()
    rng = np.random.default_rng(seed)
    pictures, classes = [], []
    for start in range(0, n, BLOCK):
        x, y = sample_batch(config, rng, min(BLOCK, n - start))
        pictures.append(to_uint8(x))
        classes.append(y.astype(np.uint8))
    return np.concatenate(pictures), np.concatenate(classes)


def generate(seed: int) -> dict[str, np.ndarray]:
    """Training and test set from one seed: two independent streams of it, one each."""
    train_seed, test_seed = np.random.SeedSequence(seed).spawn(2)
    x_train, y_train = draw(train_seed, TRAIN)
    x_test, y_test = draw(test_seed, TEST)
    return {
        "x_train": x_train,
        "y_train": y_train,
        "x_test": x_test,
        "y_test": y_test,
    }

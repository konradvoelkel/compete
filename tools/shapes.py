"""The distribution of the competitions of the kinds "formen" and "flaeche" (tools/kinds.py).

Triangles, squares and circles, 32x32 grey, rendered from the signed distance to the shape like
geomforms1/generator.py, of which this is a sibling and not a copy: geomforms1's file is frozen
with its data set, and this one serves competitions made on the moderation page
(DEVELOPMENT_PLAN.md §43.7). What it draws per picture:

* one shape of the classes asked for, the classes taking turns and then shuffled, so that they
  occur equally often (to within one);
* its area uniform between two bounds, the same for every class: counting ink must not give the
  class away. The area is the exact area of the shape as drawn, in px^2, which is what a
  competition of the kind "flaeche" asks for;
* outline or filled, light on dark or dark on light, in random greys;
* with *distractors*: circles behind the shape and in front of it, as in geomforms1;
* with *faded*: the contrast turned down afterwards, as in geomforms1.

Only NumPy. Every field of Config, every line that draws a random number and the size of a block
change the whole stream: a seed is a recipe, the generated file is the truth (§16.3). **Frozen
once a run has been drawn with it**, like geomforms1's generator: the run's file in the seed
history names this file's hash.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

TRIANGLE, SQUARE, CIRCLE = "dreieck", "quadrat", "kreis"
# Every shape, in the order a competition's classes are numbered by: the classes of a
# competition are the shapes it asks for, in this order.
SHAPES = (TRIANGLE, SQUARE, CIRCLE)
# Pictures are drawn in blocks of this size, as in tools/make_data.py: part of the recipe.
BLOCK = 2048


@dataclass(frozen=True)
class Config:
    """Everything that fixes the distribution besides the competition's own parameters."""

    size: int = 32
    # Area in px^2, uniform and the same for every class.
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
    # The circles in the way, where a competition has them: as geomforms1's.
    circles_min: int = 3
    circles_max: int = 8
    radius_min: float = 2.0
    radius_max: float = 9.0
    p_front: float = 0.6
    # The factor the finished picture's contrast is multiplied with, where it is faded.
    contrast_min: float = 0.1
    contrast_max: float = 1.0


def polygon_area(poly: np.ndarray) -> np.ndarray:
    x, y = poly[..., 0], poly[..., 1]
    return 0.5 * np.abs(
        np.sum(x * np.roll(y, -1, -1) - np.roll(x, -1, -1) * y, axis=-1)
    )


def counter_clockwise(poly: np.ndarray) -> np.ndarray:
    """The corners in counter-clockwise order (by the sign of the area)."""
    x, y = poly[..., 0], poly[..., 1]
    twice = np.sum(x * np.roll(y, -1, -1) - np.roll(x, -1, -1) * y, axis=-1)
    out = poly.copy()
    out[twice < 0] = out[twice < 0, ::-1]
    return out


def outline(
    cfg: Config, rng: np.random.Generator, shape: str, area: np.ndarray
) -> np.ndarray:
    """The corners of n triangles or squares of the given areas, centred on their centroid:
    rotation uniform; a triangle fixed by three arcs on its circumcircle (as geomforms1's)."""
    n = len(area)
    phi = rng.uniform(0, 2 * np.pi, size=n)
    if shape == SQUARE:
        angles = phi[:, None] + np.arange(4) * (np.pi / 2) + np.pi / 4
    else:
        arc_min = 2 * cfg.min_angle_deg
        arcs = np.deg2rad(
            arc_min + (360.0 - 3 * arc_min) * rng.dirichlet(np.ones(3), size=n)
        )
        angles = phi[:, None] + np.cumsum(arcs, axis=1)
    poly = np.stack([np.cos(angles), np.sin(angles)], axis=-1)
    poly = poly * np.sqrt(area / polygon_area(poly))[:, None, None]
    return counter_clockwise(poly - poly.mean(axis=1, keepdims=True))


def sdf_polygon(poly: np.ndarray, grid: np.ndarray) -> np.ndarray:
    """Signed distance to a convex, counter-clockwise polygon, (B, G). Negative inside."""
    a, b = poly, np.roll(poly, -1, axis=1)
    e = b - a
    w = grid[None, None, :, :] - a[:, :, None, :]
    t = np.clip(
        np.sum(w * e[:, :, None, :], -1) / np.sum(e * e, -1)[:, :, None],
        0.0,
        1.0,
    )
    dist = np.linalg.norm(w - t[..., None] * e[:, :, None, :], axis=-1).min(
        axis=1
    )
    cross = e[:, :, None, 0] * w[..., 1] - e[:, :, None, 1] * w[..., 0]
    return np.where(np.all(cross >= 0.0, axis=1), -dist, dist)


def sdf_circle(
    centre: np.ndarray, radius: np.ndarray, grid: np.ndarray
) -> np.ndarray:
    """Signed distance to a circle, (B, G). Negative inside."""
    return (
        np.linalg.norm(grid[None, :, :] - centre[:, None, :], axis=-1)
        - radius[:, None]
    )


def ink(
    sdf: np.ndarray, filled: np.ndarray, stroke: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """How much of each pixel the inside and the outline cover, antialiased over one pixel."""
    inside = np.where(filled[:, None], np.clip(0.5 - sdf, 0.0, 1.0), 0.0)
    band = np.clip(0.5 - (np.abs(sdf) - stroke[:, None] / 2.0), 0.0, 1.0)
    return inside, band


def paint(
    img: np.ndarray,
    inside: np.ndarray,
    band: np.ndarray,
    c_fill: np.ndarray,
    c_stroke: np.ndarray,
) -> np.ndarray:
    img = img * (1 - inside) + c_fill[:, None] * inside
    return img * (1 - band) + c_stroke[:, None] * band


def greys(
    cfg: Config, rng: np.random.Generator, c_bg: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Outline and filling of a figure, set off from the ground by at least min_contrast."""
    delta = (
        cfg.min_contrast
        + rng.random(c_bg.shape) * (1.0 - cfg.min_contrast) * 0.9
    )
    c_stroke = np.where(c_bg > 0.5, c_bg - delta, c_bg + delta)
    c_fill = c_bg + (c_stroke - c_bg) * rng.uniform(0.35, 1.0, size=c_bg.shape)
    return c_stroke, c_fill


def sample_batch(
    cfg: Config,
    rng: np.random.Generator,
    n: int,
    shapes: tuple[str, ...],
    distractors: bool,
    faded: bool,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """n pictures: x as float32 (n, size, size) in [0, 1], the class of each as int64 (its
    place in *shapes*), and the area of each shape in px^2 as float64."""
    if not shapes or any(shape not in SHAPES for shape in shapes):
        raise ValueError(f"shapes must be some of {SHAPES}, not {shapes}")
    coords = np.arange(cfg.size) + 0.5
    gx, gy = np.meshgrid(coords, coords)
    grid = np.stack([gx.ravel(), gy.ravel()], axis=-1)

    cls = rng.permutation(np.arange(n) % len(shapes))
    area = rng.uniform(cfg.area_min, cfg.area_max, size=n)
    sdf = np.empty((n, grid.shape[0]))
    for number, shape in enumerate(shapes):
        mine = np.flatnonzero(cls == number)
        if not len(mine):
            continue
        if shape == CIRCLE:
            radius = np.sqrt(area[mine] / np.pi)
            span = cfg.size - 2 * (cfg.margin + radius)
            centre = (
                cfg.margin
                + radius[:, None]
                + rng.random((len(mine), 2)) * span[:, None]
            )
            sdf[mine] = sdf_circle(centre, radius, grid)
            continue
        # A flat triangle of a large area is longer than the picture. What does not fit is
        # drawn again with the same area, rotation and form new: so the areas stay uniform,
        # which is what a competition of the kind "flaeche" asks for.
        poly = outline(cfg, rng, shape, area[mine])

        def bounds(p: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            return cfg.margin - p.min(axis=1), cfg.size - cfg.margin - p.max(
                axis=1
            )

        lo, hi = bounds(poly)
        fits = np.all(hi > lo, axis=1)
        while not fits.all():
            poly[~fits] = outline(cfg, rng, shape, area[mine][~fits])
            lo, hi = bounds(poly)
            fits = np.all(hi > lo, axis=1)
        centre = lo + rng.random((len(mine), 2)) * (hi - lo)
        sdf[mine] = sdf_polygon(poly + centre[:, None, :], grid)

    stroke = rng.uniform(cfg.stroke_min, cfg.stroke_max, size=n)
    filled = rng.random(n) < cfg.p_filled
    c_bg = rng.uniform(0.0, cfg.bg_max, size=n)
    # Half of them inverted: light ground, dark shape. Polarity must not be a cue.
    c_bg = np.where(rng.random(n) < 0.5, 1.0 - c_bg, c_bg)
    c_stroke, c_fill = greys(cfg, rng, c_bg)
    inside, band = ink(sdf, filled, stroke)

    img = np.repeat(c_bg[:, None], grid.shape[0], axis=1)
    if distractors:
        k = cfg.circles_max
        count = rng.integers(cfg.circles_min, cfg.circles_max + 1, size=n)
        active = np.arange(k)[None, :] < count[:, None]
        centres = rng.uniform(0.0, cfg.size, size=(n, k, 2))
        radii = rng.uniform(cfg.radius_min, cfg.radius_max, size=(n, k))
        front = rng.random((n, k)) < cfg.p_front
        circle_filled = rng.random((n, k)) < cfg.p_filled
        circle_stroke = rng.uniform(cfg.stroke_min, cfg.stroke_max, size=(n, k))
        cc_stroke, cc_fill = greys(
            cfg, rng, np.repeat(c_bg[:, None], k, axis=1)
        )
        for in_front in (False, True):
            if in_front:
                img = paint(img, inside, band, c_fill, c_stroke)
            for j in range(k):
                layer = (active[:, j] & (front[:, j] == in_front))[:, None]
                c_inside, c_band = ink(
                    sdf_circle(centres[:, j], radii[:, j], grid),
                    circle_filled[:, j],
                    circle_stroke[:, j],
                )
                img = paint(
                    img,
                    c_inside * layer,
                    c_band * layer,
                    cc_fill[:, j],
                    cc_stroke[:, j],
                )
    else:
        img = paint(img, inside, band, c_fill, c_stroke)

    if faded:
        # Turned down around a grey of its own for each picture: what remains says nothing
        # about the class.
        factor = rng.uniform(cfg.contrast_min, cfg.contrast_max, size=n)
        pivot = rng.random(n)
        img = pivot[:, None] + factor[:, None] * (img - pivot[:, None])

    x = (
        np.clip(img, 0.0, 1.0)
        .reshape(-1, cfg.size, cfg.size)
        .astype(np.float32)
    )
    return x, cls.astype(np.int64), area


def to_uint8(x: np.ndarray) -> np.ndarray:
    """The pictures as they are published: 256 grey levels."""
    return np.rint(x * 255.0).astype(np.uint8)


def draw(
    seed: int,
    n: int,
    shapes: tuple[str, ...],
    distractors: bool,
    faded: bool,
    cfg: Config | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """n pictures as uint8, their classes and their areas, drawn in blocks from *seed*."""
    cfg = cfg or Config()
    rng = np.random.default_rng(seed)
    pictures, classes, areas = [], [], []
    for start in range(0, n, BLOCK):
        x, y, area = sample_batch(
            cfg, rng, min(BLOCK, n - start), shapes, distractors, faded
        )
        pictures.append(to_uint8(x))
        classes.append(y)
        areas.append(area)
    return (
        np.concatenate(pictures),
        np.concatenate(classes),
        np.concatenate(areas),
    )

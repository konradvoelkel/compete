"""The site's own lettering: a monoline sans drawn from lines and arcs, for the sharing cards
(brand.card(), DEVELOPMENT_PLAN.md §44).

Why a font of its own: the cards are drawn where the site is built and, for a competition made on
the moderation page, by the scorer on the server, which has nothing but Python, polars and numpy
(CLAUDE.md, "Was beißt" 17). No Pillow, no FreeType, no font file to license or to pin. A glyph is
a few strokes on a grid; a stroke is a capsule (a line with round ends) of one width; the text is
filled with 8 x 8 samples per pixel, as the mark is (tools/brand.py).

The grid: the baseline at 0 and every stroke's middle line at least 5 units above it, so that a
stroke 10 units wide sits on the baseline. Lower case reaches 45 (its ink 50), capitals, figures
and ascenders 65 (ink 70), descenders -17 (ink -22), the dots over umlauts 79 (ink 84). A text
set at a cap height of h pixels is drawn at h / 70 pixels per unit.

What has no glyph here is drawn as an empty box, never left out: a title that shows a box says
which character is missing. Nothing but the standard library.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Iterable

Point = tuple[float, float]
Stroke = list[Point]
# A piece of a stroke in pixels, (x0, y0, x1, y1), y down; and the same made ready for span():
# its ends, its direction and its length.
Segment = tuple[float, float, float, float]
Prepared = tuple[float, float, float, float, float, float, float]

STROKE = 10  # the width of every stroke, in units
CAP = 70  # ink height of a capital
ASCENT = 84  # the highest ink: dots over a capital
DESCENT = 22  # the lowest ink below the baseline
TRACKING = 8  # space between the ink of two glyphs
SPACE = 26
SAMPLES = 8  # per pixel and axis, as in tools/brand.py


def line(*points: Point) -> Stroke:
    return list(points)


def arc(
    cx: float, cy: float, rx: float, ry: float, start: float, end: float
) -> Stroke:
    """Points on an ellipse from the angle *start* to *end* (degrees, counter-clockwise from the
    right, y up), one every 12 degrees or less: at the sizes of a card the chord lies less than a
    fifth of a pixel inside the curve."""
    steps = max(2, math.ceil(abs(end - start) / 12))
    return [
        (
            cx + rx * math.cos(math.radians(start + (end - start) * i / steps)),
            cy + ry * math.sin(math.radians(start + (end - start) * i / steps)),
        )
        for i in range(steps + 1)
    ]


def circle(cx: float, cy: float, rx: float, ry: float | None = None) -> Stroke:
    return arc(cx, cy, rx, rx if ry is None else ry, 0, 360)


def dot(x: float, y: float) -> Stroke:
    return [(x, y), (x, y)]


def joined(*parts: Stroke) -> Stroke:
    """One stroke through several pieces, each starting where the one before ended."""
    out: Stroke = []
    for part in parts:
        out.extend(part[1:] if out and part and out[-1] == part[0] else part)
    return out


def shifted(
    strokes: list[Stroke], dx: float, dy: float, scale: float = 1
) -> list[Stroke]:
    return [[(x * scale + dx, y * scale + dy) for x, y in s] for s in strokes]


def dots(*xs: float, y: float = 62) -> list[Stroke]:
    return [dot(x, y) for x in xs]


BOWL = circle(25, 25, 20)

LOWER: dict[str, list[Stroke]] = {
    "a": [BOWL, line((45, 45), (45, 5))],
    "b": [line((5, 65), (5, 5)), BOWL],
    "c": [arc(25, 25, 20, 20, 42, 318)],
    "d": [BOWL, line((45, 65), (45, 5))],
    "e": [joined(line((6, 25), (45, 25)), arc(25, 25, 20, 20, 0, 318))],
    "f": [
        joined(line((13, 5), (13, 52)), arc(27, 52, 14, 14, 180, 45)),
        line((3, 45), (28, 45)),
    ],
    "g": [
        BOWL,
        joined(line((45, 45), (45, -3)), arc(25, -3, 20, 14, 0, -155)),
    ],
    "h": [
        line((5, 65), (5, 5)),
        joined(arc(25, 25, 20, 20, 180, 0), line((45, 25), (45, 5))),
    ],
    "i": [line((5, 45), (5, 5)), dot(5, 63)],
    "j": [
        joined(line((14, 45), (14, -3)), arc(3, -3, 11, 14, 0, -165)),
        dot(14, 63),
    ],
    "k": [
        line((5, 65), (5, 5)),
        line((40, 45), (5, 18)),
        line((18, 28), (42, 5)),
    ],
    "l": [line((5, 65), (5, 5))],
    "m": [
        line((5, 45), (5, 5)),
        joined(arc(20, 30, 15, 15, 180, 0), line((35, 30), (35, 5))),
        joined(arc(50, 30, 15, 15, 180, 0), line((65, 30), (65, 5))),
    ],
    "n": [
        line((5, 45), (5, 5)),
        joined(arc(25, 25, 20, 20, 180, 0), line((45, 25), (45, 5))),
    ],
    "o": [BOWL],
    "p": [line((5, 45), (5, -17)), BOWL],
    "q": [BOWL, line((45, 45), (45, -17))],
    "r": [line((5, 45), (5, 5)), arc(25, 25, 20, 20, 180, 70)],
    "s": [
        joined(arc(23, 35, 16, 10, 30, 270), arc(23, 15, 17, 10, 90, -150)),
    ],
    "t": [
        joined(line((14, 62), (14, 17)), arc(26, 17, 12, 12, 180, 290)),
        line((3, 45), (29, 45)),
    ],
    "u": [
        joined(line((5, 45), (5, 25)), arc(25, 25, 20, 20, 180, 360)),
        line((45, 45), (45, 5)),
    ],
    "v": [line((5, 45), (25, 5), (45, 45))],
    "w": [line((5, 45), (19, 5), (35, 40), (51, 5), (65, 45))],
    "x": [line((5, 45), (43, 5)), line((43, 45), (5, 5))],
    "y": [line((5, 45), (25, 5)), line((45, 45), (14, -17))],
    "z": [line((6, 45), (43, 45), (6, 5), (45, 5))],
}
LOWER["ß"] = [
    joined(
        line((5, 5), (5, 48)),
        arc(20, 48, 15, 15, 180, -55),
        arc(22, 19, 19, 15, 75, -160),
    )
]
LOWER["ä"] = [*LOWER["a"], *dots(15, 35)]
LOWER["ö"] = [*LOWER["o"], *dots(15, 35)]
LOWER["ü"] = [*LOWER["u"], *dots(15, 35)]

UPPER: dict[str, list[Stroke]] = {
    "A": [line((5, 5), (30, 65), (55, 5)), line((15, 27), (45, 27))],
    "B": [
        line((5, 5), (5, 65)),
        joined(
            line((5, 65), (26, 65)),
            arc(26, 50, 15, 15, 90, -90),
            line((26, 35), (5, 35)),
        ),
        joined(
            line((5, 35), (29, 35)),
            arc(29, 20, 15, 15, 90, -90),
            line((29, 5), (5, 5)),
        ),
    ],
    "C": [arc(35, 35, 30, 30, 45, 315)],
    "D": [
        line((5, 5), (5, 65)),
        joined(
            line((5, 65), (25, 65)),
            arc(25, 35, 30, 30, 90, -90),
            line((25, 5), (5, 5)),
        ),
    ],
    "E": [line((45, 65), (5, 65), (5, 5), (45, 5)), line((5, 35), (38, 35))],
    "F": [line((45, 65), (5, 65), (5, 5)), line((5, 35), (38, 35))],
    "G": [
        joined(arc(35, 35, 30, 30, 45, 360), line((65, 35), (65, 5))),
        line((42, 33), (65, 33)),
    ],
    "H": [
        line((5, 5), (5, 65)),
        line((50, 5), (50, 65)),
        line((5, 35), (50, 35)),
    ],
    "I": [line((5, 5), (5, 65))],
    "J": [joined(line((38, 65), (38, 22)), arc(21, 22, 17, 17, 0, -180))],
    "K": [
        line((5, 5), (5, 65)),
        line((47, 65), (5, 24)),
        line((19, 37), (49, 5)),
    ],
    "L": [line((5, 65), (5, 5), (42, 5))],
    "M": [line((5, 5), (5, 65), (35, 15), (65, 65), (65, 5))],
    "N": [line((5, 5), (5, 65), (50, 5), (50, 65))],
    "O": [circle(35, 35, 30)],
    "P": [
        line((5, 5), (5, 65)),
        joined(
            line((5, 65), (27, 65)),
            arc(27, 49, 16, 16, 90, -90),
            line((27, 33), (5, 33)),
        ),
    ],
    "Q": [circle(35, 35, 30), line((44, 22), (66, 2))],
    "S": [
        joined(arc(28, 50, 20, 15, 30, 270), arc(28, 20, 21, 15, 90, -150)),
    ],
    "T": [line((3, 65), (51, 65)), line((27, 65), (27, 5))],
    "U": [
        joined(
            line((5, 65), (5, 30)),
            arc(30, 30, 25, 25, 180, 360),
            line((55, 30), (55, 65)),
        ),
    ],
    "V": [line((3, 65), (29, 5), (55, 65))],
    "W": [line((3, 65), (19, 5), (38, 58), (57, 5), (73, 65))],
    "X": [line((5, 65), (50, 5)), line((50, 65), (5, 5))],
    "Y": [line((3, 65), (27, 34), (51, 65)), line((27, 34), (27, 5))],
    "Z": [line((6, 65), (50, 65), (6, 5), (52, 5))],
}
UPPER["R"] = [*UPPER["P"], line((24, 33), (47, 5))]
UPPER["Ä"] = [*UPPER["A"], *dots(19, 41, y=79)]
UPPER["Ö"] = [*UPPER["O"], *dots(24, 46, y=79)]
UPPER["Ü"] = [*UPPER["U"], *dots(19, 41, y=79)]

FIGURES: dict[str, list[Stroke]] = {
    "0": [circle(25, 35, 20, 30)],
    "1": [line((8, 52), (26, 65), (26, 5))],
    "2": [
        joined(arc(24, 46, 19, 19, 160, -25), line((41.2, 38), (6, 5), (44, 5)))
    ],
    "3": [joined(arc(23, 49, 17, 16, 150, -90), arc(23, 19, 20, 14, 90, -150))],
    "4": [line((36, 5), (36, 65), (4, 22), (48, 22))],
    "5": [
        joined(
            line((44, 65), (12, 65), (9, 36)), arc(25, 22, 19, 17, 140, -150)
        )
    ],
    "6": [circle(25, 23, 19, 18), line((8, 30), (32, 65))],
    "7": [line((5, 65), (45, 65), (17, 5))],
    "8": [circle(25, 50, 15), circle(25, 19, 18, 16)],
    "9": [circle(25, 47, 19, 18), line((42, 40), (18, 5))],
}

MARKS: dict[str, list[Stroke]] = {
    ".": [dot(5, 5)],
    ",": [line((7, 8), (3, -9))],
    ":": [dot(5, 5), dot(5, 40)],
    ";": [dot(6, 40), line((7, 8), (3, -9))],
    "-": [line((5, 28), (30, 28))],
    "–": [line((5, 28), (50, 28))],
    "—": [line((5, 28), (85, 28))],
    "·": [dot(5, 32)],
    "(": [arc(32, 31, 26, 46, 125, 235)],
    ")": [arc(5, 31, 26, 46, 55, -55)],
    "/": [line((5, -12), (38, 72))],
    "+": [line((5, 30), (41, 30)), line((23, 12), (23, 48))],
    "=": [line((5, 22), (40, 22)), line((5, 38), (40, 38))],
    "×": [line((6, 47), (36, 17)), line((36, 47), (6, 17))],
    "'": [line((5, 65), (5, 50))],
    "’": [line((7, 65), (4, 51))],
    "‘": [line((4, 65), (7, 51))],
    '"': [line((5, 65), (5, 50)), line((17, 65), (17, 50))],
    "“": [line((5, 65), (8, 51)), line((17, 65), (20, 51))],
    "”": [line((8, 65), (5, 51)), line((20, 65), (17, 51))],
    "„": [line((8, 8), (5, -6)), line((20, 8), (17, -6))],
    "!": [line((5, 65), (5, 22)), dot(5, 5)],
    "?": [
        joined(
            arc(22, 48, 17, 16, 160, -60), line((30.5, 34), (22, 24), (22, 22))
        ),
        dot(22, 5),
    ],
    "…": [dot(5, 5), dot(22, 5), dot(39, 5)],
    "_": [line((5, -12), (45, -12))],
    "&": [
        joined(
            line((52, 5), (16, 43)),
            arc(25, 52, 11, 12, 225, -45),
            line((33, 43), (10, 24)),
            arc(24, 18, 15, 13, 150, 300),
            line((31.5, 6.7), (50, 26)),
        )
    ],
    "%": [
        circle(14, 52, 9, 13),
        circle(46, 18, 9, 13),
        line((48, 65), (12, 5)),
    ],
    "²": shifted(FIGURES["2"], 0, 36, 0.5),
    "³": shifted(FIGURES["3"], 0, 36, 0.5),
}

# Where a glyph's ink starts, in its own units, where its leftmost stroke is not that: the hook
# of a j reaches under the letter before it.
LEFT = {"j": 9.0}

# What has no glyph: an empty box of the lower case's height.
BOX = [line((5, 5), (35, 5), (35, 45), (5, 45), (5, 5))]

GLYPHS: dict[str, list[Stroke]] = {**LOWER, **UPPER, **FIGURES, **MARKS}


@functools.cache
def glyph(char: str) -> tuple[float, tuple[tuple[Point, ...], ...]]:
    """(advance, strokes) of *char*, its ink starting at x = 0 of its own box: every glyph is
    moved so that the middle line of its leftmost stroke lies half a stroke right of 0."""
    if char == " ":
        return float(SPACE), ()
    strokes = GLYPHS.get(char, BOX)
    left = LEFT.get(char, min(x for stroke in strokes for x, _ in stroke))
    right = max(x for stroke in strokes for x, _ in stroke)
    moved = tuple(
        tuple((x - left + STROKE / 2, y) for x, y in stroke)
        for stroke in strokes
    )
    return right - left + STROKE + TRACKING, moved


def known(char: str) -> bool:
    return char == " " or char in GLYPHS


def advance(text: str) -> float:
    """The width of *text* in units, without the tracking after its last glyph."""
    if not text:
        return 0.0
    return sum(glyph(c)[0] for c in text) - TRACKING


def wrap(text: str, units: float) -> list[str] | None:
    """*text* broken at spaces into lines no wider than *units*, or None where a single word is
    wider."""
    lines: list[str] = []
    for word in text.split():
        if advance(word) > units:
            return None
        candidate = f"{lines[-1]} {word}" if lines else word
        if lines and advance(candidate) <= units:
            lines[-1] = candidate
        else:
            lines.append(word)
    return lines


def balanced(text: str, units: float) -> list[str] | None:
    """*text* in as few lines no wider than *units* as wrap() needs, the words shared out so
    that the longest line is as short as it can be: "Einführung in / Deep Learning", not
    "Einführung in Deep / Learning". None where a single word is wider."""
    greedy = wrap(text, units)
    if greedy is None or len(greedy) < 2:
        return greedy
    words = text.split()
    count = len(greedy)

    @functools.cache
    def best(start: int, left: int) -> tuple[float, tuple[str, ...]]:
        """The narrowest way to set words[start:] in *left* lines: (its widest line, lines)."""
        if left == 1:
            rest = " ".join(words[start:])
            return advance(rest), (rest,)
        found: tuple[float, tuple[str, ...]] = (math.inf, ())
        for stop in range(start + 1, len(words) - left + 2):
            head = " ".join(words[start:stop])
            wide = advance(head)
            if wide > units:
                break
            tail_wide, tail = best(stop, left - 1)
            widest = max(wide, tail_wide)
            if widest < found[0]:
                found = (widest, (head, *tail))
        return found

    widest, lines = best(0, count)
    return list(lines) if widest <= units else greedy


def fit(
    text: str, width: int, lines: int, sizes: Iterable[int]
) -> tuple[list[str], int]:
    """The largest cap height of *sizes* (pixels, largest first) at which *text* takes at most
    *lines* lines of *width* pixels, and those lines. Where none does, the smallest size, its
    lines cut after *lines* and the last ended with an ellipsis."""
    chosen = list(sizes)
    for size in chosen:
        wrapped = balanced(text, width * CAP / size)
        if wrapped is not None and len(wrapped) <= lines:
            return wrapped, size
    size = chosen[-1]
    units = width * CAP / size
    words, kept = text.split(), []
    for word in words:
        while advance(word) > units and len(word) > 1:
            word = word[:-1]
        kept.append(word)
    wrapped = wrap(" ".join(kept), units) or [""]
    if len(wrapped) > lines:
        wrapped = wrapped[:lines]
        last = wrapped[-1]
        while last and advance(last + "…") > units:
            last = last[:-1].rstrip()
        wrapped[-1] = last + "…"
    return wrapped, size


def capsules(
    text: str, x: float, baseline: float, scale: float
) -> list[Segment]:
    """The strokes of *text* as segments in pixels, (x0, y0, x1, y1), y down, set from *x* on the
    *baseline* at *scale* pixels per unit."""
    out: list[Segment] = []
    pen = x
    for char in text:
        width, strokes = glyph(char)
        for stroke in strokes:
            points = [
                (pen + px * scale, baseline - py * scale) for px, py in stroke
            ]
            if len(points) == 1:
                points = points * 2
            out.extend(
                (x0, y0, x1, y1)
                for (x0, y0), (x1, y1) in zip(points, points[1:], strict=False)
            )
        pen += width * scale
    return out


def prepared(segment: Segment) -> Prepared:
    x0, y0, x1, y1 = segment
    length = math.hypot(x1 - x0, y1 - y0)
    if length:
        return x0, y0, x1, y1, (x1 - x0) / length, (y1 - y0) / length, length
    return x0, y0, x1, y1, 0.0, 0.0, 0.0


def span(
    segment: Prepared, radius: float, y: float
) -> tuple[float, float] | None:
    """Where the line at height *y* crosses the capsule around *segment*, or None: the union of
    the two end discs and the band between them, which is one stretch, the capsule being convex."""
    x0, y0, x1, y1, ux, uy, length = segment
    lo, hi = math.inf, -math.inf
    rest = radius * radius - (y - y0) * (y - y0)
    if rest >= 0:
        half = math.sqrt(rest)
        lo, hi = x0 - half, x0 + half
    rest = radius * radius - (y - y1) * (y - y1)
    if rest >= 0:
        half = math.sqrt(rest)
        if x1 - half < lo:
            lo = x1 - half
        if x1 + half > hi:
            hi = x1 + half
    if length:
        # In the band: |(p - p0) x u| <= r and 0 <= (p - p0) . u <= length, for p = (x, y).
        dy = y - y0
        a_lo, a_hi = -math.inf, math.inf
        across = dy * ux  # the cross product is -uy * (x - x0) + dy * ux
        if uy:
            first, second = (
                (across - radius) / uy + x0,
                (across + radius) / uy + x0,
            )
            a_lo, a_hi = (first, second) if first < second else (second, first)
        elif not -radius <= across <= radius:
            return (lo, hi) if lo <= hi else None
        along = dy * uy  # the dot product is ux * (x - x0) + dy * uy
        if ux:
            first, second = (-along) / ux + x0, (length - along) / ux + x0
            if first > second:
                first, second = second, first
            if first > a_lo:
                a_lo = first
            if second < a_hi:
                a_hi = second
        elif not 0 <= along <= length:
            a_lo, a_hi = math.inf, -math.inf
        if a_lo <= a_hi:
            if a_lo < lo:
                lo = a_lo
            if a_hi > hi:
                hi = a_hi
    return (lo, hi) if lo <= hi else None


def draw(
    canvas: bytearray,
    width: int,
    text: str,
    x: float,
    baseline: float,
    cap: float,
    rgb: tuple[int, int, int],
) -> None:
    """Set *text* into *canvas* (rows of RGB bytes, *width* pixels wide) from *x* on *baseline*,
    capitals *cap* pixels high, in *rgb*: each pixel takes the share of its 64 samples the strokes
    cover."""
    scale = cap / CAP
    radius = STROKE / 2 * scale
    segments = capsules(text, x, baseline, scale)
    if not segments:
        return
    height = len(canvas) // (3 * width)
    left = max(0, math.floor(min(min(s[0], s[2]) for s in segments) - radius))
    right = min(
        width, math.ceil(max(max(s[0], s[2]) for s in segments) + radius) + 1
    )
    top = max(0, math.floor(min(min(s[1], s[3]) for s in segments) - radius))
    bottom = min(
        height, math.ceil(max(max(s[1], s[3]) for s in segments) + radius) + 1
    )
    n = (right - left) * SAMPLES
    # Each segment under the pixel rows it reaches, once: a row asks only its own.
    rows: dict[int, list[Prepared]] = {}
    for segment in segments:
        ready = prepared(segment)
        first_row = max(top, math.floor(min(segment[1], segment[3]) - radius))
        last_row = min(
            bottom - 1, math.ceil(max(segment[1], segment[3]) + radius)
        )
        for py in range(first_row, last_row + 1):
            rows.setdefault(py, []).append(ready)
    full = SAMPLES * SAMPLES
    for py in range(top, bottom):
        near = rows.get(py)
        if not near:
            continue
        total = 0
        for k in range(SAMPLES):
            y = py + (k + 0.5) / SAMPLES
            line_bytes = bytearray(n)
            for ready in near:
                crossed = span(ready, radius, y)
                if crossed is None:
                    continue
                first = max(0, math.ceil((crossed[0] - left) * SAMPLES - 0.5))
                end = min(
                    n, math.floor((crossed[1] - left) * SAMPLES - 0.5) + 1
                )
                if end > first:
                    line_bytes[first:end] = b"\x01" * (end - first)
            total += int.from_bytes(line_bytes, "big")
        if not total:
            continue
        counts = total.to_bytes(n, "big")
        row = 3 * (py * width + left)
        # Only where the row has ink: the stretches between the first and last sample hit.
        start = (n - len(counts.lstrip(b"\x00"))) // SAMPLES
        stop = (len(counts.rstrip(b"\x00")) + SAMPLES - 1) // SAMPLES
        for px in range(start, stop):
            hit = sum(counts[px * SAMPLES : (px + 1) * SAMPLES])
            if not hit:
                continue
            at = row + 3 * px
            if hit == full:
                canvas[at : at + 3] = bytes(rgb)
                continue
            for channel in range(3):
                base = canvas[at + channel]
                canvas[at + channel] = (
                    rgb[channel] * hit + base * (full - hit) + full // 2
                ) // full

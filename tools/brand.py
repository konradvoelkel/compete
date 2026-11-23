"""The mark of the site: a winners' podium in front of a triangle in general position.

    uv run python tools/brand.py           writes the five files below into web/brand/
    uv run python tools/brand.py --check   writes nothing; fails with a line per file that is
                                           missing or differs from what this script would write

    logo.svg               the mark alone on a transparent ground, with dark tones for a dark one
    favicon.svg            the mark on a rounded tile, one picture in both colour schemes
    favicon.ico            the tile at 16, 32 and 48 px, as PNG images in an ICO container
    apple-touch-icon.png   180 px, the tile square and opaque: iOS rounds the corners itself
    icon-192.png           192 px, the rounded tile

Generated, never drawn (Playbook §3.13). The geometry is the data below, on a grid of 64 units; the
colours are taken from tools/palette.py and none is typed here. To change the mark, change the data
and run the tool; the files are output, and tests/test_brand.py holds them against this script.

Nothing but the standard library. The script fills the shapes itself (8 x 8 samples per pixel, in
whole numbers) and packs the PNG data itself, so the bytes depend neither on the machine nor on
the zlib a Python was built with, nor on the day.

The sharing card (card(), DEVELOPMENT_PLAN.md §39) is not one of these files: tools/build.py
draws it with every build, from the mark and pictures of a competition, and packs it with zlib,
because a picture of 1200 x 630 pixels is too large for the packer above.
"""

from __future__ import annotations

import functools
import math
import struct
import sys
import zlib
from bisect import bisect_right
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path
from typing import Any

import lettering
import palette

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "web" / "brand"

GRID = 64  # the design grid; y grows downwards
RADIUS = 12  # corner of the tile

# The triangle behind the podium: scalene, no right angle, no side level or upright. Its angles are
# within a quarter of a degree of 75, 60 and 45, the acute triangle whose angles stay furthest
# from each other and from a right angle. All three corners show: one left of the podium, two above.
TRIANGLE = ((27, 6), (59, 34), (4, 53))

# The podium, left to right: second, first and third place as (left, top, right, bottom). The steps
# touch and share one base. Every edge is a multiple of 4, a whole pixel at 16, 32 and 48 px.
PODIUM = ((16, 40, 28, 56), (28, 28, 44, 56), (44, 48, 56, 56))

# Role -> name in the palette, the same names by which web/style.css colours the mark in a heading.
# `soft` is the brand tone of the other mode, so ground, triangle and podium are three steps of
# lightness in both: from light to dark on light, from dark to light on dark. tests/test_brand.py
# holds the contrast between them.
ROLES = {"tile": "tint", "triangle": "soft", "podium": "accent"}
LIGHT = {role: palette.LIGHT[name] for role, name in ROLES.items()}
DARK = {role: palette.DARK[name] for role, name in ROLES.items()}

SAMPLES = 8  # per pixel and axis
ICO_SIZES = (16, 32, 48)

Point = tuple[int, int]
Spans = Callable[
    [int, int], list[tuple[int, int]]
]  # (row of samples, samples per axis) -> [first, end)
Layer = tuple[
    tuple[int, int, int], list[Spans]
]  # the three bytes of a colour, and what it fills


def podium_outline() -> list[Point]:
    """The three steps as one staircase, so that no renderer leaves a seam between them."""
    for (_, _, right, bottom), (left, _, _, next_bottom) in pairwise(PODIUM):
        if right != left or bottom != next_bottom:
            raise ValueError(
                "the steps of the podium must touch and share one base"
            )
    tops = [
        point
        for left, top, right, _ in PODIUM
        for point in ((left, top), (right, top))
    ]
    return [(PODIUM[0][0], PODIUM[0][3]), *tops, (PODIUM[-1][2], PODIUM[-1][3])]


def mark_box() -> tuple[int, int, int, int]:
    """Left, top, width and height of triangle and podium together."""
    xs, ys = zip(*TRIANGLE, *podium_outline(), strict=True)
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


# ---- SVG


def path(points: Any) -> str:
    return "M" + "L".join(f"{x} {y}" for x, y in points) + "Z"


def svg(tile: bool) -> str:
    """On its tile (favicon.svg) the mark is one picture in every colour scheme, like the ICO and
    the PNGs: the tile is its ground. That file carries no style sheet; the server sends its
    Content-Security-Policy (style-src 'self') with it too, and a browser would refuse one.

    Alone (logo.svg) the mark stands on a ground that is not its own, so one media query gives it
    the dark tones. The light tones are attributes and hold wherever the style sheet is not applied.
    """
    shapes = {
        "tile": f'rect width="{GRID}" height="{GRID}" rx="{RADIUS}"',
        "triangle": f'path d="{path(TRIANGLE)}"',
        "podium": f'path d="{path(podium_outline())}"',
    }
    fills = {role: f'fill="{palette.to_hex(LIGHT[role])}"' for role in shapes}
    if tile:
        drawn = "".join(
            f"<{shape} {fills[role]}/>\n" for role, shape in shapes.items()
        )
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {GRID} {GRID}">\n{drawn}</svg>\n'
    del shapes["tile"]
    left, top, width, height = mark_box()
    dark = "".join(
        f".{role}{{fill:{palette.to_hex(DARK[role])}}}" for role in shapes
    )
    drawn = "".join(
        f'<{shape} class="{role}" {fills[role]}/>\n'
        for role, shape in shapes.items()
    )
    return (
        # width and height: the size an <img> takes when the page names none
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{left} {top} {width} {height}"'
        f' width="{width}" height="{height}">\n'
        f"<style>@media (prefers-color-scheme:dark){{{dark}}}</style>\n{drawn}</svg>\n"
    )


# ---- Filling shapes
#
# A picture of `size` pixels is sampled at n = size * SAMPLES points per axis; sample i sits at
# (2i + 1) * GRID / 2n grid units. All of it is whole-number arithmetic, so a sample is inside a
# shape or it is not, on every machine.


def first_sample(numerator: int, denominator: int, n: int) -> int:
    """Index of the first of n samples at or right of numerator / denominator grid units."""
    if denominator < 0:
        numerator, denominator = -numerator, -denominator
    index = -(
        (GRID * denominator - 2 * n * numerator) // (2 * GRID * denominator)
    )  # rounds up
    return min(max(index, 0), n)


def polygon(points: Any) -> Spans:
    edges = list(pairwise([*points, points[0]]))

    def spans(row: int, n: int) -> list[tuple[int, int]]:
        y = (
            2 * row + 1
        ) * GRID  # times 2n, like every height in the comparison below
        crossings = []
        for (x0, y0), (x1, y1) in edges:
            if (
                min(y0, y1) * 2 * n <= y < max(y0, y1) * 2 * n
            ):  # a level edge never crosses
                rise = (y1 - y0) * 2 * n
                crossings.append(
                    first_sample(
                        x0 * rise + (y - y0 * 2 * n) * (x1 - x0), rise, n
                    )
                )
        crossings.sort()
        return list(zip(crossings[::2], crossings[1::2], strict=True))

    return spans


def disc(cx: int, cy: int, radius: int) -> Spans:
    def spans(row: int, n: int) -> list[tuple[int, int]]:
        # Times 2n, the sample centres are whole numbers: (2i + 1) * GRID.
        left_over = (radius * 2 * n) ** 2 - (
            (2 * row + 1) * GRID - cy * 2 * n
        ) ** 2
        if left_over < 0:
            return []
        half = math.isqrt(left_over)
        return [
            (
                first_sample(cx * 2 * n - half, 2 * n, n),
                first_sample(cx * 2 * n + half + 1, 2 * n, n),
            )
        ]

    return spans


def rectangle(left: int, top: int, right: int, bottom: int) -> Spans:
    return polygon([(left, top), (right, top), (right, bottom), (left, bottom)])


def tile_shapes(rounded: bool) -> list[Spans]:
    if not rounded:
        return [rectangle(0, 0, GRID, GRID)]
    near, far = RADIUS, GRID - RADIUS
    cross = [rectangle(near, 0, far, GRID), rectangle(0, near, GRID, far)]
    return cross + [
        disc(cx, cy, RADIUS) for cx in (near, far) for cy in (near, far)
    ]


def layers(tones: Any, rounded: bool) -> list[Layer]:
    """Back to front: what comes later covers what came before."""
    return [
        (palette.rgb8(tones["tile"]), tile_shapes(rounded)),
        (palette.rgb8(tones["triangle"]), [polygon(TRIANGLE)]),
        (palette.rgb8(tones["podium"]), [polygon(podium_outline())]),
    ]


def rasterise(size: int, stack: list[Layer]) -> list[bytes]:
    """Rows of RGBA bytes. A pixel is the mean of the samples that hit a shape; alpha is their share."""
    n = size * SAMPLES
    only = [
        bytes(int(value == k) for value in range(256))
        for k in range(1, len(stack) + 1)
    ]
    rows = []
    for py in range(size):
        # One line per row of samples: 0 where nothing is, k where layer k lies on top. Adding the
        # lines of a pixel row as numbers in base 256 counts each column without a loop per sample.
        sums = [0] * len(stack)
        for row in range(py * SAMPLES, (py + 1) * SAMPLES):
            line = bytearray(n)
            for k, (_, shapes) in enumerate(stack, 1):
                for shape in shapes:
                    for first, end in shape(row, n):
                        line[first:end] = bytes([k]) * (end - first)
            for k, table in enumerate(only):
                sums[k] += int.from_bytes(line.translate(table), "big")
        columns = [total.to_bytes(n, "big") for total in sums]
        pixels = bytearray()
        for px in range(size):
            counts = [
                sum(column[px * SAMPLES : (px + 1) * SAMPLES])
                for column in columns
            ]
            hit = sum(counts)
            for channel in range(3):
                light = sum(
                    count * colour[channel]
                    for count, (colour, _) in zip(counts, stack, strict=True)
                )
                pixels.append((2 * light + hit) // (2 * hit) if hit else 0)
            pixels.append((2 * 255 * hit + SAMPLES**2) // (2 * SAMPLES**2))
        rows.append(bytes(pixels))
    return rows


# ---- PNG and ICO

# RFC 1951, 3.2.5: a length of 3..258 and a distance of 1..32768 are a code plus extra bits.
# Declared as of any length: each table is written in two lines.
LENGTH_BASE: tuple[int, ...]
DISTANCE_BASE: tuple[int, ...]
LENGTH_BASE = (
    3,
    4,
    5,
    6,
    7,
    8,
    9,
    10,
    11,
    13,
    15,
    17,
    19,
    23,
    27,
    31,
    35,
    43,
    51,
    59,
    67,
    83,
    99,
    115,
    131,
    163,
    195,
)
LENGTH_BASE += (227, 258)
LENGTH_EXTRA = (
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    1,
    1,
    1,
    1,
    2,
    2,
    2,
    2,
    3,
    3,
    3,
    3,
    4,
    4,
    4,
    4,
    5,
    5,
    5,
    5,
    0,
)
DISTANCE_BASE = (
    1,
    2,
    3,
    4,
    5,
    7,
    9,
    13,
    17,
    25,
    33,
    49,
    65,
    97,
    129,
    193,
    257,
    385,
    513,
    769,
    1025,
    1537,
    2049,
    3073,
)
DISTANCE_BASE += (4097, 6145, 8193, 12289, 16385, 24577)
DISTANCE_EXTRA = (
    0,
    0,
    0,
    0,
    1,
    1,
    2,
    2,
    3,
    3,
    4,
    4,
    5,
    5,
    6,
    6,
    7,
    7,
    8,
    8,
    9,
    9,
    10,
    10,
    11,
    11,
    12,
    12,
    13,
    13,
)


class Bits:
    """A stream of bits, the least significant bit of each byte first (RFC 1951, 3.1.1)."""

    def __init__(self) -> None:
        self.out, self.pending, self.count = bytearray(), 0, 0

    def number(self, value: int, width: int) -> None:
        self.pending |= value << self.count
        self.count += width
        while self.count >= 8:
            self.out.append(self.pending & 255)
            self.pending >>= 8
            self.count -= 8

    def code(self, value: int, width: int) -> None:
        """A Huffman code goes in with its most significant bit first."""
        self.number(int(format(value, f"0{width}b")[::-1], 2), width)

    def symbol(self, value: int) -> None:
        """A literal, the end of the block or a length, in the fixed code of RFC 1951, 3.2.6."""
        if value < 144:
            self.code(0x30 + value, 8)
        elif value < 256:
            self.code(0x190 + value - 144, 9)
        elif value < 280:
            self.code(value - 256, 7)
        else:
            self.code(0xC0 + value - 280, 8)

    def finish(self) -> bytes:
        return bytes(self.out) + (bytes([self.pending]) if self.count else b"")


def deflate(data: bytes, distances: tuple[int, ...]) -> bytes:
    """A zlib stream of one block in the fixed Huffman code, written here rather than by zlib.

    zlib.compress would make the larger pictures about half as long, but what it writes depends on
    the zlib a Python was built with (zlib or zlib-ng, and which version), and --check compares
    bytes. A flat picture needs little: a repeat is looked for only at the given distances, one
    pixel back and one row up. zlib still reads the result back before it is used.
    """
    bits = Bits()
    bits.number(0b011, 3)  # the last block, fixed codes
    at = 0
    while at < len(data):
        length, distance = 0, 0
        for back in distances:
            run, limit = 0, min(258, len(data) - at) if back <= at else 0
            while run < limit and data[at + run] == data[at + run - back]:
                run += 1
            if run > length:
                length, distance = run, back
        if length < 3:
            bits.symbol(data[at])
            at += 1
            continue
        code = bisect_right(LENGTH_BASE, length) - 1
        bits.symbol(257 + code)
        bits.number(length - LENGTH_BASE[code], LENGTH_EXTRA[code])
        code = bisect_right(DISTANCE_BASE, distance) - 1
        bits.code(code, 5)
        bits.number(distance - DISTANCE_BASE[code], DISTANCE_EXTRA[code])
        at += length
    bits.symbol(256)
    packed = b"\x78\x01" + bits.finish() + struct.pack(">I", zlib.adler32(data))
    if zlib.decompress(packed) != data:
        raise AssertionError("deflate: zlib does not read back what was packed")
    return packed


def png(rows: list[bytes]) -> bytes:
    """Square, 8-bit RGBA, every row unfiltered; no chunk but the three a PNG needs."""
    size = len(rows)
    raw = b"".join(b"\0" + row for row in rows)

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data))
        )

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    body = deflate(raw, (4, 4 * size + 1))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", body)
        + chunk(b"IEND", b"")
    )


def ico(images: dict[int, bytes]) -> bytes:
    """ICONDIR, one ICONDIRENTRY per image, then the PNG files as they are."""
    directory = struct.pack("<HHH", 0, 1, len(images))
    offset = len(directory) + 16 * len(images)
    for size, image in images.items():
        directory += struct.pack(
            "<BBBBHHII", size, size, 0, 0, 1, 32, len(image), offset
        )
        offset += len(image)
    return directory + b"".join(images.values())


def tile_png(size: int, rounded: bool = True) -> bytes:
    """The mark on its tile in the light tones: a PNG cannot follow the colour scheme."""
    return png(rasterise(size, layers(LIGHT, rounded)))


# The sharing card: the size Open Graph wants for a large card (below 600 x 315 crawlers fall
# back to the small square one), the mark on the left, the pictures in a grid on the right.
CARD = (1200, 630)
CARD_MARGIN = 72
CARD_MARK = 96  # the tile in the head of the card
CARD_WORD = "compete"  # set next to it, in the brand's colour
CARD_WORD_CAP = 44
CARD_GRID = (3, 3)  # columns, rows of pictures
CARD_CELL = 128
CARD_GAP = 14
CARD_TITLE = (
    72,
    64,
    56,
    50,
    44,
    38,
)  # cap heights tried for the title, largest first
CARD_TITLE_LINES = 3
CARD_NOTE = (28, 25, 22)
CARD_NOTE_LINES = 2


@functools.cache
def card_mark(size: int) -> tuple[bytes, ...]:
    """The mark on its tile, rows of RGBA bytes: the same on every card, drawn once."""
    return tuple(rasterise(size, layers(LIGHT, True)))


def card_text(
    title: str, note: str, width: int, height: int
) -> tuple[list[str], int, list[str], int]:
    """Title and note set to fit a column *width* pixels wide and *height* high: the largest
    sizes of CARD_TITLE and CARD_NOTE at which both fit, the title at most CARD_TITLE_LINES
    lines, the note at most CARD_NOTE_LINES."""
    note_lines, note_cap = (
        lettering.fit(note, width, CARD_NOTE_LINES, CARD_NOTE)
        if note
        else ([], 0)
    )
    note_height = round(0.5 * note_cap + len(note_lines) * 1.6 * note_cap)
    # Fewer lines first, the largest size that gives them: a title in two lines of 64 pixels
    # reads better than in three of 72.
    for most in range(1, CARD_TITLE_LINES + 1):
        for cap in CARD_TITLE:
            lines = lettering.balanced(title, width * lettering.CAP / cap)
            if lines is None or len(lines) > most:
                continue
            if cap < CARD_TITLE[2] and most < CARD_TITLE_LINES:
                continue  # rather one line more than letters this small
            if block_height(len(lines), cap) + note_height <= height:
                return lines, cap, note_lines, note_cap
    lines, cap = lettering.fit(title, width, CARD_TITLE_LINES, CARD_TITLE[-1:])
    return lines, cap, note_lines, note_cap


def block_height(lines: int, cap: int) -> int:
    """From the highest ink of a title's first line to the lowest of its last."""
    ascent = lettering.ASCENT * cap // lettering.CAP
    descent = lettering.DESCENT * cap // lettering.CAP
    return ascent + (lines - 1) * round(1.3 * cap) + descent


def card(
    pictures: list[bytes],
    picture: tuple[int, int],
    title: str = "",
    note: str = "",
) -> bytes:
    """The sharing card; see drawn(). The same card is drawn once per process."""
    return drawn(tuple(pictures), picture, title, note)


@functools.lru_cache(maxsize=32)
def drawn(
    pictures: tuple[bytes, ...],
    picture: tuple[int, int],
    title: str,
    note: str,
) -> bytes:
    """The sharing card as a PNG (DEVELOPMENT_PLAN.md §39, §44): in its head the mark on its tile
    and the word compete, under it the *title* large and the *note* small, in the site's own
    lettering (tools/lettering.py); on the right up to nine grey *pictures* of *picture* (height,
    width), each enlarged by whole pixels to fill a cell. Without pictures the text takes the
    whole width. Requires pictures of exactly that size; raises ValueError for one of another."""
    width, height = CARD
    bg = palette.rgb8(palette.LIGHT["bg"])
    canvas = bytearray(bytes(bg) * (width * height))

    for row, line in enumerate(card_mark(CARD_MARK)):
        y = CARD_MARGIN + row
        for column in range(CARD_MARK):
            r, g, b, a = line[4 * column : 4 * column + 4]
            if a:
                mixed = bytes(
                    (c * a + base * (255 - a) + 127) // 255
                    for c, base in zip((r, g, b), bg, strict=True)
                )
                at = 3 * (y * width + CARD_MARGIN + column)
                canvas[at : at + 3] = mixed
    lettering.draw(
        canvas,
        width,
        CARD_WORD,
        CARD_MARGIN + CARD_MARK + 28,
        CARD_MARGIN + (CARD_MARK + CARD_WORD_CAP) // 2,
        CARD_WORD_CAP,
        palette.rgb8(palette.LIGHT["accent"]),
    )

    rows, cols = picture
    scale = max(1, CARD_CELL // max(rows, cols))
    columns, lines = CARD_GRID
    grid_width = columns * CARD_CELL + (columns - 1) * CARD_GAP
    grid_height = lines * CARD_CELL + (lines - 1) * CARD_GAP
    left = width - CARD_MARGIN - grid_width
    upper = (height - grid_height) // 2
    shown = pictures[: columns * lines]
    for place, grey in enumerate(shown):
        if len(grey) != rows * cols:
            raise ValueError(
                f"card(): a picture of {len(grey)} bytes is not {cols} x {rows}"
            )
        x0 = left + (place % columns) * (CARD_CELL + CARD_GAP)
        y0 = upper + (place // columns) * (CARD_CELL + CARD_GAP)
        for y in range(rows * scale):
            source = grey[(y // scale) * cols : (y // scale + 1) * cols]
            line = bytes(v for value in source for v in (value,) * (3 * scale))
            at = 3 * ((y0 + y) * width + x0)
            canvas[at : at + len(line)] = line

    if title:
        column = (left - 56 if shown else width - CARD_MARGIN) - CARD_MARGIN
        top = CARD_MARGIN + CARD_MARK + 40
        room = height - CARD_MARGIN - top
        title_lines, cap, note_lines, note_cap = card_text(
            title, note, column, room
        )
        note_height = round(0.5 * note_cap + len(note_lines) * 1.6 * note_cap)
        used = block_height(len(title_lines), cap) + note_height
        baseline = (
            top
            + max(0, (room - used) // 2)
            + lettering.ASCENT * cap // lettering.CAP
        )
        ink = palette.rgb8(palette.LIGHT["fg"])
        for number, text in enumerate(title_lines):
            lettering.draw(
                canvas,
                width,
                text,
                CARD_MARGIN,
                baseline + number * round(1.3 * cap),
                cap,
                ink,
            )
        baseline += (len(title_lines) - 1) * round(
            1.3 * cap
        ) + lettering.DESCENT * cap // lettering.CAP
        muted = palette.rgb8(palette.LIGHT["muted"])
        for number, text in enumerate(note_lines):
            lettering.draw(
                canvas,
                width,
                text,
                CARD_MARGIN,
                baseline
                + round(0.5 * note_cap)
                + round((number + 1) * 1.6 * note_cap)
                - round(0.35 * note_cap),
                note_cap,
                muted,
            )

    raw = b"".join(
        b"\0" + bytes(canvas[3 * width * y : 3 * width * (y + 1)])
        for y in range(height)
    )

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data))
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def files() -> dict[str, bytes]:
    """Name in web/brand/ -> content. The same bytes on every call."""
    return {
        "logo.svg": svg(tile=False).encode(),
        "favicon.svg": svg(tile=True).encode(),
        "favicon.ico": ico({size: tile_png(size) for size in ICO_SIZES}),
        "apple-touch-icon.png": tile_png(180, rounded=False),
        "icon-192.png": tile_png(192),
    }


def shown(target: Path) -> str:
    return str(
        target.relative_to(ROOT) if target.is_relative_to(ROOT) else target
    )


def problems() -> list[str]:
    found = []
    for name, content in files().items():
        target = OUT / name
        if not target.is_file():
            found.append(
                f"{shown(target)}: missing; run the tool without --check"
            )
        elif target.read_bytes() != content:
            found.append(
                f"{shown(target)}: differs from tools/brand.py; run the tool without --check"
            )
    return found


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args not in ([], ["--check"]):
        print(__doc__, file=sys.stderr)
        return 2
    if args:
        found = problems()
        for line in found:
            print(f"brand.py: {line}", file=sys.stderr)
        if not found:
            print(f"brand.py: {shown(OUT)} holds what this script writes")
        return 1 if found else 0
    OUT.mkdir(parents=True, exist_ok=True)
    for name, content in files().items():
        target = OUT / name
        current = target.is_file() and target.read_bytes() == content
        if not current:
            target.write_bytes(content)
        print(
            f"brand.py: {shown(target)} {'unchanged' if current else 'written'}, {len(content)} bytes"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""tools/brand.py: the files in web/brand/ are output, and the mark is what the brief asked for.

A winners' podium, second, first and third place from left to right, in front of a triangle in
general position. The pictures are read back here with code that shares nothing with the script:
PNG and ICO are taken apart by hand, and every sample of the small icons is asked directly whether
it lies inside a shape, where the script walks rows of samples and never asks that question.
"""

from __future__ import annotations

import ast
import math
import os
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zlib
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT

sys.path.insert(0, str(ROOT / "tools"))

import brand  # noqa: E402
import palette  # noqa: E402

BRAND = ROOT / "web" / "brand"
NAMES = {
    "logo.svg",
    "favicon.svg",
    "favicon.ico",
    "apple-touch-icon.png",
    "icon-192.png",
}
SVG = "{http://www.w3.org/2000/svg}"


@pytest.fixture(scope="module")
def made() -> dict[str, bytes]:
    return brand.files()


def read_png(data: bytes) -> tuple[int, list[bytes]]:
    """Size and rows of RGBA bytes of a PNG as brand.py writes one; anything else fails."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    chunks, at = [], 8
    while at < len(data):
        (length,) = struct.unpack(">I", data[at : at + 4])
        kind, body = data[at + 4 : at + 8], data[at + 8 : at + 8 + length]
        assert struct.unpack(
            ">I", data[at + 8 + length : at + 12 + length]
        ) == (zlib.crc32(kind + body),)
        chunks.append((kind, body))
        at += 12 + length
    # No tEXt, no tIME, no pHYs: nothing that could carry a date or a tool's name.
    assert [kind for kind, _ in chunks] == [b"IHDR", b"IDAT", b"IEND"]
    width, height, *rest = struct.unpack(">IIBBBBB", chunks[0][1])
    assert width == height and rest == [
        8,
        6,
        0,
        0,
        0,
    ]  # 8 bit, RGBA, not interlaced
    raw = zlib.decompress(chunks[1][1])
    stride = 4 * width + 1
    assert len(raw) == stride * height
    assert all(
        raw[y * stride] == 0 for y in range(height)
    )  # every row unfiltered
    return width, [
        raw[y * stride + 1 : (y + 1) * stride] for y in range(height)
    ]


def read_ico(data: bytes) -> dict[int, bytes]:
    reserved, kind, count = struct.unpack("<HHH", data[:6])
    assert (reserved, kind) == (0, 1)
    images, end = {}, 6 + 16 * count
    for n in range(count):
        entry = struct.unpack("<BBBBHHII", data[6 + 16 * n : 22 + 16 * n])
        width, height, colours, zero, planes, bits, length, offset = entry
        assert width == height and (colours, zero, planes, bits) == (
            0,
            0,
            1,
            32,
        )
        assert offset == end  # one image after the other, nothing in between
        images[width], end = data[offset : offset + length], offset + length
    assert end == len(data)
    return images


def pixel(rows: list[bytes], x: int, y: int) -> tuple[int, ...]:
    return tuple(rows[y][4 * x : 4 * x + 4])


def at(size: int, x: float, y: float) -> tuple[int, int]:
    """The pixel of a size-px picture that holds the grid point (x, y)."""
    return int(x * size / brand.GRID), int(y * size / brand.GRID)


def solid(role: str) -> tuple[int, ...]:
    return (*palette.rgb8(brand.LIGHT[role]), 255)


# ---- the files


def test_the_files_on_disk_are_what_the_script_writes(
    made: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    assert set(made) == NAMES
    assert set(os.listdir(BRAND)) == NAMES
    for name, content in made.items():
        assert (BRAND / name).read_bytes() == content, name
    assert brand.main(["--check"]) == 0
    assert capsys.readouterr().err == ""


def test_the_script_gives_the_same_bytes_every_time(made: Any) -> None:
    assert brand.files() == made
    # And in a fresh interpreter with another hash seed, started the way the docstring says.
    done = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "brand.py"), "--check"],
        env={**os.environ, "PYTHONHASHSEED": "4711"},
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr


def test_check_names_a_changed_and_a_missing_file_and_writes_nothing(
    made: Any,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = tmp_path / "brand"
    monkeypatch.setattr(brand, "OUT", out)
    assert brand.main(["--check"]) == 1
    assert not out.exists()
    assert sum(
        "missing" in line for line in capsys.readouterr().err.splitlines()
    ) == len(NAMES)

    assert brand.main([]) == 0
    assert {path.name: path.read_bytes() for path in out.iterdir()} == made
    capsys.readouterr()

    icon = out / "favicon.ico"
    changed = bytearray(icon.read_bytes())
    changed[-20] ^= 1
    icon.write_bytes(changed)
    (out / "logo.svg").unlink()
    assert brand.main(["--check"]) == 1
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 2
    assert any("logo.svg: missing" in line for line in lines)
    assert any("favicon.ico: differs" in line for line in lines)
    assert icon.read_bytes() == changed and not (out / "logo.svg").exists()

    assert brand.main([]) == 0
    assert {path.name: path.read_bytes() for path in out.iterdir()} == made


def test_any_other_argument_prints_the_docstring(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert brand.main(["--help"]) == 2
    assert "tools/brand.py --check" in capsys.readouterr().err
    assert brand.main(["--check", "now"]) == 2


# ---- the geometry


def angles(triangle: Any) -> list[float]:
    found = []
    for n, corner in enumerate(triangle):
        one, other = (
            math.atan2(p[1] - corner[1], p[0] - corner[0])
            for p in triangle[:n] + triangle[n + 1 :]
        )
        turn = abs(math.degrees(one - other)) % 360
        found.append(min(turn, 360 - turn))
    return found


def inside_triangle(x: float, y: float) -> bool:
    turns = [
        (bx - ax) * (y - ay) - (by - ay) * (x - ax)
        for (ax, ay), (bx, by) in zip(
            brand.TRIANGLE, brand.TRIANGLE[1:] + brand.TRIANGLE[:1], strict=True
        )
    ]
    return all(turn > 0 for turn in turns) or all(turn < 0 for turn in turns)


def inside_podium(x: float, y: float) -> bool:
    return any(
        left <= x < right and top <= y < bottom
        for left, top, right, bottom in brand.PODIUM
    )


def test_the_triangle_is_in_general_position() -> None:
    sides = [math.dist(p, q) for p, q in combinations(brand.TRIANGLE, 2)]
    for short, long in combinations(sorted(sides), 2):
        assert long / short > 1.1, sides  # scalene, and visibly so
    found = angles(brand.TRIANGLE)
    assert sum(found) == pytest.approx(180)
    for angle in found:
        assert abs(angle - 90) > 10, found  # no right angle
    for one, other in combinations(found, 2):
        assert abs(one - other) > 10, found  # no two angles alike
    for (px, py), (qx, qy) in combinations(brand.TRIANGLE, 2):
        slope = math.degrees(math.atan2(abs(qy - py), abs(qx - px)))
        assert 10 < slope < 80, (px, py, qx, qy)  # no side level, none upright
    # What the comment in the script says of it.
    assert sorted(found) == pytest.approx([45, 60, 75], abs=0.25)


def test_the_podium_is_second_first_third() -> None:
    (second, first, third) = brand.PODIUM
    assert (
        first[1] < second[1] < third[1]
    )  # y grows downwards: the smaller top is the higher step
    assert second[3] == first[3] == third[3]  # one base
    assert second[2] == first[0] and first[2] == third[0]  # the steps touch
    for left, top, right, bottom in brand.PODIUM:
        assert 0 < left < right < brand.GRID and 0 < top < bottom < brand.GRID
    heights = [bottom - top for _, top, _, bottom in brand.PODIUM]
    assert (
        min(b - a for a, b in combinations(sorted(heights), 2)) >= 8
    )  # two pixels apart at 16 px
    # Whole pixels at the three sizes of the ICO, so the steps keep sharp edges there.
    assert all(value % 4 == 0 for block in brand.PODIUM for value in block)
    # Drawn as one staircase: along the base only at its two ends, in between over every top.
    outline = brand.podium_outline()
    assert (outline[0], outline[-1]) == (
        (second[0], second[3]),
        (third[2], third[3]),
    )
    assert outline[1:-1] == [
        (x, top) for left, top, right, _ in brand.PODIUM for x in (left, right)
    ]


def test_the_podium_stands_in_front_of_a_larger_triangle() -> None:
    (ax, ay), (bx, by), (cx, cy) = brand.TRIANGLE
    triangle_area = abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2
    podium_area = sum(
        (right - left) * (bottom - top)
        for left, top, right, bottom in brand.PODIUM
    )
    assert triangle_area > podium_area
    xs, ys = zip(*brand.TRIANGLE, strict=True)
    assert max(xs) - min(xs) > brand.PODIUM[2][2] - brand.PODIUM[0][0]
    assert max(ys) - min(ys) > brand.PODIUM[0][3] - brand.PODIUM[1][1]
    assert all(
        0 < x < brand.GRID and 0 < y < brand.GRID for x, y in brand.TRIANGLE
    )
    # In front of it: the tops of the first and the second step lie on the triangle ...
    for left, top, right, _ in brand.PODIUM[:2]:
        assert inside_triangle((left + right) / 2, top + 1)
    # ... but no step hides one of its corners, so it still reads as a triangle.
    assert not any(inside_podium(x, y) for x, y in brand.TRIANGLE)
    # The box of the logo holds both and nothing more.
    left, top, width, height = brand.mark_box()
    all_xs, all_ys = (
        xs + tuple(x for block in brand.PODIUM for x in block[::2]),
        ys + tuple(y for b in brand.PODIUM for y in b[1::2]),
    )
    assert (left, top, left + width, top + height) == (
        min(all_xs),
        min(all_ys),
        max(all_xs),
        max(all_ys),
    )


def test_a_podium_with_a_gap_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        brand, "PODIUM", ((16, 40, 27, 56), (28, 28, 44, 56), (44, 48, 56, 56))
    )
    with pytest.raises(ValueError, match="touch"):
        brand.podium_outline()


# ---- the colours


def test_every_tone_is_a_name_of_the_palette() -> None:
    assert set(brand.ROLES) == {"tile", "triangle", "podium"}
    for mode, tones in (("light", brand.LIGHT), ("dark", brand.DARK)):
        assert tones == {
            role: palette.MODES[mode][name]
            for role, name in brand.ROLES.items()
        }
        # Three tones that can be told apart: each pair at least as far as 1.9 to 1.
        for one, other in combinations(tones.values(), 2):
            assert palette.contrast(one, other) > 1.9
        assert palette.contrast(tones["tile"], tones["podium"]) > 4.5


def test_the_stylesheet_colours_the_mark_in_a_heading_by_the_same_names() -> (
    None
):
    """The pages draw the mark inline and colour it with the .mark rules of the stylesheet; the
    icons take their tones here. One mark, so one set of names for both."""
    css = (ROOT / "web" / "style.css").read_text(encoding="utf-8")
    rules = dict(
        re.findall(r"\.mark\s+\.(\w+)\s*\{\s*fill:\s*var\(--(\w+)\)", css)
    )
    assert rules == {
        role: name for role, name in brand.ROLES.items() if role != "tile"
    }


def test_no_colour_is_typed_in_the_script() -> None:
    source = (ROOT / "tools" / "brand.py").read_text(encoding="utf-8")
    assert re.findall(r"#[0-9a-fA-F]{3,8}\b", source) == []
    assert (
        re.findall(r"\b(?:oklch|oklab|rgba?|hsla?|lab|lch|color)\(", source)
        == []
    )


@pytest.mark.parametrize("name", ["logo.svg", "favicon.svg"])
def test_an_svg_is_shapes_and_palette_colours_and_nothing_else(
    made: Any, name: Any
) -> None:
    text = made[name].decode("utf-8")
    for needle in (
        "<script",
        "href",
        "<image",
        "<text",
        "<font",
        "<foreignObject",
        "<use",
        "url(",
        "@import",
    ):
        assert needle not in text, needle
    assert not re.search(r"\sstyle=|\son\w+=|data:", text)
    assert re.findall(r"https?://[^\"]*", text) == [
        "http://www.w3.org/2000/svg"
    ]  # the namespace, not a request

    light = {palette.to_hex(colour) for colour in brand.LIGHT.values()}
    dark = {palette.to_hex(colour) for colour in brand.DARK.values()}
    assert set(re.findall(r"#[0-9a-fA-F]+", text)) <= light | dark
    assert (
        re.findall(r"\b(?:oklch|oklab|rgba?|hsla?|lab|lch|color)\(", text) == []
    )

    root = ET.fromstring(text)
    assert root.tag == SVG + "svg"
    assert all(
        set(shape.keys()) <= {"class", "fill", "d", "width", "height", "rx"}
        for shape in root
    )


def test_the_favicon_is_one_picture_and_carries_no_style_sheet(
    made: Any,
) -> None:
    """The server sends style-src 'self' with every file, with this one too, and a browser then
    refuses a style element inside it. The tile is the mark's own ground, so the light tones are
    right in both colour schemes, as in the ICO and the PNGs."""
    text = made["favicon.svg"].decode("utf-8")
    assert (
        "<style" not in text and "@media" not in text and "class=" not in text
    )
    shapes = list(ET.fromstring(text))
    assert [shape.tag for shape in shapes] == [
        SVG + "rect",
        SVG + "path",
        SVG + "path",
    ]
    fills = [
        palette.to_hex(brand.LIGHT[role])
        for role in ("tile", "triangle", "podium")
    ]
    assert [shape.get("fill") for shape in shapes] == fills
    assert set(re.findall(r"#[0-9a-fA-F]+", text)) == set(fills)


def test_the_logo_has_light_tones_as_attributes_and_dark_ones_from_one_media_query(
    made: Any,
) -> None:
    style, *shapes = list(ET.fromstring(made["logo.svg"]))
    assert style.tag == SVG + "style"
    roles = [shape.attrib["class"] for shape in shapes]
    assert roles == ["triangle", "podium"]  # no tile: the ground is the page's
    assert [shape.get("fill") for shape in shapes] == [
        palette.to_hex(brand.LIGHT[role]) for role in roles
    ]
    rules = "".join(
        f".{role}{{fill:{palette.to_hex(brand.DARK[role])}}}" for role in roles
    )
    assert style.text == f"@media (prefers-color-scheme:dark){{{rules}}}"


def test_the_svgs_draw_the_geometry_of_the_script(made: Any) -> None:
    def points(shape: Any) -> list[tuple[int, int]]:
        numbers = [int(n) for n in re.findall(r"-?\d+", shape.get("d"))]
        return list(zip(numbers[::2], numbers[1::2], strict=True))

    favicon, logo = (
        ET.fromstring(made[name]) for name in ("favicon.svg", "logo.svg")
    )
    assert favicon.get("viewBox") == "0 0 64 64"
    tile, triangle, podium = list(favicon)
    assert tile.tag == SVG + "rect"
    assert (tile.get("width"), tile.get("height"), tile.get("rx")) == (
        "64",
        "64",
        str(brand.RADIUS),
    )
    assert points(triangle) == list(brand.TRIANGLE)
    assert points(podium) == brand.podium_outline()
    # The logo is the same two shapes in a box that fits them, and no tile.
    left, top, width, height = brand.mark_box()
    assert logo.get("viewBox") == f"{left} {top} {width} {height}"
    assert (logo.get("width"), logo.get("height")) == (str(width), str(height))
    assert [points(shape) for shape in list(logo)[1:]] == [
        points(triangle),
        points(podium),
    ]


# ---- the pictures


def test_every_png_is_the_size_it_claims(made: Any) -> None:
    assert read_png(made["apple-touch-icon.png"])[0] == 180
    assert read_png(made["icon-192.png"])[0] == 192
    images = read_ico(made["favicon.ico"])
    assert list(images) == [16, 32, 48]
    for size, image in images.items():
        assert read_png(image)[0] == size


def test_the_podium_is_drawn_over_the_triangle_and_the_triangle_over_the_tile(
    made: Any,
) -> None:
    size, rows = read_png(read_ico(made["favicon.ico"])[48])
    for left, top, right, bottom in brand.PODIUM:
        assert pixel(
            rows, *at(size, (left + right) / 2, (top + bottom) / 2)
        ) == solid("podium")
    # Just below the top of the first step the triangle lies behind, and the step is what shows.
    left, top, right, _ = brand.PODIUM[1]
    assert inside_triangle((left + right) / 2, top + 2) and inside_podium(
        (left + right) / 2, top + 2
    )
    assert pixel(rows, *at(size, (left + right) / 2, top + 2)) == solid(
        "podium"
    )
    # Halfway from the centre of the triangle to its top corner: triangle, and no step in the way.
    xs, ys = zip(*brand.TRIANGLE, strict=True)
    x, y = (sum(xs) / 3 + xs[0]) / 2, (sum(ys) / 3 + ys[0]) / 2
    assert inside_triangle(x, y) and not inside_podium(x, y)
    assert pixel(rows, *at(size, x, y)) == solid("triangle")
    assert pixel(rows, size // 2, 0) == solid("tile")
    assert pixel(rows, size - 1, size // 2) == solid("tile")


def test_the_tile_has_round_corners_except_for_apple(made: Any) -> None:
    for size, image in read_ico(made["favicon.ico"]).items():
        rows = read_png(image)[1]
        for x, y in (
            (0, 0),
            (size - 1, 0),
            (0, size - 1),
            (size - 1, size - 1),
        ):
            assert pixel(rows, x, y)[3] < 8, (
                size,
                x,
                y,
            )  # at 16 px one sample in 64 still hits
    size, rows = read_png(made["icon-192.png"])
    assert {
        pixel(rows, x, y) for x in (0, size - 1) for y in (0, size - 1)
    } == {(0, 0, 0, 0)}
    assert pixel(rows, size // 2, 0) == solid("tile")

    size, rows = read_png(made["apple-touch-icon.png"])
    assert all(row[3::4] == b"\xff" * size for row in rows)  # opaque everywhere
    assert {
        pixel(rows, x, y) for x in (0, size - 1) for y in (0, size - 1)
    } == {solid("tile")}
    left, top, right, bottom = brand.PODIUM[1]
    assert pixel(
        rows, *at(size, (left + right) / 2, (top + bottom) / 2)
    ) == solid("podium")


def test_a_step_edge_inside_a_pixel_mixes_by_the_share_it_covers(
    made: Any,
) -> None:
    """At 180 px the left edge of the first step falls at 78.75: a quarter of that pixel is podium,
    the rest is the triangle behind it. Worked out by hand here, from the edge alone."""
    size, rows = read_png(made["apple-touch-icon.png"])
    left, top, _, _ = brand.PODIUM[1]
    edge = Fraction(left * size, brand.GRID)
    column = int(edge)
    covered = sum(
        Fraction(2 * i + 1, 2 * brand.SAMPLES) >= edge - column
        for i in range(brand.SAMPLES)
    )
    assert 0 < covered < brand.SAMPLES, (
        "the edge falls between two pixels: pick another size"
    )
    y = (
        top + brand.PODIUM[0][1]
    ) / 2  # above the second step, so the triangle shows beside the first
    assert inside_triangle(left - 1, y) and not inside_podium(left - 1, y)
    podium, triangle = solid("podium"), solid("triangle")
    mixed = tuple(
        (2 * (covered * p + (brand.SAMPLES - covered) * t) + brand.SAMPLES)
        // (2 * brand.SAMPLES)
        for p, t in zip(podium, triangle, strict=True)
    )
    line = int(y * size / brand.GRID)
    assert [pixel(rows, column + step, line) for step in (-1, 0, 1)] == [
        triangle,
        mixed,
        podium,
    ]


@pytest.mark.parametrize("size", brand.ICO_SIZES)
def test_the_small_icons_match_a_sample_by_sample_count(
    made: Any, size: Any
) -> None:
    """Every sample asked directly: in a step, in the triangle, in the tile? Times 2n, the sample
    centres and all corners of the shapes are whole numbers, so nothing here is rounded."""
    rows = read_png(read_ico(made["favicon.ico"])[size])[1]
    n = size * brand.SAMPLES
    scale = 2 * n
    colours = [
        palette.rgb8(brand.LIGHT[role])
        for role in ("tile", "triangle", "podium")
    ]
    triangle = [(x * scale, y * scale) for x, y in brand.TRIANGLE]
    edges = list(zip(triangle, triangle[1:] + triangle[:1], strict=True))
    blocks = [tuple(value * scale for value in block) for block in brand.PODIUM]
    radius, far = brand.RADIUS * scale, (brand.GRID - brand.RADIUS) * scale

    def layer(x: int, y: int) -> int | None:
        """0 tile, 1 triangle, 2 podium, -1 nothing; None for a sample exactly on an outline."""
        if any(
            left <= x < right and top <= y < bottom
            for left, top, right, bottom in blocks
        ):
            return 2
        turns = [
            (bx - ax) * (y - ay) - (by - ay) * (x - ax)
            for (ax, ay), (bx, by) in edges
        ]
        if all(turn > 0 for turn in turns) or all(turn < 0 for turn in turns):
            return 1
        if 0 in turns and (
            all(turn >= 0 for turn in turns) or all(turn <= 0 for turn in turns)
        ):
            return None
        dx, dy = (
            max(radius - x, x - far, 0),
            max(radius - y, y - far, 0),
        )  # distance into a corner square
        return (
            None
            if dx * dx + dy * dy == radius * radius
            else 0
            if dx * dx + dy * dy < radius * radius
            else -1
        )

    undecided = 0
    for py in range(size):
        for px in range(size):
            samples = [
                layer((2 * i + 1) * brand.GRID, (2 * j + 1) * brand.GRID)
                for j in range(py * brand.SAMPLES, (py + 1) * brand.SAMPLES)
                for i in range(px * brand.SAMPLES, (px + 1) * brand.SAMPLES)
            ]
            if None in samples:
                undecided += 1
                continue
            counts = [samples.count(k) for k in range(3)]
            hit = sum(counts)
            mean = [
                (
                    2
                    * sum(
                        count * colour[c]
                        for count, colour in zip(counts, colours, strict=True)
                    )
                    + hit
                )
                // (2 * hit)
                if hit
                else 0
                for c in range(3)
            ]
            alpha = (2 * 255 * hit + brand.SAMPLES**2) // (2 * brand.SAMPLES**2)
            assert pixel(rows, px, py) == (*mean, alpha), (px, py)
    assert undecided <= size  # a sample exactly on an outline is rare


def test_the_packed_data_is_plain_deflate_that_zlib_reads() -> None:
    """The script writes its own deflate stream. Runs, rows that repeat and bytes that do neither
    must all come back, also past the longest repeat a single code can hold (258)."""
    row = bytes(range(256)) + b"\0" * 300 + bytes([200, 143, 144, 255]) * 70
    data = row * 3 + bytes(reversed(row)) + b"\x07"
    packed = brand.deflate(data, (4, len(row)))
    assert zlib.decompress(packed) == data
    assert len(packed) < len(data) // 3
    assert zlib.decompress(brand.deflate(b"", (4,))) == b""
    assert brand.deflate(data, (4, len(row))) == packed


def test_every_length_and_every_distance_code_is_read_back() -> None:
    """The two tables of RFC 1951 are typed into the script; a slip in one would show only on the
    day a picture needs that entry. So every length is packed once, and each distance code at both
    of its ends."""
    for length in range(1, 262):
        data = (
            b"\x01\x02" + b"\x09" * (length + 1) + b"\x03"
        )  # one literal 9, then a repeat of `length`
        assert zlib.decompress(brand.deflate(data, (1,))) == data
    ends = {
        d
        for base, extra in zip(
            brand.DISTANCE_BASE, brand.DISTANCE_EXTRA, strict=True
        )
        for d in (base, base + 2**extra - 1)
    }
    assert min(ends) == 1 and max(ends) == 32768
    for distance in sorted(ends):
        block = bytes((n * 131 + n // 251 + 7) % 251 for n in range(distance))
        data = block + block + b"\xff"
        packed = brand.deflate(data, (distance,))
        assert zlib.decompress(packed) == data
        assert (
            distance < 8 or len(packed) < len(block) * 9 // 8 + 64
        )  # the second copy costs next to nothing


@pytest.mark.parametrize(
    ("script", "own"),
    [("brand.py", {"palette", "lettering"}), ("lettering.py", set())],
)
def test_the_script_needs_nothing_but_the_standard_library(
    script: str, own: set[str]
) -> None:
    """The mark and the lettering of the cards (§44): the standard library and the site's own
    tools, nothing to install, so that the scorer on the server draws the same."""
    tree = ast.parse((ROOT / "tools" / script).read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add((node.module or "").split(".")[0])
    assert names - set(sys.stdlib_module_names) == own

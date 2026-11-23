"""The site's own lettering and the sharing cards set in it (DEVELOPMENT_PLAN.md §44)."""

from __future__ import annotations

import struct
from dataclasses import replace
from pathlib import Path

import brand
import lettering
import pytest
import sitelib
from conftest import AREA, BEGINNERS, made
from sitelib import Run


def ink(text: str, cap: int = 70) -> tuple[bytes, int, int]:
    """*text* set on a white canvas just large enough, and its size."""
    width = int(lettering.advance(text) * cap / lettering.CAP) + 40
    height = (
        int((lettering.ASCENT + lettering.DESCENT) * cap / lettering.CAP) + 40
    )
    canvas = bytearray(b"\xff" * (3 * width * height))
    baseline = 20 + lettering.ASCENT * cap // lettering.CAP
    lettering.draw(canvas, width, text, 20, baseline, cap, (0, 0, 0))
    return bytes(canvas), width, height


def inked_box(
    canvas: bytes, width: int, height: int
) -> tuple[int, int, int, int] | None:
    """(left, top, right, bottom) of the pixels that are not white."""
    seen = [
        (i // 3 % width, i // 3 // width)
        for i in range(0, len(canvas), 3)
        if canvas[i : i + 3] != b"\xff\xff\xff"
    ]
    if not seen:
        return None
    xs, ys = [x for x, _ in seen], [y for _, y in seen]
    return min(xs), min(ys), max(xs), max(ys)


@pytest.mark.parametrize("char", sorted(lettering.GLYPHS))
def test_every_glyph_has_ink_within_its_box_and_its_lines(char: str) -> None:
    """Every glyph draws something, starts at the left of its own box and ends before the
    next glyph's, and stays between the lowest descender and the dots over a capital."""
    canvas, width, height = ink(char)
    box = inked_box(canvas, width, height)
    assert box is not None, char
    left, top, right, bottom = box
    advance = lettering.glyph(char)[0]
    # The hook of a j reaches under the glyph before it (lettering.LEFT).
    assert 19 <= left <= 21 or (char in lettering.LEFT and left < 19), (
        char,
        left,
    )
    assert right <= 20 + advance - lettering.TRACKING + 1, (char, right)
    baseline = 20 + lettering.ASCENT
    assert top >= baseline - lettering.ASCENT - 1, char
    assert bottom <= baseline + lettering.DESCENT + 1, char


def test_capitals_and_lower_case_sit_on_their_lines() -> None:
    """The ink of a capital is CAP high, that of x as high as the lower case, both on the
    baseline; a descender goes below it."""
    baseline = 20 + lettering.ASCENT
    for char, height in (("H", lettering.CAP), ("x", 50), ("E", lettering.CAP)):
        canvas, width, high = ink(char)
        box = inked_box(canvas, width, high)
        assert box is not None
        assert abs(box[3] - (baseline - 1)) <= 1, char
        assert abs((box[3] - box[1] + 1) - height) <= 1, char
    canvas, width, high = ink("p")
    box = inked_box(canvas, width, high)
    assert box is not None and box[3] > baseline + 15


def test_what_has_no_glyph_is_a_box_and_never_left_out() -> None:
    assert (
        not lettering.known("✓")
        and lettering.known("ä")
        and lettering.known(" ")
    )
    assert lettering.glyph("✓") == lettering.glyph("☃")
    assert lettering.advance("a✓b") > lettering.advance("ab")


def test_the_same_text_is_the_same_bytes() -> None:
    assert ink("Fläche eines Dreiecks")[0] == ink("Fläche eines Dreiecks")[0]
    assert ink("Dreiecke")[0] != ink("Dreiecks")[0]


def test_lines_are_shared_out_and_never_wider_than_asked() -> None:
    units = lettering.advance("Einführung in Deep")
    greedy = lettering.wrap("Einführung in Deep Learning", units)
    shared = lettering.balanced("Einführung in Deep Learning", units)
    assert greedy == ["Einführung in Deep", "Learning"]
    assert shared == ["Einführung in", "Deep Learning"]
    assert max(map(lettering.advance, shared)) < max(
        map(lettering.advance, greedy)
    )
    assert lettering.wrap("Unteilbar", lettering.advance("Unteil")) is None
    lines, size = lettering.fit("ein sehr langer Titel " * 8, 300, 2, (40, 30))
    assert size == 30 and len(lines) == 2 and lines[-1].endswith("…")
    assert all(
        lettering.advance(line) * size / lettering.CAP <= 300 for line in lines
    )


def size_of(card: bytes) -> tuple[int, int]:
    width, height = struct.unpack(">II", card[16:24])
    return width, height


@pytest.mark.parametrize(
    "title",
    [
        "Dreiecke gegen Quadrate",
        "Area of a Triangle",
        "Ein Titel, der so lang ist, dass er auf keiner Karte in drei Zeilen Platz hätte, "
        "nicht einmal klein, und deshalb gekürzt werden muss",
    ],
)
def test_a_card_sets_its_title_inside_its_column(title: str) -> None:
    lines, cap, notes, note_cap = brand.card_text(
        title, "Bildklassifikation mit 3 Klassen. Metrik: Accuracy.", 588, 342
    )
    assert 1 <= len(lines) <= brand.CARD_TITLE_LINES and cap in brand.CARD_TITLE
    assert all(
        lettering.advance(line) * cap / lettering.CAP <= 588 for line in lines
    )
    assert notes and note_cap in brand.CARD_NOTE
    if len(title) > 100:
        assert lines[-1].endswith("…")
    else:
        assert " ".join(lines) == title
    assert size_of(brand.card([], (32, 32), title, "")) == brand.CARD


def test_every_competition_has_a_card_per_language_that_stays_in_every_run(
    staging_site: sitelib.Site,
    tmp_path: Path,
) -> None:
    """The card of a competition: its title in each language, pictures of its own distribution
    from seeds no run has (contest.ILLUSTRATION), so the same with and without a run."""
    for definition in (BEGINNERS, AREA):
        contest = made(definition)
        cards = contest.card_files()
        assert sorted(cards) == ["og-card-de.png", "og-card-en.png"]
        assert all(size_of(card) == brand.CARD for card in cards.values())
        assert cards["og-card-de.png"] != cards["og-card-en.png"]
        assert len(contest.illustration()) == 9
        without = contest.board_files(
            [], contest.CONTRACT.rows, staging_site, 0, [], None
        )
        assert {name: without[name] for name in cards} == cards
        retitled = replace(
            contest,
            COMPETITION=replace(
                contest.COMPETITION,
                title={**contest.COMPETITION.title, "de": "Anders"},
            ),
        )
        assert (
            retitled.card_files()["og-card-de.png"] != cards["og-card-de.png"]
        )
        assert (
            retitled.card_files()["og-card-en.png"] == cards["og-card-en.png"]
        )
    assert Run(1).number == 1


def test_a_card_is_quick_enough_for_the_scorer() -> None:
    """The scorer draws two cards per competition after every submission."""
    import time

    contest = made(AREA)
    pictures = contest.illustration()
    start = time.perf_counter()
    brand.drawn.cache_clear()
    brand.card(
        pictures,
        (32, 32),
        "Fläche eines Dreiecks mit einem langen Titel",
        "Kurz.",
    )
    assert time.perf_counter() - start < 2.0

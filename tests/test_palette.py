"""tools/palette.py: the colours in web/style.css are output, and their contrasts are held.

The colour arithmetic is checked against values that do not come from this repository: the sRGB
primaries in OKLCH as the OKLab reference gives them, and the two ends of the WCAG scale.
"""

from __future__ import annotations

import re
import sys
from typing import Any

import pytest
from conftest import ROOT

sys.path.insert(0, str(ROOT / "tools"))

import palette  # noqa: E402

STYLE = (ROOT / "web" / "style.css").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("oklch", "expected"),
    [
        ((0.627955, 0.257683, 29.2339), "#ff0000"),
        ((0.866440, 0.294827, 142.4953), "#00ff00"),
        ((0.452014, 0.313214, 264.0520), "#0000ff"),
        ((1.0, 0.0, 0.0), "#ffffff"),
        ((0.0, 0.0, 0.0), "#000000"),
    ],
)
def test_oklch_lands_on_the_srgb_primaries(oklch: Any, expected: Any) -> None:
    assert palette.to_hex(oklch) == expected


def test_the_wcag_scale_has_its_two_ends() -> None:
    assert palette.contrast("#fff", "#000") == pytest.approx(21.0)
    assert palette.contrast("#000", "#fff") == pytest.approx(21.0)
    assert palette.contrast("#777", "#777") == pytest.approx(1.0)
    # The textbook value: #767676 is the lightest grey that still reaches AA on white.
    assert (
        palette.contrast("#767676", "#fff")
        >= 4.5
        > palette.contrast("#777777", "#fff")
    )


def test_the_stylesheet_is_what_the_tool_writes_and_every_pair_holds() -> None:
    assert palette.problems(STYLE) == []


def test_every_colour_the_stylesheet_uses_comes_from_the_table() -> None:
    """A hex or an oklch() typed further down in the file would be a colour nothing checks."""
    start, end = palette.block_span(STYLE)
    rest = STYLE[:start] + STYLE[end:]
    comments_gone = "".join(
        part.split("*/", 1)[-1] for part in rest.split("/*")
    )
    # "#check" is an id, not a colour: only "#" followed by nothing but hex digits counts.
    assert re.findall(r"#[0-9a-fA-F]{3,8}\b", comments_gone) == []
    assert (
        re.findall(
            r"\b(?:oklch|oklab|rgba?|hsla?|lab|lch|color)\(", comments_gone
        )
        == []
    )
    used = set(re.findall(r"var\(--([a-z]+)\)", comments_gone))
    assert used <= set(palette.LIGHT) | {"h"}
    assert set(palette.LIGHT) == set(palette.DARK)


def test_a_typed_colour_in_the_stylesheet_is_caught() -> None:
    edited = STYLE.replace(
        "--muted: oklch(0.46 0.02 var(--h));",
        "--muted: oklch(0.6 0.02 var(--h));",
        1,
    )
    assert edited != STYLE
    assert any("differ" in line for line in palette.problems(edited))


def test_a_pair_below_aa_is_caught(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(palette.LIGHT, "muted", (0.7, 0.02, palette.HUE))
    found = palette.problems(STYLE)
    assert any(
        "light --muted on --bg" in line and "below 4.5" in line
        for line in found
    ), found


def test_a_colour_outside_srgb_needs_a_name_and_a_name_needs_a_colour_outside(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(palette.DARK, "err", (0.76, 0.3, palette.RED))
    assert any(
        "dark --err" in line and "outside sRGB" in line
        for line in palette.problems(STYLE)
    )
    monkeypatch.undo()
    monkeypatch.setitem(palette.CLIPPED, ("dark", "fg"), "made up")
    assert any(
        "dark --fg" in line and "inside sRGB" in line
        for line in palette.problems(STYLE)
    )


def test_the_brand_tones_follow_the_family_rule() -> None:
    assert palette.LIGHT["accent"] == (0.52, 0.12, palette.HUE)
    assert palette.DARK["accent"] == (0.75, 0.12, palette.HUE)
    assert palette.LIGHT["tint"] == (0.95, 0.03, palette.HUE)
    for colours in palette.MODES.values():
        for name, colour in colours.items():
            if name not in ("gold", "err") and not isinstance(colour, str):
                assert colour[2] == palette.HUE, name


def test_check_mode_leaves_the_file_alone_and_agrees_with_problems(
    capsys: pytest.CaptureFixture[str],
) -> None:
    before = (ROOT / "web" / "style.css").read_bytes()
    assert palette.main(["--check"]) == 0
    assert (ROOT / "web" / "style.css").read_bytes() == before
    assert "accent on bg" in capsys.readouterr().out
    assert palette.main(["--help"]) == 2

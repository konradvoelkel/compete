"""The colours of the site: derived, never typed (Playbook §3.13).

    uv run python tools/palette.py           writes the two colour blocks at the top of web/style.css
    uv run python tools/palette.py --check   fails if the file differs from this table, a colour
                                             leaves sRGB, or a pair falls below its contrast

One hue for the whole site. Brand tones follow the family rule: oklch(0.52 0.12 H) on light,
oklch(0.75 0.12 H) on dark, light ground oklch(0.95 0.03 H). Gold and red are signals (first place,
rejected), never brand. To change a colour, change it here and run the tool; the stylesheet is
output, and tests/test_palette.py holds it against this file.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
STYLE = ROOT / "web" / "style.css"

HUE = 295  # the hue of the EiDL course (Skript, hAInrich2, assess)
GOLD, RED = 85, 25  # signal hues

BRAND_L, BRAND_C = (
    0.52,
    0.12,
)  # where white text just reaches AA, and what sRGB affords every hue
BRAND_L_DARK = 0.75
GROUND_L, GROUND_C = 0.95, 0.03

# name -> (L, C, hue) or a hex string. HUE is written as var(--h), so one line moves the site.
Colour = tuple[float, float, float] | str

LIGHT: dict[str, Colour] = {
    "bg": (0.985, 0.005, HUE),
    "fg": (0.25, 0.02, HUE),
    "muted": (0.46, 0.02, HUE),
    "line": (0.9, 0.01, HUE),
    "card": "#fff",
    "row": (0.97, 0.008, HUE),
    "tint": (GROUND_L, GROUND_C, HUE),
    "accent": (BRAND_L, BRAND_C, HUE),
    "soft": (
        BRAND_L_DARK,
        BRAND_C,
        HUE,
    ),  # the brand's other tone: the triangle behind the podium
    "gold": (0.5, 0.11, GOLD),
    "err": (0.5, 0.16, RED),
}
DARK: dict[str, Colour] = {
    "bg": (0.19, 0.012, HUE),
    "fg": (0.93, 0.01, HUE),
    "muted": (0.72, 0.02, HUE),
    "line": (0.32, 0.015, HUE),
    "card": (0.23, 0.014, HUE),
    "row": (0.26, 0.014, HUE),
    "tint": (0.3, 0.04, HUE),
    "accent": (BRAND_L_DARK, BRAND_C, HUE),
    "soft": (BRAND_L, BRAND_C, HUE),
    "gold": (0.8, 0.12, GOLD),
    "err": (0.76, 0.13, RED),
}
MODES = {"light": LIGHT, "dark": DARK}

AA = 4.5
# (text, ground, where the stylesheet puts them together). Every pair is body-size text.
PAIRS = [
    ("fg", "bg", "body text"),
    ("fg", "card", "cards, tables, code blocks"),
    ("fg", "row", "even table rows"),
    ("fg", "tint", "preview banner"),
    ("muted", "bg", "header lines, footer, language switcher"),
    ("muted", "card", "table headings, empty board, notes on the check page"),
    ("accent", "bg", "links"),
    (
        "accent",
        "card",
        "competition title on its card, verdict on the check page",
    ),
    ("gold", "card", "rank of first place, warnings on the check page"),
    ("gold", "row", "rank of a shared first place in an even row"),
    (
        "err",
        "card",
        "rejected submissions, errors on the check page and at a field of the form",
    ),
    ("err", "row", "rejected submissions in an even row"),
    ("muted", "row", "the icons of the moderation's tables in an even row"),
    (
        "accent",
        "row",
        "links and the open lock of the moderation's overview in an even row",
    ),
    ("bg", "accent", "the button of the submit form"),
]

GAMUT_SLACK = 1e-4

# Colours that leave sRGB, each with its reason. A screen clips them, and every contrast below is
# computed from the clipped bytes. A colour outside sRGB that is not named here fails the check,
# and so does a name here whose colour is inside: an exception that outlived its cause.
CLIPPED = {
    (
        "light",
        "tint",
    ): "the family's light ground at this hue; blue runs 2 % over, the bytes stay the same",
    (
        "light",
        "gold",
    ): "blue runs 0.6 % under zero; the nearest colour inside differs by two steps of 255",
}


def linear_rgb(colour: Any) -> tuple[float, float, float]:
    """oklch or hex to linear-light sRGB, not clipped."""
    if isinstance(colour, str):
        digits = colour.lstrip("#")
        if len(digits) == 3:
            digits = "".join(d * 2 for d in digits)
        red, green, blue = (
            decode(int(digits[n : n + 2], 16) / 255) for n in (0, 2, 4)
        )
        return red, green, blue
    lightness, chroma, hue = colour
    a, b = (
        chroma * math.cos(math.radians(hue)),
        chroma * math.sin(math.radians(hue)),
    )
    long = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    medium = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    short = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (
        4.0767416621 * long - 3.3077115913 * medium + 0.2309699292 * short,
        -1.2684380046 * long + 2.6097574011 * medium - 0.3413193965 * short,
        -0.0041960863 * long - 0.7034186147 * medium + 1.7076147010 * short,
    )


def encode(x: float) -> float:
    return 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055


def decode(x: float) -> float:
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4


def rgb8(colour: Any) -> tuple[int, int, int]:
    """The three bytes a screen gets: clipped to sRGB and rounded."""
    red, green, blue = (
        round(encode(min(1.0, max(0.0, c))) * 255) for c in linear_rgb(colour)
    )
    return red, green, blue


def to_hex(colour: Any) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb8(colour))


def in_gamut(colour: Any) -> bool:
    return all(-GAMUT_SLACK <= c <= 1 + GAMUT_SLACK for c in linear_rgb(colour))


def luminance(colour: Any) -> float:
    """WCAG relative luminance of the displayed bytes, not of the ideal colour."""
    red, green, blue = (decode(c / 255) for c in rgb8(colour))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: Any, other: Any) -> float:
    lighter, darker = sorted((luminance(one), luminance(other)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def css_value(colour: Any) -> str:
    if isinstance(colour, str):
        return colour
    lightness, chroma, hue = colour
    return f"oklch({lightness:g} {chroma:g} {'var(--h)' if hue == HUE else format(hue, 'g')})"


def css_block() -> str:
    """The two rule sets at the top of web/style.css, exactly as they stand in the file."""
    light = "".join(
        f"  --{name}: {css_value(colour)};\n" for name, colour in LIGHT.items()
    )
    dark = "".join(
        f"    --{name}: {css_value(colour)};\n" for name, colour in DARK.items()
    )
    return f":root {{\n  --h: {HUE};\n{light}}}\n@media (prefers-color-scheme: dark) {{\n  :root {{\n{dark}  }}\n}}\n"


def block_span(css: str) -> tuple[int, int]:
    start = css.index(":root {")
    dark = css.index("@media (prefers-color-scheme: dark)", start)
    return start, css.index("\n}\n", dark) + 3


def problems(css: str) -> list[str]:
    found = []
    try:
        start, end = block_span(css)
    except ValueError:
        return [
            "web/style.css: the colour blocks (:root and its dark twin) are not where they belong"
        ]
    if css[start:end] != css_block():
        found.append(
            "web/style.css: the colour blocks differ from tools/palette.py; run the tool without --check"
        )
    for mode, colours in MODES.items():
        for name, colour in colours.items():
            if not in_gamut(colour) and (mode, name) not in CLIPPED:
                found.append(
                    f"{mode} --{name}: {css_value(colour)} lies outside sRGB, a screen shows {to_hex(colour)}"
                )
            if in_gamut(colour) and (mode, name) in CLIPPED:
                found.append(
                    f"{mode} --{name}: named in CLIPPED, but the colour lies inside sRGB"
                )
        for text, ground, where in PAIRS:
            ratio = contrast(colours[text], colours[ground])
            if ratio < AA:
                found.append(
                    f"{mode} --{text} on --{ground}: {ratio:.2f} is below {AA} ({where})"
                )
    return found


def report() -> str:
    lines = [
        f"hue {HUE}; brand {to_hex(LIGHT['accent'])} on light, {to_hex(DARK['accent'])} on dark"
    ]
    for text, ground, where in PAIRS:
        ratios = "   ".join(
            f"{mode} {contrast(c[text], c[ground]):5.2f}"
            for mode, c in MODES.items()
        )
        lines.append(f"  {text + ' on ' + ground:16} {ratios}   {where}")
    for (mode, name), why in CLIPPED.items():
        lines.append(
            f"  clipped to sRGB: {mode} --{name}, shown as {to_hex(MODES[mode][name])} ({why})"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args not in ([], ["--check"]):
        print(__doc__, file=sys.stderr)
        return 2
    css = STYLE.read_text(encoding="utf-8")
    if not args:
        start, end = block_span(css)
        rewritten = css[:start] + css_block() + css[end:]
        if rewritten != css:
            STYLE.write_text(rewritten, encoding="utf-8")
            print(f"palette.py: {STYLE.relative_to(ROOT)} rewritten")
        css = rewritten
    print(report())
    found = problems(css)
    for line in found:
        print(f"palette.py: {line}", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())

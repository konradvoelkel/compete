"""Page shell, site settings and the string catalogue, shared by tools/build.py and each
competition's evaluate.py.

Address, contact and the preview switch live in site/site.env and nowhere else.

Languages: a page exists once per language, each under its own URL (there is no script that
could switch in place). The site's own pages are German at the bare path and English under
/en/. A competition names its languages itself; its first one sits at /<slug>/, every further
one at /<slug>/<lang>/. Every page names its alternates with hreflang, and tools/build.py
checks that the sets are reciprocal and resolve to pages it built.
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE_ENV = ROOT / "site" / "site.env"

# The two preview markers. tools/build.py checks every built page for both.
ROBOTS_META = '<meta name="robots" content="noindex, nofollow">'
BANNER_CLASS = 'class="staging"'

# Every language the site knows, in the order of the language switcher.
LANG_NAMES = {"de": "Deutsch", "en": "English"}
# Languages of the site's own pages (landing page); the first is the default at "/".
SITE_LANGS = ("de", "en")
# The legal texts exist in German only; that version is the binding one.
LEGAL_LANG = "de"
# hreflang="x-default": what a visitor with neither language gets, where the page has it.
X_DEFAULT = "en"

# One catalogue for everything the site says outside a competition's own task text.
# tests/test_i18n.py holds the two languages against each other: same keys, same placeholders.
STRINGS = {
    "de": {
        "banner": "Vorschau: Diese Seite ist noch nicht fertig und kann sich jederzeit ändern. "
        "Die Rechtstexte sind Entwürfe.",
        "lang.label": "Sprache",
        "nav.imprint": "Impressum",
        "nav.privacy": "Datenschutz",
        "only.de": "nur auf Deutsch",
        "only.en": "nur auf Englisch",
        "home.title": "Wettbewerbe",
        "home.description": "Machine-Learning-Wettbewerbe zur Vorlesung {course}.",
        "board.title": "{title} · Bestenliste",
        "board.description": "Bestenliste zur Klassifikationsaufgabe „{title}“ ({course}).",
        "board.heading": "Bestenliste",
        "board.empty": "Noch keine gültige Abgabe. Mach den Anfang!",
        "col.name": "Name",
        "col.accuracy": "Accuracy",
        "col.f1": "Macro-F1",
        "col.submitted": "Abgegeben",
        "col.file": "Datei",
        "col.problem": "Problem",
        "rejected.heading": "Abgelehnte Abgaben",
        "last": "Letzte Abgabe: {time}.",
        "none": "Noch keine Abgaben.",
        "time": "%d.%m.%Y, %H:%M UTC",
        "decimal": ",",
        "err.parse": "CSV nicht lesbar ({detail})",
        "err.columns": "Spalte(n) fehlen: {columns}",
        "err.duplicate": "{n} doppelte ID(s)",
        "err.missing": "{n} Test-ID(s) fehlen",
        "err.unknown": "{n} unbekannte ID(s)",
        "err.label": "{n} ungültige oder leere Label(s)",
    },
    "en": {
        "banner": "Preview: this site is not final and may change at any time.",
        "lang.label": "Language",
        "nav.imprint": "Legal notice (in German)",
        "nav.privacy": "Privacy (in German)",
        "only.de": "in German only",
        "only.en": "in English only",
        "home.title": "Competitions",
        "home.description": "Machine-learning competitions for the course {course}.",
        "board.title": "{title} · Leaderboard",
        "board.description": "Leaderboard for the {title} classification challenge ({course}).",
        "board.heading": "Leaderboard",
        "board.empty": "No valid submissions yet — be the first!",
        "col.name": "Participant",
        "col.accuracy": "Accuracy",
        "col.f1": "Macro F1",
        "col.submitted": "Submitted",
        "col.file": "File",
        "col.problem": "Problem",
        "rejected.heading": "Rejected submissions",
        "last": "Last submission: {time}.",
        "none": "No submissions yet.",
        "time": "%Y-%m-%d %H:%M UTC",
        "decimal": ".",
        "err.parse": "could not parse CSV ({detail})",
        "err.columns": "missing column(s): {columns}",
        "err.duplicate": "{n} duplicate id(s)",
        "err.missing": "{n} test id(s) missing",
        "err.unknown": "{n} unknown id(s)",
        "err.label": "{n} invalid/empty label(s)",
    },
}


def t(lang: str, key: str, **params: object) -> str:
    return STRINGS[lang][key].format(**params)


def fmt_number(lang: str, value: float, digits: int = 4) -> str:
    return f"{value:.{digits}f}".replace(".", STRINGS[lang]["decimal"])


def home_path(lang: str) -> str:
    """The landing page in *lang*."""
    return "/" if lang == SITE_LANGS[0] else f"/{lang}/"


def competition_paths(slug: str, languages: tuple[str, ...]) -> dict[str, str]:
    """language -> path of the competition page; the first language owns the bare path."""
    return {lang: f"/{slug}/" if i == 0 else f"/{slug}/{lang}/" for i, lang in enumerate(languages)}


def in_language(text: str, text_lang: str, page_lang: str) -> str:
    """Escaped *text*, marked with its own language where the page around it speaks another."""
    return esc(text) if text_lang == page_lang else f'<span lang="{text_lang}">{esc(text)}</span>'


@dataclass(frozen=True)
class Site:
    origin: str
    kontakt: str
    anschrift: tuple[str, ...]
    staging: bool

    @property
    def host(self) -> str:
        return self.origin.split("://", 1)[-1].strip("/")


def esc(x: object) -> str:
    return html.escape(str(x), quote=True)


def read_env(path: Path) -> dict[str, str]:
    """KEY=VALUE lines; `#` starts a comment line. Values are taken literally (no shell quoting)."""
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def load_site(path: Path = SITE_ENV) -> Site:
    env = read_env(path)
    for key in ("SITE_ORIGIN", "SITE_KONTAKT", "SITE_ANSCHRIFT"):
        if not env.get(key):
            raise SystemExit(f"{path}: {key} is missing")
    # Fail safe: only an explicit STAGING=0 builds the public version. A missing or mistyped
    # value stays a preview (noindex, banner, robots.txt blocks everything).
    staging = env.get("STAGING", "1") != "0"
    if not staging and not env.get("RECHTSTEXTE_FREIGEGEBEN"):
        raise SystemExit(
            f"{path}: STAGING=0 needs RECHTSTEXTE_FREIGEGEBEN=<date>.\n"
            "  texte/impressum.html and texte/datenschutz.html are drafts until the owner has released them."
        )
    return Site(
        origin=env["SITE_ORIGIN"].rstrip("/"),
        kontakt=env["SITE_KONTAKT"],
        anschrift=tuple(part.strip() for part in env["SITE_ANSCHRIFT"].split("|")),
        staging=staging,
    )


def head_links(site: Site, path: str, alternates: dict[str, str]) -> str:
    """Canonical for every page; hreflang for a page that exists in more than one language.

    Open Graph and hreflang know no relative form, so these are the only absolute URLs on the
    site. tools/build.py re-reads them from the built pages.
    """
    links = [f'<link rel="canonical" href="{esc(site.origin + path)}">']
    if len(alternates) > 1:
        links += [
            f'<link rel="alternate" hreflang="{code}" href="{esc(site.origin + alternates[code])}">'
            for code in LANG_NAMES
            if code in alternates
        ]
        fallback = alternates.get(X_DEFAULT, next(iter(alternates.values())))
        links.append(f'<link rel="alternate" hreflang="x-default" href="{esc(site.origin + fallback)}">')
    return "\n".join(links)


def switcher(lang: str, alternates: dict[str, str]) -> str:
    """A way out, not a headline: small, at the end of the top row, and absent on a one-language page."""
    if len(alternates) < 2:
        return ""
    items = [
        f'<span aria-current="page">{LANG_NAMES[code]}</span>'
        if code == lang
        else f'<a href="{alternates[code]}" hreflang="{code}" lang="{code}">{LANG_NAMES[code]}</a>'
        for code in LANG_NAMES
        if code in alternates
    ]
    return f'<nav class="lang" aria-label="{esc(t(lang, "lang.label"))}">{" · ".join(items)}</nav>\n'


def page(
    site: Site,
    *,
    lang: str,
    path: str,
    title: str,
    description: str,
    body: str,
    alternates: dict[str, str] | None = None,
    footer: str = "",
) -> str:
    """Wrap *body* (trusted HTML) into the full page at *path*.

    *alternates* maps language -> path for every language this page exists in, itself included.
    No inline style or script: the CSP forbids both.
    """
    alternates = alternates or {lang: path}
    robots = f"\n{ROBOTS_META}" if site.staging else ""
    banner = f"\n<div {BANNER_CLASS}>{esc(t(lang, 'banner'))}</div>" if site.staging else ""
    note = f"<p>{footer}</p>\n" if footer else ""
    legal = "" if lang == LEGAL_LANG else f' hreflang="{LEGAL_LANG}"'
    nav = " · ".join(
        [
            f'<a href="{home_path(lang)}">{esc(site.host)}</a>',
            f'<a href="/impressum/"{legal}>{esc(t(lang, "nav.imprint"))}</a>',
            f'<a href="/datenschutz/"{legal}>{esc(t(lang, "nav.privacy"))}</a>',
        ]
    )
    return f"""<!doctype html>
<html lang="{esc(lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">{robots}
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
{head_links(site, path, alternates)}
<link rel="stylesheet" href="/assets/style.css">
</head>
<body>{banner}
<main>
{switcher(lang, alternates)}{body}
<footer>
{note}<nav>{nav}</nav>
</footer>
</main>
</body>
</html>
"""

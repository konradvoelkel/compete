#!/usr/bin/env python3
"""Assemble the static site into dist/.

    uv run python tools/build.py [--out DIR]

The tree is built in a temporary directory, checked, and only then moved to its place. A
build that fails a gate leaves the previous dist/ untouched, so site/deploy.sh can never
pick up a half-built or leaking tree.

Every file in the tree is written here by name (an allowlist, not a copy of a directory):
submissions, the hidden labels and working documents cannot ship by being added later.
"""

from __future__ import annotations

import argparse
import datetime as dt
import functools
import re
import shutil
import struct
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import brand  # noqa: E402
import challenge  # noqa: E402
import pyodide_files  # noqa: E402
import rules  # noqa: E402
from contest import Contest  # noqa: E402
from sitelib import (  # noqa: E402
    BANNER_CLASS,
    CARD_PATH,
    HARNESS_PATH,
    LANG_NAMES,
    LEGAL_LANG,
    PYODIDE_PATH,
    ROBOTS_META,
    ROOT,
    RUNNER_PATH,
    SECURITY_EXPIRES,
    SECURITY_TXT,
    SITE_LANGS,
    STRINGS,
    TERMS_PATH,
    Competition,
    Site,
    about_page,
    about_path,
    card_path,
    competition_paths,
    data_paths,
    develop_paths,
    develops,
    esc,
    home_path,
    in_language,
    legal_path,
    load_site,
    mark,
    missing_path,
    page,
    submit_paths,
    t,
)

# The challenges of this repository (§47.6): one directory each, with its entry.json and the
# files of its run 1. On the server the draw keeps each in the directory of the challenges once
# (service/draw.py, migrate()), and that one is it from then on; here it is the build's fallback.
COMPETITIONS = ("geomforms1",)

# Imprint and privacy, in every language of the site (sitelib.LEGAL_PATHS, §43.2): the title is
# the word of the footer's link, the description stands in sitelib.STRINGS.
LEGAL = {"impressum": "nav.imprint", "datenschutz": "nav.privacy"}
# The terms belong to submitting and exist only with the form (the same switch, SUBMIT). German
# only, the binding version.
TERMS = {
    "nutzungsbedingungen": ("Nutzungsbedingungen", "Was für eine Abgabe gilt.")
}

# Scanned in the *built* pages. The legal texts are HTML fragments, so a marker survives until here.
PLACEHOLDER = re.compile(r"__[A-Z][A-Z0-9_]*__")
HTML_LANG = re.compile(r'<html lang="([^"]*)">')
HEAD_LINK = re.compile(
    r'<link rel="(canonical|alternate)"(?: hreflang="([^"]*)")? href="([^"]*)">'
)
# The Open Graph tags (sitelib.open_graph()): the other place a page names absolute addresses.
OPEN_GRAPH = re.compile(
    r'<meta (?:property="(og:[a-z_:]+)"|name="(twitter:[a-z_:]+)") content="([^"]*)">'
)


@functools.cache
def load_competition(slug: str) -> Contest:
    """A challenge of this repository (COMPETITIONS) as its object, made from its entry.json
    and the template it names (tools/challenge.py). Raises FileNotFoundError where there is
    none. Those made on the moderation page come from service/competitions.py instead."""
    return challenge.make(challenge.repo_entry(ROOT / slug), ROOT / slug)


def landing(
    site: Site,
    lang: str,
    competitions: list[Competition],
    leaders: dict[str, str] | None = None,
    running: set[str] | None = None,
) -> str:
    """The landing page in one language: a card for each competition with the ways into it.
    *leaders* names the team in first place by the competition's slug, where there is one; the
    card says it next to the link to the leaderboard. A team's name is what a stranger typed.
    *running* names the competitions that have a run (all, where it is None): one without has
    no pictures, no page to develop on and no form yet, and its card says so (§43.6)."""
    cards = []
    for c in competitions:
        if running is not None and c.slug not in running:
            c = replace(c, training=None, example=None)
        paths = competition_paths(c.slug, c.languages)
        # A competition that has no page in this language is listed in its own first one, and says so.
        shown = lang if lang in paths else c.languages[0]
        foreign = shown != lang
        attrs = f' hreflang="{shown}" lang="{shown}"' if foreign else ""
        note = (
            f' <span class="only" lang="{lang}">({esc(t(lang, f"only.{shown}"))})</span>'
            if foreign
            else ""
        )
        look = (
            data_paths(c.slug, c.languages)[shown]
            if c.training
            else f"{paths[shown]}#data"
        )
        actions = (
            [f'<a href="{look}"{attrs}>{esc(t(lang, "option.data"))}</a>']
            if running is None or c.slug in running
            else [
                f'<span class="hint">{esc(t(lang, "draw.none.short"))}</span>'
            ]
        )
        if develops(site, c):
            editor = develop_paths(c.slug, c.languages)[shown]
            actions.append(
                f'<a class="button" href="{editor}"{attrs}>{esc(t(lang, "option.develop"))}</a>'
            )
        if site.submit and (running is None or c.slug in running):
            go = submit_paths(c.slug, c.languages)[shown]
            actions.append(
                f'<a class="button" href="{go}"{attrs}>{esc(t(lang, "option.submit"))}</a>'
            )
        # Who leads, and the way to the leaderboard: at the end of the row, after handing in.
        board = f'<a href="{paths[shown]}#board"{attrs}>{esc(t(lang, "board.heading"))}</a>'
        leading = (leaders or {}).get(c.slug)
        if leading:
            said = esc(STRINGS[lang]["home.leader"]).format(
                team=f"<strong>{esc(leading)}</strong>"
            )
            board = f"{said} · {board}"
        actions.append(f'<span class="lead">{board}</span>')
        # A card is an article with its own heading, so the page has an outline and a screen
        # reader can jump from competition to competition (DEVELOPMENT_PLAN.md §42.3 Nr. 21).
        cards.append(
            f'<article class="comp"><h2><a href="{paths[shown]}"{attrs}>'
            f"{esc(c.slug)} · {esc(c.title[shown])}</a>{note}</h2>\n"
            f"<p>{esc(c.summary[shown])}</p>\n"
            f'<p class="actions">{" ".join(actions)}</p></article>'
        )
    first = competitions[0]
    course = in_language(first.course, first.course_lang, lang)
    return page(
        site,
        lang=lang,
        path=home_path(lang),
        alternates={code: home_path(code) for code in SITE_LANGS},
        title=t(lang, "home.page_title", course=t(lang, "home.course_name")),
        description=t(lang, "home.description", course=first.course),
        body=f"<header>\n<h1>{mark()}{esc(t(lang, 'home.title'))}</h1>\n<p>{course}</p>\n"
        f"<p>{esc(t(lang, 'home.about'))}</p>\n</header>\n" + "\n".join(cards),
    )


def home_names() -> list[str]:
    """The landing pages, by their paths in the built tree: one for each language of the site."""
    return [f"{home_path(lang).lstrip('/')}index.html" for lang in SITE_LANGS]


def home_files(
    site: Site,
    leaders: dict[str, str] | None = None,
    competitions: list[Competition] | None = None,
    running: set[str] | None = None,
) -> dict[str, bytes]:
    """The landing page in each language, by its path in the built tree. One definition for the
    build and for the scorer on the server, which writes these pages again after every
    submission, because they name who leads (*leaders*, by slug; see landing()).
    *competitions* are the public ones in their order (this repository's where None),
    *running* those of them that have a run (see landing())."""
    shown = competitions or [
        load_competition(slug).COMPETITION for slug in COMPETITIONS
    ]
    return {
        name: landing(site, lang, shown, leaders, running).encode("utf-8")
        for name, lang in zip(home_names(), SITE_LANGS, strict=True)
    }


# The sitemap (DEVELOPMENT_PLAN.md §48.1), which robots.txt names in the public version.
SITEMAP = "sitemap.xml"


def sitemap(site: Site, pages: dict[str, str]) -> str:
    """sitemap.xml from the pages themselves: every page that names itself as canonical, with the
    hreflang set it carries, so that the sitemap never says other than the pages (check_languages()
    holds those). *pages* maps a page's path in the tree (geomforms1/index.html) to its HTML. Left
    out are the pages for an address that leads nowhere and every page that asks not to be
    indexed, in a preview all of them. One definition for the build and for the scorer, which
    writes it again with the competitions made on the moderation page (service/score.py)."""
    missing_pages = {missing_path(lang).lstrip("/") for lang in SITE_LANGS}
    entries = []
    for rel, text in pages.items():
        if (
            not rel.endswith(".html")
            or rel in missing_pages
            or ROBOTS_META in text
        ):
            continue
        url = f"{site.origin}/{rel.removesuffix('index.html')}"
        links = HEAD_LINK.findall(text)
        if [href for kind, _, href in links if kind == "canonical"] != [
            esc(url)
        ]:
            continue
        alternates = [
            (code, href) for kind, code, href in links if kind == "alternate"
        ]
        entries.append((url, alternates))
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ]
    for url, alternates in sorted(entries):
        # The hrefs are as the page escaped them, which XML reads the same way.
        lines += [
            "<url>",
            f"<loc>{esc(url)}</loc>",
            *(
                f'<xhtml:link rel="alternate" hreflang="{code}" href="{href}"/>'
                for code, href in alternates
            ),
            "</url>",
        ]
    return "\n".join([*lines, "</urlset>"]) + "\n"


def robots_txt(site: Site) -> str:
    """Everything closed in a preview; open in the public version, with the way to the sitemap."""
    if site.staging:
        return "User-agent: *\nDisallow: /\n"
    return f"User-agent: *\nAllow: /\nSitemap: {site.origin}/{SITEMAP}\n"


def security_txt(site: Site) -> str:
    """/.well-known/security.txt (RFC 9116): whom to tell about a hole. The contact is the
    imprint, where the address stands; it is not repeated here in plain text."""
    return (
        f"Contact: {site.origin}/impressum/\n"
        f"Expires: {SECURITY_EXPIRES}\n"
        "Preferred-Languages: de, en\n"
        f"Canonical: {site.origin}{SECURITY_TXT}\n"
    )


def missing(site: Site, lang: str) -> str:
    """The page for an address that leads nowhere, in one language. The server answers with it
    under whatever address was asked for, so everything in it is an absolute path."""
    home = home_path(lang)
    return page(
        site,
        lang=lang,
        path=missing_path(lang),
        alternates={code: missing_path(code) for code in SITE_LANGS},
        title=t(lang, "missing.title"),
        description=t(lang, "missing.text"),
        body=f"<header>\n<h1>{mark()}{esc(t(lang, 'missing.title'))}</h1>\n</header>\n"
        f"<p>{esc(t(lang, 'missing.text'))}</p>\n"
        f'<p><a class="button" href="{home}">{esc(t(lang, "missing.home"))}</a></p>',
    )


@functools.cache
def brand_files() -> dict[str, bytes]:
    """The files of web/brand/, after checking that they are what tools/brand.py writes. Once per
    process: drawing them takes a moment, and they cannot change in between."""
    stale = brand.problems()
    if stale:
        raise SystemExit(
            "build.py: the brand files are not the generator's output:\n  "
            + "\n  ".join(stale)
        )
    return {name: (brand.OUT / name).read_bytes() for name in brand.files()}


def legal_text(lang: str, name: str) -> str:
    """A legal text or one of its parts, as written: German in texte/, English in texte/en/."""
    folder = ROOT / "texte" if lang == LEGAL_LANG else ROOT / "texte" / lang
    return (folder / f"{name}.html").read_text(encoding="utf-8")


def legal_page(site: Site, name: str, lang: str = LEGAL_LANG) -> str:
    """A legal text in *lang*. Imprint and privacy exist in every language of the site, each
    naming the others as alternates; the terms in German alone."""
    if name in LEGAL:
        title = t(lang, LEGAL[name])
        description = t(lang, f"legal.{name}.description")
        path = legal_path(name, lang)
        alternates = {code: legal_path(name, code) for code in SITE_LANGS}
    elif lang == LEGAL_LANG:
        title, description = TERMS[name]
        path, alternates = TERMS_PATH, None
    else:
        raise ValueError(f"legal_page(): {name} exists in {LEGAL_LANG} only")
    text = legal_text(lang, name)
    day = dt.date.fromisoformat(rules.TERMS_VERSION)
    text = text.replace("__FASSUNG__", f"{day.day}.{day.month}.{day.year}")
    # What the privacy text says about submitting hangs on the same switch as the form itself:
    # the form and the paragraphs about what it stores go online together or not at all.
    part = legal_text(
        lang, f"datenschutz-abgabe-{'an' if site.submit else 'aus'}"
    )
    text = text.replace("__ABGABE__", part.rstrip("\n"))
    # Where submissions are scored, and with it whether anybody looks before a team name is
    # public, hangs on the switch that hands the leaderboard to the server (§24).
    where = legal_text(
        lang,
        f"datenschutz-auswertung-{'server' if site.board_on_server else 'rechner'}",
    )
    text = text.replace("__AUSWERTUNG__", where.rstrip("\n"))
    # What the browser keeps, each part on the switch of what keeps it: the team name with the
    # form (web/remember.js), the code with the page "Develop" (web/develop.js). Neither: no
    # section (DEVELOPMENT_PLAN.md §42.3 Nr. 33).
    kept = [
        legal_text(lang, f"datenschutz-browser-{part}").rstrip("\n")
        for part, on in (("team", site.submit), ("code", site.pyodide))
        if on
    ]
    frame = legal_text(lang, "datenschutz-browser")
    text = text.replace(
        "__BROWSER__",
        frame.rstrip("\n").replace("__SPEICHER__", "\n\n".join(kept))
        if kept
        else "",
    )
    text = text.replace("__BEHALTEN__", str(rules.KEEP_PER_TEAM))
    text = text.replace("__KONTAKT__", esc(site.kontakt))
    text = text.replace(
        "__ANSCHRIFT__", "".join(f"<br>{esc(line)}" for line in site.anschrift)
    )
    return page(
        site,
        lang=lang,
        path=path,
        alternates=alternates,
        title=f"{title} · {site.host}",
        description=description,
        body=text,
    )


def assemble(
    out: Path,
    site: Site,
    ground_truth: dict[str, Path] | None = None,
    submissions: dict[str, Path] | None = None,
    samples: dict[str, Path] | None = None,
    scores: dict[str, Path] | None = None,
    training: dict[str, Path] | None = None,
    pyodide: Path | None = None,
) -> tuple[list[str], dict[str, list]]:
    """Write the whole site into the empty directory *out*.

    Returns the relative paths written and the ranked results per competition. *pyodide* is the
    directory the distribution is taken from where the site is built with it (vendor/pyodide/
    unless a test says otherwise).
    """
    written: list[str] = []

    def write(rel: str, data: str | bytes) -> None:
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(
            data.encode("utf-8") if isinstance(data, str) else data
        )
        written.append(rel)

    write("assets/style.css", (ROOT / "web" / "style.css").read_bytes())
    write("tools/validate.js", (ROOT / "tools" / "validate.js").read_bytes())
    # The browser shell of the validator; the check page loads both (DEVELOPMENT_PLAN.md §18.1).
    write("assets/check.js", (ROOT / "web" / "check.js").read_bytes())
    # The version of numpy the page "About" names: the one the pinned lock file pins.
    numpy_version = ""
    if any(
        load_competition(slug).COMPETITION.training for slug in COMPETITIONS
    ):
        # The data page's own: it pages through the published pictures (web/browse.js).
        write("assets/browse.js", (ROOT / "web" / "browse.js").read_bytes())
    if site.submit:
        # The submit page's own: it puts the team name of the last submission back into the form.
        write("assets/remember.js", (ROOT / "web" / "remember.js").read_bytes())
        # And its fields: what is missing is said at the field, and the form goes out once (§42.3).
        write("assets/form.js", (ROOT / "web" / "form.js").read_bytes())
    if site.pyodide:
        # Variant B (§26, §27): the page "Develop" with its editor, the worker behind its button,
        # the harness that calls a model, the submit page's taking over, and the distribution
        # the worker loads -- file by file as pinned, or not at all.
        source = pyodide or pyodide_files.VENDOR
        wrong = pyodide_files.problems(source)
        if wrong:
            raise SystemExit(
                f"build.py: PYODIDE=1, but {source} is not the pinned distribution:\n  "
                + "\n  ".join(wrong)
                + "\n  (uv run python tools/pyodide_files.py --install DIR)"
            )
        write("assets/develop.js", (ROOT / "web" / "develop.js").read_bytes())
        write("assets/handover.js", (ROOT / "web" / "handover.js").read_bytes())
        write(
            RUNNER_PATH.lstrip("/"), (ROOT / "web" / "runner.js").read_bytes()
        )
        write(
            HARNESS_PATH.lstrip("/"), (ROOT / "web" / "harness.py").read_bytes()
        )
        for name in pyodide_files.files(source):
            write(
                f"{PYODIDE_PATH.strip('/')}/{name}",
                (source / name).read_bytes(),
            )
        # Their licence texts, in full, from the files themselves (§48); the page "Über" links it.
        write(
            f"{PYODIDE_PATH.strip('/')}/{pyodide_files.LICENSES}",
            pyodide_files.licences(source).encode("utf-8"),
        )
        numpy_version = pyodide_files.versions(source)["numpy"]
    # The mark, where sitelib.ICON_LINKS points. /favicon.ico is the one address a browser asks
    # for unprompted, so it lies at the root.
    icons = brand_files()
    write("favicon.ico", icons["favicon.ico"])
    write("assets/favicon.svg", icons["favicon.svg"])
    write("assets/apple-touch-icon.png", icons["apple-touch-icon.png"])

    results = {}
    leaders = {}
    pictures: list[bytes] = []
    picture = (1, 1)
    for slug in COMPETITIONS:
        module = load_competition(slug)
        results[slug], files = module.build(
            out / slug,
            site,
            (ground_truth or {}).get(slug),
            (submissions or {}).get(slug),
            (samples or {}).get(slug),
            (scores or {}).get(slug),
            (training or {}).get(slug),
        )
        # The site's card shows the pictures of the first competition's own cards (§44).
        competition = module.COMPETITION
        if not pictures and competition.picture:
            pictures, picture = module.illustration(), competition.picture
        written.extend(f.relative_to(out).as_posix() for f in files)
        first = module.leader(results[slug])
        if first:
            leaders[slug] = first

    # A competition has run 1 in the build only where its pictures were handed in (the local
    # stand, the tests); on the server the scorer writes these pages with the runs it knows.
    running = {slug for slug in COMPETITIONS if (training or {}).get(slug)}
    for name, content in home_files(site, leaders, running=running).items():
        write(name, content)
    # The site's sharing card (§39, §44): the mark, the course and pictures of the first
    # competition. A competition's pages name a card of its own, which its build wrote.
    first_one = load_competition(COMPETITIONS[0]).COMPETITION
    course, _, place = first_one.course.partition(" – ")
    write(CARD_PATH.lstrip("/"), brand.card(pictures, picture, course, place))
    write(SECURITY_TXT.lstrip("/"), security_txt(site))
    for lang in SITE_LANGS:
        write(missing_path(lang).lstrip("/"), missing(site, lang))
        write(
            f"{about_path(lang).lstrip('/')}index.html",
            about_page(site, lang=lang, numpy=numpy_version),
        )
    for name in LEGAL:
        for lang in SITE_LANGS:
            write(
                f"{legal_path(name, lang).lstrip('/')}index.html",
                legal_page(site, name, lang),
            )
    if site.submit:
        for name in TERMS:
            write(f"{TERMS_PATH.lstrip('/')}index.html", legal_page(site, name))
    write("robots.txt", robots_txt(site))
    # Last, when every page of the tree is written: the sitemap reads them back.
    write(
        SITEMAP,
        sitemap(
            site,
            {
                rel: (out / rel).read_text(encoding="utf-8")
                for rel in written
                if rel.endswith(".html")
            },
        ),
    )
    return written, results


def check_tree(
    tree: Path, site: Site, written: list[str], secrets: list[Path]
) -> None:
    """The gates between a build and a deploy. Each one is proven by a failing case in tests/test_build.py."""
    problems: list[str] = []
    on_disk = sorted(
        p.relative_to(tree).as_posix() for p in tree.rglob("*") if p.is_file()
    )
    if on_disk != sorted(written):
        problems.append(
            f"files nobody wrote by name: {sorted(set(on_disk) ^ set(written))}"
        )

    needles = [(s, s.read_bytes().strip()) for s in secrets if s.is_file()]
    for rel in on_disk:
        data = (tree / rel).read_bytes()
        if "ground_truth" in rel:
            problems.append(f"{rel}: the hidden labels must not ship")
        for secret, needle in needles:
            if needle and needle in data:
                problems.append(f"{rel}: contains the content of {secret.name}")
        if not rel.endswith(".html"):
            continue
        text = data.decode("utf-8")
        found = PLACEHOLDER.search(text)
        if found:
            problems.append(f"{rel}: unfilled placeholder {found.group(0)}")
        marked = (ROBOTS_META in text, BANNER_CLASS in text)
        if site.staging and not all(marked):
            problems.append(f"{rel}: preview page without noindex or banner")
        if not site.staging and any(marked):
            problems.append(
                f"{rel}: public page still carries a preview marker"
            )

    problems += check_languages(tree, site, on_disk)
    problems += check_cards(tree, site, on_disk)

    robots = (
        (tree / "robots.txt").read_text(encoding="utf-8")
        if (tree / "robots.txt").is_file()
        else ""
    )
    if ("Disallow: /\n" in robots) != site.staging:
        problems.append("robots.txt does not match the preview switch")

    if problems:
        raise SystemExit(
            "build.py: the built tree failed its checks:\n  "
            + "\n  ".join(problems)
        )


def check_cards(tree: Path, site: Site, on_disk: list[str]) -> list[str]:
    """Open Graph, read back from the built pages. A wrong card is seen only by crawlers, so
    nobody would notice: every page names one; og:url is its canonical; the card is on the own
    origin and was built, a page of a competition names that competition's card in its own
    language and every other page the site's (§44); and the card's real size, read from the PNG,
    is the size the page declares."""
    problems: list[str] = []
    slugs = set(COMPETITIONS)
    for rel in on_disk:
        if not rel.endswith(".html"):
            continue
        text = (tree / rel).read_text(encoding="utf-8")
        tags = {
            key or name: value for key, name, value in OPEN_GRAPH.findall(text)
        }
        canonical = [
            href
            for kind, _, href in HEAD_LINK.findall(text)
            if kind == "canonical"
        ]
        if tags.get("og:url") is None or [tags["og:url"]] != canonical:
            problems.append(f"{rel}: og:url must be the canonical {canonical}")
        found = HTML_LANG.search(text)
        lang = found.group(1) if found else ""
        first = rel.split("/", 1)[0]
        wanted = (
            card_path(first, lang)
            if first in slugs and "/" in rel
            else CARD_PATH
        )
        if tags.get("og:image") != site.origin + wanted:
            problems.append(
                f"{rel}: og:image must be {site.origin + wanted}, found {tags.get('og:image')}"
            )
            continue
        card = tree / wanted.lstrip("/")
        real = (
            struct.unpack(">II", card.read_bytes()[16:24])
            if card.is_file()
            else None
        )
        declared = (tags.get("og:image:width"), tags.get("og:image:height"))
        if real is None or declared != (str(real[0]), str(real[1])):
            problems.append(
                f"{rel}: og:image is declared {declared}, the built card is {real}"
            )
        if not tags.get("og:image:alt") or not tags.get("og:title"):
            problems.append(f"{rel}: a card without og:title or og:image:alt")
    return problems


def check_languages(tree: Path, site: Site, on_disk: list[str]) -> list[str]:
    """Canonical and hreflang, read back from the built pages.

    A wrong alternate is seen only by crawlers, so nobody would notice: every page names itself
    as canonical; every alternate is on the own origin, was built, and is written in the language
    it is announced as; and the pages of one set all carry the same set (hreflang must be
    reciprocal, or search engines ignore it).
    """
    problems: list[str] = []

    def url_of(rel: str) -> str:
        return f"{site.origin}/{rel.removesuffix('index.html')}"

    pages = {url_of(rel): rel for rel in on_disk if rel.endswith(".html")}
    langs: dict[str, str] = {}
    sets: dict[str, dict[str, str]] = {}
    for url, rel in pages.items():
        text = (tree / rel).read_text(encoding="utf-8")
        found = HTML_LANG.search(text)
        langs[url] = found.group(1) if found else ""
        if langs[url] not in LANG_NAMES:
            problems.append(f"{rel}: unknown page language {langs[url]!r}")
        links = HEAD_LINK.findall(text)
        canonical = [href for kind, _, href in links if kind == "canonical"]
        if canonical != [url]:
            problems.append(
                f"{rel}: canonical must be {url}, found {canonical}"
            )
        sets[url] = {
            code: href for kind, code, href in links if kind == "alternate"
        }

    for url, alternates in sets.items():
        rel = pages[url]
        if not alternates:
            continue
        if alternates.get(langs[url]) != url:
            problems.append(
                f"{rel}: its hreflang set does not name the page itself as {langs[url]!r}"
            )
        if "x-default" not in alternates:
            problems.append(f"{rel}: hreflang set without x-default")
        for code, href in alternates.items():
            if href not in pages:
                problems.append(
                    f"{rel}: hreflang {code} points to {href}, which this build did not produce"
                )
            elif code != "x-default" and langs[href] != code:
                problems.append(
                    f"{rel}: hreflang {code} points to a page written in {langs[href]!r}"
                )
            elif sets[href] != alternates:
                problems.append(
                    f"{rel}: {pages[href]} does not carry the same hreflang set"
                )
    return problems


def build(dest: Path, site: Site, **sources: Any) -> dict[str, list]:
    dest = dest.resolve()
    if (
        dest.exists()
        and any(dest.iterdir())
        and not (dest / "robots.txt").is_file()
    ):
        raise SystemExit(
            f"build.py: {dest} is not empty and not a previous build; refusing to replace it"
        )
    dest.parent.mkdir(parents=True, exist_ok=True)

    tmp = Path(tempfile.mkdtemp(prefix=".build-", dir=dest.parent))
    try:
        tmp.chmod(0o755)
        written, results = assemble(tmp, site, **sources)
        truths = [
            (sources.get("ground_truth") or {}).get(slug)
            or load_competition(slug).default_ground_truth()
            for slug in COMPETITIONS
        ]
        check_tree(tmp, site, written, truths)
        if dest.exists():
            shutil.rmtree(dest)
        tmp.rename(dest)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp)
    return results


def board_paths(site: Site) -> list[str]:
    """Every competition's board files and the landing pages, by their paths in the built
    tree: what the scorer on the server writes again after every submission, and so what the
    web server takes from the scorer's tree where it lies there (DEVELOPMENT_PLAN.md §24; the
    landing pages since §32, because they name who leads; since §40 everything that names the
    current run or shows its pictures; since §48.1 the sitemap, which lists every competition)."""
    paths = [
        f"{slug}/{name}"
        for slug in COMPETITIONS
        for name in load_competition(slug).board_names(site)
    ]
    # The pictures of a later run: the draw puts them into the scorer's tree (service/draw.py).
    paths += [
        f"{slug}/{pictures}"
        for slug in COMPETITIONS
        if (pictures := load_competition(slug).COMPETITION.training)
    ]
    return [*paths, *home_names(), SITEMAP]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--out", type=Path, default=ROOT / "dist")
    p.add_argument(
        "--board-files",
        action="store_true",
        help="print the files the server's scorer writes again, one per line, and build nothing",
    )
    args = p.parse_args(argv)

    site = load_site()
    if args.board_files:
        # For the server's role: the paths its web server looks up in the scorer's tree first.
        for rel in board_paths(site):
            print(rel)
        return 0
    results = build(args.out, site)
    for slug in COMPETITIONS:
        load_competition(slug).report(results[slug])
    n_files = sum(1 for f in args.out.rglob("*") if f.is_file())
    print(
        f"build.py: {args.out} ready, {n_files} files{' (preview, noindex)' if site.staging else ' (PUBLIC)'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

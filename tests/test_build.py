"""tools/build.py: what ships, and the gates between a build and a deploy.

Every gate is exercised once in the direction in which it has to fail.
"""

from __future__ import annotations

import hashlib
import html
import json
import random
import re
import struct
import zlib
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import brand
import build as build_module
import numpy as np
import pytest
import sitelib
from conftest import SAMPLE, fake_distribution, first, write_csv
from sitelib import Site

EXPECTED_FILES = [
    ".well-known/security.txt",
    "404.html",
    "assets/apple-touch-icon.png",
    "assets/browse.js",
    "assets/check.js",
    "assets/favicon.svg",
    "assets/form.js",
    "assets/og-card.png",
    "assets/remember.js",
    "assets/style.css",
    "datenschutz/index.html",
    "en/404.html",
    "en/about/index.html",
    "en/imprint/index.html",
    "en/index.html",
    "en/privacy/index.html",
    "favicon.ico",
    "geomforms1/check/index.html",
    "geomforms1/data/geomforms1.npz",
    "geomforms1/data/index.html",
    "geomforms1/data/preview-0.png",
    "geomforms1/data/preview-1.png",
    "geomforms1/data/sample_submission.csv",
    "geomforms1/en/check/index.html",
    "geomforms1/en/data/index.html",
    "geomforms1/en/index.html",
    "geomforms1/en/submit/index.html",
    "geomforms1/index.html",
    "geomforms1/leaderboard.json",
    "geomforms1/og-card-de.png",
    "geomforms1/og-card-en.png",
    "geomforms1/submit/index.html",
    "impressum/index.html",
    "index.html",
    "nutzungsbedingungen/index.html",
    "robots.txt",
    "sitemap.xml",
    "tools/validate.js",
    "ueber/index.html",
]

# The only pages allowed to load script, and the only files they may load
# (DEVELOPMENT_PLAN.md §18.2): the check pages, and since 2026-11-17 the submit pages, which
# check the chosen file with the same two files before anything is sent (§19.12). Everything
# else on the site stays script-free.
SCRIPTED_PAGES = (
    "geomforms1/check/index.html",
    "geomforms1/data/index.html",
    "geomforms1/en/check/index.html",
    "geomforms1/en/data/index.html",
    "geomforms1/en/submit/index.html",
    "geomforms1/submit/index.html",
)
ALLOWED_SCRIPTS = {"/tools/validate.js", "/assets/check.js"}
# The data pages (DEVELOPMENT_PLAN.md §32) load one script of their own and none of the others:
# it pages through the published pictures. The role gives them the check pages' line.
DATA_PAGES = ("geomforms1/data/index.html", "geomforms1/en/data/index.html")
BROWSE = "/assets/browse.js"
# The only pictures a page shows: the preview sheets of the training pictures, on the
# competition's pages and on its data pages, from the own origin (img-src 'self').
PREVIEWS = ("/geomforms1/data/preview-0.png", "/geomforms1/data/preview-1.png")
PICTURE_PAGES = (
    "geomforms1/index.html",
    "geomforms1/en/index.html",
    *DATA_PAGES,
)
# The submit pages load two more: one puts the last team name back into the form, the other
# says at a field what is missing and sends the form once.
REMEMBER = "/assets/remember.js"
FORM = "/assets/form.js"

# The only pages that carry a form, and the one place it may post to (DEVELOPMENT_PLAN.md §19):
# the role's CSP allows form-action only there.
FORM_PAGES = ("geomforms1/en/submit/index.html", "geomforms1/submit/index.html")
FORM_ACTION = "/api/geomforms1/submit"
# What exists only together with the form: its two pages, the terms of use, and the two
# scripts of its fields.
WITH_THE_FORM = (
    *FORM_PAGES,
    "nutzungsbedingungen/index.html",
    "assets/remember.js",
    "assets/form.js",
)

# What stands between a script tag and its end, however the tag is written.
SCRIPT_BODY = re.compile(r"<script\b[^>]*>(.*?)</script[^>]*>", re.S | re.I)


def is_a_list(html: str) -> bool:
    """Whether *html* is one list and nothing else: items back to back inside <ul> or <ol>.
    Plain string work, so that nothing can backtrack."""
    for tag in ("ul", "ol"):
        if html.startswith(f"<{tag}>") and html.endswith(f"</li></{tag}>"):
            items = html.removeprefix(f"<{tag}>").removesuffix(f"</{tag}>")
            return all(
                item.startswith("<li>") for item in items.split("</li>")[:-1]
            )
    return False


def pictures_of(text: str) -> list[str]:
    """Where the pictures of a page come from, in their order. Fails for a picture that does not
    say its size and what it shows: the page must not jump when it loads, and it has readers
    who do not see it."""
    sources = []
    for tag in re.findall(r"<img\b[^>]*>", text):
        found = re.fullmatch(
            r'<img src="([^"]*)" width="\d+" height="\d+" alt="[^"]+">', tag
        )
        assert found, tag
        sources.append(found.group(1))
    return sources


def files(tree: Any) -> list[str]:
    return sorted(
        p.relative_to(tree).as_posix() for p in tree.rglob("*") if p.is_file()
    )


def digest(tree: Any) -> dict[str, str]:
    return {
        rel: hashlib.sha256((tree / rel).read_bytes()).hexdigest()
        for rel in files(tree)
    }


@pytest.fixture
def sources(
    tmp_path: Path, truth_file: Path, labels: dict[int, int], small_data: Path
) -> dict[str, dict[str, Path]]:
    """One perfect, one constant and one broken submission, with their own ground truth."""
    subs = tmp_path / "submissions"
    subs.mkdir()
    write_csv(subs / "ada.csv", labels.items())
    write_csv(subs / "baseline.csv", ((i, 0) for i in labels))
    write_csv(subs / "broken.csv", [("0", "circle")])
    # A table that does not exist: no test may read the repository's own data/scores.json.
    return {
        "ground_truth": {"geomforms1": truth_file},
        "submissions": {"geomforms1": subs},
        "scores": {"geomforms1": tmp_path / "no-scores.json"},
        "training": {"geomforms1": small_data},
    }


def test_the_tree_is_exactly_the_allowlist(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    out = tmp_path / "dist"
    results = build_module.build(out, staging_site, **sources)
    assert files(out) == EXPECTED_FILES
    assert [(r.participant, r.rank) for r in results["geomforms1"]] == [
        ("ada", 1),
        ("baseline", 2),
        ("broken", None),
    ]
    german = (out / "geomforms1" / "index.html").read_text(encoding="utf-8")
    english = (out / "geomforms1" / "en" / "index.html").read_text(
        encoding="utf-8"
    )
    assert "ada" in german and "Abgelehnte Abgaben" in german
    assert "ada" in english and "Rejected submissions" in english


def test_without_the_switch_no_form_ships(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """SUBMIT is off unless site.env turns it on. Then the tree has no submit page, no page links
    to one, and the competition page says that submitting is not open -- so a deploy for any
    other reason cannot put a form online that posts to a service that is not there."""
    from dataclasses import replace

    out = tmp_path / "dist"
    build_module.build(out, replace(staging_site, submit=False), **sources)
    assert files(out) == [
        rel for rel in EXPECTED_FILES if rel not in WITH_THE_FORM
    ]
    for rel in files(out):
        if rel.endswith(".html"):
            text = (out / rel).read_text(encoding="utf-8")
            assert (
                "<form" not in text
                and "submit/" not in text
                and "/api/" not in text
            ), rel
            assert "nutzungsbedingungen" not in text, rel
    assert "noch nicht freigeschaltet" in (
        out / "geomforms1/index.html"
    ).read_text(encoding="utf-8")
    assert "not open yet" in (out / "geomforms1/en/index.html").read_text(
        encoding="utf-8"
    )
    assert "freigeschaltet" not in build_page(
        tmp_path / "open", staging_site, sources
    )


def build_page(
    out: Any, site: Site, sources: dict[str, dict[str, Path]]
) -> str:
    build_module.build(out, site, **sources)
    return (out / "geomforms1/index.html").read_text(encoding="utf-8")


def test_no_labels_and_no_submissions_in_the_tree(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    truth_file: Path,
    labels: dict[int, int],
) -> None:
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    truth_bytes = truth_file.read_bytes().strip()
    column = "\n".join(str(x) for x in labels.values()).encode()
    for rel in files(out):
        data = (out / rel).read_bytes()
        assert truth_bytes not in data, rel
        assert column not in data, rel
    assert (
        out / "geomforms1/data/sample_submission.csv"
    ).read_bytes() == SAMPLE.read_bytes()


def test_a_rebuild_is_byte_identical(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    build_module.build(tmp_path / "a", staging_site, **sources)
    build_module.build(tmp_path / "b", staging_site, **sources)
    assert digest(tmp_path / "a") == digest(tmp_path / "b")


def test_preview_marks_every_page(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    pages = [rel for rel in files(out) if rel.endswith(".html")]
    assert len(pages) == 19
    for rel in pages:
        text = (out / rel).read_text(encoding="utf-8")
        assert text.count(sitelib.ROBOTS_META) == 1, rel
        assert text.count(sitelib.BANNER_CLASS) == 1, rel
    assert (out / "robots.txt").read_text() == "User-agent: *\nDisallow: /\n"
    # A preview's pages ask not to be indexed, so its sitemap lists none of them (§48.1).
    assert "<url>" not in (out / "sitemap.xml").read_text(encoding="utf-8")


def test_public_build_carries_no_preview_marker(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    out = tmp_path / "dist"
    build_module.build(out, public_site, **sources)
    for rel in files(out):
        if rel.endswith(".html"):
            text = (out / rel).read_text(encoding="utf-8")
            assert "noindex" not in text and "staging" not in text, rel
    assert "Disallow" not in (out / "robots.txt").read_text()


def test_the_public_sitemap_lists_every_page_with_its_own_languages(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """sitemap.xml (§48.1), read back as XML: one entry per page of the tree, the pages for an
    address that leads nowhere left out, each with exactly the hreflang set its own head names;
    robots.txt names the sitemap."""
    import xml.etree.ElementTree as ET

    out = tmp_path / "dist"
    build_module.build(out, public_site, **sources)
    ns = {
        "s": "http://www.sitemaps.org/schemas/sitemap/0.9",
        "x": "http://www.w3.org/1999/xhtml",
    }
    root = ET.parse(out / "sitemap.xml").getroot()
    listed = {
        entry.findtext("s:loc", default="", namespaces=ns): {
            link.get("hreflang"): link.get("href")
            for link in entry.findall("x:link", ns)
        }
        for entry in root.findall("s:url", ns)
    }
    origin = public_site.origin
    pages = [
        rel
        for rel in files(out)
        if rel.endswith(".html") and not rel.endswith("404.html")
    ]
    assert sorted(listed) == sorted(
        f"{origin}/{rel.removesuffix('index.html')}" for rel in pages
    )
    for rel in pages:
        text = (out / rel).read_text(encoding="utf-8")
        own = {
            code: href
            for kind, code, href in build_module.HEAD_LINK.findall(text)
            if kind == "alternate"
        }
        assert listed[f"{origin}/{rel.removesuffix('index.html')}"] == own, rel
    assert listed[f"{origin}/"]["en"] == f"{origin}/en/"
    assert (out / "robots.txt").read_text() == (
        f"User-agent: *\nAllow: /\nSitemap: {origin}/sitemap.xml\n"
    )


def test_pages_load_nothing_but_the_own_stylesheet(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """What the Caddy block's CSP assumes, page by page (DEVELOPMENT_PLAN.md §18.2).

    Two matchers, not one relaxed line: every page is script-free except the check pages, and
    those may load own files by src -- no inline script, no event handler, no inline style
    anywhere. A test that allowed script *somewhere* would stop being a test.
    """
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    seen_scripted = []
    seen_forms = []
    for rel in files(out):
        if not rel.endswith(".html"):
            continue
        text = (out / rel).read_text(encoding="utf-8")
        # Forbidden on every page, check page included.
        assert not re.search(r"<style|\sstyle=|<iframe|\son\w+=", text), rel
        assert pictures_of(text) == (
            list(PREVIEWS) if rel in PICTURE_PAGES else []
        ), rel
        forms = re.findall(r"<form\b[^>]*>", text)
        if rel in FORM_PAGES:
            seen_forms.append(rel)
            assert len(forms) == 1, rel
            assert (
                f'action="{FORM_ACTION}"' in forms[0]
                and 'method="post"' in forms[0]
            ), rel
            assert 'enctype="multipart/form-data"' in forms[0], rel
            assert "formaction" not in text, rel
        else:
            assert forms == [], rel
        if rel in SCRIPTED_PAGES:
            seen_scripted.append(rel)
            bodies = re.findall(SCRIPT_BODY, text)
            assert [body for body in bodies if body.strip()] == [], rel
            wanted = (
                {BROWSE}
                if rel in DATA_PAGES
                else ALLOWED_SCRIPTS
                | ({REMEMBER, FORM} if rel in FORM_PAGES else set())
            )
            assert (
                set(re.findall(r'<script[^>]*\ssrc="([^"]*)"', text)) == wanted
            ), rel
        else:
            assert "<script" not in text, rel
        # hreflang and canonical know no relative form. They are the one exception, cut out here
        # and re-read by build.check_languages; the count keeps the cut from passing on nothing.
        links = build_module.HEAD_LINK.findall(text)
        assert [kind for kind, _, _ in links].count("canonical") == 1, rel
        assert all(
            href.startswith(staging_site.origin + "/") for _, _, href in links
        ), rel
        # The Open Graph tags are the other exception (§39): cut, counted and read back the same way.
        cards = build_module.OPEN_GRAPH.findall(text)
        # Twelve tags, and one more for each further language the page exists in.
        assert len(cards) >= 12, rel
        assert all(
            value.startswith(staging_site.origin + "/")
            for key, _, value in cards
            if key in ("og:url", "og:image")
        ), rel
        rest = build_module.OPEN_GRAPH.sub(
            "", build_module.HEAD_LINK.sub("", text)
        )
        if rel in DATA_PAGES:
            # The Dataset (§41): its microdata name schema.org types, link the page itself and
            # the text of the licence. None of it is loaded. Cut and counted here; the test of
            # the Dataset reads them back.
            granted = build_module.load_competition(
                "geomforms1"
            ).COMPETITION.data_license
            assert granted is not None
            rest, typed = re.subn(
                r' itemtype="https://schema\.org/[A-Za-z]+"', "", rest
            )
            rest, linked = re.subn(
                r'<link itemprop="url" href="/[^"]*">', "", rest
            )
            rest, licensed = re.subn(
                f' href="{re.escape(sitelib.esc(granted.url))}"', "", rest
            )
            assert (typed, linked, licensed) == (3, 1, 1), rel
        # The stylesheet, and the three pictures of the mark (img-src 'self'). Nothing else.
        own = [
            "/assets/style.css",
            "/favicon.ico",
            "/assets/favicon.svg",
            "/assets/apple-touch-icon.png",
        ]
        assert re.findall(r'<link[^>]*href="([^"]*)"', rest) == own, rel
        # One link leads away from every page: to the repository, in the footer. Nothing is
        # loaded from there.
        rest, sources_linked = re.subn(
            f'<a href="{re.escape(sitelib.SOURCE_URL)}">', "<a>", rest
        )
        assert sources_linked == 1, rel
        assert not re.search(r"https?://", rest), rel
    assert sorted(seen_scripted) == sorted(SCRIPTED_PAGES)
    assert sorted(seen_forms) == sorted(FORM_PAGES)
    assert not re.search(
        r"url\(|@import", (out / "assets/style.css").read_text(encoding="utf-8")
    )


def own_path(rel: str) -> str:
    """The address a built file is served under: a directory for an index.html."""
    return "/" + rel.removesuffix("index.html")


def test_every_page_is_landmarks_lists_and_named_boxes(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """What the check against Modern Web Guidance asked of every page (DEVELOPMENT_PLAN.md
    §42.3 Nr. 1, 8, 9, 10, 12): nothing outside a landmark, links in a row as a list in a named
    nav, the path down to the page with the page itself marked, a table's box that scrolls
    reachable and named by its heading, every column and row header said to be one, every
    block of code reachable, and the colour scheme known before the stylesheet arrives."""
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    tables = 0
    for rel in files(out):
        if not rel.endswith(".html"):
            continue
        text = (out / rel).read_text(encoding="utf-8")
        assert (
            text.count('<meta name="color-scheme" content="light dark">') == 1
        ), rel
        assert re.search(
            r"<body>\n(<header class=\"top\">\n.*?\n</header>\n)?<main>\n.*\n</main>\n"
            r"<footer>\n.*\n</footer>\n</body>",
            text,
            re.S,
        ), rel
        assert text.count("<footer>") == 1 and text.count("<main>") == 1, rel
        navs = re.findall(r"<nav\b([^>]*)>(.*?)</nav>", text, re.S)
        for attrs, inside in navs:
            assert re.search(r'aria-label="[^"]+"', attrs), (rel, attrs)
            assert is_a_list(inside), (rel, inside)
            assert " · " not in inside and "> / <" not in inside, rel
        path = [inside for attrs, inside in navs if 'class="crumbs"' in attrs]
        if rel.startswith(("geomforms1/", "ueber/", "en/about/")):
            assert len(path) == 1, rel
            current = re.findall(
                r'<a href="([^"]*)" aria-current="page">', path[0]
            )
            assert current == [own_path(rel)], rel
            assert path[0].index('aria-current="page"') > path[0].rindex(
                "<li>"
            ), rel
        ids = set(re.findall(r'\sid="([^"]+)"', text))
        for match in re.finditer(r"<table\b", text):
            tables += 1
            box = text[: match.start()].rsplit("<div", 1)[1]
            named = re.fullmatch(
                r' class="card" role="region" tabindex="0" aria-labelledby="([^"]+)">',
                box,
            )
            assert named and named.group(1) in ids, (rel, box)
        for head in re.findall(r"<thead>(.*?)</thead>", text, re.S):
            assert re.findall(r"<th\b[^>]*>", head) == re.findall(
                r'<th scope="col"[^>]*>', head
            ), rel
        for body in re.findall(r"<tbody>(.*?)</tbody>", text, re.S):
            assert re.findall(r"<th\b[^>]*>", body) == re.findall(
                r'<th scope="row"[^>]*>', body
            ), rel
        for block in re.findall(r"<pre\b[^>]*>.{0,12}", text, re.S):
            assert re.match(
                r'<pre( id="[^"]+")? tabindex="0"( hidden)?><(code|samp)\b',
                block,
            ), (rel, block)
    # The staging build has submissions: the board, and the rejected one in its own table.
    assert tables >= 2


def test_a_required_field_says_so_and_says_what_is_missing(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """The submit form (§42.3 Nr. 2, 3, 4): each required field has the mark behind its label,
    hidden from a screen reader that hears "required" anyway, a sentence for when it is
    missing, which web/form.js links once it shows, and its hint as its description. And it
    starts as not invalid."""
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    for rel in FORM_PAGES:
        text = (out / rel).read_text(encoding="utf-8")
        form = text.split("<form")[1].split("</form>")[0]
        ids = set(re.findall(r'\sid="([^"]+)"', form))
        required = re.findall(r"<input\b[^>]*\srequired[\s>][^>]*>?", form)
        assert len(required) == 3, rel
        for tag in required:
            name = first(r'\sid="([^"]+)"', tag)
            assert 'aria-invalid="false"' in tag, (rel, name)
            error = first(r'data-error="([^"]+)"', tag)
            assert re.search(
                rf'<span class="error" id="{error}">[^<]+</span>', form
            ), (rel, name)
            # The error is no description from the start: it would be read while hidden.
            assert (
                error
                not in (re.findall(r'aria-describedby="([^"]*)"', tag) or [""])[
                    0
                ]
            )
            label = first(rf'<label for="{name}">(.*?)</label>', form)
            assert label.endswith(
                '<span class="req" aria-hidden="true">*</span>'
            ), rel
        for described in re.findall(r'aria-describedby="([^"]+)"', form):
            assert set(described.split()) <= ids, (rel, described)
        # A file larger than any submission is not read in the browser (§42.3 Nr. 27): the
        # limit is the service's, and the page says so in its own language.
        import rules

        lang = "en" if "/en/" in rel else "de"
        assert f'data-max="{rules.CSV_MAX}"' in form, rel
        said = sitelib.t(lang, "check.toolarge", kb=rules.kb(rules.CSV_MAX))
        assert f'data-toolarge="{sitelib.esc(said)}"' in form, rel


def test_the_text_takes_the_size_the_visitor_chose() -> None:
    """No size in pixels for the text (§42.3 Nr. 11): the browser's own setting is 100 %, and
    the editor is no smaller than that, or a phone zooms in when it is touched."""
    css = (sitelib.ROOT / "web" / "style.css").read_text(encoding="utf-8")
    body = first(r"(?s)\nbody \{(.*?)\n\}", css)
    assert re.search(r"font: 100%/", body), body
    assert not re.search(r"font(-size)?:\s*[\d.]+px", css)
    editor = first(r"(?s)\.develop textarea \{(.*?)\n\}", css)
    assert "font-size: 1rem;" in editor


def test_an_address_that_leads_nowhere_has_a_page_in_each_language(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """The server answers a wrong address with this page, under the address that was asked
    for (the owner, 2026-11-19; the role picks the language). So it says what happened in the
    page's language, leads home, and names every file by an absolute path."""
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    for rel, lang, home in (
        ("404.html", "de", "/"),
        ("en/404.html", "en", "/en/"),
    ):
        text = (out / rel).read_text(encoding="utf-8")
        assert f'<html lang="{lang}">' in text, rel
        for key in ("missing.title", "missing.text", "missing.home"):
            assert sitelib.esc(sitelib.STRINGS[lang][key]) in text, (rel, key)
        assert f'<a class="button" href="{home}">' in text, rel
        links = re.findall(
            r'(?:href|src)="([^"]*)"', build_module.HEAD_LINK.sub("", text)
        )
        # Every file by an absolute path; the footer's link to the repository is the exception.
        assert links.count(sitelib.SOURCE_URL) == 1, rel
        assert all(
            url.startswith("/") and not url.startswith("//")
            for url in links
            if url != sitelib.SOURCE_URL
        ), rel
        assert "<script" not in text and "<form" not in text, rel


def test_legal_pages_carry_contact_and_address(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    impressum = (out / "impressum/index.html").read_text(encoding="utf-8")
    assert "mail [at] compete [punkt] example" in impressum
    assert "<br>Musterstr. 1<br>12345 Ort" in impressum
    assert 'lang="de"' in impressum
    # The sentence of the sibling sites, on the owner's word of 2026-11-18.
    assert (
        "Die Nutzung ist freiwillig und hat keinen Einfluss auf\nPrüfungen oder Bewertungen."
        in impressum
    )
    assert "Zugriffsprotokolle werden nicht geführt" in (
        out / "datenschutz/index.html"
    ).read_text(encoding="utf-8")


# ------------------------------------------------------------------ the gates


def built(tmp_path: Path, site: Site, sources: Any) -> Any:
    tree = tmp_path / "tree"
    tree.mkdir()
    written, _ = build_module.assemble(tree, site, **sources)
    return tree, written


def test_gate_passes_on_a_clean_tree(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    truth_file: Path,
) -> None:
    tree, written = built(tmp_path, staging_site, sources)
    build_module.check_tree(tree, staging_site, written, [truth_file])


def test_gate_unfilled_placeholder(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    truth_file: Path,
) -> None:
    tree, written = built(tmp_path, staging_site, sources)
    page = tree / "impressum/index.html"
    page.write_text(
        page.read_text(encoding="utf-8").replace(
            "Musterstr. 1", "__ANSCHRIFT__"
        ),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="unfilled placeholder __ANSCHRIFT__"):
        build_module.check_tree(tree, staging_site, written, [truth_file])


def test_gate_page_without_preview_marker(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    truth_file: Path,
) -> None:
    tree, written = built(tmp_path, staging_site, sources)
    page = tree / "index.html"
    page.write_text(
        page.read_text(encoding="utf-8").replace(sitelib.ROBOTS_META, ""),
        encoding="utf-8",
    )
    with pytest.raises(
        SystemExit, match="index.html: preview page without noindex or banner"
    ):
        build_module.check_tree(tree, staging_site, written, [truth_file])


def test_gate_preview_marker_in_a_public_tree(
    tmp_path: Path,
    staging_site: Site,
    public_site: Site,
    sources: dict[str, dict[str, Path]],
    truth_file: Path,
) -> None:
    tree, written = built(tmp_path, staging_site, sources)
    with pytest.raises(
        SystemExit, match="public page still carries a preview marker"
    ):
        build_module.check_tree(tree, public_site, written, [truth_file])


def test_gate_stray_file(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    truth_file: Path,
) -> None:
    tree, written = built(tmp_path, staging_site, sources)
    (tree / "geomforms1" / "notes.md").write_text("working document")
    with pytest.raises(SystemExit, match="files nobody wrote by name"):
        build_module.check_tree(tree, staging_site, written, [truth_file])


def test_gate_hidden_labels_by_content_and_by_name(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    truth_file: Path,
) -> None:
    tree, written = built(tmp_path, staging_site, sources)
    (tree / "geomforms1" / "data" / "answers.csv").write_bytes(
        truth_file.read_bytes()
    )
    with pytest.raises(
        SystemExit,
        match="answers.csv: contains the content of ground_truth.csv",
    ):
        build_module.check_tree(
            tree,
            staging_site,
            [*written, "geomforms1/data/answers.csv"],
            [truth_file],
        )
    (tree / "geomforms1" / "data" / "answers.csv").rename(
        tree / "geomforms1" / "data" / "ground_truth.csv"
    )
    with pytest.raises(SystemExit, match="the hidden labels must not ship"):
        build_module.check_tree(
            tree,
            staging_site,
            [*written, "geomforms1/data/ground_truth.csv"],
            [],
        )


def test_a_failed_build_leaves_the_previous_tree(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    truth_file: Path,
) -> None:
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    before = digest(out)
    truth_rows = [
        line.split(",") for line in truth_file.read_text().split()[1:]
    ]
    leaking_sample = write_csv(tmp_path / "sample.csv", truth_rows)
    with pytest.raises(SystemExit, match="one constant"):
        build_module.build(
            out, staging_site, **sources, samples={"geomforms1": leaking_sample}
        )
    assert digest(out) == before
    assert not list(tmp_path.glob(".build-*"))


def test_build_refuses_a_directory_that_is_not_a_build(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    precious = tmp_path / "documents"
    precious.mkdir()
    (precious / "thesis.txt").write_text("do not delete")
    with pytest.raises(SystemExit, match="refusing to replace"):
        build_module.build(precious, staging_site, **sources)
    assert (precious / "thesis.txt").read_text() == "do not delete"


# ------------------------------------------------------------------- site.env


def env_file(tmp_path: Path, **overrides: Any) -> Path:
    values = {
        "SITE_ORIGIN": "https://compete.example",
        "SITE_KONTAKT": "a [at] b",
        "SITE_ANSCHRIFT": "X 1|Y",
    }
    values.update(overrides)
    path = tmp_path / "site.env"
    path.write_text(
        "# comment\n"
        + "".join(f"{k}={v}\n" for k, v in values.items() if v is not None)
    )
    return path


@pytest.mark.parametrize("staging", [None, "1", "", "yes", "false"])
def test_only_an_explicit_zero_is_public(tmp_path: Path, staging: Any) -> None:
    assert (
        sitelib.load_site(env_file(tmp_path, STAGING=staging)).staging is True
    )


def test_public_needs_released_legal_texts(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="RECHTSTEXTE_FREIGEGEBEN"):
        sitelib.load_site(env_file(tmp_path, STAGING="0"))
    site = sitelib.load_site(
        env_file(tmp_path, STAGING="0", RECHTSTEXTE_FREIGEGEBEN="2026-12-01")
    )
    assert site.staging is False and site.anschrift == ("X 1", "Y")


@pytest.mark.parametrize(
    "key", ["SITE_ORIGIN", "SITE_KONTAKT", "SITE_ANSCHRIFT"]
)
def test_site_env_must_be_complete(tmp_path: Path, key: str) -> None:
    with pytest.raises(SystemExit, match=f"{key} is missing"):
        sitelib.load_site(env_file(tmp_path, **{key: None}))


def test_the_repo_site_env_is_the_public_version_with_its_texts_released() -> (
    None
):
    """A preview until 2026-11-26; since then the public version (§48), which load_site() builds
    only with the owner's release of the legal texts, dated."""
    site = sitelib.load_site()
    assert site.staging is False
    assert (
        sitelib.read_env(sitelib.SITE_ENV)["RECHTSTEXTE_FREIGEGEBEN"]
        == "2026-11-26"
    )
    assert site.host == "compete.konradvoelkel.com"
    # Switched on by the owner on 2026-11-17, after the service ran on the server. Whoever turns
    # the service off turns this off the same day: without it the form posts into nothing.
    assert site.submit is True


def test_the_develop_pages_are_linked_and_built_like_the_other_special_pages(
    running: Any,
) -> None:
    """The role grants script by a path pattern, as for the check pages: /*/develop/ and
    /*/*/develop/. So the same two rules hold: only ever linked with the slash at the end
    (a fragment may follow it), and never built deeper than two levels."""
    out, _ = running
    linked = []
    for rel in files(out):
        if not rel.endswith(".html"):
            continue
        text = (out / rel).read_text(encoding="utf-8")
        links = re.findall(r'(?:href|src)="([^"]*)"', text)
        assert [url for url in links if url.endswith("index.html")] == [], rel
        linked += [
            url
            for url in links
            if re.search(r"(^|/)develop/?$", url.split("#")[0].split("?")[0])
        ]
    assert (
        linked
        and [url for url in linked if not url.split("#")[0].endswith("/")] == []
    )
    pages = [rel for rel in files(out) if rel.endswith("develop/index.html")]
    assert sorted(pages) == sorted(DEVELOP_PAGES)
    for rel in pages:
        assert re.fullmatch(r"[^/]+(/[^/]+)?/develop/index\.html", rel), rel


@pytest.mark.parametrize("special", ["check", "submit"])
def test_special_pages_are_only_ever_linked_with_a_trailing_slash(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    special: str,
) -> None:
    """The Caddy matcher that grants the check page its script is a path pattern ending in
    "check/" (role compete, 2026-11-17). /geomforms1/check/index.html does not match it, falls
    into the script-free matcher and would load as a dead page. So no link may name index.html,
    and every link to a check page must end in the slash. The submit page is the same case with
    form-action in place of script: under another address its form would not be sent.
    """
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    to_check = []
    for rel in files(out):
        if not rel.endswith(".html"):
            continue
        text = (out / rel).read_text(encoding="utf-8")
        links = re.findall(r'(?:href|src)="([^"]*)"', text)
        assert [url for url in links if url.endswith("index.html")] == [], rel
        to_check += [
            url
            for url in links
            if re.search(rf"(^|/){special}/?$", url.split("#")[0].split("?")[0])
        ]
    assert to_check, f"no page links to a {special} page at all"
    assert [url for url in to_check if not url.endswith("/")] == []


@pytest.mark.parametrize("special", ["check", "submit"])
def test_every_special_page_lies_where_the_role_grants_it(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    special: str,
) -> None:
    """The role's matcher is a pattern, not a list: /*/check/ and /*/*/check/ get the wide CSP,
    and a star does not reach across a slash. Measured against the live role on 2026-11-17:
    /a/b/c/check/ and /check/ fall to the narrow line. A check page built deeper than two levels
    would therefore load as a dead page, so the build must never produce one.
    """
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    pages = [rel for rel in files(out) if rel.endswith(f"{special}/index.html")]
    assert pages, f"no {special} page was built at all"
    for rel in pages:
        assert re.fullmatch(rf"[^/]+(/[^/]+)?/{special}/index\.html", rel), rel


def test_every_page_carries_the_mark_and_the_tree_carries_its_files(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """The icons a page names are shipped, with the generator's bytes; the mark in the headings is
    drawn inline, so it costs no request and needs no exception in the CSP."""
    import brand

    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    generated = brand.files()
    shipped = {
        "favicon.ico": "favicon.ico",
        "assets/favicon.svg": "favicon.svg",
    }
    shipped["assets/apple-touch-icon.png"] = "apple-touch-icon.png"
    for rel, name in shipped.items():
        assert (out / rel).read_bytes() == generated[name], rel
    for rel in files(out):
        if rel.endswith(".html"):
            text = (out / rel).read_text(encoding="utf-8")
            assert text.count(sitelib.ICON_LINKS) == 1, rel
            assert set(
                re.findall(
                    r'<link rel="(?:icon|apple-touch-icon)" href="/([^"]*)"',
                    text,
                )
            ) == set(shipped), rel
    for rel in (
        "index.html",
        "en/index.html",
        "geomforms1/index.html",
        "geomforms1/en/index.html",
    ):
        text = (out / rel).read_text(encoding="utf-8")
        assert (
            text.count('<svg class="mark"') == 1
            and 'aria-hidden="true"' in text
        ), rel


def test_gate_brand_files_that_are_not_the_generators(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import brand

    copy = tmp_path / "brand"
    copy.mkdir()
    for name, content in brand.files().items():
        (copy / name).write_bytes(content)
    (copy / "favicon.svg").write_bytes(
        b"<svg xmlns='http://www.w3.org/2000/svg'/>"
    )
    monkeypatch.setattr(brand, "OUT", copy)
    build_module.brand_files.cache_clear()
    try:
        with pytest.raises(
            SystemExit, match="brand files are not the generator's output"
        ):
            build_module.build(tmp_path / "dist", staging_site, **sources)
    finally:
        build_module.brand_files.cache_clear()


def test_the_privacy_text_says_what_the_browser_keeps_exactly_when_something_keeps_it(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """What a page leaves in the browser stands in the privacy text, each part on the switch of
    what leaves it (DEVELOPMENT_PLAN.md §42.3 Nr. 33): the team name with the form, the code
    with the page "Develop"; with neither there is no such section. And the keys it names are
    the ones the scripts use."""
    from dataclasses import replace

    distribution = fake_distribution(tmp_path / "pyodide", monkeypatch)

    def privacy(name: str, site: Site) -> str:
        build_module.build(
            tmp_path / name, site, **sources, pyodide=distribution
        )
        return (tmp_path / name / "datenschutz/index.html").read_text(
            encoding="utf-8"
        )

    heading = "<h2>Was Ihr Browser speichert</h2>"
    team, code = "<code>compete.team</code>", "<code>sessionStorage</code>"
    both = privacy("both", replace(staging_site, pyodide=True))
    form_only = privacy("form", staging_site)
    neither = privacy("neither", replace(staging_site, submit=False))
    assert heading in both and team in both and code in both
    assert heading in form_only and team in form_only and code not in form_only
    assert (
        heading not in neither and team not in neither and code not in neither
    )
    web = sitelib.ROOT / "web"
    assert "'compete.team'" in (web / "remember.js").read_text(encoding="utf-8")
    assert "window.sessionStorage" in (web / "develop.js").read_text(
        encoding="utf-8"
    )


def test_the_privacy_text_speaks_of_submitting_exactly_when_the_form_is_built(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """One switch for the form and for the paragraphs about what it stores. With the form: who
    stores what and where, in the numbers of the rules. Without: nothing about a service that is
    not there. The hoster paragraph is the same words in both (RECHTSTEXTE.md § 3)."""
    from dataclasses import replace

    import rules

    def privacy(name: str, site: Site) -> str:
        build_module.build(tmp_path / name, site, **sources)
        return (tmp_path / name / "datenschutz/index.html").read_text(
            encoding="utf-8"
        )

    with_form, without = (
        privacy("open", staging_site),
        privacy("closed", replace(staging_site, submit=False)),
    )
    for words in (
        "GitHub, Inc.",
        "USA",
        "Teamnamen, den Zeitpunkt und die Größe",
        "Zahl der Versuche",
    ):
        assert words in with_form and words not in without, words
    # Decided on 2026-11-17: the repository is never published; the winner's code may be, and
    # uploaded code is released into the public domain by the terms the form makes one accept.
    assert "das Depot mit den Abgaben wird nicht veröffentlicht" in with_form
    assert "Code der Gewinnerlösung" in with_form and "gemeinfrei" in with_form
    assert (
        'href="/nutzungsbedingungen/"' in with_form
        and "später zu veröffentlichen" not in with_form
    )
    assert (
        f"höchstens {rules.KEEP_PER_TEAM} Abgaben" in with_form
        and "Versionsgeschichte" in with_form
    )
    # The sentence about the address says what was measured on 2026-11-17, and says when: the
    # service does not get to see it (Caddy strips it, measured), and Caddy's journal did not
    # record it for a submission, also not for one that broke off (measured as root). The date
    # stands in the text because the second half holds only as long as the server's filter does.
    assert (
        "bekommt Ihre IP-Adresse\nnicht zu sehen und speichert sie nicht"
        in with_form
    )
    assert (
        "nicht in\nseinem Systemprotokoll fest (gemessen am 17.11.2026)"
        in with_form
    )
    assert (
        "speichert Ihre\nIP-Adresse nicht" not in with_form
        and "Systemprotokoll" not in without
    )
    assert (
        "Namen der\nAbgabedatei" in without and "Abgabedatei" not in with_form
    )
    # Where it is scored hangs on the switch that hands the board to the server (§24): on the
    # owner's machine, or here and by itself, and then the text says that nobody looks first.
    by_itself = privacy(
        "by-itself", replace(staging_site, board_on_server=True)
    )
    assert (
        "auf einem Rechner des\nVerantwortlichen" in with_form
        and "von selbst" not in with_form
    )
    assert (
        "Ausgewertet wird auf diesem Server, und zwar von selbst" in by_itself
    )
    assert (
        "auch der Teamname\nerscheint ungeprüft" in by_itself
        and "In eine Sicherung kommt sie nicht" in by_itself
    )
    assert "Wo ausgewertet wird" not in without and "__" not in by_itself
    hoster = "Zugriffsprotokolle werden nicht geführt."
    for text in (with_form, without):
        assert (
            text.count(hoster) == 1
            and "setzt keine Cookies" in text
            and "__" not in text
        )
        assert text.count("<h2>Ihre Rechte</h2>") == 1


def test_the_terms_say_what_the_owner_decided_and_every_page_leads_to_them(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """The terms of use (Konrad, 2026-11-17): no personal data, uploaded code goes into the public
    domain without a claim to publication, no warranty and no prizes, names may be changed and
    submissions deleted. The page carries the date of its wording, which is the value the form's
    checkbox sends and the service insists on."""
    import datetime as dt

    import rules

    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    terms = (out / "nutzungsbedingungen/index.html").read_text(encoding="utf-8")
    day = dt.date.fromisoformat(rules.TERMS_VERSION)
    assert (
        f"Fassung vom {day.day}.{day.month}.{day.year}" in terms
        and "__" not in terms
    )
    for words in (
        # The owner, 2026-11-18: an extra offer for practice, not expected, no influence on exams.
        "Er ist ein freiwilliges Zusatzangebot, um das\nProgrammieren zu üben",
        "Die Teilnahme wird nicht erwartet und hat keinen Einfluss auf Prüfungen oder\nBewertungen",
        "Es gibt keine Preise",
        "ohne Gewähr",
        "Laden Sie nichts hoch, was zu einer Person führt",
        "geben Sie den hochgeladenen Code gemeinfrei",
        "CC0",
        "Einen Anspruch darauf, dass Ihr Code veröffentlicht wird, haben Sie\nnicht",
        "dieses Depot wird nicht veröffentlicht",
        "Wir können Teamnamen ändern und Abgaben löschen",
    ):
        assert words in terms, words
    for rel in files(out):
        if rel.endswith(".html"):
            text = (out / rel).read_text(encoding="utf-8")
            assert text.count('<a href="/nutzungsbedingungen/"') >= 1, rel
    for rel in FORM_PAGES:
        form = (
            (out / rel)
            .read_text(encoding="utf-8")
            .split("<form")[1]
            .split("</form>")[0]
        )
        box = f'<input id="terms" name="terms" type="checkbox" value="{rules.TERMS_VERSION}" required'
        assert box in form and form.index("<details>") < form.index(
            box
        ) < form.index("<button"), rel


# ------------------------------------------------------------------ the published pictures


def pictures(path: Any, n_test: Any, **more: Any) -> Path:
    np.savez_compressed(
        path,
        x_train=np.zeros((4, 32, 32), np.uint8),
        y_train=np.array([0, 1, 0, 1], np.uint8),
        x_test=np.zeros((n_test, 32, 32), np.uint8),
        **more,
    )
    return path


def test_the_page_says_how_many_pictures_the_file_holds(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    ids: list[int],
) -> None:
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    for rel in ("geomforms1/index.html", "geomforms1/en/index.html"):
        text = (out / rel).read_text(encoding="utf-8")
        # The page names the file as it is saved, with its run (§40.5).
        assert (
            "<code>geomforms1-run1.npz</code>" in text
            and f" {len(ids)} " in text
            and " 6 " in text
        ), rel
    shipped = out / "geomforms1" / "data" / "geomforms1.npz"
    assert (
        shipped.read_bytes() == sources["training"]["geomforms1"].read_bytes()
    )


def test_gate_a_fourth_array_in_the_pictures(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    ids: list[int],
) -> None:
    """The file is public. Whatever else is in it could be the answers."""
    leaking = pictures(
        tmp_path / "geomforms1.npz",
        len(ids),
        y_test=np.zeros(len(ids), np.uint8),
    )
    with pytest.raises(SystemExit, match="published are only"):
        build_module.build(
            tmp_path / "dist",
            staging_site,
            **{**sources, "training": {"geomforms1": leaking}},
        )
    assert not (tmp_path / "dist").exists()


def test_gate_pictures_that_do_not_match_the_ids(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    ids: list[int],
) -> None:
    """Row i of x_test is the picture with index i. One picture short, and nobody can answer."""
    short = pictures(tmp_path / "geomforms1.npz", len(ids) - 1)
    with pytest.raises(
        SystemExit, match="test pictures, but the ground truth has"
    ):
        build_module.build(
            tmp_path / "dist",
            staging_site,
            **{**sources, "training": {"geomforms1": short}},
        )


def test_gate_pictures_that_are_not_the_file_their_manifest_names(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    ids: list[int],
) -> None:
    """The generated file is the truth: next to its manifest, it has to be that file."""
    changed = pictures(tmp_path / "geomforms1.npz", len(ids))
    (tmp_path / "manifest.json").write_text(
        '{"files": {"geomforms1.npz": {"sha256": "00"}}}', encoding="utf-8"
    )
    with pytest.raises(SystemExit, match="is not the file manifest.json names"):
        build_module.build(
            tmp_path / "dist",
            staging_site,
            **{**sources, "training": {"geomforms1": changed}},
        )


def test_gate_a_competition_that_names_pictures_and_has_none(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    with pytest.raises(SystemExit, match="the file of pictures is missing"):
        build_module.build(
            tmp_path / "dist",
            staging_site,
            **{**sources, "training": {"geomforms1": tmp_path / "no.npz"}},
        )


DEVELOP_PAGES = (
    "geomforms1/develop/index.html",
    "geomforms1/en/develop/index.html",
)
# What ships only where the site runs code (PYODIDE): the page to develop on with its script,
# the worker and the harness behind its button, and the submit page's taking over.
ASSETS_WITH_PYODIDE = (
    "develop.js",
    "handover.js",
    "harness.py",
    "runner.js",
)
WITH_PYODIDE = (
    *(f"assets/{name}" for name in ASSETS_WITH_PYODIDE),
    *DEVELOP_PAGES,
    "pyodide/LICENSES.txt",
)


@pytest.fixture
def running(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[Path, Path]:
    """The site built with PYODIDE on, over a stand-in for the distribution: (tree, source)."""
    from dataclasses import replace

    distribution = fake_distribution(tmp_path / "pyodide", monkeypatch)
    out = tmp_path / "dist"
    build_module.build(
        out,
        replace(staging_site, pyodide=True),
        **sources,
        pyodide=distribution,
    )
    return out, distribution


def scripts_of(text: str) -> list[str]:
    return re.findall(r'<script src="([^"]*)" defer></script>', text)


def test_with_pyodide_the_tree_gets_the_page_to_develop_on_and_the_distribution(
    running: Any,
) -> None:
    """PYODIDE is off unless site.env turns it on (the allowlist above is the proof: no file of
    it). On, the tree has the develop pages, their script, the worker and its harness, and the
    pinned files by name."""
    import pyodide_files

    out, distribution = running
    shipped = [f"pyodide/{name}" for name in pyodide_files.files(distribution)]
    assert f"pyodide/{pyodide_files.TORCH}" in shipped
    assert files(out) == sorted([*EXPECTED_FILES, *WITH_PYODIDE, *shipped])
    for rel in shipped:
        assert (out / rel).read_bytes() == (
            distribution / rel.removeprefix("pyodide/")
        ).read_bytes()
    for name in ASSETS_WITH_PYODIDE:
        assert (out / "assets" / name).read_bytes() == (
            sitelib.ROOT / "web" / name
        ).read_bytes()


def test_with_pyodide_every_page_loads_exactly_its_scripts(
    running: Any,
) -> None:
    """Script on the check pages, the develop pages and the submit pages, each with its own
    files and nothing inline; a form only on the submit pages. The develop page sends nothing:
    the role gives it the check pages' line, with form-action 'none'."""
    out, _ = running
    wanted = {
        **{
            rel: [*sorted(ALLOWED_SCRIPTS, reverse=True)]
            for rel in SCRIPTED_PAGES
        },
        **{rel: [BROWSE] for rel in DATA_PAGES},
        **{
            rel: [
                "/tools/validate.js",
                "/assets/check.js",
                "/assets/develop.js",
            ]
            for rel in DEVELOP_PAGES
        },
        **{
            rel: [
                "/tools/validate.js",
                "/assets/check.js",
                REMEMBER,
                FORM,
                "/assets/handover.js",
            ]
            for rel in FORM_PAGES
        },
    }
    seen = {}
    for rel in files(out):
        if not rel.endswith(".html"):
            continue
        text = (out / rel).read_text(encoding="utf-8")
        assert not re.search(r"<style|\sstyle=|<iframe|\son\w+=", text), rel
        assert pictures_of(text) == (
            list(PREVIEWS) if rel in PICTURE_PAGES else []
        ), rel
        assert (len(re.findall(r"<form\b", text)) == 1) == (
            rel in FORM_PAGES
        ), rel
        bodies = re.findall(SCRIPT_BODY, text)
        assert [body for body in bodies if body.strip()] == [], rel
        if scripts_of(text):
            seen[rel] = scripts_of(text)
        assert text.count("<script") == len(scripts_of(text)), rel
    assert seen == wanted


def test_the_develop_page_carries_everything_its_script_needs(
    running: Any,
) -> None:
    """Hidden until the script shows it: without script nothing runs, and there is no dead
    button. Every address, name, number and sentence the script uses came with the page."""
    import pyodide_files
    import rules

    out, _ = running
    contract = build_module.load_competition("geomforms1").CONTRACT
    # The example of the challenge, the same model in every language (§47.8 Nr. 8).
    examples = build_module.load_competition("geomforms1").examples
    for rel, lang, go in zip(
        DEVELOP_PAGES,
        ("de", "en"),
        ("/geomforms1/submit/", "/geomforms1/en/submit/"),
        strict=True,
    ):
        text = (out / rel).read_text(encoding="utf-8")
        (block,) = re.findall(
            r'<div id="develop" class="develop" hidden ([^>]*)>', text
        )
        given = dict(re.findall(r'data-([a-z-]+)="([^"]*)"', block))
        assert (given["worker"], given["pyodide"]) == (
            "/assets/runner.js",
            "/pyodide/",
        )
        assert (given["harness"], given["torch"]) == (
            "/assets/harness.py",
            f"/pyodide/{pyodide_files.TORCH}",
        )
        assert (given["data-name"], given["data-url"]) == (
            "geomforms1.npz",
            "/geomforms1/data/geomforms1.npz",
        )
        assert (
            given["packages"]
            == " ".join(pyodide_files.PACKAGES)
            == "numpy typing-extensions sympy mpmath"
        )
        assert (given["model"], given["csv"], given["header"]) == (
            "model.py",
            "submission.csv",
            contract.header,
        )
        assert given["slug"] == "geomforms1"
        # No limit of time (§46): a run ends when the model is done or with its button, which
        # waits hidden beside the one that starts it, and the clock waits under the state.
        assert "seconds" not in given
        stop = sitelib.esc(sitelib.t(lang, "develop.stop"))
        assert (
            f'<button type="button" id="run-stop" hidden>{stop}</button>'
            in text
        )
        assert '<p id="run-clock" class="note" hidden></p>' in text
        assert (given["csv-max"], given["code-max"]) == (
            str(rules.CSV_MAX),
            str(rules.CODE_MAX),
        )
        # Every sentence the script can say came with the page, in the page's language.
        for key, names in sitelib.RUN_STATES.items():
            assert given[key] and all(
                "{" + name + "}" in given[key] for name in names
            ), (rel, key)
            said = sitelib.t(
                lang, f"run.{key}", **{name: "{" + name + "}" for name in names}
            )
            assert html.unescape(given[key]) == said, (rel, key)
        for key in sitelib.EDITOR_STATES:
            assert html.unescape(given[f"editor-{key}"]) == sitelib.t(
                lang, f"develop.{key}"
            ), (rel, key)
        # The editor, the example it starts from, and the folded text on what a model has to do.
        assert (
            '<textarea id="editor"' in text
            and '<button type="button" id="run-go" aria-describedby="run-go-hint">'
            in text
        )
        example = examples[lang]
        assert sitelib.code_block(example, "example-code") in text, rel
        how = text.split('<details class="how">')[1].split("</details>")[0]
        assert (
            sitelib.esc(sitelib.STRINGS[lang]["develop.how"]) in how
            and '<pre id="example-code"' in how
        )
        for word in (
            "train(x, y)",
            "predict(x)",
            sitelib.X_DTYPE,
            sitelib.Y_DTYPE,
            "import torch",
            "numpy",
        ):
            assert f"<code>{word}</code>" in how, (rel, word)
        assert sitelib.esc(sitelib.STRINGS[lang]["develop.how.speed"]) in how, (
            rel
        )
        # The written file is checked by the check page's script, against the same contract.
        check = dict(
            re.findall(
                r'data-([a-z]+)="([^"]*)"',
                text.split('<div id="check" ')[1].split(">")[0],
            )
        )
        assert (check["rows"], check["column"], check["classes"]) == (
            str(contract.rows),
            "class",
            "2",
        ), rel
        assert (
            '<input id="csv" type="file" hidden>' in text
            and '<div id="result"' in text
        )
        # Going on leads to the submit page, hidden until a run made a file worth taking along.
        assert (
            f'<p id="next" hidden><a class="button" id="next-go" href="{go}">'
            in text
        ), rel


def test_with_pyodide_the_submit_page_takes_over_and_runs_nothing_itself(
    running: Any,
) -> None:
    out, _ = running
    for rel, lang in zip(FORM_PAGES, ("en", "de"), strict=True):
        text = (out / rel).read_text(encoding="utf-8")
        (block,) = re.findall(r'<div id="handover" hidden ([^>]*)></div>', text)
        given = dict(re.findall(r'data-([a-z-]+)="([^"]*)"', block))
        assert (given["slug"], given["model"], given["csv"]) == (
            "geomforms1",
            "model.py",
            "submission.csv",
        )
        assert html.unescape(given["note"]) == sitelib.t(
            lang, "handover.note", files="{files}"
        )
        assert (
            html.unescape(given["drop"])
            == sitelib.STRINGS[lang]["handover.drop"]
        )
        assert 'id="run' not in text and "runner.js" not in text
        # The fields the script fills are the ones the form sends.
        for name in ("code", "environment"):
            assert f'<input id="{name}" name="{name}"' in text, (rel, name)
        assert '<input id="csv" name="submission"' in text, rel


def test_with_pyodide_the_competition_page_has_three_panels_and_the_landing_page_a_third_link(
    running: Any,
) -> None:
    """Data, develop, submit: in this order, the develop panel with the way into the empty
    editor, to a file of one's own and to the example."""
    out, _ = running
    for rel, lang, comp in (
        ("geomforms1/index.html", "de", "/geomforms1/"),
        ("geomforms1/en/index.html", "en", "/geomforms1/en/"),
    ):
        text = (out / rel).read_text(encoding="utf-8")
        block = text.split('<div class="options">')[1].split("<h2 id=")[0]
        assert re.findall(r'<section id="([a-z]+)">', block) == [
            "data",
            "develop",
            "submit",
        ], rel
        panel = block.split('<section id="develop">')[1].split("</section>")[0]
        assert (
            f'<a class="button" href="{comp}develop/">{sitelib.STRINGS[lang]["option.develop.go"]}</a>'
            in panel
        )
        assert (
            f'<a href="{comp}develop/#file">{sitelib.STRINGS[lang]["option.develop.file"]}</a>'
            in panel
        )
        assert (
            f'<a href="{comp}develop/#example">{sitelib.STRINGS[lang]["option.develop.example"]}</a>'
            in panel
        )
        assert (
            sitelib.esc(sitelib.STRINGS[lang]["option.develop.text"]) in panel
        ), rel
        home = (
            out / ("index.html" if lang == "de" else "en/index.html")
        ).read_text(encoding="utf-8")
        # On the landing page the way to develop is a button, like the way to hand in.
        assert (
            f'<a class="button" href="{comp}develop/">{sitelib.STRINGS[lang]["option.develop"]}</a>'
            in home
        ), rel


def test_the_develop_page_says_how_a_model_is_run_and_scored(
    running: Any,
) -> None:
    """The second fold: the lines a model is run with, the command that does the same at home,
    the comparison a submission is scored by and its command, and the way to the whole
    harness. Between what a model has to do and the editor."""
    out, _ = running
    competition = build_module.load_competition("geomforms1").COMPETITION
    run = sitelib.run_script(competition)
    score = sitelib.score_script(competition)
    rows = competition.contract.rows
    for rel, lang in zip(DEVELOP_PAGES, ("de", "en"), strict=True):
        text = (out / rel).read_text(encoding="utf-8")
        fold = text.split('<details class="how" id="evaluated">')[1].split(
            "</details>"
        )[0]
        said = sitelib.STRINGS[lang]
        assert f"<summary>{sitelib.esc(said['develop.eval'])}</summary>" in fold
        assert sitelib.code_block(run, "run-script") in fold, rel
        assert sitelib.code_block(score, "score-script") in fold
        assert (
            '<pre tabindex="0"><code>uv run --with numpy --with torch==2.13.0 run.py</code></pre>'
            in fold
        )
        assert (
            '<pre tabindex="0"><code>uv run --with polars score.py</code></pre>'
            in fold
        )
        assert '<a href="/assets/harness.py">harness.py</a>' in fold
        counted = sitelib.t(
            lang, "develop.eval.accuracy", shown=rows // 2, all=rows
        )
        assert sitelib.esc(counted) in fold, rel
        assert sitelib.esc(said["develop.eval.differs"]) in fold, rel
        assert (
            text.index('id="example-code"')
            < text.index('id="evaluated"')
            < text.index('id="develop"')
        ), rel


def test_the_about_page_names_the_versions_that_are_pinned(
    running: Any,
) -> None:
    """What runs in the browser, by name and version: all of it from tools/pyodide_files.py and
    the lock file of the distribution that is shipped, none of it typed into a sentence. And
    every page leads there from its footer."""
    import pyodide_files

    out, distribution = running
    numpy = pyodide_files.versions(distribution)["numpy"]
    for rel, lang in (
        ("ueber/index.html", "de"),
        ("en/about/index.html", "en"),
    ):
        text = (out / rel).read_text(encoding="utf-8")
        said = sitelib.STRINGS[lang]
        for sentence in (
            sitelib.t(
                lang,
                "about.browser.pyodide",
                pyodide=pyodide_files.VERSION,
                python=pyodide_files.PYTHON,
                mb=pyodide_files.DOWNLOAD_MB,
            ),
            sitelib.t(lang, "about.not.time"),
            said["about.server.score"],
            said["about.server.draw"],
        ):
            assert sitelib.esc(sentence) in text, (rel, sentence)
        missing = sitelib.esc(said["about.not.torch"]).format(
            cuda="<code>torch.cuda</code>",
            compile="<code>torch.compile</code>",
            func="<code>torch.func</code>",
        )
        assert missing in text, rel
        assert (
            sitelib.esc(said["about.browser.numpy"]).format(
                numpy="<code>numpy</code>", version=numpy
            )
            in text
        ), rel
        assert f"PyTorch {pyodide_files.TORCH_VERSION}" in text, rel
        assert sitelib.TORCH_SOURCE in text, rel
    for rel in files(out):
        if rel.endswith(".html"):
            page = (out / rel).read_text(encoding="utf-8")
            lang = build_module.HTML_LANG.search(page).group(1)  # type: ignore[union-attr]  # ty: ignore[missing-union-attribute]  # every built page names its language
            assert (
                f'<a href="{sitelib.about_path(lang)}">{sitelib.STRINGS[lang]["nav.about"]}</a>'
                in page
            ), rel


def test_the_about_page_says_nothing_about_what_the_site_does_not_have(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """Without the switch for code in the browser the page names no Pyodide and no torch, and
    without the form no server that takes one: a sentence about something that is not there
    would be the first thing to be wrong."""
    from dataclasses import replace

    out = tmp_path / "plain"
    build_module.build(out, staging_site, **sources)
    bare = tmp_path / "bare"
    build_module.build(bare, replace(staging_site, submit=False), **sources)
    for lang, rel in (
        ("de", "ueber/index.html"),
        ("en", "en/about/index.html"),
    ):
        said = sitelib.STRINGS[lang]
        plain = (out / rel).read_text(encoding="utf-8")
        assert "Pyodide" not in plain and "PyTorch" not in plain, rel
        assert sitelib.esc(said["about.not"]) not in plain, rel
        assert sitelib.esc(said["about.browser.check"]) in plain, rel
        assert sitelib.esc(said["about.server.store"]) in plain, rel
        without_form = (bare / rel).read_text(encoding="utf-8")
        assert sitelib.esc(said["about.server"]) not in without_form, rel
        assert sitelib.esc(said["about.way.submit"]) not in without_form, rel


def test_every_panel_has_its_button_right_under_its_heading(
    running: Any,
) -> None:
    """Heading, then the button that leads on, then the words: the same order in each of the
    three panels, so that the buttons stand in one row where the panels stand side by side."""
    out, _ = running
    for rel, comp in (
        ("geomforms1/index.html", "/geomforms1/"),
        ("geomforms1/en/index.html", "/geomforms1/en/"),
    ):
        text = (out / rel).read_text(encoding="utf-8")
        block = text.split('<div class="options">')[1].split("<h2 id=")[0]
        first = re.findall(
            r'<section id="([a-z]+)">\n<h2>[^<]*</h2>\n<p><a class="button" href="([^"]*)">',
            block,
        )
        assert first == [
            ("data", f"{comp}data/"),
            ("develop", f"{comp}develop/"),
            ("submit", f"{comp}submit/"),
        ], rel
        assert block.count('class="button"') == 3, rel


def test_without_pyodide_nothing_points_at_a_page_to_develop_on(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    for rel in files(out):
        if rel.endswith(".html"):
            text = (out / rel).read_text(encoding="utf-8")
            assert "develop" not in text and "handover" not in text, rel


def test_gate_a_distribution_that_is_not_the_pinned_one(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pyodide would run on our page. A directory in which one file is something else stops
    the build, and the tree that was there stays."""
    from dataclasses import replace

    distribution = fake_distribution(tmp_path / "pyodide", monkeypatch)
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    before = digest(out)
    (distribution / "pyodide.mjs").write_bytes(b"alert(1)")
    with pytest.raises(SystemExit, match="pyodide.mjs: not the pinned content"):
        build_module.build(
            out,
            replace(staging_site, pyodide=True),
            **sources,
            pyodide=distribution,
        )
    with pytest.raises(SystemExit, match="is not the pinned distribution"):
        build_module.build(
            out,
            replace(staging_site, pyodide=True),
            **sources,
            pyodide=tmp_path / "nowhere",
        )
    assert digest(out) == before


def test_with_pyodide_every_licence_ships_and_the_about_page_links_it(
    running: Any,
) -> None:
    """What the page "Develop" loads is other people's free software, and its licences ask for
    their texts to go with it (§48): one file next to the distribution, with the MPL-2.0 of
    Pyodide, the licence of CPython and every licence file of every wheel; the page "Über" links
    it in each language."""
    import pyodide_files

    out, distribution = running
    text = (out / "pyodide" / pyodide_files.LICENSES).read_text(
        encoding="utf-8"
    )
    assert text == pyodide_files.licences(distribution)
    assert "Mozilla Public License Version 2.0" in text
    assert "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2" in text
    for name in (*pyodide_files.PACKAGES, "torch"):
        assert f"the licence of {name}\n" in text, name
    link = f'<a href="/pyodide/{pyodide_files.LICENSES}">'
    for about in ("ueber/index.html", "en/about/index.html"):
        assert link in (out / about).read_text(encoding="utf-8"), about


@pytest.mark.skipif(
    not __import__("pyodide_files").installed(),
    reason="needs the pinned Pyodide in vendor/pyodide/",
)
def test_the_licence_file_holds_every_licence_file_of_the_real_wheels() -> None:
    """Over the real distribution: each of the licence files the wheels bring, PyTorch's about a
    hundred among them, is in the file, under its own name."""
    import pyodide_files

    text = pyodide_files.licences()
    names = [
        name
        for name, _, _ in pyodide_files.wheels(pyodide_files.VENDOR).values()
    ]
    counted = 0
    for name in [*names, pyodide_files.TORCH]:
        _, _, licence, texts = pyodide_files.wheel_licences(
            pyodide_files.VENDOR / name
        )
        assert texts and f"Licence: {licence}\nFile: {name}\n" in text, name
        for file, _ in texts:
            assert f"---- {file} ----" in text, (name, file)
        counted += len(texts)
    assert counted > 100


# ------------------------------------------------- the data page and the previews (§32)


def decoded(png: bytes) -> tuple[int, int, bytes]:
    """Width, height and the pixels (grey, alpha) of a PNG as sitelib.grey_png() writes it."""
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    chunks = {}
    at = 8
    while at < len(png):
        (length,) = struct.unpack(">I", png[at : at + 4])
        kind, data = png[at + 4 : at + 8], png[at + 8 : at + 8 + length]
        (crc,) = struct.unpack(">I", png[at + 8 + length : at + 12 + length])
        assert crc == zlib.crc32(kind + data), kind
        chunks[kind] = data
        at += 12 + length
    assert list(chunks) == [b"IHDR", b"IDAT", b"IEND"]
    width, height, depth, colour, *rest = struct.unpack(
        ">IIBBBBB", chunks[b"IHDR"]
    )
    assert (depth, colour, rest) == (8, 4, [0, 0, 0])
    raw = zlib.decompress(chunks[b"IDAT"])
    line = 2 * width + 1
    assert len(raw) == height * line
    assert all(raw[row * line] == 0 for row in range(height))
    return (
        width,
        height,
        b"".join(
            raw[row * line + 1 : (row + 1) * line] for row in range(height)
        ),
    )


def test_a_preview_sheet_shows_the_pictures_in_order_with_gaps_between() -> (
    None
):
    """Row by row, each picture where its number puts it, opaque; between them and where there
    are fewer pictures than places the sheet is transparent. The size never depends on how many
    pictures there are: the page names it without looking."""
    rng = random.Random(7)
    picture = (5, 4)  # height, width
    pictures = [bytes(rng.randrange(256) for _ in range(20)) for _ in range(8)]
    width, height, pixels = decoded(sitelib.preview_sheet(pictures, picture))
    columns, rows, gap = (
        sitelib.PREVIEW_COLUMNS,
        sitelib.PREVIEW_ROWS,
        sitelib.PREVIEW_GAP,
    )
    assert (width, height) == sitelib.preview_size(picture)
    assert (width, height) == (
        columns * 4 + (columns - 1) * gap,
        rows * 5 + (rows - 1) * gap,
    )

    def at(x: int, y: int) -> tuple[int, int]:
        return pixels[2 * (y * width + x)], pixels[2 * (y * width + x) + 1]

    for place in range(columns * rows):
        left = (place % columns) * (4 + gap)
        top = (place // columns) * (5 + gap)
        for row in range(5):
            for column in range(4):
                want = (
                    (pictures[place][row * 4 + column], 255)
                    if place < len(pictures)
                    else (0, 0)
                )
                assert at(left + column, top + row) == want, place
    assert at(4, 0) == (0, 0) and at(0, 5) == (0, 0)
    # More pictures than places: the first ones, and the same size.
    many = [bytes([n] * 20) for n in range(columns * rows + 3)]
    assert decoded(sitelib.preview_sheet(many, picture))[:2] == (width, height)
    with pytest.raises(ValueError, match="19 bytes"):
        sitelib.preview_sheet([b"\0" * 19], picture)
    with pytest.raises(ValueError, match="7 bytes"):
        sitelib.grey_png(2, 2, b"\0" * 7)


def test_the_previews_are_the_first_training_pictures_of_each_class(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    ids: list[int],
) -> None:
    """One sheet per class, from the published file, in its order. Only training pictures: a
    test picture next to a class would be an answer."""
    rng = np.random.default_rng(3)
    x_train = rng.integers(0, 256, (7, 32, 32), dtype=np.uint8)
    y_train = np.array([1, 0, 0, 1, 1, 0, 1], np.uint8)
    x_test = rng.integers(0, 256, (len(ids), 32, 32), dtype=np.uint8)
    pictures = tmp_path / "geomforms1.npz"
    np.savez_compressed(
        pictures, x_train=x_train, y_train=y_train, x_test=x_test
    )
    out = tmp_path / "dist"
    build_module.build(
        out, staging_site, **{**sources, "training": {"geomforms1": pictures}}
    )
    for cls, src in enumerate(PREVIEWS):
        width, height, pixels = decoded((out / src.lstrip("/")).read_bytes())
        assert (width, height) == sitelib.preview_size((32, 32))
        mine = x_train[y_train == cls]
        step = 32 + sitelib.PREVIEW_GAP
        for place, picture in enumerate(mine):
            left = (place % sitelib.PREVIEW_COLUMNS) * step
            top = (place // sitelib.PREVIEW_COLUMNS) * step
            for row in (0, 13, 31):
                start = 2 * ((top + row) * width + left)
                line = pixels[start : start + 64]
                assert line[0::2] == picture[row].tobytes(), (cls, place, row)
                assert line[1::2] == b"\xff" * 32
        # No place shows anything else: after the class's pictures the sheet is empty.
        assert sum(pixels[1::2]) == 255 * 32 * 32 * len(mine), cls


def test_the_data_page_has_the_preview_the_format_and_a_browser_that_waits(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    small_data: Path,
) -> None:
    """Preview, files, the competition's own words about the file, and the browser: hidden
    until its script shows it, with every address, name and sentence it needs. Nothing on the
    page loads the pictures before somebody asks."""
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    ev = build_module.load_competition("geomforms1")
    competition = ev.COMPETITION
    assert competition.picture is not None
    assert competition.class_names is not None
    width, height = sitelib.preview_size(competition.picture)
    megabytes = small_data.stat().st_size / 1e6
    for rel, lang, comp in zip(
        DATA_PAGES,
        ("de", "en"),
        ("/geomforms1/", "/geomforms1/en/"),
        strict=True,
    ):
        text = (out / rel).read_text(encoding="utf-8")
        said = sitelib.STRINGS[lang]
        assert (
            f'<li><a href="{comp}">geomforms1</a></li><li><a href="{comp}data/" aria-current="page">'
            f"{said['data.crumb']}</a></li>"
        ) in text
        zoom = sitelib.PREVIEW_ZOOM
        for cls, src in enumerate(PREVIEWS):
            name = competition.class_names[lang][cls]
            caption = sitelib.t(lang, "option.data.class", cls=cls, name=name)
            assert (
                f'<img src="{src}" width="{zoom * width}" height="{zoom * height}" alt="'
                in text
            ), rel
            assert f"<figcaption>{sitelib.esc(caption)}</figcaption>" in text
        size = sitelib.t(
            lang, "data.files.size", mb=sitelib.fmt_number(lang, megabytes, 1)
        )
        # The address is the file's own; the name it is saved under carries the run (§40.5).
        assert (
            f'<a itemprop="contentUrl" href="/geomforms1/data/geomforms1.npz" download="geomforms1-run1.npz">'
            f"{sitelib.esc(sitelib.t(lang, 'option.data.training', name='geomforms1-run1.npz'))}</a>, {size}"
            in text
        ), rel
        assert '<h2 id="format">' in text
        assert 'data = np.load("geomforms1-run1.npz")' in text
        assert (
            "(6, 32, 32), uint8" in text
            and f"({ev.CONTRACT.rows}, 32, 32)" in text
        )
        (block,) = re.findall(
            r'<div id="browse" class="browse" hidden ([^>]*)>', text
        )
        given = {
            key: html.unescape(value)
            for key, value in re.findall(r'data-([a-z-]+)="([^"]*)"', block)
        }
        assert given["url"] == "/geomforms1/data/geomforms1.npz"
        assert (given["x-train"], given["y-train"], given["x-test"]) == (
            ev.DATA_ARRAYS
        )
        assert json.loads(given["names"]) == list(competition.class_names[lang])
        assert int(given["page"]) == sitelib.BROWSE_PAGE
        for key in ("unpacking", "failed", "unsupported", "broken", "none"):
            assert given[key] == said[f"data.browse.{key}"], (rel, key)
        assert given["loading"] == sitelib.t(
            lang, "data.browse.loading", mb="{mb}"
        )
        assert '<div id="browse-tools" hidden>' in text
        assert sitelib.esc(sitelib.t(lang, "data.browse.train", n=6)) in text
        assert (
            sitelib.esc(sitelib.t(lang, "data.browse.test", n=ev.CONTRACT.rows))
            in text
        )
        for cls in range(ev.CONTRACT.classes):
            assert f'<option value="{cls}">' in text
        assert (
            f"<noscript><p>{sitelib.esc(said['data.browse.noscript'])}</p></noscript>"
            in text
        )
        # Without Pyodide the page says nothing about a page to develop on.
        assert "float32" not in text, rel


def test_the_landing_page_names_who_leads_next_to_the_leaderboard(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """First place by name, then the way to the board, at the end of the row. The name is what a
    stranger typed: it is escaped, and braces in it are no placeholders."""
    ev = build_module.load_competition("geomforms1")
    hostile = "<img src=x onerror=alert(1)>&\"'{team}{0}"
    for lang, comp in (("de", "/geomforms1/"), ("en", "/geomforms1/en/")):
        board = f'<a href="{comp}#board">{sitelib.STRINGS[lang]["board.heading"]}</a>'
        plain = build_module.landing(staging_site, lang, [ev.COMPETITION])
        assert f'<span class="lead">{board}</span>' in plain
        named = build_module.landing(
            staging_site, lang, [ev.COMPETITION], {"geomforms1": hostile}
        )
        lead = sitelib.esc(sitelib.STRINGS[lang]["home.leader"]).format(
            team=f"<strong>{sitelib.esc(hostile)}</strong>"
        )
        assert f'<span class="lead">{lead} · {board}</span>' in named
        assert "<img" not in named and "onerror=alert(1)>" not in named
    # The build names the leader of what it scored itself: here the perfect file.
    out = tmp_path / "dist"
    results = build_module.build(out, staging_site, **sources)
    assert ev.leader(results["geomforms1"]) == "ada"
    for rel in ("index.html", "en/index.html"):
        assert "<strong>ada</strong>" in (out / rel).read_text(encoding="utf-8")
    assert ev.leader([]) is None
    assert build_module.home_names() == ["index.html", "en/index.html"]


def test_gate_pictures_of_another_size_than_the_competition_names(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    ids: list[int],
) -> None:
    """The pages say 32 x 32 and the preview is cut to it. A file of other pictures stops the
    build, and the scorer, which asks the same gate."""
    odd = tmp_path / "geomforms1.npz"
    np.savez_compressed(
        odd,
        x_train=np.zeros((2, 16, 16), np.uint8),
        y_train=np.array([0, 1], np.uint8),
        x_test=np.zeros((len(ids), 16, 16), np.uint8),
    )
    with pytest.raises(SystemExit, match=r"pictures of \[\(16, 16\)\]"):
        build_module.build(
            tmp_path / "dist",
            staging_site,
            **{**sources, "training": {"geomforms1": odd}},
        )


def test_the_published_file_is_what_the_data_page_says_it_is() -> None:
    """The sentences of the data page about the file that is shipped: three arrays of uint8,
    pictures of 32 x 32, labels 0 and 1, and both classes equally often."""
    ev = build_module.load_competition("geomforms1")
    assert ev.COMPETITION.training is not None
    with np.load(ev.HERE / ev.COMPETITION.training) as archive:
        x_train, y_train, x_test = (archive[name] for name in ev.DATA_ARRAYS)
    assert {x_train.dtype, y_train.dtype, x_test.dtype} == {np.dtype("uint8")}
    assert x_train.shape[1:] == x_test.shape[1:] == ev.COMPETITION.picture
    assert y_train.shape == (len(x_train),) and len(x_test) == ev.CONTRACT.rows
    counts = np.bincount(y_train)
    assert len(counts) == ev.CONTRACT.classes and len(set(counts)) == 1
    for text in ev.DATA_TEXT.values():
        assert "<code>uint8</code>" in text and "32" in text


# ------------------------------------------- the sharing card and security.txt (§39)


def test_every_page_has_a_card_that_says_what_it_shows(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """Open Graph on every page: the page's own address, title and description, the card at
    its real size, and what the card shows in the page's language. A page of a competition
    names the competition's own card in its language, every other page the site's (§44)."""
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    png = (out / "assets" / "og-card.png").read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", png[16:24]) == brand.CARD == (1200, 630)
    for rel in files(out):
        if not rel.endswith(".html"):
            continue
        text = (out / rel).read_text(encoding="utf-8")
        lang = build_module.HTML_LANG.search(text).group(1)  # type: ignore[union-attr]  # ty: ignore[missing-union-attribute]  # every built page names its language
        tags = {
            key or name: html.unescape(value)
            for key, name, value in build_module.OPEN_GRAPH.findall(text)
        }
        found = re.search(r"<title>([^<]*)</title>", text)
        assert found, rel
        title = html.unescape(found.group(1))
        assert tags["og:title"] == title, rel
        assert tags["og:locale"] == sitelib.OG_LOCALES[lang], rel
        if rel.startswith("geomforms1/"):
            assert tags["og:image"] == staging_site.origin + sitelib.card_path(
                "geomforms1", lang
            ), rel
            assert tags["og:image:alt"] == sitelib.t(
                lang,
                "og.alt.competition",
                title=build_module.load_competition(
                    "geomforms1"
                ).COMPETITION.title[lang],
            ), rel
        else:
            assert (
                tags["og:image"] == staging_site.origin + sitelib.CARD_PATH
            ), rel
            assert tags["og:image:alt"] == sitelib.STRINGS[lang]["og.alt"], rel
        assert tags["twitter:card"] == "summary_large_image", rel
        assert tags["og:url"].startswith(staging_site.origin + "/"), rel


def test_gate_a_card_of_another_size_than_the_pages_say(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A card that is not the size the pages declare stops the build: a crawler would show a
    cropped picture or the small one, and nobody here would see it."""
    real = brand.card
    monkeypatch.setattr(
        brand,
        "card",
        lambda *drawn: (
            real(*drawn)[:16] + struct.pack(">II", 600, 315) + real(*drawn)[24:]
        ),
    )
    with pytest.raises(SystemExit, match="the built card is \\(600, 315\\)"):
        build_module.build(tmp_path / "dist", staging_site, **sources)


def test_the_card_shows_pictures_of_both_classes_in_turn(
    ev: Any, tmp_path: Path
) -> None:
    """The first training pictures, the classes taking turns, and only as many as there are."""
    rng = np.random.default_rng(1)
    x = rng.integers(0, 256, (7, 32, 32), dtype=np.uint8)
    y = np.array([1, 0, 0, 1, 1, 0, 1], np.uint8)
    path = tmp_path / "pictures.npz"
    np.savez_compressed(path, x_train=x, y_train=y, x_test=x[:1])
    chosen = ev.card_pictures(path)
    order = [1, 0, 2, 3, 5, 4, 6]  # 0, 1, 0, 1, 0, 1, then the last 1
    assert chosen == [x[i].tobytes() for i in order]
    with pytest.raises(ValueError, match="1023 bytes"):
        brand.card([b"\0" * 1023], (32, 32))
    assert struct.unpack(">II", brand.card([], (32, 32))[16:24]) == brand.CARD


def test_security_txt_names_the_imprint_and_does_not_run_out_unnoticed(
    tmp_path: Path, staging_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """RFC 9116: a contact and an expiry are required. The contact is the imprint, where the
    address stands. This test fails two months before the expiry, so that it is renewed."""
    import datetime as dt

    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    text = (out / ".well-known" / "security.txt").read_text(encoding="utf-8")
    fields = dict(line.split(": ", 1) for line in text.splitlines())
    assert fields == {
        "Contact": "https://compete.example/impressum/",
        "Expires": sitelib.SECURITY_EXPIRES,
        "Preferred-Languages": "de, en",
        "Canonical": "https://compete.example/.well-known/security.txt",
    }
    expires = dt.datetime.fromisoformat(sitelib.SECURITY_EXPIRES)
    now = dt.datetime.now(dt.UTC)
    assert expires - now > dt.timedelta(days=60), (
        "security.txt runs out soon: move SECURITY_EXPIRES in tools/sitelib.py"
    )
    assert expires - now < dt.timedelta(days=366)


# ------------------------------------------------- the Dataset (DEVELOPMENT_PLAN.md §41)


class Microdata(HTMLParser):
    """The microdata items of a page, as nested dictionaries: what a crawler reads from
    itemscope, itemtype and itemprop. A property's value is the content of a meta element, the
    href of a link or anchor, the item it opens, or else its text."""

    VOID = {"meta", "link", "img", "br", "hr", "input"}

    def __init__(self) -> None:
        super().__init__()
        self.items: list[dict] = []
        self.stack: list[tuple[str, dict | None, str | None, list[str]]] = []

    def owner(self) -> dict | None:
        for _, item, _, _ in reversed(self.stack):
            if item is not None:
                return item
        return None

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        a = {name: value or "" for name, value in attrs}
        prop = a.get("itemprop")
        item = None
        if "itemscope" in a:
            item = {"@type": a.get("itemtype", "")}
            if prop is None:
                self.items.append(item)
        if prop is not None:
            outer = self.owner()
            assert outer is not None, f"itemprop {prop} outside an item"
            if item is not None:
                outer.setdefault(prop, []).append(item)
            elif tag == "meta":
                outer.setdefault(prop, []).append(a.get("content", ""))
            elif tag in ("a", "link"):
                outer.setdefault(prop, []).append(a.get("href", ""))
        if tag not in self.VOID:
            text_prop = (
                prop
                if prop is not None and item is None and tag not in ("a",)
                else None
            )
            self.stack.append((tag, item, text_prop, []))

    def handle_data(self, data: str) -> None:
        for _, _, _, texts in self.stack:
            texts.append(data)

    def handle_endtag(self, tag: str) -> None:
        while self.stack:
            name, _, text_prop, texts = self.stack.pop()
            if text_prop is not None:
                outer = self.owner()
                assert outer is not None
                outer.setdefault(text_prop, []).append("".join(texts).strip())
            if name == tag:
                break


def microdata(text: str) -> list[dict]:
    reader = Microdata()
    reader.feed(text)
    reader.close()
    return reader.items


def test_the_data_page_describes_the_pictures_as_a_dataset(
    tmp_path: Path,
    staging_site: Site,
    sources: dict[str, dict[str, Path]],
) -> None:
    """Google Dataset Search reads the data page: name, a description of 50 characters and
    more, the page, the run as version, the file as its distribution, the licence and who
    grants it. In microdata, without a script, and the licence visible too."""
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    competition = build_module.load_competition("geomforms1").COMPETITION
    granted = competition.data_license
    assert granted is not None
    assert granted.url == "https://creativecommons.org/licenses/by/4.0/"
    for rel, lang, address in zip(
        DATA_PAGES,
        ("de", "en"),
        ("/geomforms1/data/", "/geomforms1/en/data/"),
        strict=True,
    ):
        text = (out / rel).read_text(encoding="utf-8")
        (dataset,) = microdata(text)
        assert dataset["@type"] == "https://schema.org/Dataset"
        assert dataset["name"] == [f"{competition.title[lang]} (geomforms1)"]
        (described,) = dataset["description"]
        assert 50 <= len(described) <= 5000 and "geomforms1" not in described
        assert dataset["url"] == [address]
        assert dataset["version"] == ["1"] and "dateModified" not in dataset
        assert dataset["isAccessibleForFree"] == ["true"]
        (download,) = dataset["distribution"]
        assert download == {
            "@type": "https://schema.org/DataDownload",
            "contentUrl": ["/geomforms1/data/geomforms1.npz"],
            "encodingFormat": ["application/zip"],
        }
        assert dataset["license"] == [granted.url]
        assert dataset["creator"] == [
            {"@type": "https://schema.org/Person", "name": [granted.holder]}
        ]
        # Visible: the licence by its name, as a link, and the holder.
        assert f'href="{granted.url}">{granted.name}</a>' in text
        said = sitelib.STRINGS[lang]["data.license"].split("{license}")[0]
        assert sitelib.esc(said) in text, rel
        assert "ld+json" not in text
    # Only the data pages describe a dataset.
    for page in out.rglob("*.html"):
        rel = page.relative_to(out).as_posix()
        if rel not in DATA_PAGES:
            assert "itemscope" not in page.read_text(encoding="utf-8"), rel


def test_a_later_run_is_a_new_version_and_no_licence_is_no_claim() -> None:
    competition = build_module.load_competition("geomforms1").COMPETITION
    since = "2026-11-19T23:41:00+00:00"
    opening, closing = sitelib.dataset_markup(
        competition, "de", sitelib.Run(2, since), 16384, "/geomforms1/data/"
    )
    (dataset,) = microdata(opening + closing)
    assert dataset["version"] == ["2"] and dataset["dateModified"] == [since]
    assert "Durchlauf 2" in dataset["description"][0]
    from dataclasses import replace

    unlicensed = replace(competition, data_license=None)
    opening, closing = sitelib.dataset_markup(
        unlicensed, "en", sitelib.Run(), 16384, "/geomforms1/en/data/"
    )
    (dataset,) = microdata(opening + closing)
    assert "license" not in dataset and "creator" not in dataset
    assert closing == "</div>"

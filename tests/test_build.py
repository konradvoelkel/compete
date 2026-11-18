"""tools/build.py: what ships, and the gates between a build and a deploy.

Every gate is exercised once in the direction in which it has to fail.
"""

from __future__ import annotations

import hashlib
import html
import re

import build as build_module
import numpy as np
import pytest
import sitelib
from conftest import SAMPLE, fake_distribution, write_csv

EXPECTED_FILES = [
    "assets/apple-touch-icon.png",
    "assets/check.js",
    "assets/favicon.svg",
    "assets/style.css",
    "datenschutz/index.html",
    "en/index.html",
    "favicon.ico",
    "geomforms1/check/index.html",
    "geomforms1/data/geomforms1.npz",
    "geomforms1/data/sample_submission.csv",
    "geomforms1/en/check/index.html",
    "geomforms1/en/index.html",
    "geomforms1/en/submit/index.html",
    "geomforms1/index.html",
    "geomforms1/leaderboard.json",
    "geomforms1/submit/index.html",
    "impressum/index.html",
    "index.html",
    "nutzungsbedingungen/index.html",
    "robots.txt",
    "tools/validate.js",
]

# The only pages allowed to load script, and the only files they may load
# (DEVELOPMENT_PLAN.md §18.2): the check pages, and since 2026-11-17 the submit pages, which
# check the chosen file with the same two files before anything is sent (§19.12). Everything
# else on the site stays script-free.
SCRIPTED_PAGES = (
    "geomforms1/check/index.html",
    "geomforms1/en/check/index.html",
    "geomforms1/en/submit/index.html",
    "geomforms1/submit/index.html",
)
ALLOWED_SCRIPTS = {"/tools/validate.js", "/assets/check.js"}

# The only pages that carry a form, and the one place it may post to (DEVELOPMENT_PLAN.md §19):
# the role's CSP allows form-action only there.
FORM_PAGES = ("geomforms1/en/submit/index.html", "geomforms1/submit/index.html")
FORM_ACTION = "/api/geomforms1/submit"
# What exists only together with the form: its two pages and the terms of use.
WITH_THE_FORM = (*FORM_PAGES, "nutzungsbedingungen/index.html")


def files(tree) -> list[str]:
    return sorted(p.relative_to(tree).as_posix() for p in tree.rglob("*") if p.is_file())


def digest(tree) -> dict[str, str]:
    return {rel: hashlib.sha256((tree / rel).read_bytes()).hexdigest() for rel in files(tree)}


@pytest.fixture
def sources(tmp_path, truth_file, labels, small_data):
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


def test_the_tree_is_exactly_the_allowlist(tmp_path, staging_site, sources):
    out = tmp_path / "dist"
    results = build_module.build(out, staging_site, **sources)
    assert files(out) == EXPECTED_FILES
    assert [(r.participant, r.rank) for r in results["geomforms1"]] == [("ada", 1), ("baseline", 2), ("broken", None)]
    german = (out / "geomforms1" / "index.html").read_text(encoding="utf-8")
    english = (out / "geomforms1" / "en" / "index.html").read_text(encoding="utf-8")
    assert "ada" in german and "Abgelehnte Abgaben" in german
    assert "ada" in english and "Rejected submissions" in english


def test_without_the_switch_no_form_ships(tmp_path, staging_site, sources):
    """SUBMIT is off unless site.env turns it on. Then the tree has no submit page, no page links
    to one, and the competition page says that submitting is not open -- so a deploy for any
    other reason cannot put a form online that posts to a service that is not there."""
    from dataclasses import replace

    out = tmp_path / "dist"
    build_module.build(out, replace(staging_site, submit=False), **sources)
    assert files(out) == [rel for rel in EXPECTED_FILES if rel not in WITH_THE_FORM]
    for rel in files(out):
        if rel.endswith(".html"):
            text = (out / rel).read_text(encoding="utf-8")
            assert "<form" not in text and "submit/" not in text and "/api/" not in text, rel
            assert "nutzungsbedingungen" not in text, rel
    assert "noch nicht freigeschaltet" in (out / "geomforms1/index.html").read_text(encoding="utf-8")
    assert "not open yet" in (out / "geomforms1/en/index.html").read_text(encoding="utf-8")
    assert "freigeschaltet" not in build_page(tmp_path / "open", staging_site, sources)


def build_page(out, site, sources) -> str:
    build_module.build(out, site, **sources)
    return (out / "geomforms1/index.html").read_text(encoding="utf-8")


def test_no_labels_and_no_submissions_in_the_tree(tmp_path, staging_site, sources, truth_file, labels):
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    truth_bytes = truth_file.read_bytes().strip()
    column = "\n".join(str(x) for x in labels.values()).encode()
    for rel in files(out):
        data = (out / rel).read_bytes()
        assert truth_bytes not in data, rel
        assert column not in data, rel
    assert (out / "geomforms1/data/sample_submission.csv").read_bytes() == SAMPLE.read_bytes()


def test_a_rebuild_is_byte_identical(tmp_path, staging_site, sources):
    build_module.build(tmp_path / "a", staging_site, **sources)
    build_module.build(tmp_path / "b", staging_site, **sources)
    assert digest(tmp_path / "a") == digest(tmp_path / "b")


def test_preview_marks_every_page(tmp_path, staging_site, sources):
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    pages = [rel for rel in files(out) if rel.endswith(".html")]
    assert len(pages) == 11
    for rel in pages:
        text = (out / rel).read_text(encoding="utf-8")
        assert text.count(sitelib.ROBOTS_META) == 1, rel
        assert text.count(sitelib.BANNER_CLASS) == 1, rel
    assert (out / "robots.txt").read_text() == "User-agent: *\nDisallow: /\n"


def test_public_build_carries_no_preview_marker(tmp_path, public_site, sources):
    out = tmp_path / "dist"
    build_module.build(out, public_site, **sources)
    for rel in files(out):
        if rel.endswith(".html"):
            text = (out / rel).read_text(encoding="utf-8")
            assert "noindex" not in text and "staging" not in text, rel
    assert "Disallow" not in (out / "robots.txt").read_text()


def test_pages_load_nothing_but_the_own_stylesheet(tmp_path, staging_site, sources):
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
        assert not re.search(r"<style|\sstyle=|<img|<iframe|\son\w+=", text), rel
        forms = re.findall(r"<form\b[^>]*>", text)
        if rel in FORM_PAGES:
            seen_forms.append(rel)
            assert len(forms) == 1, rel
            assert f'action="{FORM_ACTION}"' in forms[0] and 'method="post"' in forms[0], rel
            assert 'enctype="multipart/form-data"' in forms[0], rel
            assert "formaction" not in text, rel
        else:
            assert forms == [], rel
        if rel in SCRIPTED_PAGES:
            seen_scripted.append(rel)
            bodies = re.findall(r"<script[^>]*>(.*?)</script>", text, re.S)
            assert [body for body in bodies if body.strip()] == [], rel
            assert set(re.findall(r'<script[^>]*\ssrc="([^"]*)"', text)) == ALLOWED_SCRIPTS, rel
        else:
            assert "<script" not in text, rel
        # hreflang and canonical know no relative form. They are the one exception, cut out here
        # and re-read by build.check_languages; the count keeps the cut from passing on nothing.
        links = build_module.HEAD_LINK.findall(text)
        assert [kind for kind, _, _ in links].count("canonical") == 1, rel
        assert all(href.startswith(staging_site.origin + "/") for _, _, href in links), rel
        rest = build_module.HEAD_LINK.sub("", text)
        # The stylesheet, and the three pictures of the mark (img-src 'self'). Nothing else.
        own = ["/assets/style.css", "/favicon.ico", "/assets/favicon.svg", "/assets/apple-touch-icon.png"]
        assert re.findall(r'<link[^>]*href="([^"]*)"', rest) == own, rel
        assert not re.search(r"https?://", rest), rel
    assert sorted(seen_scripted) == sorted(SCRIPTED_PAGES)
    assert sorted(seen_forms) == sorted(FORM_PAGES)
    assert not re.search(r"url\(|@import", (out / "assets/style.css").read_text(encoding="utf-8"))


def test_legal_pages_carry_contact_and_address(tmp_path, staging_site, sources):
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    impressum = (out / "impressum/index.html").read_text(encoding="utf-8")
    assert "mail [at] compete [punkt] example" in impressum
    assert "<br>Musterstr. 1<br>12345 Ort" in impressum
    assert 'lang="de"' in impressum
    assert "Zugriffsprotokolle werden nicht geführt" in (out / "datenschutz/index.html").read_text(encoding="utf-8")


# ------------------------------------------------------------------ the gates


def built(tmp_path, site, sources):
    tree = tmp_path / "tree"
    tree.mkdir()
    written, _ = build_module.assemble(tree, site, **sources)
    return tree, written


def test_gate_passes_on_a_clean_tree(tmp_path, staging_site, sources, truth_file):
    tree, written = built(tmp_path, staging_site, sources)
    build_module.check_tree(tree, staging_site, written, [truth_file])


def test_gate_unfilled_placeholder(tmp_path, staging_site, sources, truth_file):
    tree, written = built(tmp_path, staging_site, sources)
    page = tree / "impressum/index.html"
    page.write_text(page.read_text(encoding="utf-8").replace("Musterstr. 1", "__ANSCHRIFT__"), encoding="utf-8")
    with pytest.raises(SystemExit, match="unfilled placeholder __ANSCHRIFT__"):
        build_module.check_tree(tree, staging_site, written, [truth_file])


def test_gate_page_without_preview_marker(tmp_path, staging_site, sources, truth_file):
    tree, written = built(tmp_path, staging_site, sources)
    page = tree / "index.html"
    page.write_text(page.read_text(encoding="utf-8").replace(sitelib.ROBOTS_META, ""), encoding="utf-8")
    with pytest.raises(SystemExit, match="index.html: preview page without noindex or banner"):
        build_module.check_tree(tree, staging_site, written, [truth_file])


def test_gate_preview_marker_in_a_public_tree(tmp_path, staging_site, public_site, sources, truth_file):
    tree, written = built(tmp_path, staging_site, sources)
    with pytest.raises(SystemExit, match="public page still carries a preview marker"):
        build_module.check_tree(tree, public_site, written, [truth_file])


def test_gate_stray_file(tmp_path, staging_site, sources, truth_file):
    tree, written = built(tmp_path, staging_site, sources)
    (tree / "geomforms1" / "notes.md").write_text("working document")
    with pytest.raises(SystemExit, match="files nobody wrote by name"):
        build_module.check_tree(tree, staging_site, written, [truth_file])


def test_gate_hidden_labels_by_content_and_by_name(tmp_path, staging_site, sources, truth_file):
    tree, written = built(tmp_path, staging_site, sources)
    (tree / "geomforms1" / "data" / "answers.csv").write_bytes(truth_file.read_bytes())
    with pytest.raises(SystemExit, match="answers.csv: contains the content of ground_truth.csv"):
        build_module.check_tree(tree, staging_site, [*written, "geomforms1/data/answers.csv"], [truth_file])
    (tree / "geomforms1" / "data" / "answers.csv").rename(tree / "geomforms1" / "data" / "ground_truth.csv")
    with pytest.raises(SystemExit, match="the hidden labels must not ship"):
        build_module.check_tree(tree, staging_site, [*written, "geomforms1/data/ground_truth.csv"], [])


def test_a_failed_build_leaves_the_previous_tree(tmp_path, staging_site, sources, truth_file):
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    before = digest(out)
    truth_rows = [line.split(",") for line in truth_file.read_text().split()[1:]]
    leaking_sample = write_csv(tmp_path / "sample.csv", truth_rows)
    with pytest.raises(SystemExit, match="one constant"):
        build_module.build(out, staging_site, **sources, samples={"geomforms1": leaking_sample})
    assert digest(out) == before
    assert not list(tmp_path.glob(".build-*"))


def test_build_refuses_a_directory_that_is_not_a_build(tmp_path, staging_site, sources):
    precious = tmp_path / "documents"
    precious.mkdir()
    (precious / "thesis.txt").write_text("do not delete")
    with pytest.raises(SystemExit, match="refusing to replace"):
        build_module.build(precious, staging_site, **sources)
    assert (precious / "thesis.txt").read_text() == "do not delete"


# ------------------------------------------------------------------- site.env


def env_file(tmp_path, **overrides):
    values = {"SITE_ORIGIN": "https://compete.example", "SITE_KONTAKT": "a [at] b", "SITE_ANSCHRIFT": "X 1|Y"}
    values.update(overrides)
    path = tmp_path / "site.env"
    path.write_text("# comment\n" + "".join(f"{k}={v}\n" for k, v in values.items() if v is not None))
    return path


@pytest.mark.parametrize("staging", [None, "1", "", "yes", "false"])
def test_only_an_explicit_zero_is_public(tmp_path, staging):
    assert sitelib.load_site(env_file(tmp_path, STAGING=staging)).staging is True


def test_public_needs_released_legal_texts(tmp_path):
    with pytest.raises(SystemExit, match="RECHTSTEXTE_FREIGEGEBEN"):
        sitelib.load_site(env_file(tmp_path, STAGING="0"))
    site = sitelib.load_site(env_file(tmp_path, STAGING="0", RECHTSTEXTE_FREIGEGEBEN="2026-12-01"))
    assert site.staging is False and site.anschrift == ("X 1", "Y")


@pytest.mark.parametrize("key", ["SITE_ORIGIN", "SITE_KONTAKT", "SITE_ANSCHRIFT"])
def test_site_env_must_be_complete(tmp_path, key):
    with pytest.raises(SystemExit, match=f"{key} is missing"):
        sitelib.load_site(env_file(tmp_path, **{key: None}))


def test_the_repo_site_env_is_a_preview():
    site = sitelib.load_site()
    assert site.staging is True
    assert site.host == "compete.konradvoelkel.com"
    # Switched on by the owner on 2026-11-17, after the service ran on the server. Whoever turns
    # the service off turns this off the same day: without it the form posts into nothing.
    assert site.submit is True


@pytest.mark.parametrize("special", ["check", "submit"])
def test_special_pages_are_only_ever_linked_with_a_trailing_slash(tmp_path, staging_site, sources, special):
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
        to_check += [url for url in links if re.search(rf"(^|/){special}/?$", url.split("#")[0].split("?")[0])]
    assert to_check, f"no page links to a {special} page at all"
    assert [url for url in to_check if not url.endswith("/")] == []


@pytest.mark.parametrize("special", ["check", "submit"])
def test_every_special_page_lies_where_the_role_grants_it(tmp_path, staging_site, sources, special):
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


def test_every_page_carries_the_mark_and_the_tree_carries_its_files(tmp_path, staging_site, sources):
    """The icons a page names are shipped, with the generator's bytes; the mark in the headings is
    drawn inline, so it costs no request and needs no exception in the CSP."""
    import brand

    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    generated = brand.files()
    shipped = {"favicon.ico": "favicon.ico", "assets/favicon.svg": "favicon.svg"}
    shipped["assets/apple-touch-icon.png"] = "apple-touch-icon.png"
    for rel, name in shipped.items():
        assert (out / rel).read_bytes() == generated[name], rel
    for rel in files(out):
        if rel.endswith(".html"):
            text = (out / rel).read_text(encoding="utf-8")
            assert text.count(sitelib.ICON_LINKS) == 1, rel
            assert set(re.findall(r'<link rel="(?:icon|apple-touch-icon)" href="/([^"]*)"', text)) == set(shipped), rel
    for rel in ("index.html", "en/index.html", "geomforms1/index.html", "geomforms1/en/index.html"):
        text = (out / rel).read_text(encoding="utf-8")
        assert text.count('<svg class="mark"') == 1 and 'aria-hidden="true"' in text, rel


def test_gate_brand_files_that_are_not_the_generators(tmp_path, staging_site, sources, monkeypatch):
    import brand

    copy = tmp_path / "brand"
    copy.mkdir()
    for name, content in brand.files().items():
        (copy / name).write_bytes(content)
    (copy / "favicon.svg").write_bytes(b"<svg xmlns='http://www.w3.org/2000/svg'/>")
    monkeypatch.setattr(brand, "OUT", copy)
    build_module.brand_files.cache_clear()
    try:
        with pytest.raises(SystemExit, match="brand files are not the generator's output"):
            build_module.build(tmp_path / "dist", staging_site, **sources)
    finally:
        build_module.brand_files.cache_clear()


def test_the_privacy_text_speaks_of_submitting_exactly_when_the_form_is_built(tmp_path, staging_site, sources):
    """One switch for the form and for the paragraphs about what it stores. With the form: who
    stores what and where, in the numbers of the rules. Without: nothing about a service that is
    not there. The hoster paragraph is the same words in both (RECHTSTEXTE.md § 3)."""
    from dataclasses import replace

    import rules

    def privacy(name: str, site) -> str:
        build_module.build(tmp_path / name, site, **sources)
        return (tmp_path / name / "datenschutz/index.html").read_text(encoding="utf-8")

    with_form, without = privacy("open", staging_site), privacy("closed", replace(staging_site, submit=False))
    for words in ("GitHub, Inc.", "USA", "Teamnamen, den Zeitpunkt und die Größe", "Zahl der Versuche"):
        assert words in with_form and words not in without, words
    # Decided on 2026-11-17: the repository is never published; the winner's code may be, and
    # uploaded code is released into the public domain by the terms the form makes one accept.
    assert "das Depot mit den Abgaben wird nicht veröffentlicht" in with_form
    assert "Code der Gewinnerlösung" in with_form and "gemeinfrei" in with_form
    assert 'href="/nutzungsbedingungen/"' in with_form and "später zu veröffentlichen" not in with_form
    assert f"höchstens {rules.KEEP_PER_TEAM} Abgaben" in with_form and "Versionsgeschichte" in with_form
    # The sentence about the address says what was measured on 2026-11-17, and says when: the
    # service does not get to see it (Caddy strips it, measured), and Caddy's journal did not
    # record it for a submission, also not for one that broke off (measured as root). The date
    # stands in the text because the second half holds only as long as the server's filter does.
    assert "bekommt Ihre IP-Adresse\nnicht zu sehen und speichert sie nicht" in with_form
    assert "nicht in\nseinem Systemprotokoll fest (gemessen am 17.11.2026)" in with_form
    assert "speichert Ihre\nIP-Adresse nicht" not in with_form and "Systemprotokoll" not in without
    assert "Namen der\nAbgabedatei" in without and "Abgabedatei" not in with_form
    # Where it is scored hangs on the switch that hands the board to the server (§24): on the
    # owner's machine, or here and by itself, and then the text says that nobody looks first.
    by_itself = privacy("by-itself", replace(staging_site, board_on_server=True))
    assert "auf einem Rechner des\nVerantwortlichen" in with_form and "von selbst" not in with_form
    assert "Ausgewertet wird auf diesem Server, und zwar von selbst" in by_itself
    assert "auch der Teamname\nerscheint ungeprüft" in by_itself and "In eine Sicherung kommt sie nicht" in by_itself
    assert "Wo ausgewertet wird" not in without and "__" not in by_itself
    hoster = "Zugriffsprotokolle werden nicht geführt."
    for text in (with_form, without):
        assert text.count(hoster) == 1 and "setzt keine Cookies" in text and "__" not in text
        assert text.count("<h2>Ihre Rechte</h2>") == 1


def test_the_terms_say_what_the_owner_decided_and_every_page_leads_to_them(tmp_path, staging_site, sources):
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
    assert f"Fassung vom {day.day}.{day.month}.{day.year}" in terms and "__" not in terms
    for words in (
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
        form = (out / rel).read_text(encoding="utf-8").split("<form")[1].split("</form>")[0]
        box = f'<input id="terms" name="terms" type="checkbox" value="{rules.TERMS_VERSION}" required>'
        assert box in form and form.index("<details>") < form.index(box) < form.index("<button"), rel


# ------------------------------------------------------------------ the published pictures


def pictures(path, n_test, **more):
    np.savez_compressed(
        path,
        x_train=np.zeros((4, 32, 32), np.uint8),
        y_train=np.array([0, 1, 0, 1], np.uint8),
        x_test=np.zeros((n_test, 32, 32), np.uint8),
        **more,
    )
    return path


def test_the_page_says_how_many_pictures_the_file_holds(tmp_path, staging_site, sources, ids):
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    for rel in ("geomforms1/index.html", "geomforms1/en/index.html"):
        text = (out / rel).read_text(encoding="utf-8")
        assert "<code>geomforms1.npz</code>" in text and f" {len(ids)} " in text and " 6 " in text, rel
    shipped = out / "geomforms1" / "data" / "geomforms1.npz"
    assert shipped.read_bytes() == sources["training"]["geomforms1"].read_bytes()


def test_gate_a_fourth_array_in_the_pictures(tmp_path, staging_site, sources, ids):
    """The file is public. Whatever else is in it could be the answers."""
    leaking = pictures(tmp_path / "geomforms1.npz", len(ids), y_test=np.zeros(len(ids), np.uint8))
    with pytest.raises(SystemExit, match="published are only"):
        build_module.build(tmp_path / "dist", staging_site, **{**sources, "training": {"geomforms1": leaking}})
    assert not (tmp_path / "dist").exists()


def test_gate_pictures_that_do_not_match_the_ids(tmp_path, staging_site, sources, ids):
    """Row i of x_test is the picture with index i. One picture short, and nobody can answer."""
    short = pictures(tmp_path / "geomforms1.npz", len(ids) - 1)
    with pytest.raises(SystemExit, match="test pictures, but the ground truth has"):
        build_module.build(tmp_path / "dist", staging_site, **{**sources, "training": {"geomforms1": short}})


def test_gate_pictures_that_are_not_the_file_their_manifest_names(tmp_path, staging_site, sources, ids):
    """The generated file is the truth: next to its manifest, it has to be that file."""
    changed = pictures(tmp_path / "geomforms1.npz", len(ids))
    (tmp_path / "manifest.json").write_text('{"files": {"geomforms1.npz": {"sha256": "00"}}}', encoding="utf-8")
    with pytest.raises(SystemExit, match="is not the file manifest.json names"):
        build_module.build(tmp_path / "dist", staging_site, **{**sources, "training": {"geomforms1": changed}})


def test_gate_a_competition_that_names_pictures_and_has_none(tmp_path, staging_site, sources):
    with pytest.raises(SystemExit, match="the file of pictures is missing"):
        build_module.build(
            tmp_path / "dist", staging_site, **{**sources, "training": {"geomforms1": tmp_path / "no.npz"}}
        )


def test_with_pyodide_the_submit_pages_get_the_button_and_the_tree_the_distribution(
    tmp_path, staging_site, sources, monkeypatch
) -> None:
    """PYODIDE is off unless site.env turns it on (the tree above is the proof: no file of it,
    no third script). On, the submit pages and only they load web/run.js, the block carries
    every address and number the script needs, and the pinned files ship by name."""
    from dataclasses import replace

    import pyodide_files
    import rules

    distribution = fake_distribution(tmp_path / "pyodide", monkeypatch)
    out = tmp_path / "dist"
    build_module.build(out, replace(staging_site, pyodide=True), **sources, pyodide=distribution)
    shipped = [f"pyodide/{name}" for name in pyodide_files.files(distribution)]
    assert files(out) == sorted([*EXPECTED_FILES, "assets/run.js", "assets/runner.js", *shipped])
    for rel in shipped:
        assert (out / rel).read_bytes() == (distribution / rel.removeprefix("pyodide/")).read_bytes()
    assert (out / "assets" / "runner.js").read_bytes() == (sitelib.ROOT / "web" / "runner.js").read_bytes()

    for rel in files(out):
        if not rel.endswith(".html"):
            continue
        text = (out / rel).read_text(encoding="utf-8")
        loaded = set(re.findall(r'<script src="([^"]*)" defer></script>', text))
        if rel not in FORM_PAGES:
            assert 'id="run"' not in text and "/assets/run.js" not in loaded, rel
            continue
        assert loaded == ALLOWED_SCRIPTS | {"/assets/run.js"}, rel
        # Hidden until the script shows it: without script there is no run, and no dead button.
        (block,) = re.findall(r'<div id="run" class="run" hidden ([^>]*)>', text)
        given = dict(re.findall(r'data-([a-z-]+)="([^"]*)"', block))
        assert given["worker"] == "/assets/runner.js" and given["pyodide"] == "/pyodide/"
        assert (given["data-name"], given["data-url"]) == ("geomforms1.npz", "/geomforms1/data/geomforms1.npz")
        assert given["packages"] == "numpy" and given["entry"] == "main.py"
        assert given["seconds"] == str(rules.RUN_SECONDS_MAX)
        assert (given["csv-max"], given["margins-max"]) == (str(rules.CSV_MAX), str(rules.MARGINS_MAX))
        # Every sentence the script can say came with the page, in the page's language.
        lang = "en" if "/en/" in rel else "de"
        for key, names in sitelib.RUN_STATES.items():
            assert given[key] and all("{" + name + "}" in given[key] for name in names), (rel, key)
            said = sitelib.t(lang, f"run.{key}", **{name: "{" + name + "}" for name in names})
            assert html.unescape(given[key]) == said, (rel, key)
        assert '<button type="button" id="run-go">' in text and '<pre id="run-log" hidden></pre>' in text
        # The fields the script fills are the ones the form sends.
        for name in ("code", "environment", "margins"):
            assert f'<input id="{name}" name="{name}"' in text, (rel, name)


def test_gate_a_distribution_that_is_not_the_pinned_one(tmp_path, staging_site, sources, monkeypatch) -> None:
    """Pyodide would run on our page. A directory in which one file is something else stops
    the build, and the tree that was there stays."""
    from dataclasses import replace

    distribution = fake_distribution(tmp_path / "pyodide", monkeypatch)
    out = tmp_path / "dist"
    build_module.build(out, staging_site, **sources)
    before = digest(out)
    (distribution / "pyodide.js").write_bytes(b"alert(1)")
    with pytest.raises(SystemExit, match="pyodide.js: not the pinned content"):
        build_module.build(out, replace(staging_site, pyodide=True), **sources, pyodide=distribution)
    with pytest.raises(SystemExit, match="is not the pinned distribution"):
        build_module.build(out, replace(staging_site, pyodide=True), **sources, pyodide=tmp_path / "nowhere")
    assert digest(out) == before


def test_the_repo_site_env_runs_code_only_as_a_preview() -> None:
    """The owner turned the switch on to try the run on the live site, on 2026-11-18, for a site
    nobody has the address of. The public version waits for what is still missing (TODO.md:
    the licence texts of what Pyodide brings), so the one switch does not outlive the other."""
    site = sitelib.load_site()
    assert site.staging or not site.pyodide

"""Two languages, one site: the catalogue, the competition's own texts, and the hreflang sets."""

from __future__ import annotations

import re
import string
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import build as build_module
import pytest
import sitelib
from sitelib import Run, Site
from test_build import files


def placeholders(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def test_catalogue_has_the_same_keys_and_placeholders_in_every_language() -> (
    None
):
    assert set(sitelib.STRINGS) == set(sitelib.LANG_NAMES)
    reference = sitelib.STRINGS["en"]
    for lang, strings in sitelib.STRINGS.items():
        assert set(strings) == set(reference), lang
        for key, text in strings.items():
            assert text.strip(), (lang, key)
            assert placeholders(text) == placeholders(reference[key]), (
                lang,
                key,
            )


def test_language_settings_are_consistent() -> None:
    assert set(sitelib.SITE_LANGS) <= set(sitelib.LANG_NAMES)
    assert (
        sitelib.X_DEFAULT in sitelib.LANG_NAMES
        and sitelib.LEGAL_LANG in sitelib.LANG_NAMES
    )
    for lang in sitelib.LANG_NAMES:
        assert f"only.{lang}" in sitelib.STRINGS["en"]


def test_competition_texts_exist_for_every_declared_language(
    ev: ModuleType,
) -> None:
    c = ev.COMPETITION
    assert c.languages and set(c.languages) <= set(sitelib.LANG_NAMES)
    assert len(set(c.languages)) == len(c.languages)
    for lang in c.languages:
        assert c.title[lang].strip() and c.summary[lang].strip(), lang
        assert lang in ev.TEXT, lang


def test_competition_texts_have_the_same_shape(ev: ModuleType) -> None:
    """A translation must not lose a step, a link or a code sample."""

    def shape(text: str) -> Any:
        tags = re.findall(r"<(h2|ol|li|pre|code|strong|a)\b", text)
        hrefs = re.findall(r'href="([^"]*)"', text)
        return (
            tags.count("h2"),
            tags.count("li"),
            tags.count("pre"),
            tags.count("code"),
            sorted(hrefs),
        )

    reference = ev.TEXT["en"]
    for lang, text in ev.TEXT.items():
        assert (
            placeholders(text)
            == placeholders(reference)
            == {"n_test", "pictures", "data", "name", "format"}
        ), lang
        assert shape(text) == shape(reference), lang
    # The data page's own text: the same steps, the same code, the same numbers filled in.
    for lang, text in ev.DATA_TEXT.items():
        assert (
            placeholders(text)
            == placeholders(ev.DATA_TEXT["en"])
            == {"pictures", "n_train", "n_test", "name"}
        ), lang
        assert shape(text) == shape(ev.DATA_TEXT["en"]), lang
        assert 'data = np.load("{name}")' in text, lang
    assert set(ev.DATA_TEXT) == set(ev.PICTURES) == set(ev.TEXT)
    assert all(
        shape(text) == shape(ev.PICTURES["en"]) for text in ev.PICTURES.values()
    )
    # What is typed, not translated: the same command everywhere, and the same words for the
    # two classes' numbers.
    write = 'pl.DataFrame({{"index": range(len(pred)), "class": pred}}).write_csv("submission.csv")'
    for literal in (write, "<code>0</code>", "<code>1</code>"):
        assert all(literal in text for text in ev.TEXT.values()), literal
    for literal in ("<code>0</code>", "<code>1</code>", "<code>index</code>"):
        assert all(literal in text for text in ev.DATA_TEXT.values()), literal


def test_the_contract_reads_the_same_in_every_language(ev: ModuleType) -> None:
    """The section on the format is the contract in words. A translation must not lose a rule,
    and what is typed is the same everywhere: the header, the example, the numbers."""
    import contract as contract_module

    def shape(html: str) -> Any:
        return (
            html.count("<li>"),
            re.findall(r"<code>([^<]*)</code>", html),
            re.findall(r'<pre tabindex="0"><code>([^<]*)</code></pre>', html),
        )

    kinds = (
        ev.CONTRACT,
        contract_module.Contract.classification(rows=12, classes=5),
        contract_module.Contract.regression(rows=12),
    )
    for kind in kinds:
        sections = {
            lang: sitelib.format_section(kind, lang) for lang in sitelib.STRINGS
        }
        assert len({str(shape(html)) for html in sections.values()}) == 1, kind
        for lang, html in sections.items():
            assert (
                f"<code>{kind.header}</code>" in html
                and f'<pre tabindex="0"><code>{kind.header}\n0,' in html
            ), (kind, lang)
            assert (
                f"<code>{kind.lines}</code>" in html
                and f"<code>{kind.rows - 1}</code>" in html
            ), (kind, lang)
    # Binary says "0 or 1", five classes say "0 to 4", a regression names no class at all.
    binary, five, regression = (
        sitelib.format_section(kind, "en") for kind in kinds
    )
    assert (
        "<code>class</code> is the predicted class: <code>0</code> or <code>1</code>."
        in binary
    )
    assert "a whole number from <code>0</code> to <code>4</code>" in five
    assert (
        "<code>target</code> is the predicted value" in regression
        and "class" not in regression
    )


def test_numbers_follow_the_language() -> None:
    assert sitelib.fmt_number("de", 0.975) == "0,9750"
    assert sitelib.fmt_number("en", 0.975) == "0.9750"


# ----------------------------------------------------------- the built pages


@pytest.fixture
def sources(
    tmp_path: Path, truth_file: Path, small_data: Path
) -> dict[str, dict[str, Path]]:
    subs = tmp_path / "submissions"
    subs.mkdir()
    return {
        "ground_truth": {"geomforms1": truth_file},
        "submissions": {"geomforms1": subs},
        # A table that does not exist: no test may read the repository's own data/scores.json.
        "scores": {"geomforms1": tmp_path / "no-scores.json"},
        "training": {"geomforms1": small_data},
    }


def head(tree: Any, rel: Any) -> tuple[str, dict[str, str], str]:
    text = (tree / rel).read_text(encoding="utf-8")
    declared = build_module.HTML_LANG.search(text)
    assert declared is not None, rel
    lang = declared.group(1)
    links = build_module.HEAD_LINK.findall(text)
    return (
        lang,
        {code: href for kind, code, href in links if kind == "alternate"},
        text,
    )


def test_both_languages_point_at_each_other(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    out = tmp_path / "dist"
    build_module.build(out, public_site, **sources)
    origin = public_site.origin
    expected = {
        "index.html": (
            "de",
            {
                "de": f"{origin}/",
                "en": f"{origin}/en/",
                "x-default": f"{origin}/en/",
            },
        ),
        "en/index.html": (
            "en",
            {
                "de": f"{origin}/",
                "en": f"{origin}/en/",
                "x-default": f"{origin}/en/",
            },
        ),
        "geomforms1/index.html": (
            "de",
            {
                "de": f"{origin}/geomforms1/",
                "en": f"{origin}/geomforms1/en/",
                "x-default": f"{origin}/geomforms1/en/",
            },
        ),
        # Since §43.2 in English as well, each naming the other.
        "impressum/index.html": (
            "de",
            {
                "de": f"{origin}/impressum/",
                "en": f"{origin}/en/imprint/",
                "x-default": f"{origin}/en/imprint/",
            },
        ),
        "datenschutz/index.html": (
            "de",
            {
                "de": f"{origin}/datenschutz/",
                "en": f"{origin}/en/privacy/",
                "x-default": f"{origin}/en/privacy/",
            },
        ),
    }
    expected["en/imprint/index.html"] = (
        "en",
        expected["impressum/index.html"][1],
    )
    expected["en/privacy/index.html"] = (
        "en",
        expected["datenschutz/index.html"][1],
    )
    expected["geomforms1/en/index.html"] = (
        "en",
        expected["geomforms1/index.html"][1],
    )
    for rel, (lang, alternates) in expected.items():
        found_lang, found_alternates, text = head(out, rel)
        assert (found_lang, found_alternates) == (lang, alternates), rel
        # The switcher is there exactly when there is somewhere to switch to.
        assert ('class="lang"' in text) == bool(alternates), rel
    german, _, text = head(out, "geomforms1/index.html")
    assert (
        '<a href="/geomforms1/en/" hreflang="en" lang="en">English</a>' in text
    )
    assert '<span aria-current="page">Deutsch</span>' in text
    # Each page links home and to the task in its own language.
    assert '<a href="/">compete.example</a>' in text
    assert (
        '<a href="/en/">compete.example</a>'
        in head(out, "geomforms1/en/index.html")[2]
    )
    assert (
        '<article class="comp"><h2><a href="/geomforms1/">'
        in head(out, "index.html")[2]
    )
    assert (
        '<article class="comp"><h2><a href="/geomforms1/en/">'
        in head(out, "en/index.html")[2]
    )
    # Imprint and privacy in the page's own language (§43.2); the terms are German only, and
    # the English pages say so on the link.
    english = head(out, "en/index.html")[2]
    assert '<a href="/en/imprint/">Legal notice</a>' in english
    assert '<a href="/en/privacy/">Privacy</a>' in english
    assert (
        '<a href="/nutzungsbedingungen/" hreflang="de">Terms (in German)</a>'
        in english
    )
    assert '<a href="/impressum/">Impressum</a>' in head(out, "index.html")[2]


@pytest.mark.parametrize(
    ("only", "other", "note"),
    [("en", "de", "(nur auf Englisch)"), ("de", "en", "(in German only)")],
)
def test_a_competition_in_one_language(
    tmp_path: Path,
    public_site: Site,
    sources: dict[str, dict[str, Path]],
    ev: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    only: Any,
    other: Any,
    note: Any,
) -> None:
    monkeypatch.setattr(
        ev, "COMPETITION", replace(ev.COMPETITION, languages=(only,))
    )
    out = tmp_path / "dist"
    build_module.build(out, public_site, **sources)

    assert "geomforms1/index.html" in files(out)
    # One language means one address per page: the competition page, its check page and its
    # submit page, no second language level under geomforms1/.
    own = ("geomforms1/check/index.html", "geomforms1/submit/index.html")
    extra = [
        rel
        for rel in files(out)
        if rel.startswith("geomforms1/")
        and rel.count("/") > 1
        and "data" not in rel
        and rel not in own
    ]
    assert not extra
    assert set(own) <= set(files(out))
    lang, alternates, text = head(out, "geomforms1/index.html")
    assert (lang, alternates) == (only, {})
    assert 'class="lang"' not in text

    # The landing page still exists in both languages. The one without this competition's
    # language lists it anyway, marked with the language the link leads to.
    home = {"de": "index.html", "en": "en/index.html"}
    same = head(out, home[only])[2]
    foreign = head(out, home[other])[2]
    assert (
        '<article class="comp"><h2><a href="/geomforms1/">' in same
        and "only" not in same.split("<main>")[1]
    )
    assert (
        f'<article class="comp"><h2><a href="/geomforms1/" hreflang="{only}" lang="{only}">'
        in foreign
    )
    assert f'<span class="only" lang="{other}">{note}</span>' in foreign


# -------------------------------------------------------- the gate, failing


def tampered(
    tmp_path: Path, site: Site, sources: Any, rel: Any, old: Any, new: Any
) -> Any:
    tree = tmp_path / "tree"
    tree.mkdir()
    written, _ = build_module.assemble(tree, site, **sources)
    assert build_module.check_languages(tree, site, sorted(written)) == []
    page = tree / rel
    text = page.read_text(encoding="utf-8")
    assert old in text
    page.write_text(text.replace(old, new), encoding="utf-8")
    return build_module.check_languages(tree, site, sorted(written))


def test_gate_alternate_that_was_not_built(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    problems = tampered(
        tmp_path, public_site, sources, "geomforms1/index.html", 'hreflang="en" href="https://compete.example/geomforms1/en/"',
        'hreflang="en" href="https://compete.example/geomforms1/english/"',
    )  # fmt: skip
    assert any("which this build did not produce" in p for p in problems)


def test_gate_alternate_on_a_foreign_origin(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    problems = tampered(
        tmp_path, public_site, sources, "en/index.html", 'hreflang="de" href="https://compete.example/"',
        'hreflang="de" href="https://example.org/"',
    )  # fmt: skip
    assert any(
        "hreflang de points to https://example.org/, which this build did not produce"
        in p
        for p in problems
    )


def test_gate_set_that_is_not_returned(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    line = '<link rel="alternate" hreflang="de" href="https://compete.example/geomforms1/">\n'
    problems = tampered(
        tmp_path, public_site, sources, "geomforms1/en/index.html", line, ""
    )
    assert (
        "geomforms1/index.html: geomforms1/en/index.html does not carry the same hreflang set"
        in problems
    )


def test_gate_wrong_canonical(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    problems = tampered(
        tmp_path, public_site, sources, "geomforms1/en/index.html",
        'rel="canonical" href="https://compete.example/geomforms1/en/"',
        'rel="canonical" href="https://compete.example/geomforms1/"',
    )  # fmt: skip
    assert any(
        p.startswith("geomforms1/en/index.html: canonical must be")
        for p in problems
    )


def test_gate_page_in_another_language_than_announced(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    problems = tampered(
        tmp_path,
        public_site,
        sources,
        "geomforms1/en/index.html",
        '<html lang="en">',
        '<html lang="de">',
    )
    assert (
        "geomforms1/index.html: hreflang en points to a page written in 'de'"
        in problems
    )


def test_gate_missing_x_default(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    line = '<link rel="alternate" hreflang="x-default" href="https://compete.example/en/">\n'
    problems = tampered(tmp_path, public_site, sources, "index.html", line, "")
    assert "index.html: hreflang set without x-default" in problems


def test_gate_unknown_language(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    problems = tampered(
        tmp_path,
        public_site,
        sources,
        "impressum/index.html",
        '<html lang="de">',
        '<html lang="xx">',
    )
    assert "impressum/index.html: unknown page language 'xx'" in problems


# ------------------------------------------------------------ the check page


def test_the_check_page_exists_in_both_languages_and_points_at_itself(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    out = tmp_path / "dist"
    build_module.build(out, public_site, **sources)
    origin = public_site.origin
    both = {
        "de": f"{origin}/geomforms1/check/",
        "en": f"{origin}/geomforms1/en/check/",
    }
    for rel, lang in (
        ("geomforms1/check/index.html", "de"),
        ("geomforms1/en/check/index.html", "en"),
    ):
        found_lang, alternates, text = head(out, rel)
        assert found_lang == lang, rel
        assert alternates == {**both, "x-default": both[sitelib.X_DEFAULT]}, rel
        assert 'class="lang"' in text, rel
        # Breadcrumb into the competition it belongs to, in the page's own language.
        assert (
            f'<a href="{sitelib.competition_paths("geomforms1", ("de", "en"))[lang]}">geomforms1</a>'
            in text
        )


def test_the_check_page_gets_every_word_from_the_catalogue(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """check.js shows text it never contains: sitelib hands it the catalogue's strings as
    data-* attributes (CLAUDE.md, "Was beisst" 7). A missing key would show up as an empty one."""
    out = tmp_path / "dist"
    build_module.build(out, public_site, **sources)
    for rel, lang in (
        ("geomforms1/check/index.html", "de"),
        ("geomforms1/en/check/index.html", "en"),
    ):
        text = (out / rel).read_text(encoding="utf-8")
        attrs = dict(re.findall(r'data-([a-z]+)="([^"]*)"', text))
        # The contract the script checks against is the competition's own, handed over whole.
        contract = build_module.load_competition(
            "geomforms1"
        ).CONTRACT.as_json()
        assert {key: attrs[key] for key in contract} == {
            key: str(value) for key, value in contract.items()
        }, rel
        assert "sample" not in attrs, rel
        for key in ("ok", "reading", "unreadable"):
            assert attrs[key] == sitelib.STRINGS[lang][f"check.{key}"], (
                rel,
                key,
            )
        # The two that the script fills in before showing them keep their placeholder.
        assert "{n}" in attrs["bad"] and "{name}" in attrs["file"], rel
        for key in (
            "check.heading",
            "check.intro",
            "check.pick",
            "check.same",
            "check.noscript",
        ):
            assert sitelib.esc(sitelib.STRINGS[lang][key]) in text, (rel, key)
        assert sitelib.CLI_EXAMPLE in text, rel
        # The rules of the format stand on the page where a file is checked against them.
        assert (
            sitelib.format_section(
                build_module.load_competition("geomforms1").CONTRACT, lang
            )
            in text
        ), rel


def test_the_browser_shell_has_no_words_of_its_own() -> None:
    """Every visible word lives in STRINGS. If a sentence appeared in web/check.js it would
    exist only in one language, and tests/test_i18n.py could not see it."""
    for name in (
        "browse.js",
        "check.js",
        "develop.js",
        "form.js",
        "handover.js",
        "remember.js",
        "runner.js",
    ):
        glue = (sitelib.ROOT / "web" / name).read_text(encoding="utf-8")
        code = "\n".join(
            line
            for line in glue.splitlines()
            if not line.lstrip().startswith(("*", "/*", "//"))
        )
        for lang, strings in sitelib.STRINGS.items():
            for key, value in strings.items():
                if len(value) > 12:
                    assert value not in code, (name, lang, key)
        # And nothing a program prints or a traceback says is ever read as markup.
        assert "innerHTML" not in code and "insertAdjacentHTML" not in code, (
            name
        )


def test_the_submit_page_exists_in_both_languages_and_says_its_rules_in_numbers(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """The page prints the numbers the service enforces, from the one place both read
    (tools/rules.py). A limit typed into a sentence would drift from the limit that is kept."""
    import rules

    out = tmp_path / "dist"
    build_module.build(out, public_site, **sources)
    origin = public_site.origin
    both = {
        "de": f"{origin}/geomforms1/submit/",
        "en": f"{origin}/geomforms1/en/submit/",
    }
    for rel, lang in (
        ("geomforms1/submit/index.html", "de"),
        ("geomforms1/en/submit/index.html", "en"),
    ):
        found_lang, alternates, text = head(out, rel)
        assert found_lang == lang, rel
        assert alternates == {**both, "x-default": both[sitelib.X_DEFAULT]}, rel
        assert f'<input type="hidden" name="lang" value="{lang}">' in text, rel
        for name in ("team", "submission", "code", "environment"):
            assert f'name="{name}"' in text, (rel, name)
        keys = (
            "submit.heading",
            "submit.intro",
            "submit.team",
            "submit.send",
            "rule.name",
            "rule.private",
        )
        for key in (
            *keys,
            "rule.voluntary",
            "rule.code",
            "rule.nopersonal",
            "rule.nowarranty",
        ):
            assert sitelib.esc(sitelib.STRINGS[lang][key]) in text, (rel, key)
        # The predictions come first, and everything that is not required sits under "Optional".
        form = text.split("<form")[1].split("</form>")[0]
        assert (
            form.index('name="submission"')
            < form.index('name="team"')
            < form.index("<details>")
        )
        optional = form.split("<details>")[1].split("</details>")[0]
        assert sitelib.esc(sitelib.STRINGS[lang]["submit.optional"]) in optional
        assert all(
            f'name="{name}"' in optional for name in ("code", "environment")
        )
        # Dropped on the owner's word of 2026-11-18: no model outputs next to the predictions.
        assert "margins" not in text, rel
        assert (
            'name="submission"' not in optional
            and 'name="team"' not in optional
        )
        # Three required fields: the predictions, the team name, the consent. Each has its mark,
        # and the sentence before the form says what the mark means (§42.3 Nr. 3).
        assert len(re.findall(r"<input[^>]*\srequired[\s>]", form)) == 3, rel
        assert (
            form.count('<span class="req" aria-hidden="true">*</span>') == 3
        ), rel
        assert sitelib.esc(sitelib.STRINGS[lang]["submit.required"]) in form, (
            rel
        )
        assert sitelib.esc(sitelib.STRINGS[lang]["submit.terms"]) in form
        assert sitelib.esc(sitelib.STRINGS[lang]["submit.terms.read"]) in form
        # The check on the spot is the check page's: same script, same core, same words, and the
        # input carries the id the script looks for and the name the service reads.
        assert (
            '<input id="csv" name="submission" type="file"' in form
            and '<div id="result"' in form
        )
        attrs = dict(re.findall(r'data-([a-z]+)="([^"]*)"', form))
        contract = build_module.load_competition("geomforms1").CONTRACT
        assert (attrs["rows"], attrs["column"], attrs["classes"]) == (
            str(contract.rows),
            "class",
            "2",
        ), rel
        # The hint under the file field names the header as the contract has it.
        hint = sitelib.t(
            lang,
            "submit.csv.hint",
            header=contract.header,
            kb=rules.kb(rules.CSV_MAX),
        )
        assert sitelib.esc(hint) in text and "index,class" in hint, rel
        assert attrs["ok"] == sitelib.STRINGS[lang]["check.ok"], rel
        assert attrs["badnote"] == sitelib.esc(
            sitelib.STRINGS[lang]["submit.badnote"]
        ), rel
        assert sitelib.esc(sitelib.STRINGS[lang]["submit.noscript"]) in form, (
            rel
        )
        assert re.findall(r'<script src="([^"]*)" defer></script>', text) == [
            "/tools/validate.js",
            "/assets/check.js",
            "/assets/remember.js",
            "/assets/form.js",
        ]
        # The hint under the team name says that the browser keeps it, which that script does.
        hint = sitelib.t(lang, "submit.team.hint", n=rules.TEAM_MAX_LEN)
        assert (
            sitelib.esc(hint) in form and '<input id="team" name="team"' in form
        ), rel
        quota = sitelib.t(
            lang, "rule.quota", team=rules.TEAM_PER_DAY, all=rules.ALL_PER_DAY
        )
        keep = sitelib.t(
            lang, "rule.keep", n=rules.KEEP_PER_TEAM, best=rules.KEEP_BEST
        )
        assert sitelib.esc(quota) in text and sitelib.esc(keep) in text, rel
        assert f'maxlength="{rules.TEAM_MAX_LEN}"' in text, rel


def test_no_number_of_the_rules_is_typed_into_the_catalogue() -> None:
    """Every sentence about a limit takes its number as a placeholder."""
    for lang, strings in sitelib.STRINGS.items():
        for key, value in strings.items():
            if key.startswith(("rule.", "sub.", "submit.", "result.", "run.")):
                assert not re.search(r"\d", value), (lang, key, value)


def test_the_competition_page_offers_the_two_things_one_comes_for(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    """Get the data, hand in a file: both on the page itself, before the leaderboard, in the
    page's own language."""
    out = tmp_path / "dist"
    build_module.build(out, public_site, **sources)
    for rel, lang, go in (
        ("geomforms1/index.html", "de", "/geomforms1/submit/"),
        ("geomforms1/en/index.html", "en", "/geomforms1/en/submit/"),
    ):
        text = (out / rel).read_text(encoding="utf-8")
        board = f'<h2 id="board">{sitelib.STRINGS[lang]["board.heading"]}</h2>'
        block = text.split('<div class="options">')[1].split(board)[0]
        assert text.index('<div class="options">') < text.index(board)
        # Saved under a name with the run (§40.5); the address is the same in every run.
        pictures = sitelib.esc(
            sitelib.t(lang, "option.data.training", name="geomforms1-run1.npz")
        )
        assert (
            f'<a href="/geomforms1/data/geomforms1.npz" download="geomforms1-run1.npz">'
            f"{pictures}</a>" in block
        ), rel
        assert (
            'href="/geomforms1/data/sample_submission.csv" download' in block
        ), rel
        assert f'<a class="button" href="{go}">' in block, rel
        # The way to look at the pictures: a button like the other panels', to the data page.
        look = go.replace("submit/", "data/")
        assert (
            f'<a class="button" href="{look}">{sitelib.STRINGS[lang]["option.data.go"]}</a>'
            in block
        ), rel
        for key in (
            "option.data",
            "option.data.sample",
            "option.submit",
            "option.submit.go",
        ):
            assert sitelib.esc(sitelib.STRINGS[lang][key]) in block, (rel, key)
        assert (
            block.count("<a ") == 4
            and sitelib.STRINGS[lang]["option.data.pending"] not in block
        ), rel
        # The pictures first, the sample submission second; and the file the link names is shipped.
        assert block.index("geomforms1.npz") < block.index(
            "sample_submission.csv"
        )
    assert (out / "geomforms1" / "data" / "geomforms1.npz").is_file()


def test_the_pictures_are_offered_by_the_name_of_their_file(
    public_site: Site,
) -> None:
    """The address is the file's own; the name it is saved under carries the run (§40.5)."""
    ours = build_module.load_competition("geomforms1").COMPETITION
    competition = replace(ours, slug="x", training="data/train.npz")
    for lang in ("de", "en"):
        block = sitelib.options(
            public_site, competition=competition, lang=lang, run=Run(3, None)
        )
        label = sitelib.esc(
            sitelib.t(lang, "option.data.training", name="train-run3.npz")
        )
        assert (
            "train-run3.npz" in label
            and f'<a href="/x/data/train.npz" download="train-run3.npz">{label}</a>'
            in block
        )
        assert sitelib.STRINGS[lang]["option.data.pending"] not in block


def test_a_competition_without_pictures_says_so_instead_of_linking_nothing(
    public_site: Site,
) -> None:
    ours = build_module.load_competition("geomforms1").COMPETITION
    competition = replace(ours, slug="x", training=None)
    for lang in ("de", "en"):
        block = sitelib.options(public_site, competition=competition, lang=lang)
        assert (
            sitelib.esc(sitelib.STRINGS[lang]["option.data.pending"]) in block
        )
        assert "sample_submission.csv" in block and ".npz" not in block


def test_the_landing_page_offers_both_per_competition(
    tmp_path: Path, public_site: Site, sources: dict[str, dict[str, Path]]
) -> None:
    out = tmp_path / "dist"
    build_module.build(out, public_site, **sources)
    for rel, lang, comp in (
        ("index.html", "de", "/geomforms1/"),
        ("en/index.html", "en", "/geomforms1/en/"),
    ):
        text = (out / rel).read_text(encoding="utf-8")
        assert (
            f'<a href="{comp}data/">{sitelib.STRINGS[lang]["option.data"]}</a>'
            in text
        ), rel
        assert (
            f'<a class="button" href="{comp}submit/">{sitelib.STRINGS[lang]["option.submit"]}</a>'
            in text
        ), rel
        assert (out / comp.strip("/") / "data" / "index.html").is_file()
        # The leaderboard is one step away, at the end of the row.
        assert (
            f'<a href="{comp}#board">{sitelib.STRINGS[lang]["board.heading"]}</a></span></p>'
            in text
        ), rel
        assert 'id="board"' in (out / comp.strip("/") / "index.html").read_text(
            encoding="utf-8"
        )


def test_the_english_legal_texts_are_the_german_ones_part_for_part() -> None:
    """Imprint and privacy have an English translation (DEVELOPMENT_PLAN.md §43.2): every part of
    the German text has its English counterpart under the same name, with the same placeholders
    and the same headings in the same order, so that a switch fills both alike. The terms of use
    stay German only."""
    german = sitelib.ROOT / "texte"
    english = german / "en"
    parts = sorted(
        path.name
        for path in german.glob("*.html")
        if not path.name.startswith("nutzungsbedingungen")
    )
    assert sorted(path.name for path in english.glob("*.html")) == parts
    marker = re.compile(r"__[A-Z]+__")
    heading = re.compile(r"<(h[1-3])>")
    for name in parts:
        de = (german / name).read_text(encoding="utf-8")
        en = (english / name).read_text(encoding="utf-8")
        assert marker.findall(en) == marker.findall(de), name
        assert heading.findall(en) == heading.findall(de), name
        # The English text says that it is a translation and links the German one.
        if name in ("impressum.html", "datenschutz.html"):
            assert f'href="/{name.removesuffix(".html")}/" hreflang="de"' in en

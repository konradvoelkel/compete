"""Challenges made and changed on the moderation page, and the reset (DEVELOPMENT_PLAN.md §43.6,
§45, §47), across the whole local stand: the page leaves a request, the draw carries it out with
the generator in a process of its own, the scorer writes what the site shows, and the service
takes submissions for what is public.

The challenges are the templates' with small generators (tests/conftest.py, SMALL); geomforms1's
draws use the stand-in of tests/test_runs.py.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import challenge
import dev
import pytest
import rules
from conftest import (
    AREA,
    BEGINNERS,
    SMALL,
    SMALLEST,
    csv_bytes,
    entry_of,
    form,
    small_generator,
)
from test_runs import stack  # noqa: F401  (a fixture)

from service import competitions, draw, draws, runs
from service.app import App

GEOM = "geomforms1"


@pytest.fixture
def fast(stack: dev.Stack) -> None:  # noqa: F811  (the fixture of tests/test_runs.py)
    """geomforms1's draws with the stand-in of tests/test_runs.py (the stand's runner); a
    challenge made here draws with its own small generator, in its own process."""
    from test_runs import fake_runner

    assert stack.runner is fake_runner


def post(stand: dev.Stack, slug: str | None, fields: dict[str, str]) -> Any:
    """A form of the moderation page: of /<slug>/mod/, or of the overview /mod/ for None."""
    page = stand.moderation_page()
    answer = page.post(
        slug,
        {
            name: [value]
            for name, value in {"token": page.token, **fields}.items()
        },
    )
    assert answer is not None
    return answer


def form_values(spec: tuple[str, str], **changed: str) -> dict[str, str]:
    """What the form of a challenge sends for the template's challenge *spec*: its fields as the
    page shows them, the generator the small one. A textarea sends CRLF."""
    entry = entry_of(spec)
    values = {
        "slug": entry.slug,
        "task": entry.task,
        "size": str(entry.size),
        "generator": small_generator(spec[0]).replace("\n", "\r\n"),
        "example": entry.example.replace("\n", "\r\n"),
    }
    for lang in challenge.LANGS:
        values[f"title_{lang}"] = entry.title.get(lang, "")
        values[f"summary_{lang}"] = entry.summary.get(lang, "")
        values[f"description_{lang}"] = entry.description.get(lang, "")
        values[f"names_{lang}"] = "\r\n".join(entry.class_names.get(lang, ()))
    return {**values, **changed}


def create(stand: dev.Stack, spec: tuple[str, str], **changed: str) -> Any:
    return post(
        stand,
        None,
        {"action": "create", "confirm": "1", **form_values(spec, **changed)},
    )


def edit_values(spec: tuple[str, str], **changed: str) -> dict[str, str]:
    values = form_values(spec, **changed)
    for fixed in ("slug", "task", "size"):
        del values[fixed]
    return values


def edit(
    stand: dev.Stack, slug: str, spec: tuple[str, str], **changed: str
) -> Any:
    return post(
        stand,
        slug,
        {
            "action": "edit",
            "competition": slug,
            "confirm": "1",
            **edit_values(spec, **changed),
        },
    )


def switch(stand: dev.Stack, slug: str, public: bool) -> Any:
    return post(
        stand,
        None,
        {
            "competition": slug,
            "action": "public",
            "public": "1" if public else "0",
            "confirm": "1",
        },
    )


def carried(stand: dev.Stack) -> tuple[list[str], bool]:
    """The draw's turn, as on the server after a request: complete what is half done, then the
    requests, then the scorer."""
    return draw.carry_out(
        stand.draws,
        stand.seeds,
        stand.base / "worker-clone",
        stand.base / "labels",
        stand.base / "tables",
        stand.dist,
        stand.board,
        stand.site,
        now=stand.now,  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]  # the stand's clock
        folder=stand.competitions,
    )


def submit_to(stand: dev.Stack, slug: str, team: str, data: bytes) -> Any:
    content_type, body = form(
        {"team": team, "terms": rules.TERMS_VERSION},
        [("submission", "s.csv", data)],
    )
    return App(
        stand.store, stand.site, now=stand.now, folder=stand.competitions
    ).submit(slug, content_type, body)


def served(stand: dev.Stack, rel: str) -> Path:
    """Where the stand serves *rel* from: the scorer's tree first, as Caddy will."""
    mine = stand.board / rel
    return mine if mine.exists() else stand.dist / rel


def landing(stand: dev.Stack) -> str:
    return served(stand, "index.html").read_text(encoding="utf-8")


# ---------------------------------------------------------------- the registry


def test_an_entry_is_kept_and_read_back(tmp_path: Path) -> None:
    entry = entry_of(BEGINNERS)
    competitions.write(tmp_path, entry)
    kept = tmp_path / "formen1.json"
    assert kept.stat().st_mode & 0o777 == competitions.MODE
    assert competitions.read_all(tmp_path) == ([entry], [])
    contest = competitions.find(tmp_path, "formen1")
    assert contest is not None and not contest.public
    assert contest.origin == "challenge"
    assert competitions.find(tmp_path, "formen1", public_only=True) is None
    assert [c.slug for c in competitions.every(tmp_path)] == [GEOM, "formen1"]
    switched = competitions.published(tmp_path, "formen1", True)
    assert switched is not None and switched.public
    assert competitions.find(tmp_path, "formen1", public_only=True) is not None
    # Its card's pictures come from the entry: nothing that shows pages runs a generator.
    assert len(contest.illustration()) == 9 and contest.generate is None


def test_what_is_no_entry_is_left_out_and_said(tmp_path: Path) -> None:
    good = entry_of(AREA)
    competitions.write(tmp_path, good)
    record = good.as_json()
    (tmp_path / "Bad.json").write_text("{}")
    (tmp_path / "other.json").write_text(
        json.dumps({**record, "slug": "flaeche2"})
    )
    (tmp_path / "broken.json").write_text("{")
    (tmp_path / "big.json").write_bytes(b" " * (competitions.MAX + 1))
    (tmp_path / "linked.json").symlink_to(tmp_path / "flaeche1.json")
    (tmp_path / "classes.json").write_text(
        json.dumps({**record, "slug": "classes", "class_names": {"de": ["a"]}})
    )
    os.mkdir(tmp_path / "folder.json")
    found, unread = competitions.read_all(tmp_path)
    assert found == [good]
    said = dict(line.split(": ", 1) for line in unread)
    assert set(said) == {
        "Bad.json",
        "other.json",
        "broken.json",
        "big.json",
        "linked.json",
        "classes.json",
        "folder.json",
    }
    assert said["other.json"] == "names another slug"
    assert said["classes.json"] == "class_names: a regression has no classes"


# ------------------------------------------------------------- made on the page


def test_the_scorers_sitemap_names_each_public_competition_and_no_hidden_one(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    """The public version (§48.1): the scorer writes sitemap.xml over what is served, its own
    tree before the built one, so that a competition made on the moderation page is in it from
    the run after its switch, and one that is not public never, also where the build still has
    its pages."""
    import dataclasses

    stack.site = dataclasses.replace(stack.site, staging=False)
    stack.rebuild()
    stack.score()
    origin = stack.site.origin

    def listed() -> str:
        return (stack.board / "sitemap.xml").read_text("utf-8")

    assert f"<loc>{origin}/</loc>" in listed()  # from the built tree
    assert f"<loc>{origin}/geomforms1/</loc>" in listed()
    create(stack, BEGINNERS)
    post(stack, "formen1", {"action": "draw", "after": "0", "confirm": "1"})
    assert "/formen1/" not in listed()
    switch(stack, "formen1", True)
    assert f"<loc>{origin}/formen1/</loc>" in listed()
    assert f"<loc>{origin}/formen1/data/</loc>" in listed()
    # geomforms1 taken off: the build still has its page, the sitemap does not name it.
    switch(stack, GEOM, False)
    assert (stack.dist / GEOM / "index.html").is_file()
    assert f"{origin}/geomforms1/" not in listed()
    assert f"<loc>{origin}/formen1/</loc>" in listed()


def test_the_form_of_a_new_challenge_is_filled_from_a_template(
    stack: dev.Stack,  # noqa: F811
) -> None:
    page = stack.moderation_page()
    overview = page.get(None, {})
    assert overview is not None
    for name in challenge.templates():
        assert f'href="/mod/?neu={name}"' in overview.html
    new = page.get(None, {"neu": ["formen"]})
    assert new is not None and new.status == 200
    assert 'name="generator"' in new.html
    assert "def generate(seed: int)" in new.html
    assert '<option value="exclusive" selected>' in new.html
    assert 'value="3"' in new.html and "Dreieck\nQuadrat\nKreis" in new.html
    assert page.get(None, {"neu": ["malen"]}) is None
    assert page.get(None, {"neu": ["formen", "leer"]}) is None


def test_a_challenge_made_on_the_page_shows_nowhere_until_it_is_switched_on(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    stack.score()
    answer = create(stack, BEGINNERS)
    assert answer.status == 200 and "formen1: made" in answer.html, answer.html
    kept = json.loads((stack.competitions / "formen1.json").read_text("utf-8"))
    assert kept["public"] is False and kept["task"] == "exclusive"
    assert kept["class_names"]["de"] == ["Dreieck", "Quadrat", "Kreis"]
    # The form's CRLF became LF; the facts are those of seed 0.
    assert "\r" not in kept["generator"]
    assert kept["facts"] == {
        "n_train": SMALL[0],
        "n_test": SMALL[1],
        "x_shape": [32, 32],
        "x_dtype": "uint8",
        "y_dtype": "uint8",
    }
    # Its moderation page is there, the site knows nothing of it. The page says so at the top,
    # and its way leads through the overview, never to /formen1/, which has no page (§45.2).
    hidden = stack.moderation_page().get("formen1", {})
    assert hidden is not None
    assert '<div class="hidden-note">' in hidden.html
    assert "formen1 ist nicht öffentlich." in hidden.html
    assert 'href="/formen1/"' not in hidden.html
    assert '<a href="/mod/">Moderation</a>' in hidden.html
    assert not (stack.board / "formen1").exists()
    assert "formen1" not in landing(stack)
    assert submit_to(stack, "formen1", "Ada", b"index,class\n") is None

    # Run 1, from the page, with one seed: its pictures can be looked at before the switch.
    drew = post(
        stack, "formen1", {"action": "draw", "after": "0", "confirm": "1"}
    )
    assert "Durchlauf 1 hat begonnen" in drew.html, drew.html
    assert [r.number for r in runs.history(stack.seeds, "formen1", False)] == [
        1
    ]
    record = json.loads((stack.seeds / "formen1" / "1.json").read_text("utf-8"))
    assert set(record) >= {"seed", "generator", "generator_sha256", "facts"}
    assert "train_seed" not in record
    assert record["generator"] == kept["generator"]
    assert (stack.base / "labels" / "formen1.1.csv").is_file()
    page = stack.moderation_page()
    listing = page.get("formen1", {})
    assert listing is not None
    assert 'src="/formen1/mod/?bild=preview-2.png"' in listing.html
    assert 'name="seed"' in listing.html
    assert 'name="train_seed"' not in listing.html
    assert page.get("formen1", {"bild": ["../formen1.json"]}) is None
    assert (stack.base / "tables" / "formen1.npz").is_file()
    assert not (stack.board / "formen1").exists()

    # Switched on: pages, landing page, submissions.
    assert "formen1: public" in switch(stack, "formen1", True).html
    shown = stack.moderation_page().get("formen1", {})
    assert shown is not None and "hidden-note" not in shown.html
    assert 'href="/formen1/"' in shown.html
    assert (stack.board / "formen1" / "index.html").is_file()
    assert (stack.board / "formen1" / "data" / "formen1.npz").is_file()
    board = (stack.board / "formen1" / "index.html").read_text("utf-8")
    assert "Dreieck (Klasse <code>0</code>)" in board
    assert 'href="/formen1/"' in landing(stack)
    rows = SMALL[1]
    accepted = submit_to(
        stack, "formen1", "Ada", csv_bytes((i, 0) for i in range(rows))
    )
    assert accepted is not None and accepted.status == 200, accepted.html
    stack.work()
    stack.score()
    board = (stack.board / "formen1" / "index.html").read_text("utf-8")
    assert "Ada" in board

    # Switched off again: gone from the site, the run and the submission stay.
    assert "formen1: not public" in switch(stack, "formen1", False).html
    assert not (stack.board / "formen1").exists()
    assert 'href="/formen1/"' not in landing(stack)
    assert submit_to(stack, "formen1", "Bob", b"index,class\n") is None


def test_a_regression_made_on_the_page_takes_values(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    stack.score()
    create(stack, AREA)
    post(stack, "flaeche1", {"action": "draw", "after": "0", "confirm": "1"})
    switch(stack, "flaeche1", True)
    rows = SMALL[1]
    refused = submit_to(
        stack, "flaeche1", "Ada", csv_bytes((i, 0) for i in range(rows))
    )
    assert refused is not None and refused.status == 422  # a class column
    good = csv_bytes(((i, 140.5) for i in range(rows)), header="index,target")
    accepted = submit_to(stack, "flaeche1", "Ada", good)
    assert accepted is not None and accepted.status == 200, accepted.html
    stack.work()
    stack.score()
    board = json.loads(
        (stack.board / "flaeche1" / "leaderboard.json").read_text("utf-8")
    )
    [row] = board["results"]
    assert row["participant"] == "Ada" and row["mse"] > 0
    assert "accuracy" not in row


def test_the_page_makes_nothing_that_is_no_challenge(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    taken = create(stack, BEGINNERS, slug=GEOM)
    assert "Nichts angelegt: slug: taken" in taken.html
    # What was typed stays in the form.
    assert "def generate(seed: int)" in taken.html
    one_class = create(stack, BEGINNERS, size="1")
    assert "Nichts angelegt: size: 2 to" in one_class.html
    names = create(stack, BEGINNERS, names_de="Dreieck\r\nQuadrat")
    assert "class_names.de: 3 names" in names.html
    unticked = post(stack, None, {"action": "create", **form_values(BEGINNERS)})
    assert "Nichts angelegt: Das Häkchen fehlte." in unticked.html
    assert list(stack.competitions.iterdir()) == []
    # A generator that fails: nothing is made, and the page says what it said, for seed 0.
    failing = create(
        stack,
        BEGINNERS,
        generator="def generate(seed):\r\n    return 1 / seed\r\n",
    )
    assert "formen1: the generator failed (ZeroDivisionError)" in failing.html
    assert not (stack.competitions / "formen1.json").exists()
    note = stack.moderation_page().result_note(None, create=True)
    assert "ZeroDivisionError: division by zero" in note
    assert "File &quot;generator.py&quot;, line 2, in generate" in note
    # One that draws what the task does not take: said with the array.
    wrong = create(
        stack,
        BEGINNERS,
        generator=small_generator("flaeche").replace("\n", "\r\n"),
    )
    assert "y_train: whole numbers" in wrong.html
    # One of this repository's (§47.6) has a switch and its form, but is never deleted.
    page = stack.moderation_page()
    fields = {
        "token": page.token,
        "action": "delete",
        "competition": GEOM,
        "confirm": "1",
    }
    assert page.post(None, {k: [v] for k, v in fields.items()}) is None
    edit_page = page.get(GEOM, {"bearbeiten": ["1"]})
    assert (
        edit_page is not None
        and "geomforms1: exklusiv, 2 Klassen." in edit_page.html
    )
    own = page.get(GEOM, {})
    assert own is not None
    for action in ("create", "public", "reset", "delete", "edit"):
        assert f'value="{action}"' not in own.html, action
    assert 'href="/mod/"' in own.html and "?bearbeiten=1" in own.html
    assert competitions.find(stack.competitions, GEOM, public_only=True)


# ------------------------------------------------------------------- changed


def test_texts_change_and_no_run_ends(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    stack.score()
    create(stack, SMALLEST)
    post(stack, "leer1", {"action": "draw", "after": "0", "confirm": "1"})
    page = stack.moderation_page().get("leer1", {"bearbeiten": ["1"]})
    assert page is not None and 'value="edit"' in page.html
    assert "leer1: exklusiv, 2 Klassen." in page.html
    answer = edit(
        stack,
        "leer1",
        SMALLEST,
        summary_de="Hell gegen dunkel.",
        names_en="black\r\nwhite",
    )
    assert "leer1: saved" in answer.html, answer.html
    assert "ended" not in answer.html
    kept = competitions.entry(stack.competitions, "leer1")
    assert kept is not None and kept.summary["de"] == "Hell gegen dunkel."
    assert kept.class_names["en"] == ("black", "white")
    assert runs.current(runs.history(stack.seeds, "leer1", False)) is not None
    # The entry as it was is kept.
    [version] = (stack.competitions / competitions.VERSIONS).iterdir()
    assert json.loads(version.read_text("utf-8"))["summary"] == {}
    # The same again changes nothing.
    again = edit(
        stack,
        "leer1",
        SMALLEST,
        summary_de="Hell gegen dunkel.",
        names_en="black\r\nwhite",
    )
    assert "leer1: nothing changed" in again.html


def test_a_new_generator_ends_the_run_only_when_asked_and_the_next_draws_with_it(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    stack.score()
    create(stack, SMALLEST)
    post(stack, "leer1", {"action": "draw", "after": "0", "confirm": "1"})
    switch(stack, "leer1", True)
    before = competitions.entry(stack.competitions, "leer1")
    assert before is not None
    darker = small_generator("leer").replace("> 127.5", "> 100.5")
    refused = edit(stack, "leer1", SMALLEST, generator=darker)
    assert "run 1 is going" in refused.html, refused.html
    assert competitions.entry(stack.competitions, "leer1") == before

    ended = post(
        stack,
        "leer1",
        {
            "action": "edit",
            "competition": "leer1",
            "confirm": "1",
            "end": "1",
            **edit_values(SMALLEST, generator=darker),
        },
    )
    assert "leer1: saved, run 1 ended" in ended.html, ended.html
    history = runs.history(stack.seeds, "leer1", False)
    assert runs.current(history) is None and history[0].until is not None
    # No run is going: the page says so, and nothing that needs pictures is there.
    board = (stack.board / "leer1" / "index.html").read_text("utf-8")
    assert "Durchlauf 1 ist am" in board and "zu Ende gegangen" in board
    for gone in ("submit/index.html", "data/index.html", "data/leer1.npz"):
        assert not (stack.board / "leer1" / gone).exists(), gone
    # A submission now belongs to no run.
    assert runs.run_of(history, "2100-01-01T00:00:00+00:00") == 0

    # Run 2 is drawn with the new generator; run 1's file keeps the old one.
    drew = post(
        stack, "leer1", {"action": "draw", "after": "1", "confirm": "1"}
    )
    assert "Durchlauf 2 hat begonnen" in drew.html, drew.html
    one = json.loads((stack.seeds / "leer1" / "1.json").read_text("utf-8"))
    two = json.loads((stack.seeds / "leer1" / "2.json").read_text("utf-8"))
    assert one["generator"] == before.generator and two["generator"] == darker
    assert one["seed"] != two["seed"] and "until" in one
    assert (stack.board / "leer1" / "submit" / "index.html").is_file()


def test_a_run_of_a_challenge_is_drawn_again_from_its_own_record(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    stack.score()
    create(stack, SMALLEST)
    post(stack, "leer1", {"action": "draw", "after": "0", "confirm": "1"})
    labels = stack.base / "labels" / "leer1.1.csv"
    pictures = stack.base / "tables" / "leer1.npz"
    kept = labels.read_bytes(), pictures.read_bytes()
    labels.unlink()
    pictures.unlink()
    said, well = carried(stack)
    assert well and "leer1: run 1 completed" in said, said
    assert (labels.read_bytes(), pictures.read_bytes()) == kept


def test_the_draw_keeps_geomforms1_among_the_challenges_once(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    """§47.6: the first run of the draw keeps this repository's challenge in the directory of
    the challenges; its runs go on as they were, and from then on that entry is it."""
    stack.score()
    said, well = carried(stack)
    assert well and f"{GEOM}: kept in the directory of the challenges" in said
    kept = competitions.entry(stack.competitions, GEOM)
    assert kept is not None and kept.brought_first_run and kept.public
    assert runs.history(stack.seeds, GEOM) == [runs.Run(1)]
    said, well = carried(stack)
    assert well and not any("kept in" in line for line in said)
    # Changed like any other; the page and the scorer read that one.
    answer = post(
        stack,
        GEOM,
        {
            "action": "edit",
            "competition": GEOM,
            "confirm": "1",
            **{
                **edit_values(
                    ("geomforms1", GEOM), summary_de="Dreiecke, Quadrate."
                ),
                "generator": kept.generator,
                "example": kept.example,
            },
        },
    )
    assert f"{GEOM}: saved" in answer.html, answer.html
    contest = competitions.find(stack.competitions, GEOM)
    assert (
        contest is not None
        and contest.COMPETITION.summary["de"] == "Dreiecke, Quadrate."
    )
    assert runs.current(runs.history(stack.seeds, GEOM)) == runs.Run(1)


# --------------------------------------------------------------------- reset


def test_a_reset_puts_history_and_labels_aside_and_leaves_no_run(
    stack: dev.Stack,  # noqa: F811
    fast: None,
    labels: dict[int, int],
) -> None:
    stack.score()
    typed = {"seed": "1" + "2" * 24}
    first = stack.draw(GEOM, 1, chosen=typed)
    assert first is not None and first.number == 2
    before = json.loads((stack.seeds / GEOM / "2.json").read_text("utf-8"))

    answer = post(
        stack,
        None,
        {"competition": GEOM, "action": "reset", "after": "2", "confirm": "1"},
    )
    assert f"{GEOM}: reset, no run" in answer.html, answer.html
    assert runs.history(stack.seeds, GEOM) == []
    aside = list((stack.seeds / runs.RETIRED).iterdir())
    assert [p.name.split("-")[0] for p in aside] == [GEOM]
    assert json.loads((aside[0] / "2.json").read_text("utf-8")) == before
    shelf = list((stack.base / "labels" / "retired").iterdir())
    assert [p.name for p in shelf[0].iterdir()] == [f"{GEOM}.2.csv"]
    assert (stack.seeds / GEOM / runs.RESET).is_file()
    page = (stack.board / GEOM / "index.html").read_text("utf-8")
    assert "Noch kein Durchlauf" in page
    for gone in ("submit/index.html", "data/index.html", "data/geomforms1.npz"):
        assert not (stack.board / GEOM / gone).exists(), gone
    assert "Noch kein Durchlauf" in landing(stack)

    # A seed the put-aside run had is a seed a run had: its training pictures were public.
    repeated = post(
        stack,
        GEOM,
        {
            "action": "draw",
            "after": "0",
            "confirm": "1",
            "seed": typed["seed"],
        },
    )
    assert "Nichts gezogen" in repeated.html, repeated.html

    one = stack.draw(GEOM, 0)
    assert one is not None and one.number == 1 and one.since is not None
    assert runs.history(stack.seeds, GEOM) == [one]
    assert (stack.base / "labels" / f"{GEOM}.1.csv").is_file()
    assert (stack.board / GEOM / "data" / "geomforms1.npz").is_file()
    assert runs.run_of([one], "2000-01-01T00:00:00+00:00") == 0


def test_a_reset_that_was_overtaken_does_nothing(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    stack.score()
    answer = post(
        stack,
        None,
        {"competition": GEOM, "action": "reset", "after": "5", "confirm": "1"},
    )
    assert "Seit dem Laden dieser Seite" in answer.html
    assert not (stack.seeds / runs.RETIRED).exists()
    assert runs.history(stack.seeds, GEOM) == [runs.Run(1)]


def test_on_the_server_the_page_only_asks(
    stack: dev.Stack,  # noqa: F811
    tmp_path: Path,
) -> None:
    """Without a desk the page leaves the request for the draw and says so; the draw without a
    place for challenges does not make one."""
    from service import mod

    folder = tmp_path / "competitions"
    folder.mkdir()
    for place in ("tables", "labels"):
        (stack.base / place).mkdir(exist_ok=True)
    page = mod.Mod(
        stack.base / "worker-clone",
        stack.site,
        draws=stack.draws,
        folder=folder,
        tables=stack.base / "tables",
    )
    fields = {
        "token": page.token,
        "action": "create",
        "confirm": "1",
        **form_values(AREA),
    }
    answer = page.post(None, {name: [value] for name, value in fields.items()})
    assert answer is not None
    assert "Angefordert: flaeche1 wird angelegt" in answer.html
    # Its page is named as a link, and while the server works on it, the overview says so and
    # loads itself again, with a GET of its own address (§45.3).
    link = '<a href="/flaeche1/mod/">/flaeche1/mod/</a>'
    assert f"steht er unter {link};" in answer.html
    refresh = f'<meta http-equiv="refresh" content="{mod.REFRESH}; url=/mod/">'
    overview, other = page.get(None, {}), page.get(GEOM, {})
    assert overview is not None and other is not None
    for html in (answer.html, overview.html):
        assert refresh in html
        assert '<div class="answer waiting" role="status">' in html
        assert f"<li>flaeche1 anlegen, danach unter {link}</li>" in html
    # A competition's page waits only for what is its own.
    assert "http-equiv" not in other.html
    [(_, record)] = draws.read_all(stack.draws)
    assert record is not None and record["action"] == "create"
    assert record["fields"]["slug"] == "flaeche1"
    assert record["fields"]["class_names"] == {}
    assert "\r" not in record["fields"]["generator"]
    said, well = draw.carry_out(
        stack.draws,
        stack.seeds,
        stack.base / "worker-clone",
        stack.base / "labels",
        stack.base / "tables",
        stack.dist,
        stack.board,
        stack.site,
    )
    assert not well and len(said) == 1
    assert "no place for challenges" in said[0]
    assert draws.read_all(stack.draws) == []
    # Nothing waits any more: the page stays.
    after = page.get(None, {})
    assert after is not None
    assert "http-equiv" not in after.html and "waiting" not in after.html


def test_a_refused_generator_ends_the_draw_well_and_a_missing_unit_does_not(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    """A generator's own error refuses the request, and the page says why: the draw went well,
    and the watch of the server is not woken for a slip in a form. A generator that cannot run
    at all is this machine's fault: the draw fails (§47.12)."""
    from service import mod

    stack.score()
    assert carried(stack)[1]  # geomforms1 into the directory of the challenges
    page = mod.Mod(
        stack.base / "worker-clone",
        stack.site,
        draws=stack.draws,
        folder=stack.competitions,
        tables=stack.base / "tables",
    )

    def ask(**changed: str) -> None:
        fields = {
            "token": page.token,
            "action": "create",
            "confirm": "1",
            **form_values(BEGINNERS, **changed),
        }
        assert page.post(None, {k: [v] for k, v in fields.items()}) is not None

    def results() -> list[dict[str, Any]]:
        return json.loads(
            (stack.base / "tables" / draw.REQUESTS).read_text("utf-8")
        )["results"]

    ask(generator="def generate(seed):\r\n    return 1 / seed\r\n")
    said, well = carried(stack)
    assert well, said
    assert said == ["formen1: the generator failed (ZeroDivisionError)"]
    assert results()[0]["ok"] is False
    assert "ZeroDivisionError" in results()[0]["said"]
    ask()
    said, well = draw.carry_out(
        stack.draws,
        stack.seeds,
        stack.base / "worker-clone",
        stack.base / "labels",
        stack.base / "tables",
        stack.dist,
        stack.board,
        stack.site,
        folder=stack.competitions,
        runner=draw.no_runner,
    )
    assert not well
    assert "formen1: the generator failed (unit)" in said
    assert results()[0]["said"].startswith("generate(0): unit")
    assert not (stack.competitions / "formen1.json").exists()


def test_the_overview_lists_every_competition_with_its_forms(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    """/mod/ (§45, §47): every competition with task, run, submissions and switch; per
    competition the forms that switch, reset and delete it, and the templates to make one.
    Since §45.1 the switch is a lock in the row and each form waits in a dialog that a button of
    the row opens, without a script."""
    stack.score()
    create(stack, BEGINNERS)
    page = stack.moderation_page()
    answer = page.get(None, {})
    assert answer is not None and answer.status == 200
    html = answer.html
    for slug in (GEOM, "formen1"):
        assert f'href="/{slug}/mod/"' in html
        assert (
            f'commandfor="ask-public-{slug}" command="show-modal" aria-haspopup="dialog"'
            in html
        )
    assert "exklusiv, 3 Klassen" in html and "exklusiv, 2 Klassen" in html
    # The lock says what the site does: open for geomforms1, shut for the new one.
    assert (
        'class="lock on"' in html
        and 'aria-label="geomforms1: öffentlich. Umstellen"' in html
    )
    assert 'aria-label="formen1: nicht öffentlich. Umstellen"' in html
    # geomforms1 (§47.6): a run to reset and a switch, no delete.
    assert 'id="reset-geomforms1"' in html and 'id="public-geomforms1"' in html
    assert 'id="delete-geomforms1"' not in html
    assert 'commandfor="ask-delete-geomforms1"' not in html
    assert 'id="public-formen1"' in html and 'id="delete-formen1"' in html
    assert 'id="reset-formen1"' not in html
    assert 'commandfor="ask-reset-formen1"' not in html
    # Every form of the overview waits in a dialog, one in each, and each button opens one there
    # is; nothing on the page is a script.
    dialogs = re.findall(r"<dialog .*?</dialog>", html, re.S)
    assert len(dialogs) == 4
    assert [d.count("<form") for d in dialogs] == [1, 1, 1, 1]
    assert html.count("<form") == 4
    opened = set(re.findall(r'commandfor="([^"]+)" command="show-modal"', html))
    assert opened == set(re.findall(r'<dialog id="([^"]+)"', html))
    for ident in opened:
        assert f'commandfor="{ident}" command="close"' in html
    assert "<script" not in html
    assert page.get(None, {"x": ["1"]}) is None
    from service import mod

    assert mod.owns("/mod/") and mod.owns("/mod")
    assert mod.owns("/geomforms1/mod/")
    assert not mod.owns("/mod/x") and not mod.owns("/a/b/mod/")


def test_an_overview_that_cannot_ask_shows_the_lock_and_no_button(
    stack: dev.Stack,  # noqa: F811
) -> None:
    """Without a place for requests the overview only reads (§45.1): the lock is a picture with
    its state for a screen reader, and there is no button and no dialog."""
    from service import mod

    stack.score()
    page = mod.Mod(
        stack.base / "worker-clone",
        stack.site,
        folder=stack.competitions,
        tables=stack.base / "tables",
    )
    answer = page.get(None, {})
    assert answer is not None and answer.status == 200
    html = answer.html
    assert '<span class="lock on" role="img" aria-label="öffentlich">' in html
    assert (
        "<button" not in html and "<dialog" not in html and "<form" not in html
    )
    assert 'class="act"' not in html


def test_a_challenge_is_deleted_only_off_the_site_and_its_slug_stays_taken(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    stack.score()
    create(stack, BEGINNERS)
    post(stack, "formen1", {"action": "draw", "after": "0", "confirm": "1"})
    switch(stack, "formen1", True)
    page = stack.moderation_page()
    listing = page.get(None, {})
    assert listing is not None and 'id="delete-formen1"' not in listing.html
    refused = post(
        stack,
        None,
        {"competition": "formen1", "action": "delete", "confirm": "1"},
    )
    assert "public, not deleted" in refused.html
    assert (stack.competitions / "formen1.json").is_file()

    switch(stack, "formen1", False)
    unticked = post(stack, None, {"competition": "formen1", "action": "delete"})
    assert "Nichts gelöscht: Das Häkchen fehlte." in unticked.html
    gone = post(
        stack,
        None,
        {"competition": "formen1", "action": "delete", "confirm": "1"},
    )
    assert "formen1: deleted, put aside" in gone.html, gone.html
    assert not (stack.competitions / "formen1.json").exists()
    assert [
        p.name.split("-")[0]
        for p in (stack.competitions / ".retired").iterdir()
    ] == ["formen1"]
    assert competitions.find(stack.competitions, "formen1") is None
    assert stack.moderation_page().get("formen1", {}) is None
    assert not (stack.base / "tables" / "formen1.npz").exists()
    assert not (stack.base / "labels" / "formen1.1.csv").exists()
    assert list((stack.seeds / runs.RETIRED).iterdir())
    again = create(stack, BEGINNERS)
    assert "Nichts angelegt: slug: taken" in again.html


def test_the_rule_of_five_ranks_a_regression_by_its_own_metrics() -> None:
    """The desk's rule (tools/moderate.py, §4.9) keeps a team's best and newest: for a
    regression the smallest MSE is the best (§43.7, §47.2)."""
    import moderate

    rows = [
        {
            "key": "ada",
            "id": f"{i:02d}",
            "valid": True,
            "submitted": f"2026-11-23T10:{i:02d}:00+00:00",
            "mse": mse,
            "mae": mse,
        }
        for i, mse in enumerate([9.0, 1.0, 5.0, 3.0, 7.0, 2.0, 8.0])
    ]
    dropped = {row["id"] for row in moderate.to_drop(rows)}
    # Kept: the four smallest MSE (01, 05, 03, 02) and the newest (06).
    assert dropped == {"00", "04"}

"""Competitions made on the moderation page, and the reset (DEVELOPMENT_PLAN.md §43.6, §43.7),
across the whole local stand: the page leaves a request, the draw carries it out, the scorer
writes what the site shows, and the service takes submissions for what is public.

The draws use stand-ins for the generators, which give a set at once; tests/test_kinds.py draws
with the real ones.
"""

from __future__ import annotations

import json
import os
import random
from pathlib import Path
from typing import Any

import dev
import make_data
import numpy as np
import pytest
import rules
from conftest import AREA, BEGINNERS, csv_bytes, form
from test_runs import fake_generate, stack  # noqa: F401  (a fixture)

import kinds
from service import competitions, draw, draws, runs
from service.app import App

GEOM = "geomforms1"


def generate(
    slug: str, train: int, test: int, train_seed: int, test_seed: int
) -> dict[str, bytes]:
    """A stand-in for every competition: the code one's from tests/test_runs.py, and for one
    made on the page six training pictures and the labels its contract asks for, from the test
    seed."""
    if slug == GEOM:
        return fake_generate(slug, train, test, train_seed, test_seed)
    contract = kinds.KINDS[
        "formen" if slug.startswith("formen") else "flaeche"
    ].contract({"formen": ["dreieck", "quadrat", "kreis"]})
    rng = random.Random(test_seed)
    if contract.classes:
        values: list[Any] = [
            rng.randrange(contract.classes) for _ in range(contract.rows)
        ]
        y_train = np.array([0, 1, 2, 0, 1, 2], np.uint8)
    else:
        values = [round(rng.uniform(60, 220), 2) for _ in range(contract.rows)]
        y_train = np.linspace(60, 220, 6).astype(np.float32)
    arrays = {
        "x_train": np.full((6, 32, 32), train_seed % 200, np.uint8),
        "y_train": y_train,
        "x_test": np.zeros((contract.rows, 32, 32), np.uint8),
    }
    return {
        f"{slug}.npz": make_data.npz_bytes(arrays),
        "ground_truth.csv": contract.write(values),
    }


@pytest.fixture
def fast(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every draw of the stand with the stand-in: the desk's at once, and the requests'."""
    real_draw = dev.Stack.draw
    real_carry = draw.carry_out

    def quick(self: dev.Stack, *args: Any, **kwargs: Any) -> Any:
        kwargs.setdefault("generate", generate)
        return real_draw(self, *args, **kwargs)

    def carry(*args: Any, **kwargs: Any) -> tuple[list[str], bool]:
        kwargs.setdefault("generate", generate)
        return real_carry(*args, **kwargs)

    monkeypatch.setattr(dev.Stack, "draw", quick)
    monkeypatch.setattr(draw, "carry_out", carry)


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


def create(stand: dev.Stack, definition: dict) -> Any:
    params = definition["params"]
    fields = {
        "action": "create",
        "confirm": "1",
        "kind": definition["kind"],
        "slug": definition["slug"],
        "title_de": definition["title"]["de"],
        "title_en": definition["title"]["en"],
        **{f"shape_{shape}": "1" for shape in params.get("formen", [])},
        **{
            name: "1"
            for name in ("stoerkreise", "kontrast")
            if params.get(name)
        },
    }
    return post(stand, None, fields)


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


def test_a_definition_is_kept_and_read_back(tmp_path: Path) -> None:
    definition = kinds.checked(
        {**BEGINNERS, "created": "2026-11-23T10:00:00+00:00"}
    )
    competitions.write(tmp_path, definition)
    kept = tmp_path / "formen1.json"
    assert kept.stat().st_mode & 0o777 == competitions.MODE
    assert competitions.read_all(tmp_path) == ([definition], [])
    contest = competitions.find(tmp_path, "formen1")
    assert contest is not None and not contest.public
    assert competitions.find(tmp_path, "formen1", public_only=True) is None
    assert [c.slug for c in competitions.every(tmp_path)] == [GEOM, "formen1"]
    switched = competitions.published(tmp_path, "formen1", True)
    assert switched is not None and switched.public
    assert competitions.find(tmp_path, "formen1", public_only=True) is not None


def test_what_is_no_definition_is_left_out_and_said(tmp_path: Path) -> None:
    good = kinds.checked(AREA)
    competitions.write(tmp_path, good)
    (tmp_path / "Bad.json").write_text("{}")
    (tmp_path / "other.json").write_text(
        json.dumps({**AREA, "slug": "flaeche2"})
    )
    (tmp_path / "broken.json").write_text("{")
    (tmp_path / "big.json").write_bytes(b" " * (competitions.MAX + 1))
    (tmp_path / "linked.json").symlink_to(tmp_path / "flaeche1.json")
    (tmp_path / "geomforms1.json").write_text(
        json.dumps({**AREA, "slug": GEOM})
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
        "geomforms1.json",
        "folder.json",
    }
    assert said["other.json"] == "names another slug"
    assert said["geomforms1.json"] == "slug: taken"


# ------------------------------------------------------------- made on the page


def test_a_competition_made_on_the_page_shows_nowhere_until_it_is_switched_on(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    stack.score()
    answer = create(stack, BEGINNERS)
    assert answer.status == 200 and "formen1: made" in answer.html
    kept = json.loads((stack.competitions / "formen1.json").read_text("utf-8"))
    assert kept["public"] is False and kept["params"]["formen"] == [
        "dreieck",
        "quadrat",
        "kreis",
    ]
    # Its moderation page is there, the site knows nothing of it.
    assert stack.moderation_page().get("formen1", {}) is not None
    assert not (stack.board / "formen1").exists()
    assert "formen1" not in landing(stack)
    assert submit_to(stack, "formen1", "Ada", b"index,class\n") is None

    # Run 1, from the page: its pictures can be looked at before the switch.
    drew = post(
        stack,
        "formen1",
        {"action": "draw", "after": "0", "confirm": "1"},
    )
    assert "Durchlauf 1 hat begonnen" in drew.html, drew.html
    assert runs.history(stack.seeds, "formen1", False)[0].number == 1
    assert (stack.base / "labels" / "formen1.1.csv").is_file()
    page = stack.moderation_page()
    listing = page.get("formen1", {})
    assert listing is not None
    assert 'src="/formen1/mod/?bild=preview-2.png"' in listing.html
    sheet = page.get("formen1", {"bild": ["preview-2.png"]})
    assert sheet is not None and sheet.body.startswith(b"\x89PNG")
    assert page.get("formen1", {"bild": ["../formen1.json"]}) is None
    # The pictures lie next to the tables, out of the web server's reach, until the switch.
    assert (stack.base / "tables" / "formen1.npz").is_file()
    assert not (stack.board / "formen1").exists()

    # Switched on: pages, landing page, submissions.
    on = post(
        stack,
        None,
        {
            "competition": "formen1",
            "action": "public",
            "public": "1",
            "confirm": "1",
        },
    )
    assert "formen1: public" in on.html
    assert (stack.board / "formen1" / "index.html").is_file()
    assert (stack.board / "formen1" / "data" / "formen1.npz").is_file()
    assert 'href="/formen1/"' in landing(stack)
    contract = competitions.find(stack.competitions, "formen1")
    assert contract is not None
    rows = contract.CONTRACT.rows
    accepted = submit_to(
        stack, "formen1", "Ada", csv_bytes((i, 0) for i in range(rows))
    )
    assert accepted is not None and accepted.status == 200, accepted.html
    stack.work()
    stack.score()
    board = (stack.board / "formen1" / "index.html").read_text("utf-8")
    assert "Ada" in board

    # Switched off again: gone from the site, the run and the submission stay.
    off = post(
        stack,
        None,
        {
            "competition": "formen1",
            "action": "public",
            "public": "0",
            "confirm": "1",
        },
    )
    assert "formen1: not public" in off.html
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
    post(
        stack,
        None,
        {
            "competition": "flaeche1",
            "action": "public",
            "public": "1",
            "confirm": "1",
        },
    )
    contest = competitions.find(stack.competitions, "flaeche1")
    assert contest is not None
    rows = contest.CONTRACT.rows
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
    assert (
        row["participant"] == "Ada"
        and row["rmse"] > 0
        and "accuracy" not in row
    )


def test_the_page_makes_nothing_that_is_no_definition(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    taken = create(stack, {**BEGINNERS, "slug": GEOM})
    assert "Nichts angelegt: slug: taken" in taken.html
    one_shape = create(stack, {**BEGINNERS, "params": {"formen": ["kreis"]}})
    assert "Nichts angelegt: formen: at least two" in one_shape.html
    unticked = post(
        stack,
        None,
        {"action": "create", "kind": "formen", "slug": "formen1"},
    )
    assert "Nichts angelegt: Das Häkchen fehlte." in unticked.html
    assert list(stack.competitions.iterdir()) == []
    # A competition of this repository has no switch: the page has no such form for it.
    page = stack.moderation_page()
    fields = {
        "token": page.token,
        "action": "public",
        "competition": GEOM,
        "public": "0",
        "confirm": "1",
    }
    assert page.post(None, {k: [v] for k, v in fields.items()}) is None
    # Nor can it be deleted, and the slug page has none of the overview's forms.
    fields = {**fields, "action": "delete"}
    del fields["public"]
    assert page.post(None, {k: [v] for k, v in fields.items()}) is None
    own = page.get(GEOM, {})
    assert own is not None
    for action in ("create", "public", "reset", "delete"):
        assert f'value="{action}"' not in own.html, action
    assert 'href="/mod/"' in own.html
    assert competitions.find(stack.competitions, GEOM, public_only=True)


# --------------------------------------------------------------------- reset


def test_a_reset_puts_history_and_labels_aside_and_leaves_no_run(
    stack: dev.Stack,  # noqa: F811
    fast: None,
    labels: dict[int, int],
) -> None:
    stack.score()
    typed = {"train_seed": "1" + "2" * 24, "test_seed": "3" + "4" * 24}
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
    # Nothing that needs a run is served from the scorer's tree, and the page says so.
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
            "test_seed": typed["train_seed"],
        },
    )
    assert "Nichts gezogen" in repeated.html, repeated.html

    # Run 1, drawn, with its beginning; a submission from before it stands nowhere.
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
    place for competitions does not make one."""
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
        "kind": "flaeche",
        "slug": "flaeche1",
        "title_de": "Fläche",
        "title_en": "Area",
    }
    answer = page.post(None, {name: [value] for name, value in fields.items()})
    assert (
        answer is not None
        and "Angefordert: flaeche1 wird angelegt" in answer.html
    )
    [(_, record)] = draws.read_all(stack.draws)
    assert record == {
        "action": "create",
        "definition": {
            "slug": "flaeche1",
            "kind": "flaeche",
            "params": {"stoerkreise": False, "kontrast": False},
            "title": {"de": "Fläche", "en": "Area"},
            "summary": {},
        },
    }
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
    assert "no place for competitions" in said[0]
    assert draws.read_all(stack.draws) == []


def test_the_overview_lists_every_competition_with_its_forms(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    """/mod/ (§45): every competition with kind, run, submissions and switch; per competition
    the forms that switch, reset and delete it, and one form per kind to make a new one."""
    stack.score()
    create(stack, BEGINNERS)
    page = stack.moderation_page()
    answer = page.get(None, {})
    assert answer is not None and answer.status == 200
    html = answer.html
    for slug in (GEOM, "formen1"):
        assert f'href="/{slug}/mod/"' in html
        assert f'id="manage-{slug}"' in html
    assert html.count('action="/mod/"') >= 4
    # geomforms1 has a run to reset and no switch; formen1 a switch and a delete, no reset.
    assert (
        'id="reset-geomforms1"' in html and 'id="public-geomforms1"' not in html
    )
    assert 'id="public-formen1"' in html and 'id="delete-formen1"' in html
    assert 'id="reset-formen1"' not in html
    assert 'value="create"' in html and 'name="kind" value="flaeche"' in html
    assert page.get(None, {"x": ["1"]}) is None
    # The handler takes /mod/ and leads /mod there.
    from service import mod

    assert (
        mod.owns("/mod/") and mod.owns("/mod") and mod.owns("/geomforms1/mod/")
    )
    assert not mod.owns("/mod/x") and not mod.owns("/a/b/mod/")


def test_a_competition_is_deleted_only_off_the_site_and_its_slug_stays_taken(
    stack: dev.Stack,  # noqa: F811
    fast: None,
) -> None:
    stack.score()
    create(stack, BEGINNERS)
    post(stack, "formen1", {"action": "draw", "after": "0", "confirm": "1"})
    post(
        stack,
        None,
        {
            "competition": "formen1",
            "action": "public",
            "public": "1",
            "confirm": "1",
        },
    )
    page = stack.moderation_page()
    listing = page.get(None, {})
    assert listing is not None and 'id="delete-formen1"' not in listing.html
    # A request that comes anyway, for a public one, is refused by the draw.
    refused = post(
        stack,
        None,
        {"competition": "formen1", "action": "delete", "confirm": "1"},
    )
    assert "public, not deleted" in refused.html
    assert (stack.competitions / "formen1.json").is_file()

    post(
        stack,
        None,
        {
            "competition": "formen1",
            "action": "public",
            "public": "0",
            "confirm": "1",
        },
    )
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
    # The slug stays taken: submissions and seeds put aside still carry it.
    again = create(stack, BEGINNERS)
    assert "Nichts angelegt: slug: taken" in again.html


def test_the_rule_of_five_ranks_a_regression_by_its_own_metrics() -> None:
    """The desk's rule (tools/moderate.py, §4.9) keeps a team's best and newest: for a
    regression the smallest RMSE is the best (§43.7)."""
    import moderate

    rows = [
        {
            "key": "ada",
            "id": f"{i:02d}",
            "valid": True,
            "submitted": f"2026-11-23T10:{i:02d}:00+00:00",
            "rmse": rmse,
            "mae": rmse,
        }
        for i, rmse in enumerate([9.0, 1.0, 5.0, 3.0, 7.0, 2.0, 8.0])
    ]
    dropped = {row["id"] for row in moderate.to_drop(rows)}
    # Kept: the four smallest RMSE (01, 05, 03, 02) and the newest (06).
    assert dropped == {"00", "04"}

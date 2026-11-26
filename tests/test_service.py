"""service/: what the web process accepts, counts and refuses; what the worker commits; what
the moderation keeps. The whole path over HTTP is tests/test_workflow.py.

Every rule is held once in the direction in which it has to refuse.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import stat
import subprocess
import threading
import unicodedata
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import moderate as moderation
import pytest
import rules
import sitelib
from conftest import csv_bytes, form
from sitelib import Site

from service import erasure, multipart, teams, worker
from service import store as ledger_store
from service.app import App
from service.store import Store


class Clock:
    def __init__(self, start: str = "2026-11-17T10:00:00+00:00") -> None:
        self.moment = dt.datetime.fromisoformat(start)

    def __call__(self) -> dt.datetime:
        self.moment += dt.timedelta(seconds=1)
        return self.moment


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def store(tmp_path: Path) -> Store:
    return Store(tmp_path / "state")


@pytest.fixture
def app(store: Store, staging_site: Site, clock: Any) -> App:
    return App(store, staging_site, now=clock)


@pytest.fixture
def good(ids: list[int]) -> bytes:
    return csv_bytes((i, 0) for i in ids)


def post(
    app: App,
    team: str,
    files: list[tuple[str, str, bytes]],
    lang: str | None = None,
    slug: str = "geomforms1",
) -> Any:
    fields = {"team": team, "terms": rules.TERMS_VERSION} | (
        {"lang": lang} if lang else {}
    )
    return app.submit(slug, *form(fields, files))


def queued(store: Store) -> list[dict]:
    return [
        json.loads((d / "meta.json").read_text(encoding="utf-8"))
        for d in sorted(store.queue.iterdir())
    ]


# ------------------------------------------------------------------------- team names


@pytest.mark.parametrize(
    "raw",
    [
        "Team Alpha",
        "  team   alpha ",
        "TEAM ALPHA",
        "Team\tAlpha",
        "team alpha",
    ],
)
def test_spellings_of_one_team_are_one_team(raw: Any) -> None:
    shown, key, problems = teams.normalise(raw)
    assert (key, problems) == ("team alpha", [])
    assert shown == " ".join(raw.split())


def test_composed_and_decomposed_letters_are_one_team() -> None:
    composed, decomposed = (
        "Café Müller",
        unicodedata.normalize("NFD", "Café Müller"),
    )
    assert composed != decomposed
    assert (
        teams.normalise(composed)[:2]
        == teams.normalise(decomposed)[:2]
        == ("Café Müller", "café müller")
    )


@pytest.mark.parametrize(
    ("raw", "why"),
    [
        ("", "sub.team.empty"),
        ("   ", "sub.team.empty"),
        ("x" * (rules.TEAM_MAX_LEN + 1), "sub.team.long"),
        ("a/b", "sub.team.chars"),
        ("..", "sub.team.chars"),
        ("a.b", "sub.team.chars"),
        ("a\\b", "sub.team.chars"),
        ("a\0b", "sub.team.chars"),
        ("<b>x</b>", "sub.team.chars"),
        ("team 🙂", "sub.team.chars"),
    ],
)
def test_a_name_that_could_be_a_path_or_markup_is_refused(
    raw: Any, why: Any
) -> None:
    shown, key, problems = teams.normalise(raw)
    assert (shown, key) == ("", "")
    assert [p.key for p in problems] == [why]


def test_the_longest_allowed_name_is_allowed() -> None:
    assert teams.normalise("x" * rules.TEAM_MAX_LEN)[2] == []
    assert teams.normalise("Müller-Team_2")[:2] == (
        "Müller-Team_2",
        "müller-team_2",
    )


# -------------------------------------------------------------------------- the form reader


def test_parts_come_back_byte_for_byte() -> None:
    binary = bytes(range(256)) + b"\r\n--not-the-boundary\r\n"
    crlf = b"index,class\r\n0,1\r\n"
    content_type, body = form(
        {"team": "Ünïcode Team", "lang": "de"},
        [("submission", "s.csv", crlf), ("code", "a.bin", binary)],
    )
    parts = {p.name: p for p in multipart.parse(content_type, body)}
    assert (
        parts["team"].data.decode() == "Ünïcode Team"
        and parts["team"].filename is None
    )
    assert (parts["submission"].filename, parts["submission"].data) == (
        "s.csv",
        crlf,
    )
    assert parts["code"].data == binary


def test_an_empty_file_input_is_a_part_with_an_empty_name() -> None:
    parts = multipart.parse(*form({}, [("environment", "", b"")]))
    assert [(p.name, p.filename, p.data) for p in parts] == [
        ("environment", "", b"")
    ]


@pytest.mark.parametrize(
    "damage",
    [
        lambda ct, body: ("text/plain", body),
        lambda ct, body: ("multipart/form-data", body),
        lambda ct, body: (
            ct,
            body.replace(b"--\r\n", b""),
        ),  # no closing boundary
        lambda ct, body: (ct, b"preamble\r\n" + body),
        lambda ct, body: (ct, body.replace(b'name="team"', b"")),
        lambda ct, body: (
            ct,
            body.replace(
                b"Content-Disposition: form-data",
                b"Content-Disposition: attachment",
            ),
        ),
        lambda ct, body: (
            ct,
            body.replace(
                b"\r\n\r\nx", b"\r\nContent-Transfer-Encoding: base64\r\n\r\nx"
            ),
        ),
        lambda ct, body: (
            ct,
            body.replace(b"Content-Disposition", b" Content-Disposition"),
        ),
        lambda ct, body: (
            ct,
            body.replace(b"form-data; name", b"form-data; \xff name"),
        ),
    ],
)
def test_a_body_that_is_not_a_form_is_refused(damage: Any) -> None:
    content_type, body = form({"team": "x"}, [])
    assert multipart.parse(content_type, body)
    with pytest.raises(multipart.BadRequest):
        multipart.parse(*damage(content_type, body))


def test_more_parts_than_any_form_has_are_refused() -> None:
    content_type, body = form(
        {}, [("code", f"f{n}.py", b"x") for n in range(multipart.MAX_PARTS + 1)]
    )
    with pytest.raises(multipart.BadRequest):
        multipart.parse(content_type, body)


# ------------------------------------------------------------------ accepting and refusing


def test_a_file_of_model_outputs_is_a_field_the_form_does_not_have(
    app: App, store: Store, good: bytes
) -> None:
    """margins.csv was dropped on the owner's word of 2026-11-18. A request that still brings the
    field is one this service does not know, like any other made-up field: refused, nothing kept."""
    response = post(
        app,
        "Team Alpha",
        [("submission", "s.csv", good), ("margins", "m.csv", b"index,score\n")],
    )
    assert response.status == 400
    assert queued(store) == [] and store.totals("geomforms1") == (0, 0)


def test_a_good_submission_is_queued_whole_and_answered_in_the_page_language(
    app: App, store: Store, good: bytes
) -> None:
    code = b"print('hello')\n"
    response = post(
        app,
        "Team Alpha",
        [
            ("submission", "whatever.csv", good),
            ("code", "predict.py", code),
            ("environment", "x.md", b"# env\n"),
        ],
    )
    assert response.status == 200
    assert (
        "Angekommen" in response.html
        and "Team Alpha" in response.html
        and 'lang="de"' in response.html
    )
    (meta,) = queued(store)
    assert (meta["team"], meta["key"], meta["competition"]) == (
        "Team Alpha",
        "team alpha",
        "geomforms1",
    )
    assert meta["files"] == ["UMGEBUNG.md", "code/predict.py", "submission.csv"]
    assert meta["received"] == "2026-11-17T10:00:01+00:00"
    directory = store.queue / meta["id"]
    assert (directory / "submission.csv").read_bytes() == good
    assert (directory / "code" / "predict.py").read_bytes() == code
    assert meta["bytes"] == len(good) + len(code) + len(b"# env\n")
    assert store.totals("geomforms1") == (1, meta["bytes"])
    assert list(store.incoming.iterdir()) == []

    english = post(
        app, "team alpha", [("submission", "s.csv", good)], lang="en"
    )
    assert (
        english.status == 200
        and "Received" in english.html
        and 'lang="en"' in english.html
    )
    # Shown is what this request wrote; the key is the same team.
    assert [m["key"] for m in queued(store)] == ["team alpha", "team alpha"]


def test_a_form_from_another_page_is_refused_before_anything_counts(
    app: App, store: Store, good: bytes
) -> None:
    """A browser says where the form stood (Sec-Fetch-Site). One on another page, of another
    site or a sibling under the same domain, is refused before anything is read, queued or
    counted (DEVELOPMENT_PLAN.md §42.3 Nr. 30); this site's own form and a client that says
    nothing (curl) go on."""
    fields = {"team": "Team Alpha", "terms": rules.TERMS_VERSION}
    request = form(fields, [("submission", "s.csv", good)])
    for elsewhere in ("cross-site", "same-site", "none"):
        response = app.submit("geomforms1", *request, fetched=elsewhere)
        assert response is not None and response.status == 403, elsewhere
        assert sitelib.esc(sitelib.t("de", "sub.foreign")) in response.html
        assert queued(store) == [] and store.totals("geomforms1") == (0, 0)
    for own in ("same-origin", None):
        response = app.submit("geomforms1", *request, fetched=own)
        assert response is not None and response.status == 200, own
    assert len(queued(store)) == 2


def test_the_answer_escapes_what_it_repeats(app: App, good: bytes) -> None:
    response = post(
        app,
        "Team Alpha",
        [("submission", "s.csv", good), ("code", "<img src=x>.py", b"x")],
    )
    assert response.status == 422
    assert (
        "<img" not in response.html and "&lt;img src=x&gt;.py" in response.html
    )


def test_a_file_the_evaluator_would_reject_is_refused_at_the_door_with_its_reason(
    app: App, store: Store, ids: list[int]
) -> None:
    short = csv_bytes((i, 0) for i in ids[:-3])
    response = post(
        app, "Team Beta", [("submission", "s.csv", short)], lang="en"
    )
    assert response.status == 422
    assert (
        f"{len(ids) - 3} lines after the header instead of exactly {len(ids)}"
        in response.html
    )
    assert (
        f"3 indices missing (the smallest: {len(ids) - 3})" in response.html
        and "Not accepted" in response.html
    )
    assert queued(store) == [] and list(store.incoming.iterdir()) == []
    assert store.totals("geomforms1") == (0, 0)


@pytest.mark.parametrize(
    ("files", "why"),
    [
        ([], "Die Datei submission.csv fehlt."),
        (
            [("submission", "s.csv", b"x" * (rules.CSV_MAX + 1))],
            "submission.csv ist größer als 100 kB.",
        ),
        (
            [("environment", "e.md", b"x" * (rules.ENVIRONMENT_MAX + 1))],
            "UMGEBUNG.md ist größer als 16 kB.",
        ),
        (
            [("environment", "e.md", b"\x00\x01")],
            "UMGEBUNG.md ist keine Textdatei.",
        ),
        (
            [
                ("code", f"f{n}.py", b"x")
                for n in range(rules.CODE_FILES_MAX + 1)
            ],
            "Mehr als 20 Code-Dateien.",
        ),
        (
            [("code", "a.py", b"x" * 200_000), ("code", "b.py", b"x" * 60_000)],
            "größer als 256 kB",
        ),
        ([("code", "sub/a.py", b"x")], "Dateiname nicht erlaubt: sub/a.py"),
        ([("code", "..\\a.py", b"x")], "Dateiname nicht erlaubt"),
        ([("code", ".env", b"x")], "Dateiname nicht erlaubt: .env"),
        ([("code", "weights.pt", b"x")], "weights.pt: Archive und Gewichte"),
        ([("code", "code.ZIP", b"x")], "code.ZIP: Archive und Gewichte"),
        (
            [("code", "model.py", b"PK\x03\x04\x00\x00")],
            "model.py ist keine Textdatei.",
        ),
        (
            [("code", "a.py", b"x"), ("code", "A.py", b"y")],
            "A.py kommt zweimal vor.",
        ),
    ],
)
def test_caps_and_what_is_not_accepted(
    app: App, store: Store, good: bytes, files: Any, why: Any
) -> None:
    given = (
        files
        if any(name == "submission" for name, _, _ in files) or not files
        else [("submission", "s.csv", good), *files]
    )
    response = post(app, "Team Gamma", given)
    assert response.status == 422, response.html
    assert why in response.html
    assert queued(store) == [] and list(store.incoming.iterdir()) == []


@pytest.mark.parametrize(
    "request_of",
    [
        lambda good: form(
            {"team": "a", "admin": "1"}, [("submission", "s.csv", good)]
        ),
        lambda good: form({}, [("submission", "s.csv", good)]),
        lambda good: form(
            {"team": "a"},
            [("submission", "s.csv", good), ("submission", "t.csv", good)],
        ),
        lambda good: form(
            {}, [("team", "name.txt", b"a"), ("submission", "s.csv", good)]
        ),
        lambda good: form(
            {"team": "a", "code": "print(1)"}, [("submission", "s.csv", good)]
        ),
        lambda good: ("multipart/form-data; boundary=x", b"not a form"),
    ],
)
def test_a_request_that_is_not_the_form_counts_against_nobody(
    app: App, store: Store, good: bytes, request_of: Any
) -> None:
    response = app.submit("geomforms1", *request_of(good))
    assert response is not None
    assert (
        response.status == 400
        and "kein ausgefülltes Abgabeformular" in response.html
    )
    assert queued(store) == []
    assert (
        store.reserve("geomforms1", "a", "2026-11-17") == rules.TEAM_PER_DAY - 1
    )


def test_everything_that_is_wrong_is_said_at_once(
    app: App, store: Store, ids: list[int]
) -> None:
    """A file of weights among the code must not hide what is wrong with the CSV."""
    short = csv_bytes([(ids[0], "square"), *((i, 1) for i in ids[1:-3])])
    response = post(
        app,
        "Team Delta",
        [("submission", "s.csv", short), ("code", "weights.pt", b"x")],
        lang="en",
    )
    assert response.status == 422
    wrong_class = "1 line(s) with a class that is not a whole number from 0 to 1 (first: line 2)"
    for sentence in (
        "weights.pt: we do not accept",
        "3 indices missing",
        wrong_class,
    ):
        assert sentence in response.html
    # First what is wrong, then what it costs.
    assert response.html.index("3 indices missing") < response.html.index(
        "It counts towards"
    )
    assert queued(store) == [] and list(store.incoming.iterdir()) == []


@pytest.mark.parametrize(
    "terms", [None, "", "on", "1", "2020-01-01", rules.TERMS_VERSION + " "]
)
def test_without_the_consent_to_the_terms_nothing_is_read_and_nothing_counts(
    app: App, store: Store, good: bytes, terms: Any
) -> None:
    """The checkbox of the form carries the wording of the terms it stands under. No consent, or
    consent to another wording: refused before the team name is even looked at."""
    fields = {"team": "Team Alpha", "lang": "en"} | (
        {} if terms is None else {"terms": terms}
    )
    response = app.submit(
        "geomforms1", *form(fields, [("submission", "s.csv", good)])
    )
    assert response is not None
    assert response.status == 422
    assert (
        f"The terms of use in the version of {rules.TERMS_VERSION} have to be accepted"
        in response.html
    )
    assert "counts towards" not in response.html
    assert queued(store) == [] and list(store.incoming.iterdir()) == []
    assert (
        store.reserve("geomforms1", "team alpha", "2026-11-17")
        == rules.TEAM_PER_DAY - 1
    )


def test_the_accepted_wording_goes_into_the_record(
    app: App, store: Store, good: bytes, tmp_path: Path, remote: Any
) -> None:
    post(app, "Team Alpha", [("submission", "s.csv", good)])
    (meta,) = queued(store)
    assert meta["terms"] == rules.TERMS_VERSION
    (sid,) = worker.run(store.queue, tmp_path / "worker-clone", str(remote))
    stored = json.loads(
        git(
            remote,
            "show",
            f"submissions:geomforms1/submissions/team alpha/{sid}/meta.json",
        )
    )
    assert stored["terms"] == rules.TERMS_VERSION


def test_an_unknown_competition_has_no_answer(app: App, good: bytes) -> None:
    assert (
        post(app, "a", [("submission", "s.csv", good)], slug="nothere") is None
    )


# ----------------------------------------------------------------------------- the quotas


def test_ten_a_day_per_team_and_a_rejected_file_counts(
    app: App, store: Store, good: bytes, ids: list[int], clock: Any
) -> None:
    broken = csv_bytes([(ids[0], "square")])
    assert (
        post(app, "Team Alpha", [("submission", "s.csv", broken)]).status == 422
    )
    answers = [
        post(app, "Team Alpha", [("submission", "s.csv", good)])
        for _ in range(rules.TEAM_PER_DAY - 1)
    ]
    assert [a.status for a in answers] == [200] * (rules.TEAM_PER_DAY - 1)
    assert (
        "noch 8 Abgabe(n)" in answers[0].html
        and "noch 0 Abgabe(n)" in answers[-1].html
    )

    eleventh = post(app, "TEAM  alpha", [("submission", "s.csv", good)])
    assert eleventh.status == 429 and "heute schon 10 Abgaben" in eleventh.html
    assert len(queued(store)) == rules.TEAM_PER_DAY - 1
    # Another team is not touched by it.
    assert post(app, "Team Beta", [("submission", "s.csv", good)]).status == 200

    # The day is Berlin's: 22:59 UTC is still the 17th there, 23:00 UTC is the 18th.
    clock.moment = dt.datetime.fromisoformat("2026-11-17T22:58:00+00:00")
    assert (
        post(app, "Team Alpha", [("submission", "s.csv", good)]).status == 429
    )
    clock.moment = dt.datetime.fromisoformat("2026-11-17T23:00:00+00:00")
    assert (
        post(app, "Team Alpha", [("submission", "s.csv", good)]).status == 200
    )


def test_counters_of_past_days_are_not_kept(store: Store) -> None:
    import sqlite3

    for team in ("a", "b", "c"):
        store.reserve("geomforms1", team, "2026-11-17")
    store.reserve("other", "a", "2026-11-17")
    store.reserve("geomforms1", "a", "2026-11-18")
    with sqlite3.connect(store.db) as conn:
        rows = conn.execute(
            "SELECT slug, day, team, n FROM attempts ORDER BY slug, day, team"
        ).fetchall()
    assert rows == [
        ("geomforms1", "2026-11-18", "a", 1),
        ("other", "2026-11-17", "a", 1),
    ]


def test_an_invalid_team_name_counts_against_nobody(
    app: App, store: Store, good: bytes
) -> None:
    assert post(app, "a/b", [("submission", "s.csv", good)]).status == 422
    assert post(app, "", [("submission", "s.csv", good)]).status == 422
    assert (
        store.reserve("geomforms1", "a/b", "2026-11-17")
        == rules.TEAM_PER_DAY - 1
    )


def test_the_day_of_the_competition_is_full_and_that_is_not_the_teams_fault(
    app: App, store: Store, good: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rules, "ALL_PER_DAY", 2)
    assert [
        post(app, f"Team {n}", [("submission", "s.csv", good)]).status
        for n in range(2)
    ] == [200, 200]
    third = post(app, "Team 2", [("submission", "s.csv", good)], lang="en")
    assert (
        third.status == 429
        and "already accepted 2 submissions today" in third.html
    )
    assert "counts towards" not in third.html
    assert len(queued(store)) == 2 and list(store.incoming.iterdir()) == []
    # The attempt was given back: the team still has all ten.
    assert (
        store.reserve("geomforms1", "team 2", "2026-11-17")
        == rules.TEAM_PER_DAY - 1
    )


@pytest.mark.parametrize("limit", ["STORED_MAX", "BYTES_MAX"])
def test_a_full_competition_says_so_and_takes_nothing(
    app: App,
    store: Store,
    good: bytes,
    monkeypatch: pytest.MonkeyPatch,
    limit: Any,
) -> None:
    """§4.10: the error state. It is not about the file, it counts against no quota, and nothing
    that is stored is touched."""
    monkeypatch.setattr(rules, limit, 1)
    assert (
        post(app, "Team Alpha", [("submission", "s.csv", good)]).status == 200
    )
    refused = post(app, "Team Beta", [("submission", "s.csv", good)])
    assert refused.status == 507
    assert (
        "Nicht genug Speicherplatz" in refused.html
        and "nicht an deiner Datei" in refused.html
    )
    assert [m["key"] for m in queued(store)] == ["team alpha"]
    assert (
        store.reserve("geomforms1", "team beta", "2026-11-17")
        == rules.TEAM_PER_DAY - 1
    )
    # What the moderation discards makes room again.
    assert store.forget([queued(store)[0]["id"]]) == 1
    assert post(app, "Team Beta", [("submission", "s.csv", good)]).status == 200


def test_the_reserve_lets_a_submission_in_flight_finish_but_is_a_ceiling(
    store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rules, "BYTES_MAX", 1000)
    monkeypatch.setattr(rules, "BYTES_RESERVE", 1100)
    entry = {
        "slug": "c",
        "team": "t",
        "shown": "T",
        "received": "2026-11-17T10:00:00+00:00",
        "day": "2026-11-17",
    }
    assert store.accept(sid="a", size=990, **entry) is None
    assert (
        store.accept(sid="b", size=200, **entry) == "sub.full"
    )  # would pass the reserve
    assert (
        store.accept(sid="c", size=100, **entry) is None
    )  # below the limit when asked, within the reserve
    assert (
        store.accept(sid="d", size=1, **entry) == "sub.full"
    )  # at the limit: nothing new
    assert store.totals("c") == (2, 1090)


def test_limits_hold_when_everybody_asks_at_once(
    app: App, store: Store, good: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Check and count are one transaction (Playbook §3.6: a limit that is checked, awaited, then
    counted is not a limit)."""
    monkeypatch.setattr(rules, "ALL_PER_DAY", 7)
    statuses = []

    def one(team: str) -> None:
        statuses.append(post(app, team, [("submission", "s.csv", good)]).status)

    same = [
        threading.Thread(target=one, args=("Team Alpha",)) for _ in range(25)
    ]
    for thread in same:
        thread.start()
    for thread in same:
        thread.join()
    assert statuses.count(200) == 7 and statuses.count(429) == 18
    assert len(queued(store)) == 7 and store.totals("geomforms1")[0] == 7

    monkeypatch.setattr(rules, "ALL_PER_DAY", 500)
    statuses.clear()
    more = [
        threading.Thread(target=one, args=("Team Beta",)) for _ in range(25)
    ]
    for thread in more:
        thread.start()
    for thread in more:
        thread.join()
    assert (
        statuses.count(200) == rules.TEAM_PER_DAY
        and statuses.count(429) == 25 - rules.TEAM_PER_DAY
    )


def test_the_service_never_looks_at_the_senders_address_and_writes_no_log() -> (
    None
):
    """The privacy text says the service does not store an IP address. It cannot store what it
    never reads: no module of it touches the client's address, and the request log is silent."""
    from conftest import ROOT

    from service import web

    for module in sorted((ROOT / "service").glob("*.py")):
        source = module.read_text(encoding="utf-8")
        for word in (
            "client_address",
            "X-Forwarded-For",
            "X-Real-IP",
            "REMOTE_ADDR",
            "getpeername",
        ):
            assert word not in source, (module.name, word)
    handler = web.make_handler(
        app=cast(App, None)
    )  # only looked at: no request reaches an app
    assert handler.log_message(None, "%s", "anything") is None
    assert "def log_message" in (ROOT / "service" / "web.py").read_text(
        encoding="utf-8"
    )


# ------------------------------------------------------------------------------ the worker


def git(repo: Any, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


@pytest.fixture
def remote(tmp_path: Path) -> Path:
    path = tmp_path / "submissions.git"
    subprocess.run(["git", "init", "--quiet", "--bare", str(path)], check=True)
    return path


def test_the_worker_writes_one_commit_per_submission_with_the_time_of_receipt(
    app: App, store: Store, good: bytes, tmp_path: Path, remote: Any
) -> None:
    post(
        app,
        "Team Alpha",
        [("submission", "s.csv", good), ("code", "predict.py", b"print(1)\n")],
    )
    post(app, "Team Beta", [("submission", "s.csv", good)])
    first, second = queued(store)
    clone = tmp_path / "worker-clone"

    assert worker.run(store.queue, clone, str(remote)) == [
        first["id"],
        second["id"],
    ]
    assert list(store.queue.iterdir()) == []
    # Dates as seconds: how git writes an ISO date differs between its versions (2.43 prints
    # +00:00 for UTC, 2.56 prints Z), and the CI runner has another git than this machine.
    log = git(
        remote, "log", "--format=%s|%ct|%at|%an", "submissions"
    ).splitlines()

    def seconds(iso: str) -> int:
        return int(dt.datetime.fromisoformat(iso).timestamp())

    assert (first["received"], second["received"]) == (
        "2026-11-17T10:00:01+00:00",
        "2026-11-17T10:00:02+00:00",
    )
    assert log == [
        f"geomforms1: team beta {second['id']}|{seconds(second['received'])}|{seconds(second['received'])}|compete",
        f"geomforms1: team alpha {first['id']}|{seconds(first['received'])}|{seconds(first['received'])}|compete",
        log[2],
    ]
    assert "Abgabe-Depot angelegt" in log[2]
    tree = git(
        remote, "ls-tree", "-r", "--name-only", "submissions"
    ).splitlines()
    assert tree == [
        ".gitignore",
        f"geomforms1/submissions/team alpha/{first['id']}/code/predict.py",
        f"geomforms1/submissions/team alpha/{first['id']}/meta.json",
        f"geomforms1/submissions/team alpha/{first['id']}/submission.csv",
        f"geomforms1/submissions/team beta/{second['id']}/meta.json",
        f"geomforms1/submissions/team beta/{second['id']}/submission.csv",
    ]
    assert "ground_truth.csv" in git(remote, "show", "submissions:.gitignore")
    blob = subprocess.run(
        [
            "git",
            "-C",
            str(remote),
            "show",
            f"submissions:geomforms1/submissions/team alpha/{first['id']}/submission.csv",
        ],
        capture_output=True,
        check=True,
    ).stdout
    assert blob == good

    # Nothing queued: nothing happens, and nothing is committed twice.
    assert worker.run(store.queue, clone, str(remote)) == []
    assert (
        len(git(remote, "log", "--format=%H", "submissions").splitlines()) == 3
    )


def test_a_push_that_fails_loses_nothing_and_commits_nothing_twice(
    app: App, store: Store, good: bytes, tmp_path: Path, remote: Any
) -> None:
    post(app, "Team Alpha", [("submission", "s.csv", good)])
    clone = tmp_path / "worker-clone"
    worker.prepare(clone, str(remote), "submissions")
    git(clone, "remote", "set-url", "origin", str(tmp_path / "nowhere.git"))
    with pytest.raises(worker.GitFailed, match="git fetch failed with status"):
        worker.run(store.queue, clone, str(remote))
    assert len(queued(store)) == 1  # still waiting

    git(clone, "remote", "set-url", "origin", str(remote))
    assert len(worker.run(store.queue, clone, str(remote))) == 1
    assert (
        len(git(remote, "log", "--format=%H", "submissions").splitlines()) == 2
    )
    assert queued(store) == []


# -------------------------------------------- the worker does not trust the queue (§19.10)
#
# The web process faces the outside and the worker holds the key. If the web process were taken
# over, the queue would be its way to the key. Each case below is something a healthy web process
# never writes; the worker must refuse it, write nothing because of it, and carry on.


def rewrite(item: Any, **changes: Any) -> None:
    path = item / "meta.json"
    meta = json.loads(path.read_text(encoding="utf-8")) | changes
    path.write_text(json.dumps(meta), encoding="utf-8")


def spoil_target_into_git(item: Any, secret: Any) -> None:
    """The case from the server side's review: the target resolves to the clone's .git."""
    rewrite(item, competition=".git/a", key="..", id="..")
    (item / "config").write_text(
        "[core]\n\tsshCommand = touch /tmp/evil\n", encoding="utf-8"
    )


def spoil_link_as_file(item: Any, secret: Any) -> None:
    (item / "submission.csv").unlink()
    (item / "submission.csv").symlink_to(secret)


def spoil_link_in_code(item: Any, secret: Any) -> None:
    (item / "code" / "predict.py").unlink()
    (item / "code" / "predict.py").symlink_to(secret)


def spoil_code_is_a_link(item: Any, secret: Any) -> None:
    import shutil

    shutil.rmtree(item / "code")
    (item / "code").symlink_to(secret.parent, target_is_directory=True)


def spoil_meta_is_a_link(item: Any, secret: Any) -> None:
    real = item.parent.parent / "elsewhere.json"
    real.write_bytes((item / "meta.json").read_bytes())
    (item / "meta.json").unlink()
    (item / "meta.json").symlink_to(real)


def spoil_meta_is_a_directory(item: Any, secret: Any) -> None:
    """A directory opens as readily as a file; only asking the descriptor tells them apart. Read
    as a file it failed with an error that was no refusal, and the whole run died on it: found
    on 2026-11-18, by a directory among the requests to erase."""
    (item / "meta.json").unlink()
    (item / "meta.json").mkdir()


def spoil_listed_name(name: Any) -> Callable[..., None]:
    def spoil(item: Any, secret: Any) -> None:
        meta = json.loads((item / "meta.json").read_text(encoding="utf-8"))
        rewrite(item, files=[*meta["files"], name])

    return spoil


def spoil_stray(kind: Any) -> Callable[..., None]:
    def spoil(item: Any, secret: Any) -> None:
        if kind == "file":
            (item / "notes.txt").write_text("x", encoding="utf-8")
        elif kind == "directory":
            (item / "extra").mkdir()
        else:
            (item / "code" / "deep").mkdir()

    return spoil


def spoil_too_big(item: Any, secret: Any) -> None:
    (item / "submission.csv").write_bytes(b"x" * (rules.CSV_MAX + 1))


SPOILS = {
    "target_inside_dot_git": spoil_target_into_git,
    "key_climbs_out": lambda item, secret: rewrite(
        item, key="../../outside", team="../../outside"
    ),
    "key_with_a_slash": lambda item, secret: rewrite(
        item, key="a/b", team="a/b"
    ),
    "key_that_is_not_folded": lambda item, secret: rewrite(
        item, key="Team Alpha"
    ),
    "key_of_another_team": lambda item, secret: rewrite(item, key="team beta"),
    "slug_with_a_dot": lambda item, secret: rewrite(
        item, competition="geomforms1/../x"
    ),
    "id_of_another_directory": lambda item, secret: rewrite(
        item, id="20261117T100001Z-000000"
    ),
    "link_as_file": spoil_link_as_file,
    "link_in_code": spoil_link_in_code,
    "code_is_a_link": spoil_code_is_a_link,
    "meta_is_a_link": spoil_meta_is_a_link,
    "meta_is_a_directory": spoil_meta_is_a_directory,
    "listed_dot_git_config": spoil_listed_name(".git/config"),
    "listed_parent": spoil_listed_name("../evil"),
    "listed_hidden_code": spoil_listed_name("code/.hidden"),
    "listed_unknown_name": spoil_listed_name("weights.pt"),
    "listed_but_absent": spoil_listed_name("UMGEBUNG.md"),
    # Dropped on the owner's word of 2026-11-18: a file of that name is like any other stray one.
    "listed_margins": spoil_listed_name("margins.csv"),
    "stray_file": spoil_stray("file"),
    "stray_directory": spoil_stray("directory"),
    "directory_in_code": spoil_stray("deep"),
    "too_big": spoil_too_big,
    "sizes_do_not_add_up": lambda item, secret: rewrite(item, bytes=1),
    "size_is_a_boolean": lambda item, secret: rewrite(item, bytes=True),
    "no_time": lambda item, secret: rewrite(
        item, received="yesterday; rm -rf /"
    ),
    "no_terms": lambda item, secret: rewrite(item, terms=None),
    "terms_that_are_no_date": lambda item, secret: rewrite(
        item, terms="yes; of course"
    ),
    "time_without_zone": lambda item, secret: rewrite(
        item, received="2026-11-17T10:00:01"
    ),
    "files_is_not_a_list": lambda item, secret: rewrite(
        item, files="submission.csv"
    ),
    "no_submission_listed": lambda item, secret: rewrite(
        item, files=["code/predict.py"]
    ),
    "meta_is_a_list": lambda item, secret: (item / "meta.json").write_text(
        "[1, 2]", encoding="utf-8"
    ),
    "meta_is_not_json": lambda item, secret: (item / "meta.json").write_text(
        "{", encoding="utf-8"
    ),
}


@pytest.mark.parametrize("name", sorted(SPOILS))
def test_the_worker_refuses_what_a_healthy_web_process_never_writes(
    app: App, store: Store, good: bytes, tmp_path: Path, remote: Any, name: Any
) -> None:
    secret = tmp_path / "secrets" / "deploy_key"
    secret.parent.mkdir()
    secret.write_text(
        "-----BEGIN OPENSSH PRIVATE KEY-----\nTOP-SECRET-0815\n",
        encoding="utf-8",
    )
    post(
        app,
        "Team Alpha",
        [("submission", "s.csv", good), ("code", "predict.py", b"print(1)\n")],
    )
    post(app, "Team Beta", [("submission", "s.csv", good)])
    spoiled, healthy = sorted(store.queue.iterdir())
    clone = tmp_path / "worker-clone"
    worker.prepare(clone, str(remote), "submissions")
    config_before = (clone / ".git" / "config").read_bytes()
    outside_before = sorted(p.name for p in tmp_path.iterdir())

    SPOILS[name](spoiled, secret)

    # The healthy one goes through; the spoiled one is set aside and writes nothing anywhere.
    assert worker.run(store.queue, clone, str(remote)) == [healthy.name]
    assert worker.refused(store.queue) == [f".refused-{spoiled.name}"]
    assert [p.name for p in store.queue.iterdir()] == [
        f".refused-{spoiled.name}"
    ]
    assert (clone / ".git" / "config").read_bytes() == config_before
    assert (
        sorted(p.name for p in tmp_path.iterdir() if p.name != "elsewhere.json")
        == outside_before
    )
    tree = git(
        remote, "ls-tree", "-r", "--name-only", "submissions"
    ).splitlines()
    assert tree == [
        ".gitignore",
        f"geomforms1/submissions/team beta/{healthy.name}/meta.json",
        f"geomforms1/submissions/team beta/{healthy.name}/submission.csv",
    ]
    everything = subprocess.run(
        [
            "git",
            "-C",
            str(remote),
            "grep",
            "-c",
            "TOP-SECRET-0815",
            "submissions",
        ],
        capture_output=True,
        text=True,
    )
    assert (
        everything.returncode == 1 and everything.stdout == ""
    )  # nowhere in the repository
    assert not any(
        p.is_symlink() for p in clone.rglob("*") if ".git" not in p.parts
    )
    # A later run leaves it aside and has nothing else to do.
    assert worker.run(store.queue, clone, str(remote)) == []


# The race (found by the server side reading the first fix): a check on a path says nothing about
# the next open of the same path. Each test swaps something at the worst moment, by a hook in the
# worker, and nothing from outside the submission may reach the repository.


@pytest.fixture
def raced(
    app: App, store: Store, good: bytes, tmp_path: Path, remote: Any
) -> Any:
    """One queued submission with a code file, and a place outside that holds a secret under the
    very names the submission lists -- and of the very size of the code file, so that the check of
    the sizes cannot be what saves the day (a key has a handful of possible lengths)."""
    post(
        app,
        "Team Alpha",
        [
            ("submission", "s.csv", good),
            ("code", "predict.py", b"print(12345678)\n"),
        ],
    )
    assert len(b"print(12345678)\n") == len(b"TOP-SECRET-0815\n")
    (item,) = store.queue.iterdir()
    outside = tmp_path / "credentials"
    (outside / "code").mkdir(parents=True)
    for name in (
        "submission.csv",
        "meta.json",
        "code/predict.py",
        "predict.py",
    ):
        (outside / name).write_text("TOP-SECRET-0815\n", encoding="utf-8")
    return item, outside


def nothing_secret_arrived(remote: Any, outside: Any) -> None:
    branch = subprocess.run(
        [
            "git",
            "-C",
            str(remote),
            "rev-parse",
            "--verify",
            "--quiet",
            "refs/heads/submissions",
        ]
    )
    if branch.returncode == 0:  # without a branch nothing arrived at all
        found = subprocess.run(
            [
                "git",
                "-C",
                str(remote),
                "grep",
                "-c",
                "TOP-SECRET-0815",
                "submissions",
            ],
            capture_output=True,
            text=True,
        )
        assert found.returncode == 1 and found.stdout == ""
    # And what lies outside was neither removed nor changed.
    assert sorted(p.name for p in outside.iterdir()) == [
        "code",
        "meta.json",
        "predict.py",
        "submission.csv",
    ]
    assert (outside / "predict.py").read_text(
        encoding="utf-8"
    ) == "TOP-SECRET-0815\n"


def test_code_swapped_for_a_link_after_it_was_looked_through(
    store: Store,
    tmp_path: Path,
    remote: Any,
    raced: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item, outside = raced
    looked = worker.lying_there

    def then_swap(root: Any) -> Any:
        result = looked(root)
        (item / "code").rename(item / "code-was")
        (item / "code").symlink_to(outside, target_is_directory=True)
        return result

    monkeypatch.setattr(worker, "lying_there", then_swap)
    worker.run(store.queue, tmp_path / "worker-clone", str(remote))
    nothing_secret_arrived(remote, outside)
    # What was read is the file that was looked at: the directory was held open, not its name.
    stored = git(
        remote,
        "show",
        f"submissions:geomforms1/submissions/team alpha/{item.name}/code/predict.py",
    )
    assert stored == "print(12345678)"


def test_code_swapped_for_a_link_before_it_is_opened(
    store: Store,
    tmp_path: Path,
    remote: Any,
    raced: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item, outside = raced
    opened = worker.open_directory

    def swap_first(name: Any, dir_fd: Any = None) -> Any:
        if name == "code":
            (item / "code").rename(item / "code-was")
            (item / "code").symlink_to(outside, target_is_directory=True)
        return opened(name, dir_fd)

    monkeypatch.setattr(worker, "open_directory", swap_first)
    assert worker.run(store.queue, tmp_path / "worker-clone", str(remote)) == []
    assert worker.refused(store.queue) == [f".refused-{item.name}"]
    nothing_secret_arrived(remote, outside)


def test_the_submission_itself_swapped_for_a_link_after_it_was_opened(
    store: Store,
    tmp_path: Path,
    remote: Any,
    raced: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item, outside = raced
    reading = worker.read_open_item

    def swap_first(sid: Any, root: Any) -> Any:
        item.rename(item.parent.parent / "moved-away")
        item.symlink_to(outside, target_is_directory=True)
        return reading(sid, root)

    monkeypatch.setattr(worker, "read_open_item", swap_first)
    assert worker.run(store.queue, tmp_path / "worker-clone", str(remote)) == [
        item.name
    ]
    nothing_secret_arrived(remote, outside)
    stored = git(
        remote,
        "show",
        f"submissions:geomforms1/submissions/team alpha/{item.name}/code/predict.py",
    )
    assert stored == "print(12345678)"
    # The link that now stands in the queue was not followed when clearing up, but set aside.
    assert worker.refused(store.queue) == [f".refused-{item.name}"]
    assert (store.queue / f".refused-{item.name}").is_symlink()


def test_a_queue_that_is_a_link_is_not_read(
    store: Store, tmp_path: Path, remote: Any, raced: Any
) -> None:
    item, outside = raced
    fake = tmp_path / "fake-queue"
    fake.mkdir()
    (outside).rename(fake / item.name)
    real = store.queue.rename(store.dir / "queue-was")
    store.queue.symlink_to(fake, target_is_directory=True)
    with pytest.raises(worker.Refused):
        worker.run(store.queue, tmp_path / "worker-clone", str(remote))
    assert not (tmp_path / "worker-clone").exists() and real.is_dir()


def test_a_directory_that_is_no_submission_is_refused_too(
    app: App, store: Store, good: bytes, tmp_path: Path, remote: Any
) -> None:
    post(app, "Team Alpha", [("submission", "s.csv", good)])
    (healthy,) = store.queue.iterdir()
    (store.queue / "not-an-id").mkdir()
    (tmp_path / "elsewhere").mkdir()
    (store.queue / "20261117T100009Z-abcdef").symlink_to(
        tmp_path / "elsewhere", target_is_directory=True
    )
    assert worker.run(store.queue, tmp_path / "worker-clone", str(remote)) == [
        healthy.name
    ]
    assert worker.refused(store.queue) == [
        ".refused-20261117T100009Z-abcdef",
        ".refused-not-an-id",
    ]
    assert list((tmp_path / "elsewhere").iterdir()) == []


def test_a_link_checked_out_from_the_repository_does_not_lead_the_writing_away(
    app: App, store: Store, good: bytes, tmp_path: Path, remote: Any
) -> None:
    """Whoever can push to the branch could plant a link where the next submission will be
    written. The worker walks the path part by part and refuses a part that is a link."""
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    planter = tmp_path / "planter"
    subprocess.run(
        ["git", "clone", "--quiet", str(remote), str(planter)],
        check=True,
        capture_output=True,
    )
    (planter / "geomforms1").symlink_to(elsewhere, target_is_directory=True)
    identity = [
        "-c",
        "user.name=planter",
        "-c",
        "user.email=planter@example.invalid",
    ]
    git(planter, "checkout", "--quiet", "-b", "submissions")
    git(planter, "add", "geomforms1")
    git(planter, *identity, "commit", "--quiet", "-m", "a link")
    git(planter, "push", "--quiet", "origin", "submissions")

    post(app, "Team Alpha", [("submission", "s.csv", good)])
    assert worker.run(store.queue, tmp_path / "worker-clone", str(remote)) == []
    assert (
        len(worker.refused(store.queue)) == 1
        and list(elsewhere.iterdir()) == []
    )


def test_what_the_worker_stores_is_the_checked_record_not_the_file_it_was_given(
    app: App, store: Store, good: bytes, tmp_path: Path, remote: Any
) -> None:
    post(app, "Team Alpha", [("submission", "s.csv", good)])
    (item,) = store.queue.iterdir()
    rewrite(
        item, smuggled="TOP-SECRET-0815", received="2026-11-17T11:00:01+01:00"
    )
    assert worker.run(store.queue, tmp_path / "worker-clone", str(remote)) == [
        item.name
    ]
    stored = json.loads(
        git(
            remote,
            "show",
            f"submissions:geomforms1/submissions/team alpha/{item.name}/meta.json",
        )
    )
    assert sorted(stored) == [
        "bytes",
        "competition",
        "files",
        "id",
        "key",
        "received",
        "team",
        "terms",
    ]
    assert stored["received"] == "2026-11-17T11:00:01+01:00"
    assert (
        git(remote, "log", "-1", "--format=%ct", "submissions") == "1794909601"
    )


# ------------------------------------------------- nothing of a submission in the journal


def test_a_failed_push_is_reported_without_the_teams_name(
    app: App,
    store: Store,
    good: bytes,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    post(app, "Team Geheimname", [("submission", "s.csv", good)])
    (item,) = store.queue.iterdir()
    status = worker.main(
        [
            "--state",
            str(store.dir),
            "--clone",
            str(tmp_path / "clone"),
            "--remote",
            str(tmp_path / "nowhere.git"),
        ]
    )
    printed = capsys.readouterr()
    assert status == 1 and printed.out == ""
    # Three tries (§19.12), each said with git's own first lines, none with the team's name; a
    # fault that stays still ends the run with status 1.
    lines = printed.err.splitlines()
    assert len(lines) == 3, printed.err
    assert all(
        line.startswith(
            "service.worker: git fetch failed with status 128 (fatal: "
        )
        for line in lines
    )
    assert [line.rsplit("; ", 1)[1] for line in lines] == [
        "trying again in 0 s",
        "trying again in 0 s",
        "what is queued stays queued",
    ]
    assert "does not appear to be a git repository" in lines[-1]
    assert "Geheimname" not in printed.err and "geheimname" not in printed.err
    assert [p.name for p in store.queue.iterdir()] == [item.name]


def test_a_fetch_that_fails_once_is_tried_again_and_goes_through(
    app: App,
    store: Store,
    good: bytes,
    tmp_path: Path,
    remote: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """GitHub's SSH failed now and then at the full and the half hour (§19.12): the worker waits
    and tries again, says so, and the run goes through without failing the unit."""
    post(app, "Team Alpha", [("submission", "s.csv", good)])
    clone = tmp_path / "worker-clone"
    worker.prepare(clone, str(remote), "submissions")
    git(clone, "remote", "set-url", "origin", str(tmp_path / "nowhere.git"))
    waited: list[float] = []

    def wait(seconds: float) -> None:
        waited.append(seconds)
        git(
            clone, "remote", "set-url", "origin", str(remote)
        )  # the network is back

    monkeypatch.setattr(worker, "PAUSES", (15, 45))
    monkeypatch.setattr(worker, "pause", wait)
    assert len(worker.run(store.queue, clone, str(remote))) == 1
    assert waited == [15] and queued(store) == []
    [line] = capsys.readouterr().err.splitlines()
    assert line.startswith(
        "service.worker: git fetch failed with status 128 (fatal: "
    )
    assert line.endswith("; trying again in 15 s")


def test_what_git_says_reaches_the_journal_without_a_path_of_a_submission() -> (
    None
):
    """For fetch and push the first lines of git's own words, shortened and printable, with any
    path inside the submissions tree blanked: it carries a team's key. For every other step
    nothing, as before."""
    pushed = (
        "remote: error: File geomforms1/submissions/geheim/0123/code/big.bin is 120.00 MB\n"
        "\n"
        "error: failed to push some refs to 'github.com:x/y.git'\n"
        "hint: one\nhint: two\n"
    )
    assert worker.said(pushed, "push") == (
        "remote: error: File […] is 120.00 MB | error: failed to push some refs to "
        "'github.com:x/y.git' | hint: one"
    )
    assert worker.said(
        b"ssh: connect to host github.com port 22: \x1b[31mtimed out\n", "fetch"
    ) == ("ssh: connect to host github.com port 22: [31mtimed out")
    long = worker.said("x" * 500, "fetch")
    assert len(long) == worker.SAID_WIDTH and long.endswith("…")
    assert worker.said("fatal: pathspec 'geheim/x' did not match", "add") == ""
    assert (
        str(worker.GitFailed("commit", 1, ""))
        == "git commit failed with status 1"
    )
    assert str(worker.GitFailed("fetch", 128, "fatal: no")) == (
        "git fetch failed with status 128 (fatal: no)"
    )


def test_the_worker_says_how_many_it_set_aside_and_fails_so_that_somebody_looks(
    app: App,
    store: Store,
    good: bytes,
    tmp_path: Path,
    remote: Any,
    capsys: pytest.CaptureFixture[str],
) -> None:
    post(app, "Team Alpha", [("submission", "s.csv", good)])
    post(app, "Team Geheimname", [("submission", "s.csv", good)])
    first, second = sorted(store.queue.iterdir())
    rewrite(second, key="../x")
    arguments = [
        "--state",
        str(store.dir),
        "--clone",
        str(tmp_path / "clone"),
        "--remote",
        str(remote),
    ]
    assert worker.main(arguments) == 1
    printed = capsys.readouterr()
    assert (
        printed.out
        == "service.worker: 1 submission(s) pushed, 1 set aside as refused\n"
    )
    assert "geheimname" not in (printed.out + printed.err).casefold()
    assert (
        worker.main(arguments) == 1
    )  # and it keeps failing until somebody has looked


def test_an_error_in_the_web_process_is_named_by_its_kind_only(
    store: Store,
    staging_site: Site,
    good: bytes,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """A parser likes to quote the value it failed on. Whatever is printed stays in the journal for
    months, so what is printed is the kind of the error and not a word of it."""
    import threading
    import urllib.error
    import urllib.request

    from service import web

    class Broken(App):
        def submit(
            self, slug: Any, content_type: Any, body: Any, fetched: Any = None
        ) -> None:
            raise ValueError(
                "could not convert 'Team Geheimname' from the submitted file"
            )

    server = web.serve(Broken(store, staging_site), "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        content_type, body = form(
            {"team": "Team Geheimname"}, [("submission", "s.csv", good)]
        )
        url = (
            f"http://127.0.0.1:{server.server_address[1]}/api/geomforms1/submit"
        )
        request = urllib.request.Request(
            url, data=body, headers={"Content-Type": content_type}
        )
        with pytest.raises(urllib.error.HTTPError) as answer:
            urllib.request.urlopen(request, timeout=10)
        assert answer.value.code == 500 and answer.value.read() == b""
    finally:
        server.shutdown()
        server.server_close()
    printed = capfd.readouterr()
    assert (
        printed.err == "service.web: ValueError while answering a submission\n"
        and printed.out == ""
    )


def test_the_server_reports_a_broken_handler_without_traceback_or_address(
    capsys: pytest.CaptureFixture[str],
) -> None:
    from service import web

    server = web.QuietServer(
        ("127.0.0.1", 0), web.make_handler(app=cast(App, None))
    )  # as above
    try:
        try:
            raise KeyError("Team Geheimname")
        except KeyError:
            server.handle_error(object(), ("203.0.113.7", 4711))
    finally:
        server.server_close()
    printed = capsys.readouterr()
    assert (
        printed.err == "service.web: KeyError in a request\n"
        and printed.out == ""
    )


def test_the_server_answers_only_so_many_requests_at_once_and_the_next_one_waits(
    app: App,
) -> None:
    """Every handler is a thread, and the unit on the server has a limit on tasks that the
    process must never reach (DEVELOPMENT_PLAN.md §24.10). So a full house makes the next
    request wait; it is not turned away, and it is answered as soon as a place is free."""
    import socket

    from service import web

    class Small(web.QuietServer):
        at_once = 2

    server = Small(("127.0.0.1", 0), web.make_handler(app))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = ("127.0.0.1", server.server_address[1])
    held: list[socket.socket] = []
    try:
        # Two uploads that announce a body and do not send it: each one holds a handler.
        for _ in range(Small.at_once):
            upload = socket.create_connection(address, timeout=10)
            upload.sendall(
                b"POST /api/nothing HTTP/1.1\r\nHost: x\r\nContent-Length: 5\r\n\r\n"
            )
            held.append(upload)
        with socket.create_connection(address, timeout=10) as third:
            third.sendall(b"GET /api/health HTTP/1.1\r\nHost: x\r\n\r\n")
            third.settimeout(0.5)
            with pytest.raises(TimeoutError):
                third.recv(100)
            # One upload ends, its handler answers and leaves, and the one that waited gets in.
            held[0].sendall(b"12345")
            assert held[0].recv(100).startswith(b"HTTP/1.0 404")
            third.settimeout(10)
            assert third.recv(100).startswith(b"HTTP/1.0 204")
    finally:
        for upload in held:
            upload.close()
        server.shutdown()
        server.server_close()


def test_a_thread_that_cannot_start_gives_its_place_back(
    app: App, monkeypatch: pytest.MonkeyPatch
) -> None:
    """At the limit on tasks the library cannot start a handler. The place it had taken must
    not stay taken, or after `at_once` such moments the server would answer nobody."""
    import socket

    from service import web

    class Small(web.QuietServer):
        at_once = 1

    def refuse(self: Any) -> None:
        raise RuntimeError("can't start new thread")

    server = Small(("127.0.0.1", 0), web.make_handler(app))
    try:
        ours, theirs = socket.socketpair()
        with ours, theirs, monkeypatch.context() as patch:
            patch.setattr(threading.Thread, "start", refuse)
            with pytest.raises(RuntimeError):
                server.process_request(theirs, ("127.0.0.1", 0))
        assert server.places.acquire(blocking=False)
    finally:
        server.server_close()


# ------------------------------------------------------------------- what a team keeps (§4.9)


def row(
    team: str, n: int, accuracy: float | None, f1: float | None = None
) -> dict:
    valid = accuracy is not None
    return {
        "team": team,
        "key": team.casefold(),
        "id": f"2026111{n}",
        "submitted": f"2026-11-1{n}T10:00:00+00:00",
        "accuracy": accuracy,
        "macro_f1": (accuracy if f1 is None else f1) if valid else None,
        "valid": valid,
        "problems": [] if valid else [{"key": "err.empty", "params": {}}],
        "bytes": 10,
    }


def dropped_ids(rows: list[dict]) -> list[str]:
    return [r["id"] for r in moderation.to_drop(rows)]


def test_a_team_keeps_its_four_best_and_its_newest() -> None:
    rows = [
        row("A", n, acc)
        for n, acc in enumerate([0.9, 0.5, 0.8, 0.7, 0.6, 0.95, 0.1])
    ]
    # best four: 0.95 (5), 0.9 (0), 0.8 (2), 0.7 (3); newest: 6 -> five stay, 1 and 4 go.
    assert dropped_ids(rows) == ["20261111", "20261114"]


def test_four_stay_when_the_newest_is_among_the_best() -> None:
    rows = [
        row("A", n, acc)
        for n, acc in enumerate([0.9, 0.5, 0.8, 0.7, 0.6, 0.95])
    ]
    assert dropped_ids(rows) == ["20261111", "20261114"]
    assert len(rows) - len(dropped_ids(rows)) == rules.KEEP_BEST


def test_rejected_ones_go_first_except_the_newest() -> None:
    rows = [row("A", 0, None), row("A", 1, 0.5), row("A", 2, None)]
    assert dropped_ids(rows) == ["20261110"]


def test_ties_are_broken_by_f1_and_then_by_the_earlier_one() -> None:
    rows = [
        row("A", 0, 0.9, 0.80),
        row("A", 1, 0.9, 0.85),
        row("A", 2, 0.9, 0.85),
        row("A", 3, 0.9, 0.90),
    ]
    rows += [row("A", 4, 0.9, 0.80), row("A", 5, 0.1)]
    # rank: 3, 1, 2, 0, then 4 (same scores as 0, later) -> 4 goes; 5 is the newest and stays.
    assert dropped_ids(rows) == ["20261114"]


def test_the_rule_is_per_team_and_a_small_team_loses_nothing() -> None:
    rows = [row("A", n, 0.5) for n in range(7)] + [
        row("B", n, 0.1) for n in range(rules.KEEP_PER_TEAM)
    ]
    assert {r["key"] for r in moderation.to_drop(rows)} == {"a"}
    assert (
        moderation.to_drop([row("B", n, 0.1) for n in range(rules.KEEP_BEST)])
        == []
    )


# ------------------------------------------- two users write the ledger: the mode of its file


def mode_of(path: Any) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def test_the_ledger_is_writable_for_the_group_whatever_the_umask(
    tmp_path: Path,
) -> None:
    """The worker takes rows off the ledger and is another user of the same group. SQLite creates
    the file under the umask; under the service's 0007 that was 0640, and the worker could read
    it and not write it (found in the server repository's VM, 2026-11-18)."""
    for umask in (0o007, 0o077, 0o022):
        old = os.umask(umask)
        try:
            made = Store(tmp_path / f"state-{umask:o}")
        finally:
            os.umask(old)
        assert mode_of(made.db) == 0o660, oct(umask)
    # An older database that was created too tight is opened up the next time the service starts.
    os.chmod(made.db, 0o640)
    assert mode_of(Store(made.dir).db) == 0o660


def test_another_process_does_not_open_a_ledger_it_cannot_write(
    tmp_path: Path,
) -> None:
    """Opening a WAL database creates files next to it. Done without the right to write the
    database, that left -wal and -shm behind as the worker's own, and the web process was locked
    out of its own database: every submission failed after that."""
    made = Store(tmp_path / "state")
    for sid in ("20261117T100000Z-aaaaaa", "20261117T100001Z-bbbbbb"):
        row: dict[str, Any] = {
            "sid": sid,
            "slug": "geomforms1",
            "team": "ada",
            "shown": "Ada",
        }
        row |= {"day": "2026-11-17", "size": 10}
        assert made.accept(received="2026-11-17T10:00:00+00:00", **row) is None
    lying = sorted(p.name for p in made.dir.iterdir())

    os.chmod(made.db, 0o440)
    with pytest.raises(ledger_store.LedgerClosed):
        ledger_store.forget(made.dir, ["20261117T100000Z-aaaaaa"])
    assert (
        sorted(p.name for p in made.dir.iterdir()) == lying
    )  # nothing was created next to it
    os.chmod(made.db, 0o660)
    os.chmod(made.dir, 0o550)
    try:
        with pytest.raises(ledger_store.LedgerClosed):
            ledger_store.forget(made.dir, ["20261117T100000Z-aaaaaa"])
    finally:
        os.chmod(made.dir, 0o770)
    with pytest.raises(ledger_store.LedgerClosed):
        ledger_store.forget(tmp_path / "nowhere", ["20261117T100000Z-aaaaaa"])
    assert made.totals("geomforms1")[0] == 2

    assert (
        ledger_store.forget(
            made.dir, ["20261117T100000Z-aaaaaa", "20260101T000000Z-cccccc"]
        )
        == 1
    )
    assert made.totals("geomforms1")[0] == 1
    # What SQLite puts next to the database carries the database's mode, so the other user of the
    # group can write it too.
    assert all(
        mode_of(p) == 0o660
        for p in made.dir.iterdir()
        if p.name.startswith("state.sqlite")
    )


def test_a_request_to_erase_is_readable_for_the_group_whatever_the_umask(
    tmp_path: Path,
) -> None:
    old = os.umask(0o077)
    try:
        assert erasure.ask(tmp_path, "geomforms1", "ada", None)
    finally:
        os.umask(old)
    (written,) = list(tmp_path.iterdir())
    assert mode_of(written) == 0o660 and erasure.asked(tmp_path) == [
        {"competition": "geomforms1", "key": "ada", "id": None}
    ]

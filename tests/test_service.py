"""service/: what the web process accepts, counts and refuses; what the worker commits; what
the moderation keeps. The whole path over HTTP is tests/test_workflow.py.

Every rule is held once in the direction in which it has to refuse.
"""

from __future__ import annotations

import datetime as dt
import json
import subprocess
import threading
import unicodedata

import moderate as moderation
import pytest
import rules
from conftest import csv_bytes, form

from service import multipart, teams, worker
from service.app import App
from service.store import Store


class Clock:
    def __init__(self, start: str = "2026-11-17T10:00:00+00:00"):
        self.moment = dt.datetime.fromisoformat(start)

    def __call__(self) -> dt.datetime:
        self.moment += dt.timedelta(seconds=1)
        return self.moment


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def store(tmp_path) -> Store:
    return Store(tmp_path / "state")


@pytest.fixture
def app(store, staging_site, clock) -> App:
    return App(store, staging_site, now=clock)


@pytest.fixture
def good(ids) -> bytes:
    return csv_bytes((i, "triangle") for i in ids)


def post(app: App, team: str, files: list[tuple[str, str, bytes]], lang: str | None = None, slug: str = "geomforms1"):
    fields = {"team": team} | ({"lang": lang} if lang else {})
    return app.submit(slug, *form(fields, files))


def queued(store: Store) -> list[dict]:
    return [json.loads((d / "meta.json").read_text(encoding="utf-8")) for d in sorted(store.queue.iterdir())]


# ------------------------------------------------------------------------- team names


@pytest.mark.parametrize("raw", ["Team Alpha", "  team   alpha ", "TEAM ALPHA", "Team\tAlpha", "team alpha"])
def test_spellings_of_one_team_are_one_team(raw):
    shown, key, problems = teams.normalise(raw)
    assert (key, problems) == ("team alpha", [])
    assert shown == " ".join(raw.split())


def test_composed_and_decomposed_letters_are_one_team():
    composed, decomposed = "Café Müller", unicodedata.normalize("NFD", "Café Müller")
    assert composed != decomposed
    assert teams.normalise(composed)[:2] == teams.normalise(decomposed)[:2] == ("Café Müller", "café müller")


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
def test_a_name_that_could_be_a_path_or_markup_is_refused(raw, why):
    shown, key, problems = teams.normalise(raw)
    assert (shown, key) == ("", "")
    assert [p.key for p in problems] == [why]


def test_the_longest_allowed_name_is_allowed():
    assert teams.normalise("x" * rules.TEAM_MAX_LEN)[2] == []
    assert teams.normalise("Müller-Team_2")[:2] == ("Müller-Team_2", "müller-team_2")


# -------------------------------------------------------------------------- the form reader


def test_parts_come_back_byte_for_byte():
    binary = bytes(range(256)) + b"\r\n--not-the-boundary\r\n"
    crlf = b"id,label\r\n0,triangle\r\n"
    content_type, body = form(
        {"team": "Ünïcode Team", "lang": "de"}, [("submission", "s.csv", crlf), ("code", "a.bin", binary)]
    )
    parts = {p.name: p for p in multipart.parse(content_type, body)}
    assert parts["team"].data.decode() == "Ünïcode Team" and parts["team"].filename is None
    assert (parts["submission"].filename, parts["submission"].data) == ("s.csv", crlf)
    assert parts["code"].data == binary


def test_an_empty_file_input_is_a_part_with_an_empty_name():
    parts = multipart.parse(*form({}, [("margins", "", b"")]))
    assert [(p.name, p.filename, p.data) for p in parts] == [("margins", "", b"")]


@pytest.mark.parametrize(
    "damage",
    [
        lambda ct, body: ("text/plain", body),
        lambda ct, body: ("multipart/form-data", body),
        lambda ct, body: (ct, body.replace(b"--\r\n", b"")),  # no closing boundary
        lambda ct, body: (ct, b"preamble\r\n" + body),
        lambda ct, body: (ct, body.replace(b'name="team"', b"")),
        lambda ct, body: (ct, body.replace(b"Content-Disposition: form-data", b"Content-Disposition: attachment")),
        lambda ct, body: (ct, body.replace(b"\r\n\r\nx", b"\r\nContent-Transfer-Encoding: base64\r\n\r\nx")),
        lambda ct, body: (ct, body.replace(b"Content-Disposition", b" Content-Disposition")),
        lambda ct, body: (ct, body.replace(b"form-data; name", b"form-data; \xff name")),
    ],
)
def test_a_body_that_is_not_a_form_is_refused(damage):
    content_type, body = form({"team": "x"}, [])
    assert multipart.parse(content_type, body)
    with pytest.raises(multipart.BadRequest):
        multipart.parse(*damage(content_type, body))


def test_more_parts_than_any_form_has_are_refused():
    content_type, body = form({}, [("code", f"f{n}.py", b"x") for n in range(multipart.MAX_PARTS + 1)])
    with pytest.raises(multipart.BadRequest):
        multipart.parse(content_type, body)


# ------------------------------------------------------------------ accepting and refusing


def test_a_good_submission_is_queued_whole_and_answered_in_the_page_language(app, store, good):
    code = b"print('hello')\n"
    response = post(
        app,
        "Team Alpha",
        [
            ("submission", "whatever.csv", good),
            ("code", "predict.py", code),
            ("environment", "x.md", b"# env\n"),
            ("margins", "m.csv", b"id,score\n"),
        ],
    )
    assert response.status == 200
    assert "Angekommen" in response.html and "Team Alpha" in response.html and 'lang="de"' in response.html
    (meta,) = queued(store)
    assert (meta["team"], meta["key"], meta["competition"]) == ("Team Alpha", "team alpha", "geomforms1")
    assert meta["files"] == ["UMGEBUNG.md", "code/predict.py", "margins.csv", "submission.csv"]
    assert meta["received"] == "2026-11-17T10:00:01+00:00"
    directory = store.queue / meta["id"]
    assert (directory / "submission.csv").read_bytes() == good
    assert (directory / "code" / "predict.py").read_bytes() == code
    assert meta["bytes"] == len(good) + len(code) + len(b"# env\n") + len(b"id,score\n")
    assert store.totals("geomforms1") == (1, meta["bytes"])
    assert list(store.incoming.iterdir()) == []

    english = post(app, "team alpha", [("submission", "s.csv", good)], lang="en")
    assert english.status == 200 and "Received" in english.html and 'lang="en"' in english.html
    # Shown is what this request wrote; the key is the same team.
    assert [m["key"] for m in queued(store)] == ["team alpha", "team alpha"]


def test_the_answer_escapes_what_it_repeats(app, good):
    response = post(app, "Team Alpha", [("submission", "s.csv", good), ("code", "<img src=x>.py", b"x")])
    assert response.status == 422
    assert "<img" not in response.html and "&lt;img src=x&gt;.py" in response.html


def test_a_file_the_evaluator_would_reject_is_refused_at_the_door_with_its_reason(app, store, ids):
    short = csv_bytes((i, "triangle") for i in ids[:-3])
    response = post(app, "Team Beta", [("submission", "s.csv", short)], lang="en")
    assert response.status == 422
    assert "3 test id(s) missing" in response.html and "Not accepted" in response.html
    assert queued(store) == [] and list(store.incoming.iterdir()) == []
    assert store.totals("geomforms1") == (0, 0)


@pytest.mark.parametrize(
    ("files", "why"),
    [
        ([], "Die Datei submission.csv fehlt."),
        ([("submission", "s.csv", b"x" * (rules.CSV_MAX + 1))], "submission.csv ist größer als 100 kB."),
        ([("margins", "m.csv", b"x" * (rules.MARGINS_MAX + 1))], "margins.csv ist größer als 100 kB."),
        ([("environment", "e.md", b"x" * (rules.ENVIRONMENT_MAX + 1))], "UMGEBUNG.md ist größer als 16 kB."),
        ([("environment", "e.md", b"\x00\x01")], "UMGEBUNG.md ist keine Textdatei."),
        ([("code", f"f{n}.py", b"x") for n in range(rules.CODE_FILES_MAX + 1)], "Mehr als 20 Code-Dateien."),
        ([("code", "a.py", b"x" * 200_000), ("code", "b.py", b"x" * 60_000)], "größer als 256 kB"),
        ([("code", "sub/a.py", b"x")], "Dateiname nicht erlaubt: sub/a.py"),
        ([("code", "..\\a.py", b"x")], "Dateiname nicht erlaubt"),
        ([("code", ".env", b"x")], "Dateiname nicht erlaubt: .env"),
        ([("code", "weights.pt", b"x")], "weights.pt: Archive und Gewichte"),
        ([("code", "code.ZIP", b"x")], "code.ZIP: Archive und Gewichte"),
        ([("code", "model.py", b"PK\x03\x04\x00\x00")], "model.py ist keine Textdatei."),
        ([("code", "a.py", b"x"), ("code", "A.py", b"y")], "A.py kommt zweimal vor."),
    ],
)
def test_caps_and_what_is_not_accepted(app, store, good, files, why):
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
        lambda good: form({"team": "a", "admin": "1"}, [("submission", "s.csv", good)]),
        lambda good: form({}, [("submission", "s.csv", good)]),
        lambda good: form({"team": "a"}, [("submission", "s.csv", good), ("submission", "t.csv", good)]),
        lambda good: form({}, [("team", "name.txt", b"a"), ("submission", "s.csv", good)]),
        lambda good: form({"team": "a", "code": "print(1)"}, [("submission", "s.csv", good)]),
        lambda good: ("multipart/form-data; boundary=x", b"not a form"),
    ],
)
def test_a_request_that_is_not_the_form_counts_against_nobody(app, store, good, request_of):
    response = app.submit("geomforms1", *request_of(good))
    assert response.status == 400 and "kein ausgefülltes Abgabeformular" in response.html
    assert queued(store) == []
    assert store.reserve("geomforms1", "a", "2026-11-17") == rules.TEAM_PER_DAY - 1


def test_everything_that_is_wrong_is_said_at_once(app, store, ids):
    """A file of weights among the code must not hide what is wrong with the CSV."""
    short = csv_bytes([(ids[0], "circle"), *((i, "square") for i in ids[1:-3])])
    response = post(app, "Team Delta", [("submission", "s.csv", short), ("code", "weights.pt", b"x")], lang="en")
    assert response.status == 422
    for sentence in ("weights.pt: we do not accept", "3 test id(s) missing", "1 invalid/empty label(s)"):
        assert sentence in response.html
    # First what is wrong, then what it costs.
    assert response.html.index("3 test id(s) missing") < response.html.index("It counts towards")
    assert queued(store) == [] and list(store.incoming.iterdir()) == []


def test_an_unknown_competition_has_no_answer(app, good):
    assert post(app, "a", [("submission", "s.csv", good)], slug="nothere") is None


# ----------------------------------------------------------------------------- the quotas


def test_ten_a_day_per_team_and_a_rejected_file_counts(app, store, good, ids, clock):
    broken = csv_bytes([(ids[0], "circle")])
    assert post(app, "Team Alpha", [("submission", "s.csv", broken)]).status == 422
    answers = [post(app, "Team Alpha", [("submission", "s.csv", good)]) for _ in range(rules.TEAM_PER_DAY - 1)]
    assert [a.status for a in answers] == [200] * (rules.TEAM_PER_DAY - 1)
    assert "noch 8 Abgabe(n)" in answers[0].html and "noch 0 Abgabe(n)" in answers[-1].html

    eleventh = post(app, "TEAM  alpha", [("submission", "s.csv", good)])
    assert eleventh.status == 429 and "heute schon 10 Abgaben" in eleventh.html
    assert len(queued(store)) == rules.TEAM_PER_DAY - 1
    # Another team is not touched by it.
    assert post(app, "Team Beta", [("submission", "s.csv", good)]).status == 200

    # The day is Berlin's: 22:59 UTC is still the 17th there, 23:00 UTC is the 18th.
    clock.moment = dt.datetime.fromisoformat("2026-11-17T22:58:00+00:00")
    assert post(app, "Team Alpha", [("submission", "s.csv", good)]).status == 429
    clock.moment = dt.datetime.fromisoformat("2026-11-17T23:00:00+00:00")
    assert post(app, "Team Alpha", [("submission", "s.csv", good)]).status == 200


def test_counters_of_past_days_are_not_kept(store):
    import sqlite3

    for team in ("a", "b", "c"):
        store.reserve("geomforms1", team, "2026-11-17")
    store.reserve("other", "a", "2026-11-17")
    store.reserve("geomforms1", "a", "2026-11-18")
    with sqlite3.connect(store.db) as conn:
        rows = conn.execute("SELECT slug, day, team, n FROM attempts ORDER BY slug, day, team").fetchall()
    assert rows == [("geomforms1", "2026-11-18", "a", 1), ("other", "2026-11-17", "a", 1)]


def test_an_invalid_team_name_counts_against_nobody(app, store, good):
    assert post(app, "a/b", [("submission", "s.csv", good)]).status == 422
    assert post(app, "", [("submission", "s.csv", good)]).status == 422
    assert store.reserve("geomforms1", "a/b", "2026-11-17") == rules.TEAM_PER_DAY - 1


def test_the_day_of_the_competition_is_full_and_that_is_not_the_teams_fault(app, store, good, monkeypatch):
    monkeypatch.setattr(rules, "ALL_PER_DAY", 2)
    assert [post(app, f"Team {n}", [("submission", "s.csv", good)]).status for n in range(2)] == [200, 200]
    third = post(app, "Team 2", [("submission", "s.csv", good)], lang="en")
    assert third.status == 429 and "already accepted 2 submissions today" in third.html
    assert "counts towards" not in third.html
    assert len(queued(store)) == 2 and list(store.incoming.iterdir()) == []
    # The attempt was given back: the team still has all ten.
    assert store.reserve("geomforms1", "team 2", "2026-11-17") == rules.TEAM_PER_DAY - 1


@pytest.mark.parametrize("limit", ["STORED_MAX", "BYTES_MAX"])
def test_a_full_competition_says_so_and_takes_nothing(app, store, good, monkeypatch, limit):
    """§4.10: the error state. It is not about the file, it counts against no quota, and nothing
    that is stored is touched."""
    monkeypatch.setattr(rules, limit, 1)
    assert post(app, "Team Alpha", [("submission", "s.csv", good)]).status == 200
    refused = post(app, "Team Beta", [("submission", "s.csv", good)])
    assert refused.status == 507
    assert "Nicht genug Speicherplatz" in refused.html and "nicht an deiner Datei" in refused.html
    assert [m["key"] for m in queued(store)] == ["team alpha"]
    assert store.reserve("geomforms1", "team beta", "2026-11-17") == rules.TEAM_PER_DAY - 1
    # What the moderation discards makes room again.
    assert store.forget([queued(store)[0]["id"]]) == 1
    assert post(app, "Team Beta", [("submission", "s.csv", good)]).status == 200


def test_the_reserve_lets_a_submission_in_flight_finish_but_is_a_ceiling(store, monkeypatch):
    monkeypatch.setattr(rules, "BYTES_MAX", 1000)
    monkeypatch.setattr(rules, "BYTES_RESERVE", 1100)
    entry = {"slug": "c", "team": "t", "shown": "T", "received": "2026-11-17T10:00:00+00:00", "day": "2026-11-17"}
    assert store.accept(sid="a", size=990, **entry) is None
    assert store.accept(sid="b", size=200, **entry) == "sub.full"  # would pass the reserve
    assert store.accept(sid="c", size=100, **entry) is None  # below the limit when asked, within the reserve
    assert store.accept(sid="d", size=1, **entry) == "sub.full"  # at the limit: nothing new
    assert store.totals("c") == (2, 1090)


def test_limits_hold_when_everybody_asks_at_once(app, store, good, monkeypatch):
    """Check and count are one transaction (Playbook §3.6: a limit that is checked, awaited, then
    counted is not a limit)."""
    monkeypatch.setattr(rules, "ALL_PER_DAY", 7)
    statuses = []

    def one(team: str) -> None:
        statuses.append(post(app, team, [("submission", "s.csv", good)]).status)

    same = [threading.Thread(target=one, args=("Team Alpha",)) for _ in range(25)]
    for thread in same:
        thread.start()
    for thread in same:
        thread.join()
    assert statuses.count(200) == 7 and statuses.count(429) == 18
    assert len(queued(store)) == 7 and store.totals("geomforms1")[0] == 7

    monkeypatch.setattr(rules, "ALL_PER_DAY", 500)
    statuses.clear()
    more = [threading.Thread(target=one, args=("Team Beta",)) for _ in range(25)]
    for thread in more:
        thread.start()
    for thread in more:
        thread.join()
    assert statuses.count(200) == rules.TEAM_PER_DAY and statuses.count(429) == 25 - rules.TEAM_PER_DAY


def test_the_service_never_looks_at_the_senders_address_and_writes_no_log():
    """The privacy text says the service does not store an IP address. It cannot store what it
    never reads: no module of it touches the client's address, and the request log is silent."""
    from conftest import ROOT

    from service import web

    for module in sorted((ROOT / "service").glob("*.py")):
        source = module.read_text(encoding="utf-8")
        for word in ("client_address", "X-Forwarded-For", "X-Real-IP", "REMOTE_ADDR", "getpeername"):
            assert word not in source, (module.name, word)
    handler = web.make_handler(app=None)
    assert handler.log_message(None, "%s", "anything") is None
    assert "def log_message" in (ROOT / "service" / "web.py").read_text(encoding="utf-8")


# ------------------------------------------------------------------------------ the worker


def git(repo, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def remote(tmp_path):
    path = tmp_path / "submissions.git"
    subprocess.run(["git", "init", "--quiet", "--bare", str(path)], check=True)
    return path


def test_the_worker_writes_one_commit_per_submission_with_the_time_of_receipt(app, store, good, tmp_path, remote):
    post(app, "Team Alpha", [("submission", "s.csv", good), ("code", "predict.py", b"print(1)\n")])
    post(app, "Team Beta", [("submission", "s.csv", good)])
    first, second = queued(store)
    clone = tmp_path / "worker-clone"

    assert worker.run(store.queue, clone, str(remote)) == [first["id"], second["id"]]
    assert list(store.queue.iterdir()) == []
    # Dates as seconds: how git writes an ISO date differs between its versions (2.43 prints
    # +00:00 for UTC, 2.56 prints Z), and the CI runner has another git than this machine.
    log = git(remote, "log", "--format=%s|%ct|%at|%an", "submissions").splitlines()

    def seconds(iso: str) -> int:
        return int(dt.datetime.fromisoformat(iso).timestamp())

    assert (first["received"], second["received"]) == ("2026-11-17T10:00:01+00:00", "2026-11-17T10:00:02+00:00")
    assert log == [
        f"geomforms1: team beta {second['id']}|{seconds(second['received'])}|{seconds(second['received'])}|compete",
        f"geomforms1: team alpha {first['id']}|{seconds(first['received'])}|{seconds(first['received'])}|compete",
        log[2],
    ]
    assert "Abgabe-Depot angelegt" in log[2]
    tree = git(remote, "ls-tree", "-r", "--name-only", "submissions").splitlines()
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
    assert len(git(remote, "log", "--format=%H", "submissions").splitlines()) == 3


def test_a_push_that_fails_loses_nothing_and_commits_nothing_twice(app, store, good, tmp_path, remote):
    post(app, "Team Alpha", [("submission", "s.csv", good)])
    clone = tmp_path / "worker-clone"
    worker.prepare(clone, str(remote), "submissions")
    git(clone, "remote", "set-url", "origin", str(tmp_path / "nowhere.git"))
    with pytest.raises(subprocess.CalledProcessError):
        worker.run(store.queue, clone, str(remote))
    assert len(queued(store)) == 1  # still waiting

    git(clone, "remote", "set-url", "origin", str(remote))
    assert len(worker.run(store.queue, clone, str(remote))) == 1
    assert len(git(remote, "log", "--format=%H", "submissions").splitlines()) == 2
    assert queued(store) == []


# ------------------------------------------------------------------- what a team keeps (§4.9)


def row(team: str, n: int, accuracy: float | None, f1: float | None = None) -> dict:
    valid = accuracy is not None
    return {
        "team": team,
        "key": team.casefold(),
        "id": f"2026111{n}",
        "submitted": f"2026-11-1{n}T10:00:00+00:00",
        "accuracy": accuracy,
        "macro_f1": (accuracy if f1 is None else f1) if valid else None,
        "valid": valid,
        "problems": [] if valid else [{"key": "err.label", "params": {"n": 1}}],
        "bytes": 10,
    }


def dropped_ids(rows: list[dict]) -> list[str]:
    return [r["id"] for r in moderation.to_drop(rows)]


def test_a_team_keeps_its_four_best_and_its_newest():
    rows = [row("A", n, acc) for n, acc in enumerate([0.9, 0.5, 0.8, 0.7, 0.6, 0.95, 0.1])]
    # best four: 0.95 (5), 0.9 (0), 0.8 (2), 0.7 (3); newest: 6 -> five stay, 1 and 4 go.
    assert dropped_ids(rows) == ["20261111", "20261114"]


def test_four_stay_when_the_newest_is_among_the_best():
    rows = [row("A", n, acc) for n, acc in enumerate([0.9, 0.5, 0.8, 0.7, 0.6, 0.95])]
    assert dropped_ids(rows) == ["20261111", "20261114"]
    assert len(rows) - len(dropped_ids(rows)) == rules.KEEP_BEST


def test_rejected_ones_go_first_except_the_newest():
    rows = [row("A", 0, None), row("A", 1, 0.5), row("A", 2, None)]
    assert dropped_ids(rows) == ["20261110"]


def test_ties_are_broken_by_f1_and_then_by_the_earlier_one():
    rows = [row("A", 0, 0.9, 0.80), row("A", 1, 0.9, 0.85), row("A", 2, 0.9, 0.85), row("A", 3, 0.9, 0.90)]
    rows += [row("A", 4, 0.9, 0.80), row("A", 5, 0.1)]
    # rank: 3, 1, 2, 0, then 4 (same scores as 0, later) -> 4 goes; 5 is the newest and stays.
    assert dropped_ids(rows) == ["20261114"]


def test_the_rule_is_per_team_and_a_small_team_loses_nothing():
    rows = [row("A", n, 0.5) for n in range(7)] + [row("B", n, 0.1) for n in range(rules.KEEP_PER_TEAM)]
    assert {r["key"] for r in moderation.to_drop(rows)} == {"a"}
    assert moderation.to_drop([row("B", n, 0.1) for n in range(rules.KEEP_BEST)]) == []

"""The whole path, as somebody outside sees it: open the submit page, send the form, and after
the evaluation find the team on the leaderboard.

Nothing is called directly here except what a person or a unit would run: the pages are fetched
over HTTP, the form is the one the page carries, the worker pushes into a real (bare) repository,
the moderation pulls from it. The stack is tools/dev.py's, with its own labels and clock.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import dev
import pytest
import rules
from conftest import (
    IN_PYODIDE,
    csv_bytes,
    first,
    form,
    guess_source,
    guessed,
    run_model,
    turned,
)
from sitelib import Site

from service import web


class Clock:
    def __init__(self) -> None:
        self.moment = dt.datetime.fromisoformat("2026-11-17T10:00:00+00:00")

    def __call__(self) -> dt.datetime:
        self.moment += dt.timedelta(minutes=1)
        return self.moment


@pytest.fixture
def stack(
    tmp_path: Path,
    staging_site: Site,
    truth_file: Path,
    small_data: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Any]:
    # The moderation's discard commit is the owner's own commit, made with his identity. A CI
    # runner has none.
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "Moderation")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "moderation@example.invalid")
    empty = tmp_path / "no-flat-files"
    empty.mkdir()
    sources = {
        "ground_truth": {"geomforms1": truth_file},
        "submissions": {"geomforms1": empty},
        "training": {"geomforms1": small_data},
    }
    stack: Any = dev.Stack(
        tmp_path / "stack", staging_site, sources=sources, now=Clock()
    )
    stack.rebuild()
    server = stack.server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    stack.url = f"http://127.0.0.1:{server.server_address[1]}"
    yield stack
    server.shutdown()
    server.server_close()


def get(stack: Any, path: str) -> Any:
    try:
        with urllib.request.urlopen(stack.url + path, timeout=10) as response:
            return (
                response.status,
                dict(response.headers),
                response.read().decode("utf-8"),
            )
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read().decode("utf-8")


def send(
    stack: Any, page_path: str, team: str, files: list[tuple[str, str, bytes]]
) -> Any:
    """What a browser does: read the form off the page, then post exactly that form."""
    status, _, page = get(stack, page_path)
    assert status == 200
    (tag,) = re.findall(r"<form\b[^>]*>", page)
    action = first(r'action="([^"]*)"', tag)
    assert 'method="post"' in tag and 'enctype="multipart/form-data"' in tag
    names = set(re.findall(r'<input[^>]*\bname="([^"]*)"', page))
    assert {"team", "lang"} | {name for name, _, _ in files} <= names
    hidden = dict(
        re.findall(
            r'<input type="hidden" name="([^"]*)" value="([^"]*)">', page
        )
    )
    # The box somebody ticks: required by the page, and its value is what the browser sends.
    ticked = first(
        r'<input id="terms" name="terms" type="checkbox" value="([^"]*)" required[ >]',
        tag_and_after(page),
    )
    content_type, body = form({**hidden, "team": team, "terms": ticked}, files)
    request = urllib.request.Request(
        stack.url + action, data=body, headers={"Content-Type": content_type}
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return (
                response.status,
                dict(response.headers),
                response.read().decode("utf-8"),
            )
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read().decode("utf-8")


def tag_and_after(page: str) -> str:
    return page[page.index("<form") :]


def predictions(labels: dict[int, int], wrong: int = 0) -> bytes:
    """The truth, with labels turned over: *wrong* of every 200, whatever the size of the test
    set, and as many of them in the half the leaderboard shows as in the other. So 40 is an
    accuracy of 0.8 on the whole test set and on the shown half alike, and the numbers below
    move neither with the data nor with the question which of the two a page prints."""
    assert len(labels) % 400 == 0, len(labels)
    spoilt = wrong * len(labels) // 200
    return turned(labels, seen=spoilt // 2, hidden=spoilt - spoilt // 2)


def git(repo: Any, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def board(stack: Any, path: str = "/geomforms1/") -> list[tuple[str, str, str]]:
    """(rank, name, accuracy) of every row of the leaderboard, read off the page."""
    _, _, page = get(stack, path)
    table = (
        page.split("<tbody>")[1].split("</tbody>")[0]
        if "<tbody>" in page
        else ""
    )
    return re.findall(
        r'<td class="rank">(\d+)</td><th scope="row" class="name">([^<]*)</th><td class="num">([^<]*)</td>',
        table,
    )


def test_somebody_submits_and_ends_up_on_the_leaderboard(
    stack: Any, labels: dict[int, int]
) -> None:
    assert board(stack) == []

    status, headers, answer = send(
        stack,
        "/geomforms1/submit/",
        "Ada Lovelace",
        [
            ("submission", "meine.csv", predictions(labels)),
            ("code", "predict.py", b"print('ada')\n"),
        ],
    )
    assert status == 200 and "Angekommen" in answer and "Ada Lovelace" in answer
    assert (
        headers["Cache-Control"] == "no-store"
        and "form-action 'none'" in headers["Content-Security-Policy"]
    )

    assert (
        send(
            stack,
            "/geomforms1/submit/",
            "Bob",
            [("submission", "s.csv", predictions(labels, wrong=40))],
        )[0]
        == 200
    )
    # A second, worse file of the same team, under another spelling of its name.
    assert (
        send(
            stack,
            "/geomforms1/submit/",
            "ada  LOVELACE",
            [("submission", "s.csv", predictions(labels, 90))],
        )[0]
        == 200
    )

    # Received is ranked at once: the scorer runs behind the worker, and nobody has to press
    # anything (DEVELOPMENT_PLAN.md §24; until 2026-11-18 the board waited for the owner).
    assert board(stack) == [
        ("1", "Ada Lovelace", "1,0000"),
        ("2", "Bob", "0,8000"),
    ]
    assert (
        len(git(stack.remote, "log", "--format=%H", "submissions").splitlines())
        == 4
    )  # three and the first commit

    # The owner's desk scores the same submissions the same way, and knows their commits.
    outcome = stack.moderate()
    rows, dropped = outcome["geomforms1"]
    # In the order they arrived; both spellings are one team.
    assert dropped == [] and [(r["key"], r["valid"]) for r in rows] == [
        (k, True) for k in ("ada lovelace", "bob", "ada lovelace")
    ]

    assert board(stack) == [
        ("1", "Ada Lovelace", "1,0000"),
        ("2", "Bob", "0,8000"),
    ]
    assert board(stack, "/geomforms1/en/") == [
        ("1", "Ada Lovelace", "1.0000"),
        ("2", "Bob", "0.8000"),
    ]
    status, _, published = get(stack, "/geomforms1/leaderboard.json")
    results = json.loads(published)["results"]
    assert [(r["participant"], r["rank"], r["accuracy"]) for r in results] == [
        ("Ada Lovelace", 1, 1.0),
        ("Bob", 2, 0.8),
    ]
    # The commit of the table is the commit that brought exactly these bytes in.
    best = min(rows, key=lambda r: -r["accuracy"])
    assert (
        git(stack.remote, "log", "-1", "--format=%s", best["commit"])
        == f"geomforms1: ada lovelace {best['id']}"
    )
    stored = f"{best['commit']}:geomforms1/submissions/ada lovelace/{best['id']}/submission.csv"
    assert git(stack.remote, "show", stored).encode() + b"\n" == predictions(
        labels
    )
    assert rows[0]["submitted"] == "2026-11-17T10:01:00+00:00"


def test_a_broken_file_is_refused_at_the_door_in_the_language_of_the_page(
    stack: Any, labels: dict[int, int], ids: list[int]
) -> None:
    broken = csv_bytes([(ids[0], "triangle"), *((i, 0) for i in ids[1:-2])])
    status, _, answer = send(
        stack,
        "/geomforms1/en/submit/",
        "Eve",
        [("submission", "s.csv", broken)],
    )
    assert status == 422 and 'lang="en"' in answer
    assert (
        "2 indices missing" in answer
        and "1 line(s) with a class that is not a whole number" in answer
    )
    assert "It counts towards this team name" in answer
    # Nothing reached the repository: there is not even a branch yet.
    assert git(stack.remote, "branch", "--list") == ""
    assert (
        send(
            stack,
            "/geomforms1/en/submit/",
            "a/b",
            [("submission", "s.csv", predictions(labels))],
        )[0]
        == 422
    )


@pytest.mark.skipif(
    shutil.which("curl") is None, reason="curl is not installed"
)
def test_a_client_we_did_not_write_sends_the_same_form(
    stack: Any, labels: dict[int, int], tmp_path: Path
) -> None:
    """The test's own form writer and service/multipart.py could agree on a mistake. curl's
    multipart writer is nobody's here."""
    csv = tmp_path / "upload.csv"
    csv.write_bytes(predictions(labels, wrong=10).replace(b"\n", b"\r\n"))
    (tmp_path / "a.py").write_text("print('a')\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("# ümlaut\n", encoding="utf-8")
    run = subprocess.run(
        [
            "curl",
            "--silent",
            "--output",
            str(tmp_path / "answer.html"),
            "--write-out",
            "%{http_code}",
        ]
        + [
            "--form",
            "team=Team Cürl",
            "--form",
            "lang=en",
            "--form",
            f"submission=@{csv}",
        ]
        + ["--form", f"terms={rules.TERMS_VERSION}"]
        + [
            "--form",
            f"code=@{tmp_path / 'a.py'}",
            "--form",
            f"code=@{tmp_path / 'b.py'}",
        ]
        + [f"{stack.url}/api/geomforms1/submit"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert run.stdout == "200", (tmp_path / "answer.html").read_text(
        encoding="utf-8"
    )
    assert "Received" in (tmp_path / "answer.html").read_text(encoding="utf-8")
    stack.moderate()
    assert board(stack) == [("1", "Team Cürl", "0,9500")]
    tree = git(
        stack.remote, "ls-tree", "-r", "--name-only", "-z", "submissions"
    ).split("\0")
    assert sum(name.endswith(("code/a.py", "code/b.py")) for name in tree) == 2
    # CRLF went in, CRLF is stored: the bytes of a submission are not touched.
    path = next(name for name in tree if name.endswith("submission.csv"))
    stored = subprocess.run(
        ["git", "-C", str(stack.remote), "show", f"submissions:{path}"],
        capture_output=True,
    ).stdout
    assert stored == csv.read_bytes()


def test_discarding_keeps_four_and_the_newest_and_the_next_submission_still_lands(
    stack: Any, labels: dict[int, int]
) -> None:
    """§4.9 through the whole path, as on the server (§50): after every scoring the scorer lists
    what the rule discards, and the worker's next run takes it off the branch in a commit of its
    own, between the submissions it pushes. The ledger forgets what went, the history keeps it,
    and at the owner's desk nothing is left to discard."""
    for wrong in (60, 10, 50, 20, 40, 30, 70):
        assert (
            send(
                stack,
                "/geomforms1/submit/",
                "Ada",
                [("submission", "s.csv", predictions(labels, wrong))],
            )[0]
            == 200
        )
    # The fifth scoring listed the one with 60 wrong, the sixth the one with 50 wrong; the sixth
    # and seventh run of the worker took them off. The newest (70 wrong) stays.
    tree = "submissions:geomforms1/submissions/ada"
    kept = git(stack.remote, "ls-tree", "-d", "--name-only", tree).splitlines()
    scored = json.loads((stack.base / "tables" / "geomforms1.json").read_text())
    rows = {row["id"]: row for row in scored["scored"]}
    assert sorted(rows[sid]["accuracy"] for sid in kept) == [
        0.65,
        0.8,
        0.85,
        0.9,
        0.95,
    ]
    assert len(kept) == rules.KEEP_PER_TEAM
    subjects = git(
        stack.remote, "log", "--format=%s", "submissions"
    ).splitlines()
    assert [line for line in subjects if "verworfen" in line] == [
        "geomforms1: 1 verworfen (je Team bleiben die 4 besten und die neuste)"
    ] * 2
    # Discarded, not erased: both are still in the history.
    ever = git(
        stack.remote, "log", "--format=", "--name-only", "submissions", "--"
    ).splitlines()
    assert len({line.split("/")[3] for line in ever if "/ada/" in line}) == 7
    assert stack.store.totals("geomforms1")[0] == rules.KEEP_PER_TEAM
    assert board(stack) == [("1", "Ada", "0,9500")]
    assert stack.moderate(prune=True)["geomforms1"][1] == []

    # The best so far: four stay, the newest among them. The scorer lists two, the worker's
    # next run takes them off, and a list carried out changes nothing on a run after that.
    assert (
        send(
            stack,
            "/geomforms1/submit/",
            "Ada",
            [("submission", "s.csv", predictions(labels))],
        )[0]
        == 200
    )
    assert list(stack.store.queue.iterdir()) == []
    assert board(stack) == [("1", "Ada", "1,0000")]
    assert (
        len(
            json.loads((stack.discards / "geomforms1.json").read_text())["drop"]
        )
        == 2
    )
    stack.work()
    stack.score()
    kept = git(stack.remote, "ls-tree", "-d", "--name-only", tree).splitlines()
    assert len(kept) == rules.KEEP_BEST
    assert stack.store.totals("geomforms1")[0] == rules.KEEP_BEST
    assert (
        json.loads((stack.discards / "geomforms1.json").read_text())["drop"]
        == []
    )
    head = git(stack.remote, "rev-parse", "submissions")
    stack.work()
    assert git(stack.remote, "rev-parse", "submissions") == head


def test_the_addresses_answer_as_the_role_is_meant_to(
    stack: Any, labels: dict[int, int]
) -> None:
    def csp(path: str) -> str:
        return get(stack, path)[1]["Content-Security-Policy"]

    # The submit pages may send the form and run the check on the spot; no other page may both.
    for page in ("/geomforms1/submit/", "/geomforms1/en/submit/"):
        assert (
            "form-action 'self'" in csp(page)
            and "script-src 'self'" in csp(page)
            and "connect-src 'self'" in csp(page)
        )
    assert "script-src" not in csp(
        "/geomforms1/"
    ) and "form-action 'self'" not in csp("/geomforms1/check/")
    assert "form-action 'none'" in csp(
        "/geomforms1/"
    ) and "form-action 'none'" in csp("/geomforms1/check/")
    # The file name does not match the pattern: under it the form would not be sent.
    assert "form-action 'none'" in csp("/geomforms1/submit/index.html")

    assert get(stack, "/api/geomforms1/submit")[0] == 405
    assert get(stack, "/api/geomforms1/")[0] == 404

    # The sign of life for the server's watchdog: 204, no body, nothing read and nothing stored.
    # It answers GET only, and a competition cannot be named "health".
    before = sorted(p.name for p in stack.store.dir.rglob("*"))
    status, headers, body = get(stack, "/api/health")
    assert (status, body, headers["Cache-Control"]) == (204, "", "no-store")
    assert sorted(p.name for p in stack.store.dir.rglob("*")) == before
    assert (
        get(stack, "/api/health/")[0] == 404
        and get(stack, "/api/health?x=1")[0] == 404
    )

    def post(path: str, body: bytes, headers: dict) -> tuple[int, str]:
        request = urllib.request.Request(
            stack.url + path, data=body, headers=headers
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode("utf-8")

    content_type, body = form(
        {"team": "x"}, [("submission", "s.csv", predictions(labels))]
    )
    assert (
        post("/api/nothere/submit", body, {"Content-Type": content_type})[0]
        == 404
    )
    assert post("/api/health", body, {"Content-Type": content_type})[0] == 404
    assert (
        post("/api/health/submit", body, {"Content-Type": content_type})[0]
        == 404
    )
    assert (
        post("/geomforms1/submit/", body, {"Content-Type": content_type})[0]
        == 404
    )

    # An answer carries each header once. The role leaves /api/ to the service; if both sent
    # them, every answer would have two policies, and the stricter reading of two is a guess.
    import http.client

    connection = http.client.HTTPConnection(
        "127.0.0.1", int(stack.url.rsplit(":", 1)[1]), timeout=10
    )
    connection.request(
        "POST",
        "/api/geomforms1/submit",
        body=body,
        headers={"Content-Type": content_type},
    )
    answer_headers = connection.getresponse().msg
    connection.close()
    assert answer_headers.get_all("Content-Security-Policy") == [
        web.HEADERS["Content-Security-Policy"]
    ]
    assert answer_headers.get_all("Cache-Control") == ["no-store"]
    assert answer_headers.get_all("Server") == ["compete"]

    # Too large: nothing is kept, and the sender is told so on a page, not by a dropped line.
    status, answer = post(
        "/api/geomforms1/submit",
        b"x" * (rules.BODY_MAX + 1),
        {"Content-Type": content_type},
    )
    assert (
        status == 413 and f"größer als {rules.kb(rules.BODY_MAX)} kB" in answer
    )
    assert (
        post(
            "/api/nothere/submit",
            b"x" * (rules.BODY_MAX + 1),
            {"Content-Type": content_type},
        )[0]
        == 404
    )
    assert (
        list(stack.store.queue.iterdir()) == []
        and list(stack.store.incoming.iterdir()) == []
    )
    # Far too large: the line is closed, with or without the sender having seen the 413.
    try:
        status, _ = post(
            "/api/geomforms1/submit",
            b"x" * (web.DRAIN_MAX + 1),
            {"Content-Type": content_type},
        )
    except (urllib.error.URLError, ConnectionError):
        status = 413
    assert status == 413
    assert (
        get(stack, "/geomforms1/")[0] == 200
    )  # and the service is still there


@pytest.mark.parametrize(
    "how", ["here", pytest.param("pyodide", marks=IN_PYODIDE)]
)
def test_a_model_guesses_and_ends_up_on_the_leaderboard_at_about_a_half(
    how: str,
    stack: Any,
    labels: dict[int, int],
    small_data: Path,
    tmp_path: Path,
) -> None:
    """Variant B without its browser (DEVELOPMENT_PLAN.md §26, §27): a model draws a class for
    every test picture, uniformly; the file made from it and the model itself go through the
    form; the scorer ranks it at once. A guess is right about every second time, so each of
    them stands near 0.5, some a little above. Where the pinned Pyodide is installed, the file
    is made there, by the runner and the harness the page "Develop" starts; without it, by the
    same draw in this Python (tests/test_run.py holds the two against each other).

    The seeds leave out 7: the labels of these tests are that seed's draw (tests/conftest.py)."""
    seeds = (1, 2, 3)
    for seed in seeds:
        source = guess_source(seed)
        if how == "pyodide":
            work = tmp_path / f"run-{seed}"
            done = run_model(source, work, small_data)
            assert done.returncode == 0, done.stderr
            made = (work / "submission.csv").read_bytes()
        else:
            made = guessed(seed, len(labels))
        files = [
            ("submission", "submission.csv", made),
            ("code", "model.py", source),
        ]
        status, _, answer = send(
            stack, "/geomforms1/submit/", f"Zufall {seed}", files
        )
        assert status == 200 and "Angekommen" in answer, answer

    rows = board(stack)
    assert sorted(name for _, name, _ in rows) == [
        f"Zufall {seed}" for seed in seeds
    ]
    shares = [float(share.replace(",", ".")) for _, _, share in rows]
    # Five standard deviations of a guess over this many test cases; and the best one leads.
    assert all(
        abs(share - 0.5) < 0.04 for share in shares
    ) and shares == sorted(shares, reverse=True)

    # What made each file lies next to it in the repository: the program, with its seed.
    tree = git(
        stack.remote, "ls-tree", "-r", "--name-only", "submissions"
    ).splitlines()
    programs = [name for name in tree if name.endswith("/code/model.py")]
    assert len(programs) == len(seeds)
    stored = {
        git(stack.remote, "show", f"submissions:{name}").encode() + b"\n"
        for name in programs
    }
    assert stored == {guess_source(seed) for seed in seeds}

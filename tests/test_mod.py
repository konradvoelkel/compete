"""The moderation page (service/mod.py, DEVELOPMENT_PLAN.md §22): what the owner reads.

Two places are played here. The page as the server runs it reads the worker's clone and has no
button. The page as the owner runs it, through tools/dev.py's stack, has a desk with the labels
and two buttons. Every repository is a temporary one; nothing here pushes anywhere else.
"""

from __future__ import annotations

import http.client
import inspect
import json
import os
import re
import socket
import stat
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import app_files
import dev
import moderate as moderation
import pytest
import rules
from conftest import ROOT, first, form
from sitelib import SOURCE_URL, Site
from test_workflow import Clock, git, predictions

from service import erasure, mod, worker
from service.app import App
from service.store import Store

SLUG = "geomforms1"
HERE = f"/{SLUG}/mod/"
HOSTILE = (
    b"import os\n"
    b"print('<script>alert(1)</script>')\n"
    b'x = "</pre><img src=x onerror=alert(2)>&amp;"\n'
    b"# rechts nach links: \xe2\x80\xae versteckt \xe2\x80\x8b\n"
)


@pytest.fixture
def stack(
    tmp_path: Path,
    staging_site: Site,
    truth_file: Path,
    small_data: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Any:
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "Moderation")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "moderation@example.invalid")
    empty = tmp_path / "no-flat-files"
    empty.mkdir()
    sources = {
        "ground_truth": {SLUG: truth_file},
        "submissions": {SLUG: empty},
        "training": {SLUG: small_data},
    }
    stack = dev.Stack(
        tmp_path / "stack", staging_site, sources=sources, now=Clock()
    )
    stack.rebuild()
    return stack


def submit(
    stack: Any, team: str, data: bytes, code: tuple[tuple[str, bytes], ...] = ()
) -> None:
    """One accepted submission, pushed by the worker."""
    files = [
        ("submission", "s.csv", data),
        *(("code", name, content) for name, content in code),
    ]
    content_type, body = form(
        {"team": team, "terms": rules.TERMS_VERSION}, files
    )
    response = App(stack.store, stack.site, now=stack.now).submit(
        SLUG, content_type, body
    )
    assert response is not None
    assert response.status == 200, response.html
    assert stack.work()


class Served:
    def __init__(self, server: Any) -> None:
        self.server = server
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.port = server.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}"

    def ask(
        self, path: str, fields: dict | None = None, headers: dict | None = None
    ) -> Any:
        """GET, or with *fields* the POST a form sends. (status, headers, text)."""
        data = (
            urllib.parse.urlencode(fields).encode("ascii")
            if fields is not None
            else None
        )
        request = urllib.request.Request(
            self.url + path, data=data, headers=headers or {}
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return (
                    response.status,
                    response.headers,
                    response.read().decode("utf-8", "replace"),
                )
        except urllib.error.HTTPError as error:
            return error.code, error.headers, error.read().decode("utf-8")

    def token(self) -> str:
        return first(
            r'<input type="hidden" name="token" value="([^"]*)">',
            self.ask(HERE)[2],
        )

    def press(self, action: str, **more: str) -> Any:
        return self.ask(HERE, {"token": self.token(), "action": action, **more})


@pytest.fixture
def serving() -> Iterator[Any]:
    """Start servers and stop them afterwards."""
    started = []

    def start(server: Any) -> Served:
        started.append(server)
        return Served(server)

    yield start
    for server in started:
        server.shutdown()
        server.server_close()


@pytest.fixture
def on_the_server(stack: Any, serving: Any) -> Any:
    """The page as the role runs it: over the worker's clone, without a desk."""

    def start(**more: Any) -> Served:
        page = mod.Mod(stack.base / "worker-clone", stack.site, **more)
        return serving(mod.serve(page, 0))

    return start


@pytest.fixture
def at_home(stack: Any, serving: Any) -> Served:
    """The page as tools/dev.py serves it: one address with the site, the form and the desk."""
    return serving(stack.server(0))


def main_of(page: str) -> str:
    return page.split("<main>")[1].split("<footer>")[0]


def rows_of(page: str) -> list[list[str]]:
    body = page.split("<tbody>")[1].split("</tbody>")[0]
    return [
        # The team is the row's header (DEVELOPMENT_PLAN.md §42.3 Nr. 8), a cell like the others.
        re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row)
        for row in re.findall(r"<tr>(.*?)</tr>", body)
    ]


# ------------------------------------------------------------------------- on the server


def test_the_list_shows_what_arrived_before_anybody_scored_it(
    stack: Any, labels: dict[int, int], on_the_server: Any
) -> None:
    submit(
        stack,
        "Ada Lovelace",
        predictions(labels, 10),
        (("predict.py", b"print('ada')\n"), ("net.py", b"x = 1\n")),
    )
    bobs = predictions(labels, 40)
    submit(stack, "Bob", bobs)
    # The size of a submission follows the number of test pictures, so it is read off the file.
    weight = f"{len(bobs) / 1000:.1f} kB".replace(".", ",")
    status, headers, page = on_the_server().ask(HERE)
    assert status == 200 and 'lang="de"' in page
    assert (
        "2 Abgabe(n) von 2 Team(s) im Klon, 0 davon in der Punktetabelle."
        in page
    )
    newest, older = rows_of(page)
    # Team (a link to the submission), time, code files, size, accepted terms, shape, the two scores.
    assert re.fullmatch(
        rf'<a href="/{SLUG}/mod/\?id=\d{{8}}T\d{{6}}Z-[0-9a-f]{{6}}">Bob</a>',
        newest[0],
    )
    assert "Ada Lovelace</a>" in older[0]
    assert newest[1:] == [
        "17.11.2026, 10:02",
        "–",
        weight,
        rules.TERMS_VERSION,
        "gültig",
        "–",
        "–",
    ]
    assert older[1:3] == ["17.11.2026, 10:01", "2"] and older[4:] == [
        rules.TERMS_VERSION,
        "gültig",
        "–",
        "–",
    ]
    assert '<th scope="col">Eingang (UTC)</th>' in page
    # It reads and nothing else, and says where the rest happens.
    assert (
        "Diese Seite liest nur." in page
        and "tools/moderate.py --repo DIR --serve" in page
    )
    assert (
        "Gezeigt wird der Klon des Workers" in page
        and "bis die nächste Abgabe eintrifft" in page
    )
    assert (
        "<form" not in page and "<button" not in page and "<input" not in page
    )
    assert "form-action 'none'" in headers["Content-Security-Policy"]


def test_a_strangers_code_is_text_and_nothing_else(
    stack: Any, labels: dict[int, int], on_the_server: Any
) -> None:
    submit(stack, "Mallory", predictions(labels, 5), (("evil.py", HOSTILE),))
    served = on_the_server()
    link = first(r'href="(/[^"]*\?id=[^"]*)"', served.ask(HERE)[2])
    status, headers, page = served.ask(link)
    assert status == 200
    shown = main_of(page)
    # Every character that could end the <pre> or start a tag arrives as an entity.
    assert "print(&#x27;&lt;script&gt;alert(1)&lt;/script&gt;&#x27;)" in shown
    assert (
        "x = &quot;&lt;/pre&gt;&lt;img src=x onerror=alert(2)&gt;&amp;amp;&quot;"
        in shown
    )
    assert "<script" not in page and "<img" not in page and "<style" not in page
    assert not re.search(r"<[^>]*\son[a-z]+=", page) and not re.search(
        r"<[^>]*\sstyle=", page
    )
    # One <pre> per file, each closed once: nothing in a file closed one early.
    assert (
        shown.count('<pre tabindex="0">')
        == shown.count("</pre>")
        == shown.count("<details")
        == 2
    )
    assert "<summary>code/evil.py · 0,1 kB · 4 Zeile(n)</summary>" in shown
    # What cannot be seen is shown by its number, and the page says how many.
    assert "# rechts nach links: ⟦U+202E⟧ versteckt ⟦U+200B⟧" in shown
    assert "\u202e" not in page and "\u200b" not in page
    assert (
        "2 unsichtbare(s) oder steuernde(s) Zeichen sichtbar gemacht." in shown
    )
    # The code is open, the table of predictions is folded; nothing is loaded from elsewhere.
    assert (
        shown.index("<details open>")
        < shown.index("code/evil.py")
        < shown.index("<details>\n<summary>submission")
    )
    targets = re.findall(r'(?:href|src|action)="([^"]*)"', page)
    # The one address elsewhere is the footer's link to the repository, the same on every page.
    assert targets.count(SOURCE_URL) == 1
    assert all(
        t.startswith(("/", stack.site.origin + "/")) and not t.startswith("//")
        for t in targets
        if t != SOURCE_URL
    )
    for name, value in mod.READING.items():
        assert headers.get_all(name) == [value], name
    assert (
        headers["X-Robots-Tag"] == "noindex, nofollow"
        and headers["Cache-Control"] == "no-store"
    )


def test_the_static_checker_says_where_to_look_and_what_it_quotes_is_text(
    stack: Any, labels: dict[int, int], on_the_server: Any
) -> None:
    """§49.3: the findings stand above the file, each with its line and reason, and the few
    characters of the file a finding names are escaped and shown like the file itself."""
    code = (
        "import os\nopen(f'/{x}</code><script>', 'w')\nopen('/tmp/‮', 'w')\n"
    ).encode()
    submit(
        stack,
        "Mallory",
        predictions(labels, 5),
        (("look.py", code), ("notes.txt", b"import os\n")),
    )
    served = on_the_server()
    link = first(r'href="(/[^"]*\?id=[^"]*)"', served.ask(HERE)[2])
    page = served.ask(link)[2]
    shown = main_of(page)
    assert (
        '<th scope="row">Statischer Prüfer</th>'
        '<td class="name">3 Stelle(n) zum Hinsehen in 1 Datei(en)</td>'
    ) in shown
    assert "Statischer Prüfer: 3 Stelle(n) zum Hinsehen." in shown
    assert (
        "<li>Zeile 1: importiert ein Modul für Prozesse, Dateien, Netz oder Code aus "
        "Bytes <code>os</code></li>"
    ) in shown
    assert (
        "<code>f&#x27;/{x}&lt;/code&gt;&lt;script&gt;&#x27;</code></li>"
        in shown
    )
    # A character one cannot see reaches the finding written out, as Python writes it.
    assert "<code>&#x27;/tmp/\\u202e&#x27;</code></li>" in shown
    assert "<script" not in page and "‮" not in page
    # The findings come before the file they are about; only Python is read.
    assert shown.index('<ul class="findings">') < shown.index("<pre")
    assert shown.count("Statischer Prüfer:") == 1


def test_bytes_that_are_no_text_do_not_break_the_page() -> None:
    text, marked, clean = mod.shown(b"a\xff\x00b\x1b[31m\r\n\tc\xef\xbb\xbf")
    assert (text, marked, clean) == (
        "a\ufffd⟦U+0000⟧b⟦U+001B⟧[31m\r\n\tc⟦U+FEFF⟧",
        3,
        False,
    )
    assert mod.shown("größer <\u2028>".encode()) == (
        "größer &lt;⟦U+2028⟧&gt;",
        1,
        True,
    )


def spoil(clone: Any, truth_file: Path) -> Any:
    """Put into a clone's working tree what the service never writes. Returns the places."""
    base = clone / SLUG / "submissions"
    team = next(p for p in sorted(base.iterdir()) if p.is_dir())
    honest = next(iter(sorted(team.iterdir())))
    meta = json.loads((honest / "meta.json").read_text(encoding="utf-8"))

    def copy_of(sid: str, key: str = team.name, **changed: Any) -> dict:
        target = base / key / sid
        target.mkdir(parents=True)
        (target / "submission.csv").write_bytes(
            (honest / "submission.csv").read_bytes()
        )
        record = {
            **meta,
            "id": sid,
            "key": key,
            "files": ["submission.csv"],
            **changed,
        }
        record["bytes"] = (target / "submission.csv").stat().st_size
        (target / "meta.json").write_text(json.dumps(record), encoding="utf-8")
        return record

    def rewrite(sid: str, **changed: Any) -> None:
        path = base / team.name / sid / "meta.json"
        path.write_text(
            json.dumps(
                {**json.loads(path.read_text(encoding="utf-8")), **changed}
            ),
            encoding="utf-8",
        )

    # The labels as somebody's predictions: a link where the table should be. The record is as
    # good as it can be made, sizes and all, so that the link is the only thing wrong with it.
    labels_size = truth_file.stat().st_size
    copy_of("20261117T110000Z-aaaaaa")
    (base / team.name / "20261117T110000Z-aaaaaa" / "submission.csv").unlink()
    (
        base / team.name / "20261117T110000Z-aaaaaa" / "submission.csv"
    ).symlink_to(truth_file)
    rewrite("20261117T110000Z-aaaaaa", bytes=labels_size)
    # The labels as a code file, listed and all.
    linked = copy_of(
        "20261117T110001Z-bbbbbb", files=["code/labels.py", "submission.csv"]
    )
    (base / team.name / linked["id"] / "code").mkdir()
    (base / team.name / linked["id"] / "code" / "labels.py").symlink_to(
        truth_file
    )
    rewrite(linked["id"], bytes=linked["bytes"] + labels_size)
    # A whole directory that is a link to an honest one.
    (base / team.name / "20261117T110002Z-cccccc").symlink_to(
        honest, target_is_directory=True
    )
    # A record that names another team than the directory it lies in, and one with markup as its name.
    copy_of(
        "20261117T110003Z-dddddd",
        key="other team",
        team="Somebody Else",
        competition=SLUG,
    )
    (base / "other team" / "20261117T110003Z-dddddd" / "meta.json").write_text(
        json.dumps({**meta, "id": "20261117T110003Z-dddddd"}), encoding="utf-8"
    )
    copy_of("20261117T110004Z-eeeeee", team="<script>alert(3)</script>")
    # Things that are not directories of submissions at all.
    (base / "<b>fett<").mkdir()
    (base / "<b>fett<" / "x").mkdir()
    (base / team.name / "notes.txt").write_text("hello", encoding="utf-8")
    (base / "team-as-link").symlink_to(team, target_is_directory=True)
    return [
        f"{team.name}/20261117T110000Z-aaaaaa",
        f"{team.name}/20261117T110001Z-bbbbbb",
        f"{team.name}/20261117T110002Z-cccccc",
        "other team/20261117T110003Z-dddddd",
        f"{team.name}/20261117T110004Z-eeeeee",
        "&lt;b&gt;fett&lt;/x",
        f"{team.name}/notes.txt",
        "team-as-link",
    ]


def test_what_the_service_did_not_write_is_listed_and_never_shown(
    stack: Any, labels: dict[int, int], truth_file: Path, on_the_server: Any
) -> None:
    """The clone is another repository's content. A link in it must not put a file of this
    machine on the page -- at the owner's, the hidden labels."""
    submit(
        stack, "Ada", predictions(labels, 10), (("predict.py", b"print(1)\n"),)
    )
    places = spoil(stack.base / "worker-clone", truth_file)
    served = on_the_server()
    status, _, page = served.ask(HERE)
    assert (
        status == 200
        and "1 Abgabe(n) von 1 Team(s) im Klon" in page
        and len(rows_of(page)) == 1
    )
    odd = page.split("<h2>Nicht lesbar</h2>")[1]
    listed = re.findall(r"<li><code>(.*?)</code>: <code>(.*?)</code></li>", odd)
    assert sorted(place for place, _ in listed) == sorted(places)
    assert all(reason for _, reason in listed)
    assert "<script" not in page and "<b>" not in page
    # None of them has a page, and the labels are in no answer.
    needle = truth_file.read_text(encoding="utf-8").strip()
    answers = [page]
    for place in places:
        sid = place.rsplit("/", 1)[-1]
        if mod.shape.SID.fullmatch(sid):
            status, _, answer = served.ask(f"{HERE}?id={sid}")
            assert status == 404 and "<pre" not in answer, place
            answers.append(answer)
    honest = first(r'href="(/[^"]*\?id=[^"]*)"', page)
    answers.append(served.ask(honest)[2])
    assert answers[-1].count('<pre tabindex="0">') == 2
    assert all(needle not in answer for answer in answers)


def test_a_table_that_was_delivered_shows_its_numbers_and_still_no_button(
    stack: Any, labels: dict[int, int], on_the_server: Any, tmp_path: Path
) -> None:
    submit(stack, "Ada", predictions(labels, 10))
    submit(stack, "Bob", predictions(labels, 40))
    # Scored at the owner's, and the table brought to the server with the service's files.
    rows, _ = stack.moderate()[SLUG]
    submit(stack, "Carol", predictions(labels, 20))
    page = on_the_server(scores={SLUG: stack.scores(SLUG)}).ask(HERE)[2]
    assert (
        "3 Abgabe(n) von 3 Team(s) im Klon, 2 davon in der Punktetabelle."
        in page
    )
    assert [
        (row[0].split(">")[1].split("<")[0], row[6]) for row in rows_of(page)
    ] == [
        ("Carol", "–"),
        ("Bob", "0,8000"),
        ("Ada", "0,9500"),
    ]
    assert rows_of(page)[0][7] == "–" and all(
        re.fullmatch(r"0,\d{4}", row[7]) for row in rows_of(page)[1:]
    )
    assert len(rows) == 2
    assert (
        "würde verworfen" not in page
        and "Regel" not in page
        and "<form" not in page
    )
    # A table that is none is no table: the page still answers.
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    assert (
        "0 davon in der Punktetabelle"
        in on_the_server(scores={SLUG: broken}).ask(HERE)[2]
    )


def test_without_a_desk_nothing_can_be_changed(
    stack: Any, labels: dict[int, int], on_the_server: Any
) -> None:
    submit(stack, "Ada", predictions(labels, 10))
    served = on_the_server()
    before = git(stack.remote, "rev-parse", "submissions")
    assert (
        "token" not in served.ask(HERE)[2]
    )  # there is no form to read one from
    for fields in (
        {"action": "evaluate"},
        {"action": "discard", "confirm": "1", "token": "x"},
        {},
    ):
        status, headers, body = served.ask(HERE, fields)
        assert (status, body, headers["Allow"]) == (405, "", "GET")
    # The confirmation page of discarding belongs to the desk; here the address does not exist.
    assert served.ask(f"{HERE}?step=discard")[0] == 404
    assert (
        git(stack.remote, "rev-parse", "submissions") == before
        and not stack.scores(SLUG).exists()
    )


def test_addresses_that_are_not_the_pages(
    stack: Any, labels: dict[int, int], on_the_server: Any
) -> None:
    submit(stack, "Ada", predictions(labels, 10))
    served = on_the_server()
    for path in (
        "/nothere/mod/",
        f"{HERE}?id=../../etc",
        f"{HERE}?id=20261117T100100Z-abcdef&x=1",
        f"{HERE}?x",
    ):
        assert served.ask(path)[0] == 404, path
    assert (
        served.ask(f"{HERE}index.html")[0] == 404 and served.ask("/")[0] == 404
    )
    # A well-formed id nobody has: a page that says so and leads back.
    status, _, page = served.ask(f"{HERE}?id=20200101T000000Z-000000")
    assert (
        status == 404
        and "keine lesbare Abgabe" in page
        and f'href="{HERE}"' in page
    )
    # Without the slash the role's matcher would not fit: sent on, like a directory.
    connection = http.client.HTTPConnection(
        "127.0.0.1", served.port, timeout=10
    )
    connection.request("GET", f"/{SLUG}/mod")
    answer = connection.getresponse()
    assert (answer.status, answer.getheader("Location")) == (308, HERE)
    connection.close()
    # The stylesheet is the site's to serve, not this process's.
    assert served.ask("/assets/style.css")[0] == 404


# ---------------------------------------------------------------- where it listens, and what ships


def test_the_page_listens_on_this_machine_only(
    stack: Any, tmp_path: Path, on_the_server: Any
) -> None:
    assert on_the_server().server.server_address[0] == "127.0.0.1"
    assert "host" not in inspect.signature(mod.serve).parameters
    for extra in (["--host", "0.0.0.0"], ["--bind", "0.0.0.0"], ["0.0.0.0"]):
        with pytest.raises(SystemExit):
            mod.main(["--clone", str(tmp_path), *extra])
        with pytest.raises(SystemExit):
            moderation.main(["--repo", str(tmp_path), "--serve", *extra])
    # The owner's start: a clone it must be, and discarding is never a flag there.
    with pytest.raises(SystemExit):
        moderation.main(["--repo", str(tmp_path), "--serve"])
    with pytest.raises(SystemExit):
        moderation.main(["--repo", str(stack.remote), "--serve", "--prune"])


def test_behind_a_socket_file_a_full_house_makes_the_next_ones_wait(
    tmp_path: Path, staging_site: Site
) -> None:
    """Caddy connects without waiting. At a socket file a full listen queue is an error at
    once, and Caddy answers 502: seen in the server repository's VM with twelve requests at a
    time and the library's queue of 5 (2026-11-18). With one place taken, twenty more connect,
    wait and are answered."""
    from service import web

    class Small(mod.SocketServer):
        at_once = 1

    path = tmp_path / "m.sock"
    server = Small(
        str(path),
        web.make_handler(App(Store(tmp_path / "state"), staging_site)),
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    waiting: list[socket.socket] = []
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as upload:
        try:
            upload.settimeout(10)
            upload.connect(str(path))
            upload.sendall(
                b"POST /api/nothing HTTP/1.1\r\nHost: x\r\nContent-Length: 5\r\n\r\n"
            )
            for _ in range(20):
                client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                waiting.append(client)
                client.setblocking(False)
                client.connect(
                    str(path)
                )  # BlockingIOError where the queue is full
                client.sendall(b"GET /api/health HTTP/1.1\r\nHost: x\r\n\r\n")
            upload.sendall(b"12345")
            assert upload.recv(100).startswith(b"HTTP/1.0 404")
            for client in waiting:
                client.settimeout(10)
                assert client.recv(100).startswith(b"HTTP/1.0 204")
        finally:
            for client in waiting:
                client.close()
            server.shutdown()
            server.server_close()


def test_behind_a_socket_file_only_its_group_gets_in(
    stack: Any, labels: dict[int, int], tmp_path: Path, serving: Any
) -> None:
    """For the server: who may ask is then the file's mode, and the web process is not in it."""
    submit(stack, "Ada", predictions(labels, 10))
    path = tmp_path / "m.sock"
    path.write_text(
        "stale", encoding="utf-8"
    )  # not a socket: left alone, and the start fails
    with pytest.raises(OSError):
        mod.serve(
            mod.Mod(stack.base / "worker-clone", stack.site), socket_path=path
        )
    path.unlink()
    server = mod.serve(
        mod.Mod(stack.base / "worker-clone", stack.site), socket_path=path
    )
    serving(server)
    assert (
        stat.S_ISSOCK(path.stat().st_mode)
        and stat.S_IMODE(path.stat().st_mode) == 0o660
    )
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(10)
        client.connect(str(path))
        client.sendall(
            f"GET {HERE} HTTP/1.1\r\nHost: compete.example\r\nConnection: close\r\n\r\n".encode()
        )
        answer = b""
        while chunk := client.recv(65536):
            answer += chunk
    assert answer.startswith(b"HTTP/1.0 200") and b">Ada</a>" in answer
    # A second start takes the place of a socket that was left behind.
    server.shutdown()
    server.server_close()
    again = mod.serve(
        mod.Mod(stack.base / "worker-clone", stack.site), socket_path=path
    )
    again.server_close()
    # The buttons never go behind a socket: they are for the owner's own machine.
    with pytest.raises(ValueError):
        mod.serve(stack.moderation_page(), socket_path=tmp_path / "n.sock")


ISOLATED = """
import json, sys
sys.modules["sklearn"] = None
from pathlib import Path
from service import mod  # the package puts tools/ on the path, as on the server
import sitelib

page = mod.Mod(Path(sys.argv[1]), sitelib.load_site())
answer = page.get("geomforms1", {})
print(json.dumps({
    "status": answer.status,
    "rows": answer.html.count("?id="),
    "desk": page.desk is not None,
    "post": page.post("geomforms1", {"action": ["evaluate"]}) is None,
    "modules": sorted(m for m in sys.modules if m in ("moderate", "dev", "pytest") or m.startswith("scipy")),
}))
"""


def test_the_server_gets_the_page_and_neither_the_desk_nor_a_label(
    stack: Any, labels: dict[int, int], tmp_path: Path
) -> None:
    submit(stack, "Ada", predictions(labels, 10))
    listed = app_files.files()
    assert "service/mod.py" in listed
    assert not any(
        name in rel
        for rel in listed
        for name in ("moderate", "dev.py", "ground_truth", "tests/")
    )
    copy = tmp_path / "app"
    app_files.copy(copy)
    (tmp_path / "probe.py").write_text(ISOLATED, encoding="utf-8")
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("PYTHONPATH", "GROUND_TRUTH_PATH")
    }
    run = subprocess.run(
        [
            sys.executable,
            str(tmp_path / "probe.py"),
            str(stack.base / "worker-clone"),
        ],
        cwd=copy,
        env={**env, "PYTHONPATH": str(copy), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert run.returncode == 0, run.stderr
    assert json.loads(run.stdout) == {
        "status": 200,
        "rows": 1,
        "desk": False,
        "post": True,
        "modules": [],
    }
    # And the built site knows nothing of it: the page is the service's, never a file in dist/.
    built = [
        p.relative_to(stack.dist).as_posix()
        for p in stack.dist.rglob("*")
        if p.is_file()
    ]
    assert built and not any("/mod" in rel for rel in built)
    assert not any(
        "/mod/" in (stack.dist / rel).read_text(encoding="utf-8")
        for rel in built
        if rel.endswith(".html")
    )


def test_the_score_table_ships_only_behind_its_switch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The page on the server can show the numbers of a table that was delivered. The table names
    every scored submission with team, time and size, and /srv on the server is backed up, while
    the privacy text says none of that reaches a backup. So it ships only when site.env says so,
    and the repository's own site.env does not."""
    rel = f"{SLUG}/data/scores.json"
    assert app_files.ship_table() is False and rel not in app_files.files()
    promise = " ".join(
        (ROOT / "texte" / "datenschutz-abgabe-an.html")
        .read_text(encoding="utf-8")
        .split()
    )
    assert "In eine Sicherung kommt davon nichts." in promise

    def env(**values: str) -> Path:
        path = tmp_path / "site.env"
        path.write_text(
            "".join(f"{key}={value}\n" for key, value in values.items()),
            encoding="utf-8",
        )
        return path

    assert [
        app_files.ship_table(env(MOD_TABLE=value))
        for value in ("1", "0", "yes", "true", "")
    ] == [
        True,
        False,
        False,
        False,
        False,
    ]
    assert app_files.ship_table(env()) is False
    # Switched on, the table ships once there is one, and the list still passes its own gate.
    table = ROOT / SLUG / "data" / "scores.json"
    monkeypatch.setattr(app_files, "ship_table", lambda: True)
    if table.exists():
        assert rel in app_files.files()
        return
    assert rel not in app_files.files()
    try:
        table.write_text(
            '{"competition": "geomforms1", "n_test": 200, "scored": []}\n',
            encoding="utf-8",
        )
        assert rel in app_files.files() and app_files.problems() == []
    finally:
        table.unlink()


def test_the_privacy_text_says_where_the_files_lie() -> None:
    """The worker's clone keeps every submission on the server, and the moderation page reads
    there. The text said the files lie on the server only until they are passed on."""
    text = " ".join(
        (ROOT / "texte" / "datenschutz-abgabe-an.html")
        .read_text(encoding="utf-8")
        .split()
    )
    assert "nur, bis sie weitergegeben sind" not in text
    assert (
        "eine Arbeitskopie des Depots samt seiner Versionsgeschichte bleibt dabei auf diesem Server"
        in text
    )
    assert "Der Verantwortliche kann die Abgaben dort lesen." in text
    assert "In eine Sicherung kommt davon nichts." in text


# ----------------------------------------------------------------------------- at the owner's


def test_the_stack_serves_the_page_where_it_will_be_and_every_header_once(
    stack: Any, labels: dict[int, int], at_home: Any
) -> None:
    submit(stack, "Ada", predictions(labels, 10))
    status, headers, page = at_home.ask(HERE)
    assert (
        status == 200
        and "Holen und auswerten" in page
        and "Im Klon liegt keine Abgabe." in page
    )
    for name, value in mod.ACTING.items():
        assert headers.get_all(name) == [value], name
    assert "form-action 'self'" in headers[
        "Content-Security-Policy"
    ] and "script-src" not in str(headers)
    assert headers["Referrer-Policy"] == "no-referrer"
    assert headers.get_all("Server") == ["compete"]
    # The rest of the stack is what it was: the site with the role's headers, the form's address.
    assert (
        "form-action 'none'"
        in at_home.ask(f"/{SLUG}/")[1]["Content-Security-Policy"]
    )
    assert (
        at_home.ask(f"/{SLUG}/submit/")[0] == 200
        and at_home.ask(f"/api/{SLUG}/submit")[0] == 405
    )
    assert at_home.ask("/assets/style.css")[0] == 200


def test_scoring_is_a_button_and_only_this_pages_own(
    stack: Any, labels: dict[int, int], at_home: Any
) -> None:
    submit(
        stack,
        "Ada",
        predictions(labels, 10),
        (("predict.py", b"print('ada')\n"),),
    )
    submit(stack, "Bob", predictions(labels, 40))
    table = stack.scores(SLUG)
    token = at_home.token()
    press = {"token": token, "action": "evaluate"}
    here = at_home.url

    # A form on some other page, in the same browser: refused before anything is read or run.
    refused = [
        ({"action": "evaluate"}, {}),
        (
            {**press, "token": token[:-1] + ("A" if token[-1] != "A" else "B")},
            {},
        ),
        ({**press, "token": [token, token]}, {}),
        (press, {"Origin": "https://evil.example"}),
        (press, {"Origin": "null"}),
        (press, {"Sec-Fetch-Site": "cross-site"}),
        (press, {"Sec-Fetch-Site": "same-site", "Origin": here}),
        (press, {"Sec-Fetch-Site": "none"}),
        (press, {"Host": "evil.example"}),
        (press, {"Host": f"evil.example:{at_home.port}"}),
    ]
    for fields, headers in refused:
        data = urllib.parse.urlencode(fields, doseq=True)
        request = urllib.request.Request(
            here + HERE, data=data.encode("ascii"), headers=headers
        )
        with pytest.raises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=10)
        assert caught.value.code == 403, (fields, headers)
        assert not table.exists()
    # A name that merely resolves to this machine does not get to read either.
    assert at_home.ask(HERE, headers={"Host": "evil.example"})[0] == 403
    assert (
        at_home.ask(HERE, headers={"Host": f"localhost:{at_home.port}"})[0]
        == 200
    )
    # Not a form of this page at all.
    assert at_home.ask(HERE, {**press, "action": "format-disk"})[0] == 404
    assert at_home.ask(HERE, {**press, "extra": "1"})[0] == 404
    assert at_home.ask(f"{HERE}?x=1", press)[0] == 404
    # A form larger than any (FORM_MAX, two files of code since §47.5): refused by what it says
    # it weighs, before a byte of it is read.
    import http.client

    connection = http.client.HTTPConnection(
        "127.0.0.1", at_home.port, timeout=10
    )
    connection.putrequest("POST", HERE)
    connection.putheader("Content-Length", str(mod.FORM_MAX + 1))
    connection.putheader("Content-Type", "application/x-www-form-urlencoded")
    connection.endheaders()
    assert connection.getresponse().status == 413 and not table.exists()
    connection.close()

    # The button, as a browser sends it. The page goes out with `Referrer-Policy: no-referrer`,
    # and under it the browser's own form carries `Origin: null` (Chromium, 2026-11-18; Playbook
    # §3.10). A check on Origin alone refuses exactly this request.
    status, headers, page = at_home.ask(
        HERE, press, {"Origin": "null", "Sec-Fetch-Site": "same-origin"}
    )
    assert (
        status == 200
        and "Ausgewertet: 2 Abgabe(n) von 2 Team(s) stehen in der Punktetabelle."
        in page
    )
    assert (
        "Die Seiten dieses Probierstands sind neu gebaut." in page
        and "tools/build.py" not in page
    )
    assert (
        "2 Abgabe(n) von 2 Team(s) im Klon, 2 davon in der Punktetabelle."
        in page
    )
    assert [
        (row[0].split(">")[1].split("<")[0], row[2], row[6])
        for row in rows_of(page)
    ] == [
        ("Bob", "–", "0,8000"),
        ("Ada", "1", "0,9500"),
    ]
    scored = json.loads(table.read_text(encoding="utf-8"))["scored"]
    assert [(row["team"], row["accuracy"]) for row in scored] == [
        ("Ada", 0.95),
        ("Bob", 0.8),
    ]
    # It went through tools/moderate.py and wrote the stack's table, not the repository's.
    assert (
        scored[0]["commit"]
        == git(stack.remote, "log", "--format=%H", "submissions").splitlines()[
            1
        ]
    )
    assert (
        not (ROOT / SLUG / "data" / "scores.json").exists()
        or table != ROOT / SLUG / "data" / "scores.json"
    )
    # The detail page knows the numbers and the commit now; the board was rebuilt by the desk.
    one = at_home.ask(first(r'href="(/[^"]*\?id=[^"]*)">Ada', page))[2]
    assert (
        "0,9500 / " in one
        and scored[0]["commit"] in one
        and "print(&#x27;ada&#x27;)" in one
    )
    assert ">Ada</th>" in at_home.ask(f"/{SLUG}/")[2]
    # No answer carried the labels (both files are wrong somewhere, so neither is the labels).
    needle = stack.truth(SLUG).read_text(encoding="utf-8").strip()
    assert needle not in page and needle not in one


def test_discarding_needs_the_box_and_exactly_the_list_that_was_shown(
    stack: Any, labels: dict[int, int], at_home: Any
) -> None:
    for wrong in (60, 10, 50, 20, 40, 30, 70):
        submit(stack, "Ada", predictions(labels, wrong))

    def kept() -> list[str]:
        return git(
            stack.remote,
            "ls-tree",
            "-d",
            "--name-only",
            f"submissions:{SLUG}/submissions/ada",
        ).splitlines()

    def head() -> str:
        return git(stack.remote, "rev-parse", "submissions")

    page = at_home.press("evaluate")[2]
    assert "Die Regel würde 2 davon verwerfen." in page
    going = '<br><span class="hint">würde verworfen</span>'
    assert sorted(
        row[6] for row in rows_of(page) if row[0].endswith(going)
    ) == ["0,7000", "0,7500"]
    assert page.count("würde verworfen") == 2
    assert (
        f'<a href="{HERE}?step=discard">Verwerfen: 2 Abgabe(n) ansehen und bestätigen</a>'
        in page
    )

    # The confirmation: the list, a box that must be ticked, and the name of exactly this list.
    status, _, confirm = at_home.ask(f"{HERE}?step=discard")
    assert status == 200 and [row[2] for row in rows_of(confirm)] == [
        "0,7000",
        "0,7500",
    ]
    box = (
        '<input id="confirm" name="confirm" type="checkbox" value="1" required>'
    )
    assert box in confirm and "löschen und das pushen" in confirm
    shown = first(
        r'<input type="hidden" name="set" value="([0-9a-f]{64})">', confirm
    )
    before, seven = head(), kept()
    assert len(seven) == 7

    # Without the box: nothing. With a list nobody was shown: nothing.
    status, _, page = at_home.press("discard", set=shown)
    assert status == 200 and "Nichts verworfen: Das Häkchen fehlte." in page
    assert (
        "Nichts verworfen: Holen und Bewerten ergaben eine andere Liste"
        in at_home.press("discard", set="0" * 64, confirm="1")[2]
    )
    assert "Nichts verworfen" in at_home.press("discard", confirm="1")[2]
    assert head() == before and kept() == seven

    # Something arrives after the list was shown, and it changes what the rule would take: the
    # confirmation was for another list, so nothing goes.
    submit(stack, "Ada", predictions(labels, 0))
    after_arrival = head()
    page = at_home.press("discard", set=shown, confirm="1")[2]
    assert (
        "Nichts verworfen: Holen und Bewerten ergaben eine andere Liste" in page
    )
    assert head() == after_arrival and len(kept()) == 8
    # The table was written as scored, so the next look shows the new list: four now.
    confirm = at_home.ask(f"{HERE}?step=discard")[2]
    assert sorted(row[2] for row in rows_of(confirm)) == [
        "0,6500",
        "0,7000",
        "0,7500",
        "0,8000",
    ]
    shown = first(r'name="set" value="([0-9a-f]{64})"', confirm)

    counted = stack.store.totals(SLUG)[0]
    status, _, page = at_home.press("discard", set=shown, confirm="1")
    assert (
        status == 200
        and "Verworfen: 4 Abgabe(n), als ein Commit. In der Punktetabelle stehen noch 4."
        in page
    )
    assert len(kept()) == rules.KEEP_BEST and "4 verworfen" in git(
        stack.remote, "log", "-1", "--format=%s", "submissions"
    )
    assert len(rows_of(page)) == 4 and "würde verworfen" not in page
    assert stack.store.totals(SLUG)[0] == counted - 4
    # Sending the same form again discards nothing more: its list is gone.
    again = head()
    assert (
        "Nichts verworfen"
        in at_home.press("discard", set=shown, confirm="1")[2]
        and head() == again
    )
    assert (
        "Nach der Regel ist nichts zu verwerfen"
        in at_home.ask(f"{HERE}?step=discard")[2]
    )


def test_a_clone_with_something_strange_in_it_is_not_scored(
    stack: Any,
    labels: dict[int, int],
    truth_file: Path,
    at_home: Any,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """Scoring reads by path. A link where a table should be would score the labels themselves,
    as somebody's perfect submission."""
    submit(stack, "Ada", predictions(labels, 10))
    assert "Ausgewertet: 1 Abgabe(n)" in at_home.press("evaluate")[2]
    table = stack.scores(SLUG).read_bytes()
    places = spoil(stack.base / "moderation-clone", truth_file)
    capfd.readouterr()
    status, _, page = at_home.press("evaluate")
    assert (
        status == 200
        and "Holen und Auswerten ist gescheitert (SystemExit)." in page
    )
    assert (
        "Im Klon liegt etwas, das keine Abgabe ist" in page
        and "<h2>Nicht lesbar</h2>" in page
    )
    assert stack.scores(SLUG).read_bytes() == table
    # The terminal names the places, the page's own line only the kind.
    said = capfd.readouterr().err
    assert (
        f"{len(places)} place(s) under {SLUG}/submissions/" in said
        and "service.mod: SystemExit while evaluate" in said
    )
    assert truth_file.read_text(encoding="utf-8").strip() not in page + said


def test_a_desk_that_fails_is_reported_by_its_kind(
    stack: Any,
    staging_site: Site,
    serving: Any,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """What the processes print lies in a journal for months; what a message quotes may be a file."""

    class Broken(moderation.Desk):
        def evaluate(self, slug: Any) -> Any:
            raise RuntimeError("0,dreieck 1,quadrat from the label file")

    page = mod.Mod(
        stack.base / "nothing-here",
        staging_site,
        desk=Broken(stack.base / "nothing-here"),
    )
    served = serving(mod.serve(page, 0))
    status, _, answer = served.press("evaluate")
    assert (
        status == 200
        and "Holen und Auswerten ist gescheitert (RuntimeError)." in answer
    )
    assert "dreieck" not in answer and "label file" not in answer
    assert (
        capfd.readouterr().err.strip()
        == "service.mod: RuntimeError while evaluate"
    )


def test_the_owners_start_serves_the_stylesheet_itself(
    stack: Any, labels: dict[int, int], serving: Any
) -> None:
    """tools/moderate.py --serve has no built site beside it."""
    submit(stack, "Ada", predictions(labels, 10))
    clone = stack.base / "own-clone"
    subprocess.run(
        [
            "git",
            "clone",
            "--quiet",
            "--branch",
            "submissions",
            str(stack.remote),
            str(clone),
        ],
        check=True,
    )
    desk = moderation.Desk(
        clone,
        truths={SLUG: stack.truth(SLUG)},
        tables={SLUG: stack.base / "own.json"},
    )
    served = serving(
        mod.serve(
            mod.Mod(
                clone, stack.site, scores={SLUG: desk.table(SLUG)}, desk=desk
            ),
            0,
            assets=ROOT,
        )
    )
    status, headers, css = served.ask("/assets/style.css")
    assert (
        status == 200 and headers["Content-Type"] == "text/css; charset=utf-8"
    )
    assert css == (ROOT / "web" / "style.css").read_text(encoding="utf-8")
    assert (
        served.ask("/favicon.ico")[0] == 200
        and served.ask("/assets/../CLAUDE.md")[0] == 404
    )
    assert served.ask("/tools/moderate.py")[0] == 404
    page = served.press("evaluate")[2]
    assert (
        "Ausgewertet: 1 Abgabe(n) von 1 Team(s)" in page
        and (stack.base / "own.json").is_file()
    )
    # Here nothing is rebuilt, and the page says what it takes.
    assert (
        "erst mit dem nächsten Bau" in page
        and "<code>uv run python tools/build.py</code>" in page
    )
    assert served.server.server_address[0] == "127.0.0.1"


# ------------------------------------------------- erasing: out of the history (§23)

SECRET = b"MATRIKEL-4711 steht hier und soll weg\n"


def tree_of(repo: Any, team: str, rev: str = "submissions") -> str:
    """Every file of a team at a revision, with the names of its contents."""
    return git(repo, "ls-tree", "-r", rev, "--", f"{SLUG}/submissions/{team}")


def history(repo: Any, rev: str = "submissions") -> list[tuple[str, str, str]]:
    """(subject, author date, committer date) of every commit, oldest first."""
    lines = git(
        repo, "log", "--reverse", "--format=%s%x09%aI%x09%cI", rev
    ).splitlines()
    found = []
    for line in lines:
        subject, authored, committed = line.split("\t")
        found.append((subject, authored, committed))
    return found


def knows(repo: Any, name: str) -> bool:
    """Whether the repository still has this object."""
    return (
        subprocess.run(
            ["git", "-C", str(repo), "cat-file", "-e", name],
            capture_output=True,
        ).returncode
        == 0
    )


def three_teams(stack: Any, labels: dict[int, int]) -> dict[str, str]:
    """Ada, then Bob with a file nobody else has, then Cyd. Returns the id of each."""
    submit(stack, "Ada", predictions(labels, 10), (("net.py", b"x = 1\n"),))
    submit(stack, "Bob", predictions(labels, 40), (("geheim.py", SECRET),))
    submit(stack, "Cyd", predictions(labels, 20))
    listed = git(
        stack.remote, "ls-tree", "-d", "-r", "--name-only", "submissions"
    ).splitlines()
    return {
        path.split("/")[2]: path.split("/")[3]
        for path in listed
        if path.count("/") == 3 and "/code" not in path
    }


def erase_form(at_home: Any, sid: str) -> tuple[str, dict]:
    """The page that asks, and the fields its form would send (without the box)."""
    status, _, page = at_home.ask(f"{HERE}?step=erase&id={sid}")
    assert status == 200, page
    fields = dict(
        re.findall(
            r'<input type="hidden" name="(id|key|set|token)" value="([^"]*)">',
            page,
        )
    )
    return page, fields


def test_the_bin_takes_one_submission_out_of_the_history_and_nothing_else(
    stack: Any, labels: dict[int, int], at_home: Any
) -> None:
    ids = three_teams(stack, labels)
    assert "Ausgewertet: 3 Abgabe(n)" in at_home.press("evaluate")[2]
    clone = stack.base / "moderation-clone"
    before = history(stack.remote)
    root, ada_commit = (
        git(
            stack.remote, "log", "--reverse", "--format=%H", "submissions"
        ).splitlines()[i]
        for i in (0, 1)
    )
    old_head = git(stack.remote, "rev-parse", "submissions")
    ada, cyd = tree_of(stack.remote, "ada"), tree_of(stack.remote, "cyd")
    secret = git(
        stack.remote,
        "rev-parse",
        f"submissions:{SLUG}/submissions/bob/{ids['bob']}/code/geheim.py",
    )
    assert knows(clone, secret) and stack.store.totals(SLUG)[0] == 3

    # The list has a bin for each submission, and the bin is a link to the page that asks.
    listing = at_home.ask(HERE)[2]
    assert (
        listing.count('<a class="bin" href=') == 3
        and '<th scope="col" class="act" aria-label="Löschen"></th>' in listing
    )
    assert (
        f'href="{HERE}?step=erase&amp;id={ids["bob"]}" aria-label="Löschen: Bob, {ids["bob"]}"'
        in listing
    )
    page, fields = erase_form(at_home, ids["bob"])
    assert (
        "<h1>Löschen · Bob</h1>" in page
        and "auch aus seiner Versionsgeschichte" in page
    )
    assert (
        "<code>code/geheim.py</code>" in page
        and "<code>meta.json</code>" in page
    )
    for beyond in (
        "Die Arbeitskopie und das Hauptbuch auf dem Server",
        "GitHub",
        "Bestenliste im Netz",
    ):
        assert beyond in page, beyond
    assert (
        set(fields) == {"token", "id", "key", "set"} and fields["key"] == "bob"
    )
    assert 'name="confirm" type="checkbox" value="1" required>' in page

    status, _, page = at_home.ask(
        HERE, {**fields, "action": "erase", "confirm": "1"}
    )
    assert status == 200, page
    assert (
        f"Gelöscht: die Abgabe {ids['bob']} des Teams Bob. 1 Commit(s) entfernt, 1 danach neu geschrieben"
        in page
    )
    assert (
        "Die Arbeitskopie und das Hauptbuch auf dem Server folgen beim nächsten Lauf des Workers."
        in page
    )
    assert (
        "Nicht erreicht hat das GitHubs eigene Aufbewahrung und andere Klone."
        in page
    )

    # In the repository: Bob's commit is gone, the others are the same commits in every word and
    # second, and their files are the same bytes.
    after = history(stack.remote)
    assert (
        after == [entry for entry in before if " bob " not in entry[0]]
        and len(after) == len(before) - 1
    )
    assert (
        git(
            stack.remote,
            "rev-list",
            "submissions",
            "--",
            f"{SLUG}/submissions/bob",
        )
        == ""
    )
    assert (
        tree_of(stack.remote, "ada") == ada
        and tree_of(stack.remote, "cyd") == cyd
    )
    commits = git(
        stack.remote, "log", "--reverse", "--format=%H", "submissions"
    ).splitlines()
    # What came before Bob keeps its name; what came after has a new one.
    assert (
        commits[:2] == [root, ada_commit]
        and git(stack.remote, "rev-parse", "submissions") != old_head
    )
    assert (
        git(stack.remote, "log", "--format=%an <%ae>", "-1", "submissions")
        == "compete <compete@noreply.invalid>"
    )

    # In the owner's clone the old commits are thrown away at once, with Bob's file.
    assert not knows(clone, secret) and not knows(clone, old_head)
    assert not (clone / SLUG / "submissions" / "bob").exists()
    assert (
        git(clone, "status", "--porcelain") == ""
        and git(clone, "rev-parse", "HEAD") == commits[-1]
    )
    assert git(clone, "reflog", "show", "--all") == ""

    # The table is written anew: no row of Bob's, and Cyd's row names her new commit.
    table = json.loads(stack.scores(SLUG).read_text(encoding="utf-8"))["scored"]
    assert [row["key"] for row in table] == ["ada", "cyd"]
    assert {row["key"]: row["commit"] for row in table} == {
        "ada": ada_commit,
        "cyd": commits[-1],
    }
    assert len(rows_of(page)) == 2 and all(
        "Bob" not in row[0] for row in rows_of(page)
    )
    # The stack tells the ledger; in production nothing does (the page says so).
    assert stack.store.totals(SLUG)[0] == 2
    # Asking again: the submission is gone, and so is its page.
    assert at_home.ask(f"{HERE}?step=erase&id={ids['bob']}")[0] == 404
    assert (
        "Nichts gelöscht"
        in at_home.ask(
            HERE,
            {
                **fields,
                "token": at_home.token(),
                "action": "erase",
                "confirm": "1",
            },
        )[2]
    )


def test_the_worker_follows_and_does_not_bring_the_erased_submission_back(
    stack: Any, labels: dict[int, int], at_home: Any
) -> None:
    """The worker's clone still has the old history. A plain rebase onto the new one would find
    Bob's commit missing there and put it back, and the next push would undo the erasing."""
    ids = three_teams(stack, labels)
    at_home.press("evaluate")
    worker_clone = stack.base / "worker-clone"
    secret = git(
        stack.remote,
        "rev-parse",
        f"submissions:{SLUG}/submissions/bob/{ids['bob']}/code/geheim.py",
    )
    _, fields = erase_form(at_home, ids["bob"])
    assert (
        "Gelöscht"
        in at_home.ask(HERE, {**fields, "action": "erase", "confirm": "1"})[2]
    )
    erased_head = git(stack.remote, "rev-parse", "submissions")
    assert (
        knows(worker_clone, secret)
        and (worker_clone / SLUG / "submissions" / "bob").is_dir()
    )

    # A run with nothing queued: the clone follows, and forgets.
    assert stack.work() == []
    assert git(worker_clone, "rev-parse", "HEAD") == erased_head
    assert not (
        worker_clone / SLUG / "submissions" / "bob"
    ).exists() and not knows(worker_clone, secret)
    assert git(worker_clone, "reflog", "show", "--all") == ""

    # The next submission lands on top of the new history, and Bob stays gone.
    submit(stack, "Dan", predictions(labels, 30))
    assert git(stack.remote, "rev-parse", "submissions~1") == erased_head
    assert [
        subject.split()[1] for subject, _, _ in history(stack.remote)[1:]
    ] == ["ada", "cyd", "dan"]
    assert (
        git(
            stack.remote,
            "rev-list",
            "submissions",
            "--",
            f"{SLUG}/submissions/bob",
        )
        == ""
    )


def test_a_submission_queued_while_the_history_was_rewritten_still_lands(
    stack: Any, labels: dict[int, int], at_home: Any
) -> None:
    """The other order: the worker has not looked since the erasing, and something is queued."""
    ids = three_teams(stack, labels)
    at_home.press("evaluate")
    _, fields = erase_form(at_home, ids["bob"])
    assert (
        "Gelöscht"
        in at_home.ask(HERE, {**fields, "action": "erase", "confirm": "1"})[2]
    )
    submit(stack, "Dan", predictions(labels, 30))
    assert [
        subject.split()[1] for subject, _, _ in history(stack.remote)[1:]
    ] == ["ada", "cyd", "dan"]
    worker_clone = stack.base / "worker-clone"
    assert not (worker_clone / SLUG / "submissions" / "bob").exists()
    assert (
        git(worker_clone, "rev-list", "--all", "--", f"{SLUG}/submissions/bob")
        == ""
    )


def test_erasing_needs_the_box_and_the_submission_that_was_shown(
    stack: Any, labels: dict[int, int], at_home: Any
) -> None:
    ids = three_teams(stack, labels)
    at_home.press("evaluate")
    head = git(stack.remote, "rev-parse", "submissions")
    _, fields = erase_form(at_home, ids["bob"])
    send = {**fields, "action": "erase"}

    assert "Nichts gelöscht: Das Häkchen fehlte." in at_home.ask(HERE, send)[2]
    # Another submission's name under this confirmation, a team that is not there, a made-up path.
    for changed in (
        {"set": "0" * 64},
        {"id": ids["ada"]},
        {"key": "ada"},
        {"key": "../../.git"},
        {"key": ""},
    ):
        page = at_home.ask(HERE, {**send, **changed, "confirm": "1"})[2]
        assert (
            "Nichts gelöscht: Die bestätigte Abgabe gibt es im Depot nicht (mehr)"
            in page
        ), changed
    # A field the form does not have, and the token of another process.
    assert at_home.ask(HERE, {**send, "confirm": "1", "path": "x"})[0] == 404
    assert (
        at_home.ask(HERE, {**send, "confirm": "1", "token": "x" * 32})[0] == 403
    )
    assert git(stack.remote, "rev-parse", "submissions") == head
    # An id that is none, and the page for an id nobody has.
    assert at_home.ask(f"{HERE}?step=erase&id=../x")[0] == 404
    assert (
        at_home.ask(f"{HERE}?step=erase&id=20260101T000000Z-abcdef")[0] == 404
    )


def test_on_the_server_there_is_no_bin(
    stack: Any, labels: dict[int, int], on_the_server: Any
) -> None:
    ids = three_teams(stack, labels)
    served = on_the_server()
    page = served.ask(HERE)[2]
    assert 'class="bin"' not in page and 'class="act"' not in page
    assert (
        "Ausgewertet, verworfen und gelöscht wird dort, wo die Labels liegen"
        in page
    )
    assert 'class="bin"' not in served.ask(f"{HERE}?id={ids['bob']}")[2]
    assert served.ask(f"{HERE}?step=erase&id={ids['bob']}")[0] == 404
    assert (
        served.ask(
            HERE,
            {"action": "erase", "id": ids["bob"], "key": "bob", "confirm": "1"},
        )[0]
        == 405
    )


def test_erasing_refuses_a_clone_that_is_not_where_the_repository_is(
    stack: Any, labels: dict[int, int], at_home: Any, tmp_path: Path
) -> None:
    """The function itself, without the page: it does not rewrite what it has not pulled, it
    leaves the clone as it was when the push fails, and it says when there is nothing to erase."""
    ids = three_teams(stack, labels)
    at_home.press("evaluate")
    clone = stack.base / "moderation-clone"
    head = git(clone, "rev-parse", "HEAD")

    submit(
        stack, "Dan", predictions(labels, 30)
    )  # the repository moves, the clone does not
    git(clone, "fetch", "--quiet", "origin")
    with pytest.raises(SystemExit, match="not where the repository is"):
        moderation.erase(clone, SLUG, "bob", ids["bob"])
    git(clone, "pull", "--quiet", "--ff-only")
    with pytest.raises(
        SystemExit, match="nothing of this submission is in the history"
    ):
        moderation.erase(clone, SLUG, "nobody", ids["bob"])
    (clone / "note.txt").write_text("mine\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="changes of its own"):
        moderation.erase(clone, SLUG, "bob", ids["bob"])
    (clone / "note.txt").unlink()

    # A push that fails: the clone stands where it stood, with Bob in it.
    head = git(clone, "rev-parse", "HEAD")
    git(
        clone,
        "remote",
        "set-url",
        "--push",
        "origin",
        str(tmp_path / "nowhere.git"),
    )
    with pytest.raises(subprocess.CalledProcessError):
        moderation.erase(clone, SLUG, "bob", ids["bob"])
    assert (
        git(clone, "rev-parse", "HEAD") == head
        and git(clone, "status", "--porcelain") == ""
    )
    assert (
        clone / SLUG / "submissions" / "bob" / ids["bob"] / "code" / "geheim.py"
    ).read_bytes() == SECRET
    assert (
        git(
            stack.remote,
            "rev-list",
            "submissions",
            "--",
            f"{SLUG}/submissions/bob",
        )
        != ""
    )


def test_a_discarding_commit_survives_the_erasing_of_another_team(
    stack: Any, labels: dict[int, int], at_home: Any
) -> None:
    """Discarding is a commit of its own. Erasing somebody else rewrites it and keeps it, and the
    page says how much of a team is left in the history only."""
    for wrong in (60, 10, 50, 20, 40, 30, 70):
        submit(stack, "Ada", predictions(labels, wrong))
    submit(stack, "Bob", predictions(labels, 40), (("geheim.py", SECRET),))
    at_home.press("evaluate")
    confirm = at_home.ask(f"{HERE}?step=discard")[2]
    shown = first(r'name="set" value="([0-9a-f]{64})"', confirm)
    assert (
        "Verworfen: 2 Abgabe(n)"
        in at_home.press("discard", set=shown, confirm="1")[2]
    )
    before = history(stack.remote)
    bob = git(
        stack.remote,
        "ls-tree",
        "-d",
        "--name-only",
        f"submissions:{SLUG}/submissions/bob",
    ).strip()

    _, fields = erase_form(at_home, bob)
    page = at_home.ask(HERE, {**fields, "action": "erase", "confirm": "1"})[2]
    assert "1 Commit(s) entfernt, 1 danach neu geschrieben" in page
    after = history(stack.remote)
    assert (
        after == [entry for entry in before if " bob " not in entry[0]]
        and "2 verworfen" in after[-1][0]
    )
    # Ada's discarded submissions are still in the history, and the page that asks says so.
    kept = git(
        stack.remote,
        "ls-tree",
        "-d",
        "--name-only",
        f"submissions:{SLUG}/submissions/ada",
    ).splitlines()
    assert len(kept) == 5
    asking = at_home.ask(f"{HERE}?step=erase&id={kept[0]}")[2]
    assert (
        "liegen 4 weitere Abgabe(n) im Depot und 2 verworfene nur noch in der Versionsgeschichte"
        in asking
    )


# -------------------------------- erasing from the page on the server: a request to the worker

# What a browser sends with the page's own form, behind Caddy: the site's host, and its own word
# for where the request comes from.
OWN = {"Host": "compete.example", "Sec-Fetch-Site": "same-origin"}


def waiting(stack: Any) -> list[dict]:
    return [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(stack.requests.glob("*.json"))
    ]


def test_on_the_server_the_bin_asks_and_the_worker_erases(
    stack: Any, labels: dict[int, int], on_the_server: Any
) -> None:
    ids = three_teams(stack, labels)
    served = on_the_server(requests=stack.requests)
    secret = git(
        stack.remote,
        "rev-parse",
        f"submissions:{SLUG}/submissions/bob/{ids['bob']}/code/geheim.py",
    )
    before = history(stack.remote)

    listing = served.ask(HERE)[2]
    assert listing.count('<a class="bin" href=') == 3
    assert "Diese Seite liest, und sie kann eine Löschung anfordern" in listing
    # It can ask to erase and nothing else: no button that scores or discards.
    assert (
        "Holen und auswerten" not in main_of(listing).split("<table")[0]
        and "<button" not in listing
    )
    page, fields = erase_form(served, ids["bob"])
    assert (
        "Die Bitte geht an den Worker auf diesem Server" in page
        and "nimmt die Zeilen aus dem Hauptbuch" in page
    )
    assert (
        "Deinen eigenen Klon und die Punktetabelle bei dir" in page
        and "GitHub" in page
    )
    assert "Alles von diesem Team löschen, auch Verworfenes" in page
    send = {**fields, "action": "erase", "confirm": "1"}

    # The three locks, on the server: the site's own host, this page as the origin, the token.
    assert (
        served.ask(HERE, send)[0] == 403
    )  # the Host of a process on 127.0.0.1, not the site's
    assert (
        served.ask(
            HERE,
            send,
            {"Host": "evil.example", "Sec-Fetch-Site": "same-origin"},
        )[0]
        == 403
    )
    for elsewhere in ("cross-site", "same-site", "none"):
        assert (
            served.ask(HERE, send, {**OWN, "Sec-Fetch-Site": elsewhere})[0]
            == 403
        ), elsewhere
    assert (
        served.ask(
            HERE, send, {"Host": OWN["Host"], "Origin": "https://evil.example"}
        )[0]
        == 403
    )
    # Without Sec-Fetch-Site, the Origin of the site itself, but over http: another page's form.
    assert (
        served.ask(
            HERE, send, {"Host": OWN["Host"], "Origin": f"http://{OWN['Host']}"}
        )[0]
        == 403
    )
    assert served.ask(HERE, {**send, "token": "x" * 32}, OWN)[0] == 403
    # Scoring and discarding are not this page's to do, whoever asks.
    for action in ("evaluate", "discard"):
        assert (
            served.ask(HERE, {"token": fields["token"], "action": action}, OWN)[
                0
            ]
            == 404
        )
    assert (
        "Nichts gelöscht: Das Häkchen fehlte."
        in served.ask(HERE, {**fields, "action": "erase"}, OWN)[2]
    )
    assert (
        "Nichts gelöscht" in served.ask(HERE, {**send, "set": "0" * 64}, OWN)[2]
    )
    assert (
        "Nichts gelöscht"
        in served.ask(HERE, {**send, "key": "../../.git"}, OWN)[2]
    )
    assert waiting(stack) == [] and history(stack.remote) == before

    status, _, page = served.ask(HERE, send, OWN)
    assert (
        status == 200
        and f"Löschung angefordert: die Abgabe {ids['bob']} des Teams Bob."
        in page
    )
    assert waiting(stack) == [
        {"competition": SLUG, "key": "bob", "id": ids["bob"]}
    ]
    assert all(erasure.NAME.fullmatch(p.name) for p in stack.requests.iterdir())
    # Until the worker has run, the page says so at the top and loads itself again (§45.3).
    refresh = f'<meta http-equiv="refresh" content="{mod.REFRESH}; url={HERE}">'
    assert refresh in page and "<li>Löschungen im Depot: 1</li>" in page
    assert refresh in served.ask(HERE)[2]
    # Until the worker has run the submission is still there, and the list says what is asked.
    assert [
        row[0].endswith('<br><span class="hint">Löschung angefordert</span>')
        for row in rows_of(page)
    ] == [
        False,
        True,
        False,
    ]
    assert (
        "Diese Löschung ist schon angefordert."
        in served.ask(HERE, send, OWN)[2]
        and len(waiting(stack)) == 1
    )
    assert history(stack.remote) == before and stack.store.totals(SLUG)[0] == 3

    # The worker's turn: it has the key. Nothing is queued; the request is enough.
    assert stack.work() == []
    assert history(stack.remote) == [
        entry for entry in before if " bob " not in entry[0]
    ]
    assert (
        git(
            stack.remote,
            "rev-list",
            "submissions",
            "--",
            f"{SLUG}/submissions/bob",
        )
        == ""
    )
    worker_clone = stack.base / "worker-clone"
    assert (
        not knows(worker_clone, secret)
        and git(worker_clone, "reflog", "show", "--all") == ""
    )
    assert (
        list(stack.requests.iterdir()) == []
        and worker.refused(stack.requests) == []
    )
    # The ledger no longer names the team, and the page no longer shows it.
    assert stack.store.totals(SLUG)[0] == 2
    listing = served.ask(HERE)[2]
    assert len(rows_of(listing)) == 2 and "Bob" not in main_of(listing)
    assert "http-equiv" not in listing and "Löschungen im Depot" not in listing
    # A request for what is already gone is done by being removed.
    erasure.ask(stack.requests, SLUG, "bob", ids["bob"])
    assert stack.work() == [] and list(stack.requests.iterdir()) == []


def test_the_owners_clone_follows_what_the_server_erased(
    stack: Any, labels: dict[int, int], at_home: Any, on_the_server: Any
) -> None:
    """The owner's clone has the old history. Pulling must not fail on that, and must not keep it."""
    ids = three_teams(stack, labels)
    assert "Ausgewertet: 3 Abgabe(n)" in at_home.press("evaluate")[2]
    clone = stack.base / "moderation-clone"
    secret = git(
        stack.remote,
        "rev-parse",
        f"submissions:{SLUG}/submissions/bob/{ids['bob']}/code/geheim.py",
    )
    served = on_the_server(requests=stack.requests)
    _, fields = erase_form(served, ids["bob"])
    assert (
        "Löschung angefordert"
        in served.ask(HERE, {**fields, "action": "erase", "confirm": "1"}, OWN)[
            2
        ]
    )
    stack.work()
    assert knows(clone, secret)

    page = at_home.press("evaluate")[2]
    assert "Ausgewertet: 2 Abgabe(n) von 2 Team(s)" in page
    assert git(clone, "rev-parse", "HEAD") == git(
        stack.remote, "rev-parse", "submissions"
    )
    assert (
        not knows(clone, secret)
        and not (clone / SLUG / "submissions" / "bob").exists()
    )
    table = json.loads(stack.scores(SLUG).read_text(encoding="utf-8"))["scored"]
    assert [row["key"] for row in table] == ["ada", "cyd"]


def seven_and_one(stack: Any, labels: dict[int, int], at_home: Any) -> None:
    """Ada seven times, two of them discarded and in the history only; Bob once."""
    for wrong in (60, 10, 50, 20, 40, 30, 70):
        submit(
            stack, "Ada", predictions(labels, wrong), (("geheim.py", SECRET),)
        )
    submit(stack, "Bob", predictions(labels, 40))
    at_home.press("evaluate")
    confirm = at_home.ask(f"{HERE}?step=discard")[2]
    shown = first(r'name="set" value="([0-9a-f]{64})"', confirm)
    assert (
        "Verworfen: 2 Abgabe(n)"
        in at_home.press("discard", set=shown, confirm="1")[2]
    )


def test_everything_of_a_team_goes_also_what_was_discarded(
    stack: Any, labels: dict[int, int], at_home: Any
) -> None:
    seven_and_one(stack, labels, at_home)
    kept = git(
        stack.remote,
        "ls-tree",
        "-d",
        "--name-only",
        f"submissions:{SLUG}/submissions/ada",
    ).splitlines()
    assert (
        len(kept) == 5
        and len(
            git(
                stack.remote,
                "rev-list",
                "submissions",
                "--",
                f"{SLUG}/submissions/ada",
            ).split()
        )
        == 8
    )
    assert stack.store.totals(SLUG)[0] == 6

    # From the page of one submission the way leads to the page for the whole team.
    one = at_home.ask(f"{HERE}?step=erase&id={kept[0]}")[2]
    assert (
        f'<a href="{HERE}?step=erase&amp;id={kept[0]}&amp;all=1">Alles von diesem Team löschen'
        in one
    )
    status, _, page = at_home.ask(f"{HERE}?step=erase&id={kept[0]}&all=1")
    assert status == 200 and "<h1>Alles löschen · Ada</h1>" in page
    assert "5 Abgabe(n) im Depot:" in page and all(
        f"<code>{sid}</code>" in page for sid in kept
    )
    assert (
        "Dazu 2 verworfene, die nur noch in der Versionsgeschichte liegen."
        in page
    )
    assert (
        '<input type="hidden" name="all" value="1">' in page
        and "alles, was das Team Ada je abgegeben hat" in page
    )
    fields = dict(
        re.findall(
            r'<input type="hidden" name="(id|key|set|token|all)" value="([^"]*)">',
            page,
        )
    )
    send = {**fields, "action": "erase", "confirm": "1"}
    # The confirmation of one submission is not one for the team, and the other way round.
    single = dict(
        re.findall(
            r'<input type="hidden" name="(id|key|set|token)" value="([^"]*)">',
            one,
        )
    )
    assert (
        "Nichts gelöscht"
        in at_home.ask(HERE, {**send, "set": single["set"]})[2]
    )
    assert (
        "Nichts gelöscht"
        in at_home.ask(
            HERE,
            {**single, "action": "erase", "confirm": "1", "set": fields["set"]},
        )[2]
    )
    assert at_home.ask(HERE, {**send, "all": "0"})[0] == 404

    status, _, page = at_home.ask(HERE, send)
    assert (
        status == 200 and "Gelöscht: alles vom Team Ada, 7 Abgabe(n)." in page
    )
    # Nothing of the team is in any commit: neither the five that were kept nor the two that were
    # discarded, nor the commit that discarded them. What is left is the first commit and Bob's.
    assert (
        git(
            stack.remote,
            "rev-list",
            "submissions",
            "--",
            f"{SLUG}/submissions/ada",
        )
        == ""
    )
    assert [
        subject.split()[1] for subject, _, _ in history(stack.remote)[1:]
    ] == ["bob"]
    assert not any(
        " ada " in subject or "verworfen" in subject
        for subject, _, _ in history(stack.remote)
    )
    clone = stack.base / "moderation-clone"
    assert (
        git(clone, "log", "--all", "--format=%H", "-S", "MATRIKEL-4711") == ""
    )
    table = json.loads(stack.scores(SLUG).read_text(encoding="utf-8"))["scored"]
    assert [row["key"] for row in table] == ["bob"] and stack.store.totals(
        SLUG
    )[0] == 1


def test_on_the_server_everything_of_a_team_is_one_request(
    stack: Any, labels: dict[int, int], at_home: Any, on_the_server: Any
) -> None:
    seven_and_one(stack, labels, at_home)
    assert stack.work() == []  # the worker's clone learns of the discarding
    served = on_the_server(requests=stack.requests)
    kept = git(
        stack.remote,
        "ls-tree",
        "-d",
        "--name-only",
        f"submissions:{SLUG}/submissions/ada",
    ).splitlines()
    status, _, page = served.ask(f"{HERE}?step=erase&id={kept[0]}&all=1")
    assert status == 200 and "5 Abgabe(n) im Depot:" in page
    # This page reads a working tree; what the history holds beyond it, it cannot count.
    assert (
        "Dazu alles, was von diesem Team verworfen wurde" in page
        and "wie viel das ist, sieht diese Seite nicht" in page
    )
    fields = dict(
        re.findall(
            r'<input type="hidden" name="(id|key|set|token|all)" value="([^"]*)">',
            page,
        )
    )
    answer = served.ask(
        HERE, {**fields, "action": "erase", "confirm": "1"}, OWN
    )[2]
    assert "Löschung angefordert: alles vom Team Ada." in answer
    assert waiting(stack) == [{"competition": SLUG, "key": "ada", "id": None}]
    assert (
        answer.count("Löschung angefordert</span>") == 5
    )  # every submission of the team is marked

    assert stack.work() == []
    assert (
        git(
            stack.remote,
            "rev-list",
            "submissions",
            "--",
            f"{SLUG}/submissions/ada",
        )
        == ""
    )
    assert [
        subject.split()[1] for subject, _, _ in history(stack.remote)[1:]
    ] == ["bob"]
    assert (
        git(
            stack.base / "worker-clone",
            "log",
            "--all",
            "--format=%H",
            "-S",
            "MATRIKEL-4711",
        )
        == ""
    )
    assert (
        stack.store.totals(SLUG)[0] == 1
        and list(stack.requests.iterdir()) == []
    )


def test_the_worker_does_not_take_the_pages_word_for_a_request(
    stack: Any, labels: dict[int, int], tmp_path: Path
) -> None:
    """Whoever took the page over could write into the directory. A request is three checked
    fields; everything else is set aside, erases nothing, and makes the run fail."""
    ids = three_teams(stack, labels)
    before = history(stack.remote)
    good = {"competition": SLUG, "key": "bob", "id": ids["bob"]}
    name = "0123456789abcdef0123456789abcdef.json"
    spoils = {
        "not-a-name.json": good,
        "1" * 32 + ".json": {**good, "key": "../.."},
        "2" * 32 + ".json": {
            **good,
            "key": "Bob",
        },  # a name, not the key it normalises to
        "3" * 32 + ".json": {**good, "competition": "../x"},
        "4" * 32 + ".json": {**good, "id": "20260101"},
        "5" * 32 + ".json": {**good, "path": "geomforms1"},
        "6" * 32 + ".json": [good],
        "7" * 32 + ".json": {"competition": SLUG, "key": "bob"},
    }
    for bad, record in spoils.items():
        (stack.requests / bad).write_text(json.dumps(record), encoding="utf-8")
    (stack.requests / ("8" * 32 + ".json")).write_bytes(b"\xff not json")
    (stack.requests / ("9" * 32 + ".json")).write_bytes(
        json.dumps(good).encode() + b" " * erasure.MAX
    )
    elsewhere = tmp_path / "a-request-somewhere-else.json"
    elsewhere.write_text(json.dumps(good), encoding="utf-8")
    (stack.requests / ("a" * 32 + ".json")).symlink_to(elsewhere)
    (stack.requests / ("b" * 32 + ".json")).mkdir()
    assert (
        erasure.asked(stack.requests) == []
    )  # the page lists none of them either

    assert stack.work() == []
    assert history(stack.remote) == before
    aside = worker.refused(stack.requests)
    assert len(aside) == len(spoils) + 4 and all(
        entry.startswith(".refused-") for entry in aside
    )
    assert elsewhere.read_text(encoding="utf-8") == json.dumps(
        good
    )  # the link was moved, not followed

    # A real request next to all that is carried out; what was set aside stays for whoever looks.
    (stack.requests / name).write_text(json.dumps(good), encoding="utf-8")
    assert stack.work() == []
    assert history(stack.remote) == [
        entry for entry in before if " bob " not in entry[0]
    ]
    assert (
        worker.refused(stack.requests) == aside
        and not (stack.requests / name).exists()
    )
    with pytest.raises(ValueError, match="not a request"):
        erasure.ask(stack.requests, SLUG, "../..", None)


def test_what_the_moderation_discards_leaves_the_ledger_through_the_worker(
    stack: Any, labels: dict[int, int], tmp_path: Path, truth_file: Path
) -> None:
    """In production nobody told the ledger what was discarded (§19.4). The worker now does: what
    was in its tree before a run and is not after it no longer counts."""
    for wrong in (60, 10, 50, 20, 40, 30, 70):
        submit(stack, "Ada", predictions(labels, wrong))
    clone = tmp_path / "owner"
    subprocess.run(
        [
            "git",
            "clone",
            "--quiet",
            "--branch",
            "submissions",
            str(stack.remote),
            str(clone),
        ],
        check=True,
    )
    _, dropped = moderation.moderate(
        clone, SLUG, truth_file, tmp_path / "scores.json", prune=True
    )
    assert len(dropped) == 2 and stack.store.totals(SLUG)[0] == 7
    assert stack.work() == []
    assert stack.store.totals(SLUG)[0] == 5


def test_a_page_cannot_have_a_desk_and_requests(stack: Any) -> None:
    with pytest.raises(ValueError, match="a desk erases itself"):
        mod.Mod(
            stack.base / "worker-clone",
            stack.site,
            desk=object(),
            requests=stack.requests,
        )


def test_the_worker_owes_the_ledger_what_it_could_not_tell_it(
    stack: Any, labels: dict[int, int], on_the_server: Any
) -> None:
    """Telling the ledger is the last step of a run. If it fails there, the branch is already
    written anew and the request is gone: the next run sees nothing missing in the tree. So the
    worker writes down what it owes, and pays the next time."""
    ids = three_teams(stack, labels)
    served = on_the_server(requests=stack.requests)
    _, fields = erase_form(served, ids["bob"])
    assert (
        "Löschung angefordert"
        in served.ask(HERE, {**fields, "action": "erase", "confirm": "1"}, OWN)[
            2
        ]
    )
    clone = stack.base / "worker-clone"
    note = clone / ".git" / worker.OWED

    def closed(sids: Any) -> None:
        raise RuntimeError("the ledger cannot be written")

    with pytest.raises(RuntimeError):
        worker.run(
            stack.store.queue,
            clone,
            str(stack.remote),
            "submissions",
            requests=stack.requests,
            ledger=closed,
        )
    # Everything but the ledger is done, and the debt is written down.
    assert (
        git(
            stack.remote,
            "rev-list",
            "submissions",
            "--",
            f"{SLUG}/submissions/bob",
        )
        == ""
    )
    assert (
        list(stack.requests.iterdir()) == []
        and stack.store.totals(SLUG)[0] == 3
    )
    assert note.read_text(encoding="ascii").split() == [ids["bob"]]
    assert (
        git(clone, "status", "--porcelain") == ""
    )  # the note is no file of the repository

    # The next run has nothing to do in the repository, and still pays.
    assert stack.work() == []
    assert stack.store.totals(SLUG)[0] == 2 and not note.exists()
    # A note that is no list of ids is no debt.
    note.write_text("../../etc/passwd\nnot-an-id\n", encoding="ascii")
    assert worker.owed(clone) == set()

"""The pages in a real browser (DEVELOPMENT_PLAN.md §43.3; the owner, 2026-11-23: "Integration
Tests, zunächst einfache Abläufe").

Everything else checks the pieces: the validator under Node, the service over HTTP, the runner
under Node. Here the pages' own scripts run where they are meant to run, in Chromium, under the
CSP each page gets from the server (tools/dev.py sends Caddy's lines), against the whole local
stack: the check page reads a file, the form goes out and the team ends up on the leaderboard,
the data page pages through the pictures, and no page asks another origin for anything.

The browser is Playwright's own build of Chromium, pinned by the version of Playwright in the
lock file; `uv run playwright install chromium-headless-shell` puts it in place (the hook and the
workflow run it). Missing, the tests fail instead of skipping: a skip reads like a pass.
`COMPETE_BROWSERS=chromium,firefox,webkit` runs every test in each of them (Playwright's builds
of Firefox and of WebKit, the engine of Safari; `uv run playwright install firefox webkit`).
"""

from __future__ import annotations

import dataclasses
import os
import re
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import build as site_build
import pytest
import sitelib
import smoke
from conftest import IN_PYODIDE, csv_bytes, guess_source
from playwright.sync_api import (
    Browser,
    ConsoleMessage,
    FilePayload,
    Page,
    Request,
    expect,
    sync_playwright,
)
from test_workflow import Clock, stack  # noqa: F401  (the stack is a fixture)

# How long a page may take for something it does at once: reading a file, answering a form.
# Generous on purpose (§52): a passing test does not wait for it, and on a machine that other
# work keeps busy, a form the desk carries out at once (draw, score, rebuild) took longer than
# the five seconds Playwright gives an assertion of itself. So it holds for both, the actions
# (set_default_timeout in each page) and every expect() without a timeout of its own.
QUICK = 30_000
expect.set_options(timeout=QUICK)
CONTRACT = site_build.load_competition("geomforms1").CONTRACT
# Which engines the tests run in; the hook and the workflow take the default.
BROWSERS = os.environ.get("COMPETE_BROWSERS", "chromium").split(",")


@pytest.fixture(scope="module", params=BROWSERS)
def browser(request: pytest.FixtureRequest) -> Iterator[Browser]:
    with sync_playwright() as playwright:
        launched = getattr(playwright, request.param).launch()
        yield launched
        launched.close()


@dataclass
class Watched:
    """What a page did besides showing itself: messages on the console, errors thrown by its
    scripts, and every address it asked for."""

    page: Page
    origin: str
    console: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    asked: list[str] = field(default_factory=list)

    def foreign(self) -> list[str]:
        return [
            url
            for url in self.asked
            if urlsplit(url).scheme in ("http", "https")
            and f"{urlsplit(url).scheme}://{urlsplit(url).netloc}"
            != self.origin
        ]


@pytest.fixture
def tab(browser: Browser, stack: Any) -> Iterator[Watched]:  # noqa: F811
    context = browser.new_context(locale="de-DE")
    page = context.new_page()
    page.set_default_timeout(QUICK)
    watched = Watched(page, stack.url)

    def said(message: ConsoleMessage) -> None:
        # What an engine says of itself and names no script of ours (smoke.HARMLESS, §49.1).
        if message.type in ("error", "warning") and not smoke.harmless(
            message.text
        ):
            watched.console.append(f"{message.type}: {message.text}")

    def asked(request: Request) -> None:
        watched.asked.append(request.url)

    page.on("console", said)
    page.on("pageerror", lambda error: watched.errors.append(str(error)))
    page.on("request", asked)
    yield watched
    context.close()


def valid_file(value: int = 0) -> bytes:
    """A valid submission: one line per test case, all the same class."""
    return csv_bytes((index, value) for index in range(CONTRACT.rows))


def csv_file(data: bytes, name: str = "submission.csv") -> FilePayload:
    return {"name": name, "mimeType": "text/csv", "buffer": data}


def test_every_page_loads_from_its_own_origin_and_says_nothing_on_the_console(
    tab: Watched,
    stack: Any,  # noqa: F811
) -> None:
    """Each page as a visitor opens it: no request leaves the origin, no script fails, and the
    console stays empty, which it would not if the CSP refused a script, a style or an image."""
    for path in (
        "/",
        "/en/",
        "/geomforms1/",
        "/geomforms1/en/",
        "/geomforms1/data/",
        "/geomforms1/check/",
        "/geomforms1/submit/",
        "/geomforms1/en/submit/",
        "/ueber/",
        "/en/about/",
        "/impressum/",
        "/en/imprint/",
        "/datenschutz/",
        "/en/privacy/",
        "/nutzungsbedingungen/",
    ):
        response = tab.page.goto(stack.url + path)
        assert response is not None and response.status == 200, path
        tab.page.wait_for_load_state("load")
    assert tab.foreign() == []
    assert tab.errors == []
    assert tab.console == []


def test_the_check_page_reads_a_file_and_says_whether_it_is_valid(
    tab: Watched,
    stack: Any,  # noqa: F811
) -> None:
    """The validator in the browser: a valid file is called valid, a broken one gets its
    problems, the field is marked invalid, and the file leaves the browser in neither case."""
    page = tab.page
    page.goto(stack.url + "/geomforms1/check/")
    field = page.locator("#csv")
    result = page.locator("#result")

    field.set_input_files(csv_file(valid_file()))
    expect(result).to_contain_text(sitelib.t("de", "check.ok"))
    expect(field).to_have_attribute("aria-invalid", "false")

    field.set_input_files(csv_file(b"index,class\n0,banana\n", "kaputt.csv"))
    expect(field).to_have_attribute("aria-invalid", "true")
    expect(result.locator("ul")).to_have_attribute("lang", "en")
    assert sitelib.t("de", "check.ok") not in result.inner_text()

    sent = [url for url in tab.asked if "/api/" in url]
    assert sent == []
    assert tab.errors == [] and tab.console == []


def test_somebody_submits_in_the_browser_and_finds_the_team_on_the_leaderboard(
    tab: Watched,
    stack: Any,  # noqa: F811
) -> None:
    """The whole way through the page's own form: fill it, send it, read the answer; after the
    worker and the scorer the team stands on the leaderboard, and the next visit to the form has
    the team name back (web/remember.js, with the consent of the terms, §43.1)."""
    page = tab.page
    page.goto(stack.url + "/geomforms1/submit/")
    page.locator("#team").fill("Browser Team")
    page.locator("#csv").set_input_files(csv_file(valid_file()))
    page.locator("#terms").check()
    with page.expect_navigation():
        page.locator("form.submit button[type=submit]").click()
    assert "/api/geomforms1/submit" in page.url
    answer = page.locator("main").inner_text()
    assert "Browser Team" in answer
    assert (
        page.evaluate("() => window.localStorage.getItem('compete.team')")
        == "Browser Team"
    )

    # The worker and the scorer run behind the service, as on the server.
    page.goto(stack.url + "/geomforms1/")
    expect(page.locator("#board ~ .card").first).to_contain_text("Browser Team")

    page.goto(stack.url + "/geomforms1/submit/")
    expect(page.locator("#team")).to_have_value("Browser Team")
    assert tab.foreign() == []
    assert tab.errors == []


def test_a_form_without_what_it_needs_says_so_at_the_fields_and_sends_nothing(
    tab: Watched,
    stack: Any,  # noqa: F811
) -> None:
    """Sending an empty form: the browser does not send it, every required field is marked
    invalid and names its error, and nothing reached the service."""
    page = tab.page
    page.goto(stack.url + "/geomforms1/submit/")
    page.locator("form.submit button[type=submit]").click()
    for name in ("csv", "team", "terms"):
        field = page.locator(f"#{name}")
        expect(field).to_have_attribute("aria-invalid", "true")
        error = page.locator(f"#{name}-error")
        expect(error).to_be_visible()
        assert f"{name}-error" in (
            field.get_attribute("aria-describedby") or ""
        )
    assert page.url.endswith("/geomforms1/submit/")
    assert [url for url in tab.asked if "/api/" in url] == []
    # Nothing is remembered from a form that did not go out.
    assert (
        page.evaluate("() => window.localStorage.getItem('compete.team')")
        is None
    )


def test_the_overview_asks_in_a_dialog_and_sends_only_from_there(
    tab: Watched,
    stack: Any,  # noqa: F811
) -> None:
    """/mod/ (§45.1): the lock in a competition's row opens its dialog without a script, under
    the page's own CSP. The dialog is modal and takes the focus; "Abbrechen" closes it; its button
    sends nothing without the box; with it, the switch is done and the lock shut."""
    page = tab.page
    page.goto(stack.url + "/mod/")
    lock = page.get_by_role("button", name="geomforms1: öffentlich. Umstellen")
    dialog = page.locator("#ask-public-geomforms1")
    expect(dialog).to_be_hidden()
    lock.click()
    expect(dialog).to_be_visible()
    modal = page.evaluate("() => document.querySelector('dialog:modal')?.id")
    assert modal == "ask-public-geomforms1"
    box = dialog.get_by_label(
        "Ja, geomforms1 von der Website nehmen. Abgaben bleiben im Depot."
    )
    expect(box).to_be_focused()
    dialog.get_by_role("button", name="Abbrechen").click()
    expect(dialog).to_be_hidden()
    expect(lock).to_be_focused()

    lock.click()
    send = dialog.get_by_role("button", name="Nicht mehr öffentlich")
    send.click()
    expect(dialog).to_be_visible()
    assert page.url == stack.url + "/mod/"
    box.check()
    send.click()
    expect(
        page.get_by_role(
            "button", name="geomforms1: nicht öffentlich. Umstellen"
        )
    ).to_be_visible()
    expect(page.locator("#ask-public-geomforms1")).to_be_hidden()
    assert tab.foreign() == []
    assert tab.errors == [] and tab.console == []


def test_while_the_server_works_the_overview_loads_itself_again(
    browser: Browser,
    stack: Any,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """/mod/ as on the server, without a desk (§45.3): after a request the answer says what the
    server works on and loads the page again, by itself and without a script; the browser does
    that with a GET, so the form goes out once. When the request is done, the page stays."""
    from service import draws, mod

    monkeypatch.setattr(mod, "REFRESH", 1)
    for place in ("tables", "labels"):
        (stack.base / place).mkdir(exist_ok=True)
    moderation = mod.Mod(
        stack.base / "worker-clone",
        stack.site,
        draws=stack.draws,
        folder=stack.competitions,
        tables=stack.base / "tables",
    )
    server = mod.serve(moderation, 0, assets=sitelib.ROOT)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host = f"127.0.0.1:{server.server_address[1]}"
    # On the server a POST must name the site's host; here that is this address.
    moderation.site = dataclasses.replace(stack.site, origin=f"http://{host}")
    context = browser.new_context(locale="de-DE")
    try:
        page = context.new_page()
        page.set_default_timeout(QUICK)
        loads: list[str] = []
        page.on(
            "request",
            lambda request: (
                loads.append(request.method)
                if request.resource_type == "document"
                else None
            ),
        )
        refused: list[str] = []
        page.on(
            "console",
            lambda message: (
                refused.append(message.text)
                if "Content Security Policy" in message.text
                else None
            ),
        )
        page.goto(f"http://{host}/mod/")
        expect(page.locator(".waiting")).to_have_count(0)
        page.get_by_role(
            "button", name="geomforms1: öffentlich. Umstellen"
        ).click()
        dialog = page.locator("#ask-public-geomforms1")
        dialog.get_by_label(
            "Ja, geomforms1 von der Website nehmen. Abgaben bleiben im Depot."
        ).check()
        dialog.get_by_role("button", name="Nicht mehr öffentlich").click()
        expect(page.locator(".waiting li")).to_have_text(
            "geomforms1 von der Website nehmen"
        )
        # Loaded again, by a GET; the one POST was the button's. A second after the answer, or
        # later on a busy machine: waited for as long as anything else here (QUICK).
        for _ in range(QUICK // 100):
            if loads.count("GET") >= 2:
                break
            page.wait_for_timeout(100)
        assert loads[:2] == ["GET", "POST"] and loads.count("GET") >= 2, loads
        expect(page.locator(".waiting")).to_be_visible()
        # The draw has done it: the next load has nothing to wait for, and the page stays.
        for name, _ in draws.read_all(stack.draws):
            draws.remove(stack.draws, name)
        expect(page.locator(".waiting")).to_have_count(0)
        settled = len(loads)
        page.wait_for_timeout(2500)
        assert len(loads) == settled and loads.count("POST") == 1, loads
        assert refused == []
    finally:
        context.close()
        server.shutdown()
        server.server_close()


def test_the_data_page_loads_the_pictures_and_pages_through_them(
    tab: Watched,
    stack: Any,  # noqa: F811
) -> None:
    """The picture browser reads the file of pictures in the browser and draws a page of them;
    the next page shows other indices, the test set the test pictures."""
    page = tab.page
    page.goto(stack.url + "/geomforms1/data/")
    page.locator("#browse-load").click()
    expect(page.locator("#browse-tools")).to_be_visible()
    tiles = page.locator("#browse-grid canvas")
    expect(tiles.first).to_be_visible()
    # The stand-in file has six training pictures: all on the first page.
    assert tiles.count() == 6
    page.locator("#browse-set").select_option("test")
    expect(tiles.first).to_be_visible()
    first_page = page.locator("#browse-grid").inner_text()
    page.locator("#browse-next").click()
    expect(page.locator("#browse-grid")).not_to_have_text(first_page)
    assert tab.foreign() == []
    assert tab.errors == [] and tab.console == []


def test_the_page_speaks_the_other_language_after_one_click(
    tab: Watched,
    stack: Any,  # noqa: F811
) -> None:
    page = tab.page
    page.goto(stack.url + "/geomforms1/")
    page.locator(".lang a[hreflang=en]").click()
    page.wait_for_url("**/geomforms1/en/")
    assert page.locator("html").get_attribute("lang") == "en"
    page.locator("footer a", has_text="Privacy").click()
    page.wait_for_url("**/en/privacy/")
    assert page.locator("html").get_attribute("lang") == "en"


@pytest.fixture
def developing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[str]:
    """The local stack with Pyodide and a small picture file, served; its address. Needs the
    pinned distribution in vendor/pyodide/."""
    import threading

    import dev
    from conftest import write_csv

    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "Moderation")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "moderation@example.invalid")
    import numpy as np

    contract = CONTRACT
    pictures = tmp_path / "geomforms1.npz"
    rng = np.random.default_rng(3)
    np.savez_compressed(
        pictures,
        x_train=rng.integers(0, 255, (20, 32, 32), dtype=np.uint8),
        y_train=np.array([0, 1] * 10, np.uint8),
        x_test=rng.integers(0, 255, (contract.rows, 32, 32), dtype=np.uint8),
    )
    truth = write_csv(
        tmp_path / "ground_truth.csv",
        ((i, i % 2) for i in range(contract.rows)),
    )
    empty = tmp_path / "no-flat-files"
    empty.mkdir()
    site = sitelib.Site(
        "https://compete.example",
        "mail [at] compete [punkt] example",
        ("Musterstr. 1", "12345 Ort"),
        True,
        submit=True,
    )
    local: Any = dev.Stack(
        tmp_path / "stack",
        site,
        sources={
            "ground_truth": {"geomforms1": truth},
            "submissions": {"geomforms1": empty},
            "training": {"geomforms1": pictures},
        },
        now=Clock(),
        pyodide=True,
    )
    local.rebuild()
    server = local.server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


@IN_PYODIDE
def test_a_model_runs_on_the_develop_page_and_its_file_goes_to_the_form(
    browser: Browser, developing: str
) -> None:
    """Variant B in the browser (§26, §27): the guess model runs in Pyodide in the page's worker,
    under the worker's own CSP, writes a valid file, and the way on to the form takes code and
    file along (web/handover.js)."""
    url = developing
    context = browser.new_context(locale="de-DE")
    try:
        page = context.new_page()
        # Pyodide and PyTorch load in a worker: under a full parallel test run that takes longer
        # than a page does for anything else here.
        page.set_default_timeout(60_000)
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url + "/geomforms1/develop/")
        page.locator("#editor").fill(guess_source(1).decode("utf-8"))
        page.locator("#run-go").click()
        next_step = page.locator("#next")
        # Loading Pyodide and PyTorch, then the run: 10 s alone, much more under a full parallel
        # test run with other processes of Pyodide beside it.
        expect(next_step).to_be_visible(timeout=300_000)
        with page.expect_navigation():
            page.locator("#next-go").click()
        assert page.url.endswith("/geomforms1/submit/")
        expect(page.locator("#handover")).to_be_visible()
        # The form holds what the run made: the predictions, the code, the note on the
        # environment, each as the file the service expects.
        for name, file in (
            ("csv", "submission.csv"),
            ("code", "model.py"),
            ("environment", "UMGEBUNG.md"),
        ):
            held = page.locator(f"#{name}").evaluate(
                "field => Array.from(field.files, file => file.name)"
            )
            assert held == [file], name
        handed = page.locator("#csv").evaluate("field => field.files[0].text()")
        assert CONTRACT.check(handed.encode("utf-8")) == []
        # Under a loaded machine Chromium now and then gives up the transition between two
        # pages (@view-transition, DEVELOPMENT_PLAN.md §42.8) and reports it as an unhandled
        # rejection; the page arrives all the same. Not an error of the page's scripts.
        aborted = "Transition was aborted because of invalid state"
        assert [error for error in errors if aborted not in error] == []
    finally:
        context.close()


@IN_PYODIDE
def test_an_empty_editor_offers_the_example_and_never_replaces_code(
    browser: Browser, developing: str
) -> None:
    """§51: whoever comes to the editor by "Zum Editor" finds it empty, and the way to start
    with the example stands above it, as long as it is empty and no longer."""
    context = browser.new_context(locale="de-DE")
    try:
        page = context.new_page()
        page.set_default_timeout(QUICK)
        page.goto(developing + "/geomforms1/develop/")
        start, take = (
            page.locator("#example-start"),
            page.locator("#example-take"),
        )
        editor = page.locator("#editor")
        expect(take).to_be_visible()
        expect(take).to_have_text(sitelib.t("de", "develop.take"))
        take.click()
        expect(editor).not_to_have_value("")
        expect(start).to_be_hidden()
        assert page.evaluate("document.activeElement.id") == "editor"
        assert "def train" in editor.input_value()
        editor.fill("")
        expect(take).to_be_visible()
        editor.fill("print(1)")
        expect(start).to_be_hidden()
        # The code stays in the tab: back on the page, it is there and the way in is not.
        page.reload()
        expect(editor).to_have_value("print(1)")
        expect(start).to_be_hidden()
    finally:
        context.close()


# A model that takes its time when it is imported, in train() and in predict(), and says when
# it is imported: so that the page is seen in each of the three.
SLOW_MODEL = """import time

import torch

print("imported")
time.sleep(4)


def train(x, y):
    time.sleep(3)


def predict(x):
    time.sleep(3)
    return torch.zeros(len(x), dtype=torch.long)
"""


@IN_PYODIDE
def test_the_page_says_train_first_and_adds_predict_when_it_begins(
    browser: Browser, developing: str
) -> None:
    """§53: until train() begins, the page says that Pyodide and torch load, also while the
    model is imported, and shows no clock; "first train" and the clock come with train(), and
    ", then predict" only once train() is through."""
    context = browser.new_context(locale="de-DE")
    try:
        page = context.new_page()
        page.set_default_timeout(QUICK)
        page.goto(developing + "/geomforms1/develop/")
        page.locator("#editor").fill(SLOW_MODEL)
        page.locator("#run-go").click()
        state, clock = page.locator("#run-state"), page.locator("#run-clock")
        loading = sitelib.STRINGS["de"]["run.loading"].split(",")[0]
        expect(page.locator("#run-out")).to_contain_text(
            "imported", timeout=300_000
        )
        expect(state).to_contain_text(loading)
        expect(clock).to_be_hidden()
        expect(state).to_have_text(sitelib.t("de", "run.training"))
        expect(clock).to_be_visible()
        expect(state).to_have_text(sitelib.t("de", "run.running"))
        expect(page.locator("#next")).to_be_visible()
    finally:
        context.close()


# A model that never ends: it learns forever.
ENDLESS = """def train(x, y):
    while True:
        pass


def predict(x):
    raise RuntimeError("never reached")
"""

# Whether the page would ask before it is left: its guard, called as the browser calls it.
ASKS_BEFORE_LEAVING = """() => {
    const leaving = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(leaving);
    return leaving.defaultPrevented;
}"""


@IN_PYODIDE
def test_a_run_has_no_limit_and_stops_with_its_button(
    browser: Browser, developing: str
) -> None:
    """No limit of time (§46; the owner, 2026-11-23): a run goes until it is done or until the
    visitor stops it. Stopped while Pyodide arrives, the page says the code never ran; stopped
    while the model learns, it says for how long it did, by the clock it showed. While a run
    goes, the page asks before it is left, and afterwards no longer."""
    context = browser.new_context(locale="de-DE")
    try:
        page = context.new_page()
        page.set_default_timeout(60_000)
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(developing + "/geomforms1/develop/")
        go, stop = page.locator("#run-go"), page.locator("#run-stop")
        state, clock = page.locator("#run-state"), page.locator("#run-clock")
        expect(stop).to_be_hidden()
        assert page.evaluate(ASKS_BEFORE_LEAVING) is False
        page.locator("#editor").fill(ENDLESS)

        go.click()
        expect(stop).to_be_visible()
        assert page.evaluate(ASKS_BEFORE_LEAVING) is True
        stop.click()
        expect(state).to_have_text(sitelib.t("de", "run.cancelled"))
        expect(stop).to_be_hidden()
        expect(go).to_have_attribute("aria-disabled", "false")
        expect(go).to_be_focused()
        assert page.evaluate(ASKS_BEFORE_LEAVING) is False

        go.click()
        # Pyodide and PyTorch first, then the model, and the clock with it: under a full
        # parallel test run that can take minutes.
        expect(clock).to_be_visible(timeout=300_000)
        running = sitelib.t("de", "run.clock", time="")[:-1]
        expect(clock).to_have_text(
            re.compile(re.escape(running) + r"\d+:\d\d\.")
        )
        # The clock goes on while the model learns.
        expect(clock).not_to_have_text(clock.inner_text(), timeout=QUICK)
        assert page.evaluate(ASKS_BEFORE_LEAVING) is True
        stop.click()
        stopped = sitelib.t("de", "run.stopped", time="")[:-1]
        expect(state).to_have_text(
            re.compile(re.escape(stopped) + r"\d+:\d\d\.")
        )
        expect(clock).to_be_hidden()
        expect(stop).to_be_hidden()
        expect(go).to_be_focused()
        assert page.evaluate(ASKS_BEFORE_LEAVING) is False
        aborted = "Transition was aborted because of invalid state"
        assert [error for error in errors if aborted not in error] == []
    finally:
        context.close()

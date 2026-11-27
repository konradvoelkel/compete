#!/usr/bin/env python3
"""Smoke test of the running site in a real browser (Playbook §4; DEVELOPMENT_PLAN.md §49.4).

    uv run python tools/smoke.py                                    the site in site/site.env
    uv run python tools/smoke.py --browsers chromium,firefox,webkit
    uv run python tools/smoke.py --quick                            no run in Pyodide, no pictures
    uv run python tools/smoke.py --url http://127.0.0.1:8772         the local stack (tools/dev.py)

From the two home pages it follows every link to a page of the site's own origin and opens each
in the browser; every link to a file of the site it asks for once, without the body. It only
reads, and it sends nothing anybody would have to clear up: the check pages read a broken file
and the sample submission in the browser, which uploads neither; the data page of each
competition pages through its pictures; "Entwickeln" of each competition runs the example model
in Pyodide and goes on to the form, which stays unsent. The moderation pages lie behind a
password and are left out.

Every page and every file must answer 200, carry the headers of the role (tools/dev.py mirrors
them, with the CSP per address, so a difference between the mirror and the server shows here
either way), and no page may ask another origin for anything, throw, or say anything on the
console. Every problem is one line; the exit status is 1 if there is any.

Playwright's own browsers: `uv run playwright install chromium-headless-shell firefox webkit`.
Nothing on the server imports this file, and tools/app_files.py does not name it.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import dev
import sitelib
from playwright.sync_api import (
    Browser,
    ConsoleMessage,
    Page,
    Response,
    expect,
    sync_playwright,
)

# What an engine says of itself and names no script of the site (DEVELOPMENT_PLAN.md §49.1):
# Firefox's note on the data page, where the browser's own streams unpack the pictures; the
# view transition Chromium now and then gives up under load, reported as a rejected promise;
# Firefox's warning, four times per run on "Entwickeln", that the WebAssembly of Pyodide or of
# its wheels uses the old instruction for exceptions (a risk for later, in TODO.md); and
# WebKit's note on every page under COOP without COEP that it is not cross-origin isolated,
# which nothing here needs: no script uses SharedArrayBuffer, a run stops by ending its worker.
HARMLESS = (
    "The execution of microtasks on this page was reordered to avoid unsafe execution.",
    "Transition was aborted because of invalid state",
    "The WebAssembly exception handling 'try' instruction is deprecated",
    "This document is not cross-origin isolated because the Cross-Origin-Embedder-Policy "
    "header is missing",
)
LEFT_OUT = re.compile(r"/mod/")
PAGES_MAX = 400
# How long a page may take for something it does at once, and how long a run in Pyodide may
# take with loading Pyodide and PyTorch first.
QUICK = 15_000
RUN = 300_000
BROKEN = b"index,class\n0,banana\n"


def origin_of(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


def header_problems(
    origin: str, url: str, headers: dict[str, str]
) -> list[str]:
    """What the answer for *url* lacks of the role's headers, or has that it should not."""
    path = urlsplit(url).path
    wanted = {name.lower(): value for name, value in dev.HEADERS.items()}
    wanted["content-security-policy"] = dev.csp_for(path)
    found = [
        f"{path}: {name}: {headers.get(name, 'missing')!r}, not {value!r}"
        for name, value in wanted.items()
        if headers.get(name) != value
    ]
    if (
        origin.startswith("https:")
        and "strict-transport-security" not in headers
    ):
        found.append(f"{path}: strict-transport-security missing")
    if "x-robots-tag" in headers:
        found.append(f"{path}: x-robots-tag {headers['x-robots-tag']!r}")
    return found


@dataclass
class Smoke:
    """One pass over the site at *origin* in one browser; *problems* collects what failed."""

    browser: Browser
    origin: str
    quick: bool = False
    problems: list[str] = field(default_factory=list)
    pages: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    checked: set[str] = field(default_factory=set)

    def run(self) -> None:
        self.crawl()
        for url in self.pages:
            path = urlsplit(url).path
            if path.endswith("/check/"):
                self.in_tab(url, self.check_page)
        if self.quick:
            return
        for url in self.first_per_competition("data"):
            self.in_tab(url, self.data_page)
        # The editor starts empty; the address of the way in "start with the example" fills it.
        for url in self.first_per_competition("develop"):
            self.in_tab(url + "#example", self.develop_page)

    def watch(self, page: Page) -> None:
        def said(message: ConsoleMessage) -> None:
            if message.type in ("error", "warning") and not harmless(
                message.text
            ):
                self.fail(page, f"console {message.type}: {message.text}")

        def threw(error: Exception) -> None:
            if not harmless(str(error)):
                self.fail(page, f"script error: {error}")

        def answered(response: Response) -> None:
            if origin_of(response.url) != self.origin:
                return
            key = urlsplit(response.url).path
            if key in self.checked:
                return
            self.checked.add(key)
            self.problems.extend(
                header_problems(
                    self.origin, response.url, response.all_headers()
                )
            )

        page.on("console", said)
        page.on("pageerror", threw)
        page.on(
            "request",
            lambda request: (
                self.fail(page, f"asked another origin: {request.url}")
                if urlsplit(request.url).scheme in ("http", "https")
                and origin_of(request.url) != self.origin
                else None
            ),
        )
        page.on("response", answered)

    def fail(self, page: Page, what: str) -> None:
        self.problems.append(f"{urlsplit(page.url).path or '/'}: {what}")

    def in_tab(self, url: str, action: Callable[[Page], None]) -> None:
        context = self.browser.new_context(locale="de-DE")
        try:
            page = context.new_page()
            page.set_default_timeout(QUICK)
            self.watch(page)
            page.goto(url)
            action(page)
        except (
            Exception
        ) as error:  # a timeout of one step is that page's problem only
            self.problems.append(
                f"{urlsplit(url).path}: {type(error).__name__}: {str(error).splitlines()[0]}"
            )
        finally:
            context.close()

    def crawl(self) -> None:
        """Every page the home pages lead to, opened; every file they link, asked for."""
        queue = [f"{self.origin}/", f"{self.origin}/en/"]
        seen, files = set(queue), set()
        context = self.browser.new_context(locale="de-DE")
        try:
            page = context.new_page()
            page.set_default_timeout(QUICK)
            self.watch(page)
            while queue and len(self.pages) < PAGES_MAX:
                url = queue.pop(0)
                response = page.goto(url)
                status = response.status if response else None
                if status != 200:
                    self.problems.append(
                        f"{urlsplit(url).path}: status {status}"
                    )
                    continue
                self.pages.append(url)
                links = page.eval_on_selector_all(
                    "a[href]", "links => links.map(link => link.href)"
                )
                for link in links:
                    target = link.split("#")[0]
                    parts = urlsplit(target)
                    if (
                        origin_of(target) != self.origin
                        or parts.query
                        or LEFT_OUT.search(parts.path)
                    ):
                        continue
                    if parts.path.endswith("/"):
                        if target not in seen:
                            seen.add(target)
                            queue.append(target)
                    else:
                        files.add(target)
            if queue:
                self.problems.append(
                    f"more than {PAGES_MAX} pages; the rest not opened"
                )
            for url in sorted(files):
                answer = context.request.head(url)
                path = urlsplit(url).path
                if answer.status != 200:
                    self.problems.append(f"{path}: status {answer.status}")
                elif path not in self.checked:
                    self.checked.add(path)
                    self.problems.extend(
                        header_problems(self.origin, url, answer.headers)
                    )
                self.files.append(url)
        finally:
            context.close()

    def first_per_competition(self, kind: str) -> list[str]:
        """The first page of *kind* (`data`, `develop`) of every competition, in the order found."""
        firsts: dict[str, str] = {}
        for url in self.pages:
            parts = urlsplit(url).path.strip("/").split("/")
            if parts[-1] == kind and len(parts) in (2, 3):
                firsts.setdefault(parts[0], url)
        return list(firsts.values())

    def check_page(self, page: Page) -> None:
        """A broken file is called broken and a valid one valid; neither leaves the browser."""
        field_ = page.locator("#csv")
        result = page.locator("#result")
        ok = page.locator("[data-ok]").first.get_attribute("data-ok") or ""
        field_.set_input_files(
            {"name": "broken.csv", "mimeType": "text/csv", "buffer": BROKEN}
        )
        expect(field_).to_have_attribute("aria-invalid", "true", timeout=QUICK)
        slug = urlsplit(page.url).path.strip("/").split("/")[0]
        sample = page.context.request.get(
            f"{self.origin}/{slug}/data/sample_submission.csv"
        )
        if sample.status != 200:
            self.fail(page, f"sample submission: status {sample.status}")
            return
        field_.set_input_files(
            {
                "name": "sample.csv",
                "mimeType": "text/csv",
                "buffer": sample.body(),
            }
        )
        expect(result).to_contain_text(ok, timeout=QUICK)
        expect(field_).to_have_attribute("aria-invalid", "false", timeout=QUICK)

    def data_page(self, page: Page) -> None:
        """The picture browser loads the competition's file of pictures and shows a page, then
        the test set, and its next page where there is one."""
        grid = page.locator("#browse-grid")
        page.locator("#browse-load").click()
        expect(grid.locator("canvas").first).to_be_visible(timeout=RUN)
        page.locator("#browse-set").select_option("test")
        expect(grid.locator("canvas").first).to_be_visible(timeout=QUICK)
        step = page.locator("#browse-next")
        if step.is_enabled():
            first = grid.inner_text()
            step.click()
            expect(grid).not_to_have_text(first, timeout=QUICK)

    def develop_page(self, page: Page) -> None:
        """The example model in the editor runs in Pyodide, and the way on fills the form."""
        expect(page.locator("#editor")).not_to_have_value("", timeout=QUICK)
        page.locator("#run-go").click()
        expect(page.locator("#next")).to_be_visible(timeout=RUN)
        with page.expect_navigation():
            page.locator("#next-go").click()
        if not urlsplit(page.url).path.endswith("/submit/"):
            self.fail(page, "the way on from a run does not lead to the form")
            return
        expect(page.locator("#handover")).to_be_visible(timeout=QUICK)


def harmless(text: str) -> bool:
    return any(note in text for note in HARMLESS)


def smoke(origin: str, engine: str = "chromium", quick: bool = False) -> Smoke:
    """The smoke test of the site at *origin* in the browser *engine*, done."""
    with sync_playwright() as playwright:
        browser = getattr(playwright, engine).launch()
        try:
            done = Smoke(browser, origin.rstrip("/"), quick)
            done.run()
        finally:
            browser.close()
    return done


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    p.add_argument(
        "--url",
        help="the site's origin (default: the address in site/site.env)",
    )
    p.add_argument(
        "--browsers",
        default="chromium",
        help="comma-separated: chromium, firefox, webkit (default: chromium)",
    )
    p.add_argument(
        "--quick", action="store_true", help="no run in Pyodide and no pictures"
    )
    args = p.parse_args(argv)
    origin = args.url or sitelib.load_site().origin
    failed = False
    for engine in args.browsers.split(","):
        done = smoke(origin, engine, args.quick)
        for line in done.problems:
            print(f"smoke.py [{engine}] {line}", file=sys.stderr)
        print(
            f"smoke.py [{engine}] {origin}: {len(done.pages)} pages, {len(done.files)} files, "
            f"{len(done.problems)} problem(s)"
        )
        failed = failed or bool(done.problems)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

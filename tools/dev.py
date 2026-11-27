#!/usr/bin/env python3
"""The whole submission path on this machine, to try it by hand.

    uv run python tools/dev.py serve       then open http://127.0.0.1:8772/geomforms1/submit/
                                           and, to moderate, http://127.0.0.1:8772/geomforms1/mod/
    uv run python tools/dev.py moderate    score what came in and rebuild the pages (--prune to discard)
    uv run python tools/dev.py reset       forget everything under .dev/

Everything lives under .dev/ (git-ignored): a bare repository that stands in for the submissions
repository at GitHub, the worker's clone and the moderation's clone of it, the service's state,
the score table and the built pages. Nothing leaves the machine and nothing in the repository
changes -- in particular not geomforms1/data/scores.json.

`serve` is one process that plays four parts: Caddy (the pages as files, with the headers the
role sends), the web process (the form's address), after every accepted submission the worker
and the scorer, and the moderation page with its buttons (service/mod.py), which in production
reads on the server and scores only on the owner's machine (DEVELOPMENT_PLAN.md §19.5, §22).

As on the server, the scorer writes into a tree of its own (.dev/board/), and the files are
taken from there where one lies there, from the build otherwise. The moderation page has the
button for a new run (§40): here the desk draws at once, with the real generator, and the seeds
go to .dev/seeds/.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import build as site_build  # noqa: E402
import moderate as moderation  # noqa: E402
import pyodide_files  # noqa: E402
import sitelib  # noqa: E402

from service import draw, mod, runs, score, worker  # noqa: E402
from service.app import App, utc_now  # noqa: E402
from service.store import Store  # noqa: E402
from service.web import QuietServer, make_handler  # noqa: E402

DEV = ROOT / ".dev"
BRANCH = "submissions"
PORT = 8772

# What the role `compete` sends, per address (the server repository is the authority; this is its
# mirror for a local try). Script on the check, the develop and the submit pages, a form target
# only on the submit pages.
NARROW = "default-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
CHECK = NARROW.replace(
    "default-src 'none';",
    "default-src 'none'; script-src 'self'; connect-src 'self';",
)
# The submit page checks the chosen file with the check page's script before anything is sent.
SUBMIT = CHECK.replace("form-action 'none'", "form-action 'self'")
# The develop pages (DEVELOPMENT_PLAN.md §27) load script and no form: the check pages' line.
# So do the data pages (§32), whose script fetches the pictures; the role sends it for them
# since 2026-11-19.
SPECIAL = re.compile(r"/[^/]+(?:/[^/]+)?/(check|develop|data|submit)/")
# With Pyodide (DEVELOPMENT_PLAN.md §26) the submit page starts a worker, and a worker is held
# to the policy its own script came with, not to the page's (measured in Chromium on
# 2026-11-18, both ways round). So the page keeps its line, and WebAssembly is allowed in
# exactly one place: the worker, which also loads Pyodide's files and the pictures. The role
# sends this line since 2026-11-18: the narrow one plus what the worker needs. Without it the
# live page says that Pyodide could not be started (seen that day, §26.7).
# Since the real PyTorch (§38) the worker also needs 'unsafe-eval': loading torch/_C.so evaluates
# JavaScript from strings, and fails without it (measured in Chromium, §37.4).
WORKER = NARROW.replace(
    "default-src 'none';",
    "default-src 'none'; script-src 'self' 'wasm-unsafe-eval' 'unsafe-eval'; connect-src 'self';",
)


# The other headers the role sends on every answer, as seen on the live site with `curl -I` on
# 2026-11-27. Strict-Transport-Security is left out: this stack speaks plain HTTP.
# Cross-Origin-Resource-Policy is asked of the role the same day (DEVELOPMENT_PLAN.md §49.5);
# tools/smoke.py says whether the live site sends it, and every other line here.
HEADERS = {
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


def csp_for(path: str) -> str:
    """The policy the role sends for the page or file at *path*."""
    path = path.split("?")[0]
    if path == sitelib.RUNNER_PATH:
        return WORKER
    found = SPECIAL.fullmatch(path)
    return {
        None: NARROW,
        "check": CHECK,
        "develop": CHECK,
        "data": CHECK,
        "submit": SUBMIT,
    }[found.group(1) if found else None]


@dataclass
class StackDesk(moderation.Desk):
    """The desk of the moderation page over a Stack: its clone, its labels, its tables. The clone
    is made on the first pull; what is discarded is taken off the service's ledger (in production
    this step has no channel yet, TODO.md); and the pages are rebuilt after every run."""

    def __init__(self, stack: Stack) -> None:
        self.stack = stack
        slugs = site_build.COMPETITIONS
        super().__init__(
            stack.base / "moderation-clone",
            truths={slug: stack.truth(slug) for slug in slugs},
            tables={slug: stack.scores(slug) for slug in slugs},
        )

    rebuilds = True

    def fetch(self) -> None:
        if self.repo.is_dir():
            return super().fetch()
        remote = str(self.stack.remote)
        asked = [
            "git",
            "-C",
            remote,
            "rev-parse",
            "--verify",
            "--quiet",
            f"refs/heads/{BRANCH}",
        ]
        arrived = subprocess.run(asked, capture_output=True)
        if arrived.returncode:
            raise SystemExit("dev.py: no submission has arrived yet")
        subprocess.run(
            [
                "git",
                "clone",
                "--quiet",
                "--branch",
                BRANCH,
                remote,
                str(self.repo),
            ],
            check=True,
        )

    def done(self, slug: str, dropped: list[dict]) -> None:
        if dropped:
            self.stack.store.forget([row["id"] for row in dropped])
        self.stack.rebuild()

    def run(
        self, slug: str, prune: bool, confirmed: str | None = None
    ) -> tuple[list[dict], list[dict], bool]:
        # The desk scores against the labels of run 1 and nothing else: at the owner's desk
        # nothing is scored any more (2026-11-18), so it never learnt the runs (§40).
        if len(runs.history(self.stack.seeds, slug)) > 1:
            raise SystemExit(
                "dev.py: the desk knows run 1 only; after a new run the scorer's numbers count"
            )
        return super().run(slug, prune, confirmed)

    def draw(
        self, slug: str, after: int, chosen: dict[str, str] | None = None
    ) -> sitelib.Run | None:
        """A new run, at once: what the draw on the server does after the page's request, with
        the seeds the owner typed, if any."""
        return self.stack.draw(slug, after, chosen=chosen)

    def carry(self) -> tuple[list[str], bool]:
        """The requests the page left (reset, switch, a new competition), carried out at once,
        as the draw on the server carries them out (§43.6, §43.7)."""
        return self.stack.carry()


@dataclass
class Stack:
    """Everything the path needs, under one directory. tools/dev.py uses .dev/, and
    tests/test_workflow.py a temporary one with its own labels and clock."""

    base: Path
    site: sitelib.Site
    sources: dict = field(
        default_factory=dict
    )  # further sources for the build, e.g. ground_truth
    now: object = utc_now
    # Build the submit page with the button that runs code in Pyodide (§26). The tests leave it
    # off, or every stack of theirs would copy 18 MB; `serve` turns it on where the files lie.
    pyodide: bool = False
    # The scorer's own tree, as on the server, which the files prefer (§24, §40). Without it the
    # scorer writes into the built tree, which shows the same until the next build.
    own_board: bool = False
    # How a challenge's generator is called (service/draw.py, §47.4): a subprocess here, unless
    # a test hands in a quicker stand-in.
    runner: Any = None

    def __post_init__(self) -> None:
        # Trying the path means having the form, whatever site.env says about the live site.
        self.site = replace(self.site, submit=True, pyodide=self.pyodide)
        self.base.mkdir(parents=True, exist_ok=True)
        self.remote = self.base / "submissions.git"
        self.dist = self.base / "dist"
        self.store = Store(self.base / "state")
        # Where the moderation page on the server leaves its requests to erase (service/erasure.py).
        self.requests = self.base / "erase-requests"
        self.requests.mkdir(exist_ok=True)
        # Where the scorer leaves its lists of what the rule discards (service/discard.py).
        self.discards = self.base / "discards"
        self.discards.mkdir(exist_ok=True)
        # The seed history (service/runs.py), for this user alone as on the server.
        self.seeds = self.base / "seeds"
        self.seeds.mkdir(mode=0o700, exist_ok=True)
        # The competitions made on the moderation page (service/competitions.py, §43.7), and
        # where the page leaves its requests to make, switch and reset them.
        self.competitions = self.base / "competitions"
        self.competitions.mkdir(exist_ok=True)
        self.draws = self.base / "draw-requests"
        self.draws.mkdir(exist_ok=True)
        self.board = self.base / "board" if self.own_board else self.dist
        self.board.mkdir(parents=True, exist_ok=True)
        if not self.remote.is_dir():
            subprocess.run(
                ["git", "init", "--quiet", "--bare", str(self.remote)],
                check=True,
            )

    def scores(self, slug: str) -> Path:
        return self.base / f"scores-{slug}.json"

    def truth(self, slug: str) -> Path:
        given = (self.sources.get("ground_truth") or {}).get(slug)
        return given or site_build.load_competition(slug).default_ground_truth()

    def rebuild(self) -> None:
        tables = {slug: self.scores(slug) for slug in site_build.COMPETITIONS}
        site_build.build(
            self.dist, self.site, **{**self.sources, "scores": tables}
        )

    def work(self) -> list[str]:
        """The worker's turn: queue -> commits -> push."""
        return worker.run(
            self.store.queue,
            self.base / "worker-clone",
            str(self.remote),
            BRANCH,
            requests=self.requests,
            ledger=self.store.forget,
            discards=self.discards,
        )

    def score(self) -> dict:
        """The scorer's turn, as on the server: table and board from the worker's clone, with
        the labels at hand. On the server the board goes into a tree of the scorer's own that
        the web server prefers; here it goes straight into the served tree, which shows the
        same. Returns what service/score.py's run() returns."""
        labels, tables = self.base / "labels", self.base / "tables"
        for place in (labels, tables):
            place.mkdir(exist_ok=True)
        for slug in site_build.COMPETITIONS:
            # A link, not a copy: the hidden labels stay the one file they are.
            link = labels / f"{slug}.csv"
            link.unlink(missing_ok=True)
            link.symlink_to(self.truth(slug).resolve())
        with score.locked(tables):
            return score.run(
                self.base / "worker-clone",
                labels,
                tables,
                www=self.dist,
                board=self.board,
                site=self.site,
                seeds=self.seeds,
                folder=self.competitions,
                discards=self.discards,
            )

    def carry(self) -> tuple[list[str], bool]:
        """The draw's turn over the requests the moderation page left, as on the server: make,
        switch, reset, draw; then the scorer. Returns what service/draw.py's carry_out()
        returns."""
        labels, tables = self.base / "labels", self.base / "tables"
        for place in (labels, tables):
            place.mkdir(exist_ok=True)
        return draw.carry_out(
            self.draws,
            self.seeds,
            self.base / "worker-clone",
            labels,
            tables,
            www=self.dist,
            board=self.board,
            site=self.site,
            now=cast(Callable[[], dt.datetime], self.now),
            folder=self.competitions,
            runner=self.runner or draw.local_runner,
        )

    def draw(
        self,
        slug: str,
        after: int,
        chosen: dict[str, str] | None = None,
    ) -> sitelib.Run | None:
        """Run *after* + 1 of *slug*, drawn here as the draw on the server draws it, and the
        scorer's turn behind it. None where *after* is no longer the current run; raises
        draws.Repeated for a typed seed that a run had before."""
        labels, tables = self.base / "labels", self.base / "tables"
        for place in (labels, tables):
            place.mkdir(exist_ok=True)
        # As the draw on the server does first: this repository's challenges into the directory
        # of the challenges (§47.6).
        draw.migrate(self.competitions)
        made = draw.draw(
            slug,
            after,
            self.seeds,
            labels,
            tables,
            chosen=chosen,
            now=cast(Callable[[], dt.datetime], self.now),
            folder=self.competitions,
            runner=self.runner or draw.local_runner,
        )
        if made is not None:
            self.score()
        return made

    def moderation_page(self) -> mod.Mod:
        """The moderation page over this stack, with the desk: here the labels are at hand."""
        desk = StackDesk(self)
        tables = {slug: self.scores(slug) for slug in site_build.COMPETITIONS}
        # The runs as the scorer's tables name them: the desk's own know run 1 only.
        scored = {
            slug: self.base / "tables" / f"{slug}.json"
            for slug in site_build.COMPETITIONS
        }
        return mod.Mod(
            desk.repo,
            self.site,
            scores=tables,
            desk=desk,
            run_tables=scored,
            draws=self.draws,
            folder=self.competitions,
            tables=self.base / "tables",
        )

    def server(
        self, port: int = 0, work_after_submit: bool = True
    ) -> ThreadingHTTPServer:
        """One process in four parts: the files with the role's headers, the web process, (if
        asked) the worker right behind every accepted submission, and the moderation page."""
        stack = self

        class DevApp(App):
            def submit(
                self,
                slug: str,
                content_type: str,
                body: bytes,
                fetched: str | None = None,
            ) -> Any:
                response = super().submit(slug, content_type, body, fetched)
                if (
                    work_after_submit
                    and response is not None
                    and response.status == 200
                ):
                    stack.work()
                    stack.score()
                return response

        class Files(SimpleHTTPRequestHandler):
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                super().__init__(*args, directory=str(stack.dist), **kwargs)

            def translate_path(self, path: str) -> str:
                # What the role's web server does: the scorer's tree first, the build second.
                built = super().translate_path(path)
                if stack.board == stack.dist:
                    return built
                try:
                    rel = Path(built).relative_to(stack.dist)
                except ValueError:
                    return built
                mine = stack.board / rel
                found = (
                    (mine / "index.html").is_file()
                    if built.endswith("/")
                    else mine.is_file()
                )
                return (
                    str(mine) + ("/" if built.endswith("/") else "")
                    if found
                    else built
                )

            def end_headers(self) -> None:
                # The answers of the service and of the moderation page bring their own headers;
                # the role leaves both alone as well, or every answer would carry each of them twice.
                if not self.path.startswith("/api/") and not mod.owns(
                    self.path
                ):
                    self.send_header(
                        "Content-Security-Policy", csp_for(self.path)
                    )
                    for name, value in HEADERS.items():
                        self.send_header(name, value)
                    self.send_header("Cache-Control", "no-cache")
                super().end_headers()

        app = DevApp(
            self.store, self.site, now=self.now, folder=self.competitions
        )
        handler = mod.make_handler(
            self.moderation_page(), base=make_handler(app, base=Files)
        )
        return QuietServer(("127.0.0.1", port), handler)

    def moderate(
        self, prune: bool = False
    ) -> dict[str, tuple[list[dict], list[dict]]]:
        """Pull what the worker pushed, score it, write the tables, rebuild the pages."""
        clone = self.base / "moderation-clone"
        if not clone.is_dir():
            subprocess.run(
                [
                    "git",
                    "clone",
                    "--quiet",
                    "--branch",
                    BRANCH,
                    str(self.remote),
                    str(clone),
                ],
                check=True,
            )
        else:
            moderation.git(clone, "pull", "--quiet", "--ff-only")
        outcome = {}
        for slug in site_build.COMPETITIONS:
            rows, dropped = moderation.moderate(
                clone, slug, self.truth(slug), self.scores(slug), prune=prune
            )
            outcome[slug] = (rows, dropped)
            if prune and dropped:
                # In production this step has no channel yet (TODO.md): here the service's ledger
                # learns that what was discarded no longer counts against the limits.
                self.store.forget([row["id"] for row in dropped])
        self.rebuild()
        return outcome


def brought() -> dict:
    """Run 1 of this repository's competitions as it came with the repository, where its hidden
    labels lie on this machine: the stand starts where the server stood before its reset
    (§43.6). Without them it starts with no run, as the server after its reset."""
    sources: dict = {"training": {}, "ground_truth": {}}
    for slug in site_build.COMPETITIONS:
        contest = site_build.load_competition(slug)
        truth = contest.default_ground_truth()
        pictures = contest.COMPETITION.training
        if pictures and truth.is_file() and (contest.HERE / pictures).is_file():
            sources["training"][slug] = contest.HERE / pictures
            sources["ground_truth"][slug] = truth
    return sources


def serve(port: int) -> int:
    runs = pyodide_files.installed()
    stack = Stack(
        DEV,
        sitelib.load_site(),
        sources=brought(),
        pyodide=runs,
        own_board=True,
    )
    stack.rebuild()
    # As on the server after a delivery: the board shows what lies in the worker's clone.
    stack.score()
    server = stack.server(port)
    print(
        f"dev.py: http://127.0.0.1:{port}/geomforms1/submit/   (Ctrl-C ends it)",
        flush=True,
    )
    print(
        "dev.py: a submission is scored at once and stands on the leaderboard, as the server is meant to do",
        flush=True,
    )
    if runs:
        print(
            f"dev.py: the submit page runs code in Pyodide {pyodide_files.VERSION} (vendor/pyodide/)",
            flush=True,
        )
    else:
        print(
            "dev.py: no Pyodide in vendor/pyodide/, so the submit page has no button to run code",
            flush=True,
        )
    print(
        f"dev.py: to read and discard, moderate at http://127.0.0.1:{port}/geomforms1/mod/",
        flush=True,
    )
    print(
        "dev.py: or, in a second terminal:  uv run python tools/dev.py moderate",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def moderate(prune: bool) -> int:
    # The same pages as `serve` builds: this rebuilds the tree a running `serve` hands out.
    stack = Stack(
        DEV,
        sitelib.load_site(),
        sources=brought(),
        pyodide=pyodide_files.installed(),
        own_board=True,
    )
    arrived = subprocess.run(
        [
            "git",
            "-C",
            str(stack.remote),
            "rev-parse",
            "--verify",
            "--quiet",
            f"refs/heads/{BRANCH}",
        ],
        capture_output=True,
    )
    if arrived.returncode:
        raise SystemExit(
            "dev.py: no submission has arrived yet; start with `serve` and submit something"
        )
    for slug, (rows, dropped) in stack.moderate(prune).items():
        moderation.report(slug, rows, dropped, prune)
    print(
        f"dev.py: pages rebuilt; reload http://127.0.0.1:{PORT}/geomforms1/",
        flush=True,
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("serve").add_argument("--port", type=int, default=PORT)
    sub.add_parser("moderate").add_argument("--prune", action="store_true")
    sub.add_parser("reset")
    args = p.parse_args(argv)
    if args.command == "serve":
        return serve(args.port)
    if args.command == "moderate":
        return moderate(args.prune)
    shutil.rmtree(DEV, ignore_errors=True)
    print("dev.py: .dev/ is gone")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""The web process: one address, POST /api/<slug>/submit, answered with a page.

    uv run python -m service.web --state DIR [--port 8772]

It listens on 127.0.0.1 only; Caddy stands in front of it and serves everything else as files.
It holds no key and needs no way out (DEVELOPMENT_PLAN.md §15.5.3). It writes no access log: the
privacy text says none is kept, so not here either.
"""

from __future__ import annotations

import argparse
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import rules
import sitelib

from service.app import App
from service.store import Store

SUBMIT = re.compile(r"/api/([a-z0-9]+)/submit")
# For the watchdog on the server: is the process there? No state is read and nothing is touched.
# Caddy passes only POST on to this process, so from outside this address does not exist.
HEALTH = "/api/health"
# How many requests are answered at the same time, and how many connections may wait for a place.
# A process has at most sixteen tasks of its own (OWN_TASKS in tests/test_deploy.py) and one per
# handler, whatever the machine: 48 here, under the 64 the unit on the server allows.
AT_ONCE = 32
WAITING = 64
# How much of a body is read at most. Up to BODY_MAX it is kept; above that it is read and thrown
# away, so that the sender gets a page; above this the line is closed without reading.
DRAIN_MAX = 8_000_000

# The answer page loads the stylesheet and nothing else. Sent from here, so the page is locked
# down the same way behind Caddy and on a developer's machine.
HEADERS = {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; "
        "frame-ancestors 'none'"
    ),
}


def make_handler(
    app: App, base: type[BaseHTTPRequestHandler] = BaseHTTPRequestHandler
) -> type[Any]:
    class Handler(base):  # type: ignore[valid-type,misc]  # ty: ignore[unsupported-base]  # the base class is the caller's choice
        def version_string(self) -> str:
            # Not the library's name and version: a visitor has no use for them.
            return "compete"

        # A client that sends nothing more is let go; without this one slow upload holds a thread.
        timeout = 30

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            pass

        def plain(
            self, status: int, extra: dict[str, str] | None = None
        ) -> None:
            self.send_response(status)
            for name, value in {
                "Content-Length": "0",
                "Cache-Control": "no-store",
                **(extra or {}),
            }.items():
                self.send_header(name, value)
            self.end_headers()

        def do_POST(self) -> Any:  # noqa: N802
            # One request per connection, and its body is always read to the end (up to
            # DRAIN_MAX): what is left unread would be taken for the next request, and a sender
            # that is cut off mid-upload sees a broken line instead of the answer.
            self.close_connection = True
            found = SUBMIT.fullmatch(self.path)
            length = self.headers.get("Content-Length", "")
            if not length.isdigit():
                return self.plain(411, {"Connection": "close"})
            size = int(length)
            if size > DRAIN_MAX:
                return self.plain(413, {"Connection": "close"})
            keep = found is not None and size <= rules.BODY_MAX
            chunks, left = [], size
            while left > 0:
                chunk = self.rfile.read(min(left, 65536))
                if not chunk:
                    return self.plain(400, {"Connection": "close"})
                left -= len(chunk)
                if keep:
                    chunks.append(chunk)
            if found is None:
                return self.plain(404, {"Connection": "close"})
            try:
                if keep:
                    response = app.submit(
                        found.group(1),
                        self.headers.get("Content-Type", ""),
                        b"".join(chunks),
                        fetched=self.headers.get("Sec-Fetch-Site"),
                    )
                else:
                    response = app.too_large(found.group(1))
            except Exception as error:  # noqa: BLE001
                # The kind of error and nothing of it: a traceback quotes values, and the values
                # here are what somebody submitted. The journal keeps what is printed for months.
                print(
                    f"service.web: {type(error).__name__} while answering a submission",
                    file=sys.stderr,
                    flush=True,
                )
                return self.plain(500, {"Connection": "close"})
            if response is None:
                return self.plain(404, {"Connection": "close"})
            data = response.html.encode("utf-8")
            self.send_response(response.status)
            for name, value in {
                **HEADERS,
                "Content-Length": str(len(data)),
                "Connection": "close",
            }.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> Any:  # noqa: N802
            if base is not BaseHTTPRequestHandler and not self.path.startswith(
                "/api/"
            ):
                return super().do_GET()
            if self.path == HEALTH:
                return self.plain(204)
            return self.plain(
                405 if SUBMIT.fullmatch(self.path) else 404, {"Allow": "POST"}
            )

    return Handler


class QuietServer(ThreadingHTTPServer):
    """A server that reports an error in a handler by its kind, and that answers only so many
    requests at the same time. The library's version prints the traceback and the sender's
    address, and starts a thread for every connection without end.

    The second matters because the unit on the server has a limit on tasks, and a process that
    reaches it is not merely slow: polars, asked to read a file then, waits for a thread it
    cannot get (DEVELOPMENT_PLAN.md §24.10). So the process stays far below the limit by itself:
    at most `at_once` handlers, and whoever comes then waits in the listen queue, up to
    `request_queue_size` of them. The library's queue of 5 is too short for that; at a socket
    file a full queue is an error at once, and Caddy makes a 502 of it.
    """

    daemon_threads = True
    at_once = AT_ONCE
    request_queue_size = WAITING

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.places = threading.BoundedSemaphore(self.at_once)
        super().__init__(*args, **kwargs)

    def process_request(self, request: Any, sender: Any, /) -> None:  # ty: ignore[lost-keyword-for-regular-parameter]  # the library's keyword would name the sender's address
        """Start the handler's thread once a place is free. Waiting here means no further
        connection is accepted meanwhile; they queue in the kernel. (What the library hands
        over is passed on as it is: the sender's address is in it, and nothing here reads it.)"""
        self.places.acquire()
        try:
            super().process_request(request, sender)
        except BaseException:
            self.places.release()
            raise

    def process_request_thread(self, request: Any, sender: Any, /) -> None:  # ty: ignore[lost-keyword-for-regular-parameter]  # the library's keyword would name the sender's address
        try:
            super().process_request_thread(request, sender)
        finally:
            self.places.release()

    def handle_error(self, request: Any, sender: Any, /) -> None:  # ty: ignore[lost-keyword-for-regular-parameter]  # the library's keyword would name the sender's address
        print(
            f"service.web: {type(sys.exception()).__name__} in a request",
            file=sys.stderr,
            flush=True,
        )


def serve(app: App, host: str, port: int) -> QuietServer:
    return QuietServer((host, port), make_handler(app))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument(
        "--state",
        type=Path,
        required=True,
        help="directory for counters, ledger and queue",
    )
    p.add_argument("--port", type=int, default=8772)
    p.add_argument(
        "--competitions",
        type=Path,
        help="the competitions made on the moderation page, <slug>.json (read)",
    )
    args = p.parse_args(argv)
    app = App(Store(args.state), sitelib.load_site(), folder=args.competitions)
    server = serve(app, "127.0.0.1", args.port)
    print(
        f"service.web: 127.0.0.1:{args.port}, state in {args.state}", flush=True
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

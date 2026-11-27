#!/usr/bin/env python3
"""Fetch the pinned Pyodide distribution with torch into vendor/pyodide/, for CI and the hook.

    uv run python tools/fetch_pyodide.py

Where vendor/pyodide/ already is the pinned distribution, nothing is fetched: the hook runs this
before every push. Otherwise every file tools/pyodide_files.py names comes from its source into
a temporary directory, and only when each of them has its pinned content there does
pyodide_files.install() copy them in. The hashes, not the addresses, say what the distribution
is: a file that arrives changed stops the run, and nothing lands in vendor/.

The sources (DEVELOPMENT_PLAN.md §33.1, §38, §49.2): the core and Pyodide's own wheels from the
project's CDN, which holds the same bytes as the npm package the hashes were read from; torch
from the release of mmtftr/pyodide-pytorch whose wheel TORCH names. About DOWNLOAD_MB megabytes.
Nothing on the server imports this file, and tools/app_files.py does not name it.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path

import pyodide_files

CDN = f"https://cdn.jsdelivr.net/pyodide/v{pyodide_files.VERSION}/full/"
TORCH_RELEASE = (
    "https://github.com/mmtftr/pyodide-pytorch/releases/download/"
    "torch-2.13.0-pyodide-314.0.2-r7/"
)
# A runner's network fails now and then; a fetch is tried this often, with these pauses between.
PAUSES = (5, 20)
TIMEOUT = 120


def download(url: str) -> bytes:
    """The bytes behind *url*, tried once more after each pause of PAUSES."""
    for wait in (*PAUSES, None):
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT) as response:
                data: bytes = response.read()
                return data
        except OSError as error:  # URLError and the timeouts are OSErrors
            if wait is None:
                raise
            print(
                f"fetch_pyodide.py: {url}: {type(error).__name__}; trying again in {wait} s",
                file=sys.stderr,
            )
            time.sleep(wait)
    raise AssertionError("unreachable")


def address(name: str) -> str:
    """Where the file *name* of the distribution is fetched from."""
    base = TORCH_RELEASE if name == pyodide_files.TORCH else CDN
    return base + urllib.parse.quote(name)


def fetch(work: Path, get: Callable[[str], bytes] = download) -> list[str]:
    """Every file of the distribution from its source into *work*; what keeps *work* from being
    the pinned distribution afterwards, empty if nothing does. The wheels are named by the lock
    file, so the lock file is checked against its pin before any of them is asked for."""
    for name in pyodide_files.PINS:
        (work / name).write_bytes(get(address(name)))
    core = [
        f"{name}: not the pinned content"
        for name, pin in pyodide_files.PINS.items()
        if pyodide_files.sha256(work / name) != pin
    ]
    if core:
        return core
    wheels = [name for name, _, _ in pyodide_files.wheels(work).values()]
    for name in [*wheels, pyodide_files.TORCH]:
        (work / name).write_bytes(get(address(name)))
    return pyodide_files.problems(work)


def provide(target: Path, get: Callable[[str], bytes] = download) -> str:
    """Make *target* the pinned distribution, fetching only when it is not; says what it did.
    Raises SystemExit, with every problem, when what arrived is not what is pinned."""
    if pyodide_files.installed(target):
        return f"{target.name}/ is the pinned distribution already; nothing fetched"
    with tempfile.TemporaryDirectory() as work:
        found = fetch(Path(work), get)
        if found:
            raise SystemExit(
                "fetch_pyodide.py: what arrived is not the pinned distribution:\n  "
                + "\n  ".join(found)
            )
        names = pyodide_files.install(Path(work), target)
    size = sum((target / name).stat().st_size for name in names)
    return f"{len(names)} files, {size / 1e6:.1f} MB -> {target}"


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(
        description=(__doc__ or "").split("\n")[0]
    ).parse_args(argv)
    print(f"fetch_pyodide.py: {provide(pyodide_files.VENDOR)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

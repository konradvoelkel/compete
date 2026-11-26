#!/usr/bin/env python3
"""The Pyodide distribution the page "Develop" runs code in: which files, with which content.

    uv run python tools/pyodide_files.py --install DIR    copy the pinned files from DIR to vendor/pyodide/
    uv run python tools/pyodide_files.py --check          are they there, each with its pinned content?

Variant B of submitting (DEVELOPMENT_PLAN.md §15.2, §26): the predictions are made in the
browser, by Pyodide, from the code that is handed in. Pyodide is megabytes of somebody else's
software that would run on our page, so it is pinned like every other dependency: the files of
the core by their SHA-256 below, the packages through the lock file, which is itself one of the
pinned files and names every wheel with its hash. The build copies exactly these files and
refuses a directory in which one of them is something else.

`import torch` is the real PyTorch, built for Pyodide by somebody else: PyTorch does not publish
a WebAssembly wheel, and Pyodide does not package one (DEVELOPMENT_PLAN.md §37, §38). The wheel
is an experimental build from github.com/mmtftr/pyodide-pytorch; it is not in Pyodide's lock
file, so its hash is pinned here, like the core's. A newer build is a new pin, set by whoever
measured it in the browser.

This tool fetches nothing. DIR is a directory that already holds the distribution: the files
of the npm package pyodide (where the hashes below were read: pyodide 314.0.8, integrity
sha512-74Wq1kXO...HsoarLQ==; the same files lie on the project's CDN), the wheels of PACKAGES,
which npm does not bring and which the lock file pins, and the torch wheel of that project's
release, whose hash is the one it publishes (DEVELOPMENT_PLAN.md §33, §38).

vendor/ is git-ignored: megabytes of binaries and of other people's code do not belong into
the history.
"""

from __future__ import annotations

import argparse
import email.parser
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor" / "pyodide"

VERSION = "314.0.8"
PYTHON = "3.14.2"
LOCK = "pyodide-lock.json"
# The core: the loader and the interpreter's own script, both modules (Pyodide 314 runs in a
# module worker and refuses a classic one), the interpreter, the standard library, the lock file.
PINS = {
    "pyodide.mjs": "1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70",
    "pyodide.asm.mjs": "22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972",
    "pyodide.asm.wasm": "e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329",
    "python_stdlib.zip": "2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28",
    LOCK: "5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010",
}
# Pyodide's own packages every run loads, by their names in the lock file: numpy for the
# pictures and for a model, and what torch needs to train. torch declares eight requirements;
# a training run imports two, typing-extensions at `import torch` and sympy (with mpmath, which
# the lock file makes sympy load) at the first optimiser, because torch.optim imports
# torch._dynamo (measured in the browser, DEVELOPMENT_PLAN.md §37.4). Pyodide's networkx would
# pull matplotlib in; nothing measured needs it.
PACKAGES = ("numpy", "typing-extensions", "sympy", "mpmath")
# The real PyTorch: release torch-2.13.0-pyodide-314.0.2-r7 of mmtftr/pyodide-pytorch, built for
# Pyodide 314.0.2 and measured in 314.0.8 (it brings its own OpenBLAS). Its hash is the one the
# release publishes, and the one of the file measured on 2026-11-19.
TORCH = (
    "torch-2.13.0+pyodide314.0.2.r7-cp314-cp314-pyemscripten_2026_0_wasm32.whl"
)
TORCH_PIN = "074e99919ddc271a0e955c90dac57a0aab5569db5bcf3ae0941b75e11b8a5e69"
# The version of PyTorch a participant installs to get the same numbers at home: the wheel's
# own, without its local part.
TORCH_VERSION = "2.13.0"
# What a browser loads the first time, in decimal megabytes: the page says it before anybody
# presses the button. problems() holds the number against the files.
DOWNLOAD_MB = 48


def sha256(path: Path) -> str:
    """The SHA-256 of the file at *path*, as hex."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def wheels(directory: Path) -> dict[str, tuple[str, str, str]]:
    """Per package of PACKAGES: (file name, sha256, version), as the lock file in *directory*
    says. Requires the lock file to be the pinned one; whoever calls this has checked that."""
    lock = json.loads((directory / LOCK).read_text(encoding="utf-8"))[
        "packages"
    ]
    return {
        name: (
            lock[name]["file_name"],
            lock[name]["sha256"],
            lock[name]["version"],
        )
        for name in PACKAGES
    }


def problems(directory: Path = VENDOR) -> list[str]:
    """What keeps *directory* from being the pinned distribution; empty if nothing does."""
    found = []
    for name, wanted in PINS.items():
        path = directory / name
        if not path.is_file():
            found.append(f"{name}: missing")
        elif sha256(path) != wanted:
            found.append(f"{name}: not the pinned content")
    if found:
        return found  # without the pinned lock file nothing can be said about the wheels
    for package, (name, wanted, _) in wheels(directory).items():
        path = directory / name
        if not path.is_file():
            found.append(f"{name}: missing (package {package})")
        elif sha256(path) != wanted:
            found.append(f"{name}: not the content the lock file names")
    torch = directory / TORCH
    if not torch.is_file():
        found.append(f"{TORCH}: missing")
    elif sha256(torch) != TORCH_PIN:
        found.append(f"{TORCH}: not the pinned content")
    if not found:
        weight = round(
            sum((directory / name).stat().st_size for name in files(directory))
            / 1e6
        )
        if weight != DOWNLOAD_MB:
            found.append(
                f"DOWNLOAD_MB says {DOWNLOAD_MB}, the files weigh {weight} MB"
            )
    return found


def files(directory: Path = VENDOR) -> list[str]:
    """The names of the files that make the distribution, sorted. Requires *directory* to have
    passed problems()."""
    return sorted(
        [*PINS, TORCH, *(name for name, _, _ in wheels(directory).values())]
    )


def versions(directory: Path = VENDOR) -> dict[str, str]:
    """The version of every package of PACKAGES, as the lock file in *directory* says."""
    return {
        package: version
        for package, (_, _, version) in wheels(directory).items()
    }


def installed(directory: Path = VENDOR) -> bool:
    """Whether the pinned distribution lies in *directory*."""
    return directory.is_dir() and not problems(directory)


def install(source: Path, target: Path = VENDOR) -> list[str]:
    """Copy the pinned files from *source* to *target*, after checking each of them there.
    Nothing is copied from a directory in which one of them is wrong or missing."""
    found = problems(source)
    if found:
        raise SystemExit(
            f"pyodide_files.py: {source} is not Pyodide {VERSION} with torch as pinned:\n  "
            + "\n  ".join(found)
        )
    target.mkdir(parents=True, exist_ok=True)
    names = files(source)
    for name in names:
        shutil.copyfile(source / name, target / name)
    return names


# The licence texts of everything above, one plain text file next to the distribution, which the
# page "Über" links (DEVELOPMENT_PLAN.md §48). Built from the files themselves: each wheel brings
# its own licence files, PyTorch's about a hundred of its parts. What no wheel brings lies in
# licenses/: the MPL-2.0 of Pyodide (Debian's copy, /usr/share/common-licenses/MPL-2.0) and the
# LICENSE.txt of CPython's 3.14 series (taken from 3.14.6; the terms are those of every 3.x).
LICENSES = "LICENSES.txt"
TEXTS = ROOT / "licenses"
PYODIDE_SOURCE = "https://github.com/pyodide/pyodide"
CPYTHON_SOURCE = "https://github.com/python/cpython"
RULE = "=" * 78


def wheel_licences(path: Path) -> tuple[str, str, str, list[tuple[str, str]]]:
    """(name, version, licence as its metadata says, [(file, text)]) of one wheel, the files
    in the order of their names. A text that is not UTF-8 is shown with replacement marks."""
    with zipfile.ZipFile(path) as wheel:
        names = wheel.namelist()
        meta = next(
            n
            for n in names
            if n.count("/") == 1 and n.endswith(".dist-info/METADATA")
        )
        info = email.parser.Parser().parsestr(
            wheel.read(meta).decode("utf-8", "replace")
        )
        folder = meta.removesuffix("METADATA") + "licenses/"
        texts = [
            (
                name.removeprefix(folder),
                wheel.read(name).decode("utf-8", "replace"),
            )
            for name in sorted(names)
            if name.startswith(folder) and not name.endswith("/")
        ]
    licence = (
        info.get("License-Expression")
        or info.get("License")
        or "see the files below"
    )
    return info["Name"], info["Version"], " ".join(licence.split()), texts


def licences(directory: Path = VENDOR) -> str:
    """The text of LICENSES: what the distribution in *directory* is made of, and every licence
    text that comes with it. Requires *directory* to have passed problems()."""

    def part(title: str, lines: list[str], texts: list[tuple[str, str]]) -> str:
        body = [RULE, title, RULE, *lines, ""]
        for name, text in texts:
            body += [f"---- {name} ----", "", text.rstrip("\n"), ""]
        return "\n".join(body)

    core = [name for name in PINS if name != LOCK]
    parts = [
        "\n".join(
            [
                'Licences of the software that the page "Develop" loads into the browser',
                f"(the files under /pyodide/: Pyodide {VERSION} with Python {PYTHON}, its packages,",
                f"and PyTorch {TORCH_VERSION}). Each part is free software under its own licence;",
                "this file gives every licence text that the files bring, in full.",
                "",
            ]
        ),
        part(
            f"Pyodide {VERSION}",
            [
                "Licence: MPL-2.0",
                f"Files: {', '.join(sorted(core))}",
                f"Source code: {PYODIDE_SOURCE} (tag {VERSION})",
                "The WebAssembly module also holds the runtime of Emscripten and the C libraries",
                "that CPython needs; their licences are named in Pyodide's source code.",
            ],
            [("MPL-2.0", (TEXTS / "MPL-2.0.txt").read_text(encoding="utf-8"))],
        ),
        part(
            f"CPython {PYTHON}",
            [
                "Licence: PSF-2.0",
                "Files: python_stdlib.zip and the interpreter in pyodide.asm.wasm",
                f"Source code: {CPYTHON_SOURCE} (tag v{PYTHON})",
            ],
            [
                (
                    "LICENSE",
                    (TEXTS / "CPython-3.14-LICENSE.txt").read_text(
                        encoding="utf-8"
                    ),
                )
            ],
        ),
    ]
    wheel_names = [name for name, _, _ in wheels(directory).values()]
    for name in [*sorted(wheel_names), TORCH]:
        package, version, licence, texts = wheel_licences(directory / name)
        lines = [f"Licence: {licence}", f"File: {name}"]
        if name == TORCH:
            lines.append(
                "Built for Pyodide by github.com/mmtftr/pyodide-pytorch; PyTorch's source code: "
                "https://github.com/pytorch/pytorch"
            )
        parts.append(part(f"{package} {version}", lines, texts))
    return "\n".join(parts).rstrip("\n") + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--install",
        type=Path,
        metavar="DIR",
        help="copy the pinned files from DIR to vendor/pyodide/",
    )
    group.add_argument(
        "--check",
        action="store_true",
        help="say whether vendor/pyodide/ is the pinned distribution",
    )
    args = p.parse_args(argv)
    if args.install:
        names = install(args.install)
        size = sum((VENDOR / name).stat().st_size for name in names)
        print(
            f"pyodide_files.py: {len(names)} files, {size / 1e6:.1f} MB -> {VENDOR.relative_to(ROOT)}"
        )
        return 0
    found = problems()
    for line in found:
        print(f"pyodide_files.py: {line}", file=sys.stderr)
    if not found:
        print(
            f"pyodide_files.py: Pyodide {VERSION} with {', '.join(PACKAGES)} and torch "
            f"{TORCH_VERSION} lies in {VENDOR.relative_to(ROOT)}"
        )
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())

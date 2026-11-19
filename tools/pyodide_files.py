#!/usr/bin/env python3
"""The Pyodide distribution the page "Develop" runs code in: which files, with which content.

    uv run python tools/pyodide_files.py --install DIR    copy the pinned files from DIR to vendor/pyodide/
    uv run python tools/pyodide_files.py --shim REPO      pack torch over tinygrad from a futurecoder checkout
    uv run python tools/pyodide_files.py --check          are they there, each with its pinned content?

Variant B of submitting (DEVELOPMENT_PLAN.md §15.2, §26): the predictions are made in the
browser, by Pyodide, from the code that is handed in. Pyodide is megabytes of somebody else's
software that would run on our page, so it is pinned like every other dependency: the files of
the core by their SHA-256 below, the packages through the lock file, which is itself one of the
pinned files and names every wheel with its hash. The build copies exactly these files and
refuses a directory in which one of them is something else.

This tool fetches nothing. DIR is a directory that already holds the distribution: the files
of the npm package pyodide (where the hashes below were read: pyodide 314.0.8, integrity
sha512-74Wq1kXO...HsoarLQ==; the same files lie on the project's CDN), plus the wheels of
PACKAGES, which npm does not bring and which the lock file pins (DEVELOPMENT_PLAN.md §33).

`import torch` is not Pyodide's: PyTorch does not exist for it. What a model imports under that
name is the owner's shim over tinygrad from the futurecoder repository (eidl/shim/torch, a
teaching subset), with tinygrad itself and the one patch it needs in Pyodide (DEVELOPMENT_PLAN.md
§27). --shim packs the three into one archive, always the same bytes for the same files, and
keeps it only if it is the archive pinned below. A changed shim or another tinygrad is a new
pin, set by whoever looked at the difference.

vendor/ is git-ignored: megabytes of binaries and of other people's code do not belong into
the history.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import shutil
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor" / "pyodide"

VERSION = "314.0.8"
PYTHON = "3.14.2"
LOCK = "pyodide-lock.json"
# The core: the loader, the interpreter, the standard library, and the lock file.
PINS = {
    # The loader and the interpreter's own script, both as modules: Pyodide 314 runs in a
    # module worker and refuses a classic one, so the classic loader (pyodide.js) is not shipped.
    "pyodide.mjs": "1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70",
    "pyodide.asm.mjs": "22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972",
    "pyodide.asm.wasm": "e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329",
    "python_stdlib.zip": "2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28",
    LOCK: "5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010",
}
# Pyodide's own packages every run loads: numpy, for the pictures and for a model. sqlite3,
# which tinygrad imports for its cache, was a package of its own until 0.26 and is part of the
# standard library here.
PACKAGES = ("numpy",)
# torch for a model: the shim, tinygrad and the patch in one archive (see the docstring). The
# worker unpacks it next to the code; the names in it are the modules.
SHIM = "torch-shim.tar"
# Packed on 2026-11-18 from futurecoder (shim as of c1ddee5): torch 0.0.1+tinygrad-shim (11 files), the
# patch, and tinygrad 0.14.0 as installed there from PyPI (120 files after TINYGRAD_SKIP).
SHIM_PIN = "43e80f3adc92a00e0180f9fa4299bbfdaf9786b0156945ed579157d957d0561d"
TINYGRAD = "0.14.0"
# What of tinygrad is left out, as futurecoder leaves it out: nothing a run in Pyodide loads.
TINYGRAD_SKIP = (
    "tinygrad/runtime/autogen",
    "tinygrad/viz",
    "tinygrad/renderer/amd",
    "tinygrad/nn/onnx.py",
)
# Where the three lie in a checkout of futurecoder.
SHIM_SOURCES = {
    "tinygrad": ".venv/lib/python3.12/site-packages/tinygrad",
    "torch": "eidl/shim/torch",
}
SHIM_PATCH = "eidl/tinygrad_pyodide_patch.py"
# What a browser loads the first time, in decimal megabytes: the page says it before anybody
# presses the button. problems() holds the number against the files.
DOWNLOAD_MB = 18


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
    shim = directory / SHIM
    if not shim.is_file():
        found.append(f"{SHIM}: missing (pack it with --shim)")
    elif sha256(shim) != SHIM_PIN:
        found.append(f"{SHIM}: not the pinned content")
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
        [*PINS, SHIM, *(name for name, _, _ in wheels(directory).values())]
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
    """Copy Pyodide's pinned files from *source* to *target*, after checking each of them there.
    Nothing is copied from a directory in which one of them is wrong or missing. The shim is not
    Pyodide's and comes with pack_shim()."""
    found = [line for line in problems(source) if not line.startswith(SHIM)]
    if found:
        raise SystemExit(
            f"pyodide_files.py: {source} is not Pyodide {VERSION} as pinned:\n  "
            + "\n  ".join(found)
        )
    target.mkdir(parents=True, exist_ok=True)
    names = [name for name in files(source) if name != SHIM]
    for name in names:
        shutil.copyfile(source / name, target / name)
    return names


def shim_archive(repo: Path) -> bytes:
    """torch over tinygrad from the futurecoder checkout *repo*, as one tar: tinygrad without
    TINYGRAD_SKIP, the shim as the package `torch`, and the patch. The same files give the same
    bytes: sorted names, no time, no owner."""
    members: dict[str, Path] = {}
    for package, where in SHIM_SOURCES.items():
        root = repo / where
        if not root.is_dir():
            raise SystemExit(f"pyodide_files.py: {root} is missing")
        for path in root.rglob("*"):
            name = f"{package}/{path.relative_to(root).as_posix()}"
            if (
                path.is_file()
                and "__pycache__" not in name
                and not name.startswith(TINYGRAD_SKIP)
            ):
                members[name] = path
    patch = repo / SHIM_PATCH
    if not patch.is_file():
        raise SystemExit(f"pyodide_files.py: {patch} is missing")
    members[patch.name] = patch
    packed = io.BytesIO()
    with tarfile.open(
        fileobj=packed, mode="w", format=tarfile.USTAR_FORMAT
    ) as tar:
        for name in sorted(members):
            content = members[name].read_bytes()
            entry = tarfile.TarInfo(name)
            entry.size, entry.mode = len(content), 0o644
            tar.addfile(entry, io.BytesIO(content))
    return packed.getvalue()


def pack_shim(repo: Path, target: Path = VENDOR) -> Path:
    """Pack the shim from *repo* into *target*, if what comes out is the pinned archive. A
    different one is not written: its hash is said, for whoever decides to pin it."""
    packed = shim_archive(repo)
    found = hashlib.sha256(packed).hexdigest()
    if found != SHIM_PIN:
        raise SystemExit(
            f"pyodide_files.py: the shim in {repo} is not the pinned one.\n"
            f"  pinned: {SHIM_PIN}\n  found:  {found}\n"
            "Nothing was written. If the difference is wanted, SHIM_PIN is the place to say so."
        )
    target.mkdir(parents=True, exist_ok=True)
    (target / SHIM).write_bytes(packed)
    return target / SHIM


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
        "--shim",
        type=Path,
        metavar="REPO",
        help="pack torch over tinygrad from a futurecoder checkout",
    )
    group.add_argument(
        "--check",
        action="store_true",
        help="say whether vendor/pyodide/ is the pinned distribution",
    )
    args = p.parse_args(argv)
    if args.shim:
        written = pack_shim(args.shim)
        print(
            f"pyodide_files.py: {written.stat().st_size / 1e6:.1f} MB -> {written.relative_to(ROOT)}"
        )
        return 0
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
        with_what = f"{', '.join(PACKAGES)} and torch over tinygrad {TINYGRAD}"
        print(
            f"pyodide_files.py: Pyodide {VERSION} with {with_what} lies in {VENDOR.relative_to(ROOT)}"
        )
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())

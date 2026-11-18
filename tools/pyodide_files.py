#!/usr/bin/env python3
"""The Pyodide distribution the submit page runs code in: which files, with which content.

    uv run python tools/pyodide_files.py --install DIR    copy the pinned files from DIR to vendor/pyodide/
    uv run python tools/pyodide_files.py --check          are they there, each with its pinned content?

Variant B of submitting (DEVELOPMENT_PLAN.md §15.2, §26): the predictions are made in the
browser, by Pyodide, from the code that is handed in. Pyodide is 25 MB of somebody else's
software that would run on our page, so it is pinned like every other dependency: the files of
the core by their SHA-256 below, the packages through the lock file, which is itself one of the
pinned files and names every wheel with its hash. The build copies exactly these files and
refuses a directory in which one of them is something else.

This tool fetches nothing. DIR is a directory that already holds the distribution, for example
node_modules/pyodide of an `npm ci` with a lock file (which is where the hashes below were
read: the npm package pyodide 0.26.4, integrity sha512-z2CHsjVl...8fnoqrVrFg==), plus the
wheels of PACKAGES, which npm does not bring and which the lock file pins.

vendor/ is git-ignored: 25 MB of binaries do not belong into the history.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor" / "pyodide"

VERSION = "0.26.4"
PYTHON = "3.12.1"
LOCK = "pyodide-lock.json"
# The core: the loader, the interpreter, the standard library, and the lock file.
PINS = {
    "pyodide.js": "c0069107621d5b942a659e737a12e774cc0451feaa2256f475d72e071d844ec7",
    "pyodide.asm.js": "919560652ed3dad3707cb3a394785da1e046fb13dc0defa162058ff230cb7eed",
    "pyodide.asm.wasm": "b7e66a19427a55010ac3367c1b6c64b893f9826f783412945fdf0c3337f3bc94",
    "python_stdlib.zip": "72894522b791858b9d613ac786b951d8b5094035dcf376313ea24a466810f336",
    LOCK: "cd50b49de944c579045e122fe8628b31f9ce446379f032f36c05e273d38766e0",
}
# What a submission may import beyond the standard library. Each is a wheel of megabytes that
# every visitor of the run loads; torch and tensorflow do not exist for Pyodide at all (§10).
PACKAGES = ("numpy",)
# What a browser loads the first time, in decimal megabytes: the page says it before anybody
# presses the button. problems() holds the number against the files.
DOWNLOAD_MB = 26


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
    lock = json.loads((directory / LOCK).read_text(encoding="utf-8"))["packages"]
    return {name: (lock[name]["file_name"], lock[name]["sha256"], lock[name]["version"]) for name in PACKAGES}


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
    if not found:
        weight = round(sum((directory / name).stat().st_size for name in files(directory)) / 1e6)
        if weight != DOWNLOAD_MB:
            found.append(f"DOWNLOAD_MB says {DOWNLOAD_MB}, the files weigh {weight} MB")
    return found


def files(directory: Path = VENDOR) -> list[str]:
    """The names of the files that make the distribution, sorted. Requires *directory* to have
    passed problems()."""
    return sorted([*PINS, *(name for name, _, _ in wheels(directory).values())])


def versions(directory: Path = VENDOR) -> dict[str, str]:
    """The version of every package of PACKAGES, as the lock file in *directory* says."""
    return {package: version for package, (_, _, version) in wheels(directory).items()}


def installed(directory: Path = VENDOR) -> bool:
    """Whether the pinned distribution lies in *directory*."""
    return directory.is_dir() and not problems(directory)


def install(source: Path, target: Path = VENDOR) -> list[str]:
    """Copy the pinned files from *source* to *target*, after checking each of them there.
    Nothing is copied from a directory in which one of them is wrong or missing."""
    found = problems(source)
    if found:
        raise SystemExit(f"pyodide_files.py: {source} is not Pyodide {VERSION} as pinned:\n  " + "\n  ".join(found))
    target.mkdir(parents=True, exist_ok=True)
    names = files(source)
    for name in names:
        shutil.copyfile(source / name, target / name)
    return names


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--install", type=Path, metavar="DIR", help="copy the pinned files from DIR to vendor/pyodide/")
    group.add_argument("--check", action="store_true", help="say whether vendor/pyodide/ is the pinned distribution")
    args = p.parse_args(argv)
    if args.install:
        names = install(args.install)
        size = sum((VENDOR / name).stat().st_size for name in names)
        print(f"pyodide_files.py: {len(names)} files, {size / 1e6:.1f} MB -> {VENDOR.relative_to(ROOT)}")
        return 0
    found = problems()
    for line in found:
        print(f"pyodide_files.py: {line}", file=sys.stderr)
    if not found:
        print(f"pyodide_files.py: Pyodide {VERSION} with {', '.join(PACKAGES)} lies in {VENDOR.relative_to(ROOT)}")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())

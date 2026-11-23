"""Shared fixtures. No test needs the real, git-ignored ground truth: each one builds its own
labels for the test cases of the competition's contract, so the suite runs on a fresh clone."""

from __future__ import annotations

import hashlib
import json
import random
import re
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import polars as pl
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))  # the package service/

import build as build_module  # noqa: E402
import pyodide_files  # noqa: E402
from contest import Contest  # noqa: E402
from sitelib import Site  # noqa: E402

import kinds  # noqa: E402

SAMPLE = ROOT / "geomforms1" / "data" / "sample_submission.csv"
EXAMPLES = ROOT / "geomforms1" / "examples"
GUESS = EXAMPLES / "guess.py"
ZEROS = EXAMPLES / "zeros.py"
NULLEN = EXAMPLES / "nullen.py"
RUNNER = ROOT / "web" / "runner.js"
HARNESS = ROOT / "web" / "harness.py"

# The two competitions of §43.7, as the moderation page makes them: the beginners' shapes and
# the area of a triangle. Not public, no run; a test that needs one draws or builds it.
BEGINNERS: dict[str, Any] = {
    "slug": "formen1",
    "kind": "formen",
    "params": {
        "formen": ["dreieck", "quadrat", "kreis"],
        "stoerkreise": False,
        "kontrast": False,
    },
    "title": {
        "de": "Dreiecke, Quadrate, Kreise",
        "en": "Triangles, squares, circles",
    },
}
AREA: dict[str, Any] = {
    "slug": "flaeche1",
    "kind": "flaeche",
    "params": {"stoerkreise": True, "kontrast": True},
    "title": {"de": "Flächeninhalt", "en": "Area"},
}


def made(definition: dict) -> Contest:
    """A competition as the moderation page makes it from *definition*."""
    return kinds.make(kinds.checked(definition))


# Tests that run a model in real Pyodide, under Node. CI has no distribution (it is megabytes and
# git-ignored), so they are skipped there, and a skip reads like a pass: TODO.md says so.
IN_PYODIDE = pytest.mark.skipif(
    shutil.which("node") is None or not pyodide_files.installed(),
    reason="needs Node and the pinned Pyodide in vendor/pyodide/ (tools/pyodide_files.py --install DIR)",
)


@pytest.fixture(scope="session")
def ev() -> Contest:
    """geomforms1 as its competition object (CONTEST in geomforms1/evaluate.py), with every name
    that file had as a module (tools/contest.py)."""
    return build_module.load_competition("geomforms1")


@pytest.fixture(scope="session")
def ids(ev: ModuleType) -> list[int]:
    """The indices of the test cases: 0 to rows - 1, as the contract counts them."""
    return list(range(ev.CONTRACT.rows))


@pytest.fixture(scope="session")
def labels(ids: list[int]) -> dict[int, int]:
    """The tests' own truth: a class for every index."""
    rng = random.Random(7)
    return {i: rng.randrange(2) for i in ids}


def write_csv(path: Path, rows: Any, header: str = "index,class") -> Path:
    path.write_text(
        header + "\n" + "".join(f"{i},{value}\n" for i, value in rows),
        encoding="utf-8",
    )
    return path


@pytest.fixture
def truth_file(tmp_path: Path, labels: dict[int, int]) -> Path:
    return write_csv(tmp_path / "ground_truth.csv", labels.items())


@pytest.fixture(scope="session")
def small_data(
    tmp_path_factory: pytest.TempPathFactory, ids: list[int]
) -> Path:
    """A stand-in for the published file of pictures. The real one weighs megabytes and every
    build copies it; this one has the same arrays, one test picture for each id, and no content."""
    path = tmp_path_factory.mktemp("pictures") / "geomforms1.npz"
    np.savez_compressed(
        path,
        x_train=np.zeros((6, 32, 32), np.uint8),
        y_train=np.array([0, 1, 0, 1, 0, 1], np.uint8),
        x_test=np.zeros((len(ids), 32, 32), np.uint8),
    )
    return path


@pytest.fixture
def staging_site() -> Site:
    """A preview with the submit form switched on: the whole site, as it will be."""
    return Site(
        "https://compete.example",
        "mail [at] compete [punkt] example",
        ("Musterstr. 1", "12345 Ort"),
        True,
        submit=True,
    )


@pytest.fixture
def public_site(staging_site: Site) -> Site:
    return replace(staging_site, staging=False)


def first(pattern: str, text: str) -> str:
    """What the pattern's first group matched at its first place in *text*. A page without such
    a place fails the test here, with the pattern in the message, and not later as a None."""
    found = re.search(pattern, text)
    assert found is not None, pattern
    return found.group(1)


def form(
    fields: dict[str, str],
    files: list[tuple[str, str, bytes]],
    boundary: str = "----testboundary7MA4YWxk",
) -> tuple[str, bytes]:
    """A multipart/form-data body the way a browser writes it: (Content-Type, body)."""
    out = []
    for name, value in fields.items():
        out.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'.encode()
            + value.encode("utf-8")
        )
    for name, filename, data in files:
        head = f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
        out.append(
            head.encode("utf-8")
            + b"Content-Type: application/octet-stream\r\n\r\n"
            + data
        )
    return f"multipart/form-data; boundary={boundary}", b"\r\n".join(
        out
    ) + f"\r\n--{boundary}--\r\n".encode()


def csv_bytes(rows: Any, header: str = "index,class") -> bytes:
    return (
        header + "\n" + "".join(f"{i},{value}\n" for i, value in rows)
    ).encode("utf-8")


def turned(labels: dict[int, int], seen: int = 0, hidden: int = 0) -> bytes:
    """The truth as a submission, with *seen* labels turned over in the half of the test set
    the leaderboard shows and *hidden* ones in the other half (shown_half() in evaluate.py)."""
    shown = build_module.load_competition("geomforms1").shown_half(
        pl.Series(list(labels.values()))
    )
    in_sight = [
        i for i, mask in zip(labels, shown.to_list(), strict=True) if mask
    ]
    out_of_sight = [
        i for i, mask in zip(labels, shown.to_list(), strict=True) if not mask
    ]
    flipped = {*in_sight[:seen], *out_of_sight[:hidden]}
    return csv_bytes(
        (i, 1 - x if i in flipped else x) for i, x in labels.items()
    )


def guess_source(seed: int) -> bytes:
    """geomforms1/examples/guess.py with another seed: the one line a participant would change."""
    text = GUESS.read_text(encoding="utf-8")
    assert text.count("\nSEED = 1\n") == 1
    return text.replace("\nSEED = 1\n", f"\nSEED = {seed}\n").encode("utf-8")


def guessed(seed: int, rows: int) -> bytes:
    """The file the guess model makes for *seed*, drawn here: the same generator, the same
    stream in every Python, the lines the harness writes."""
    rng = random.Random(seed)
    return csv_bytes((index, rng.randrange(2)) for index in range(rows))


def run_model(
    source: bytes, work: Path, pictures: Path, header: str = "index,class"
) -> subprocess.CompletedProcess[str]:
    """Train and predict with the model *source* in Pyodide under Node, through web/runner.js
    and web/harness.py as the worker of the page "Develop" does, on *pictures*. The file it
    made lies in *work* as submission.csv; how the run ended says the last line of stderr."""
    work.mkdir(parents=True, exist_ok=True)
    model = work / "model.py"
    model.write_bytes(source)
    vendor = pyodide_files.VENDOR
    command = [
        "node",
        str(RUNNER),
        "--pyodide",
        str(vendor),
        "--harness",
        str(HARNESS),
    ]
    command += [
        "--torch",
        str(vendor / pyodide_files.TORCH),
        "--data",
        str(pictures),
        "--header",
        header,
    ]
    for package in pyodide_files.PACKAGES:
        command += ["--package", package]
    return subprocess.run(
        [*command, "--out", str(work), str(model)],
        capture_output=True,
        text=True,
        timeout=300,
    )


def ended(done: subprocess.CompletedProcess[str]) -> dict:
    """How a run of run_model() ended, as the runner's last line says it."""
    last = done.stderr.splitlines()[-1]
    assert last.startswith("runner: {"), done.stderr
    return json.loads(last.removeprefix("runner: "))


def fake_distribution(directory: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A few bytes under the names of the distribution's files in *directory*, and the pins
    turned to name exactly them: what tools/pyodide_files.py does with a distribution, without
    its megabytes."""
    directory.mkdir(parents=True)
    packages = {
        name: (f"{name}-0.bin", f"not {name}".encode())
        for name in pyodide_files.PACKAGES
    }
    lock = {
        "packages": {
            name: {
                "file_name": file,
                "sha256": hashlib.sha256(data).hexdigest(),
                "version": "0",
            }
            for name, (file, data) in packages.items()
        }
    }
    contents = {name: name.encode() for name in pyodide_files.PINS}
    contents[pyodide_files.LOCK] = json.dumps(lock).encode()
    contents[pyodide_files.TORCH] = b"not a wheel"
    contents.update(dict(packages.values()))
    for name, data in contents.items():
        (directory / name).write_bytes(data)
    pins = {
        name: hashlib.sha256(contents[name]).hexdigest()
        for name in pyodide_files.PINS
    }
    monkeypatch.setattr(pyodide_files, "PINS", pins)
    monkeypatch.setattr(
        pyodide_files,
        "TORCH_PIN",
        hashlib.sha256(contents[pyodide_files.TORCH]).hexdigest(),
    )
    monkeypatch.setattr(pyodide_files, "DOWNLOAD_MB", 0)
    return directory

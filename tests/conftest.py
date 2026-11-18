"""Shared fixtures. No test needs the real, git-ignored ground truth: each one builds its own
labels for the test cases of the competition's contract, so the suite runs on a fresh clone."""

from __future__ import annotations

import random
import re
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))  # the package service/

import build as build_module  # noqa: E402
from sitelib import Site  # noqa: E402

SAMPLE = ROOT / "geomforms1" / "data" / "sample_submission.csv"


@pytest.fixture(scope="session")
def ev():
    """geomforms1/evaluate.py as a module."""
    return build_module.load_competition("geomforms1")


@pytest.fixture(scope="session")
def ids(ev) -> list[int]:
    """The indices of the test cases: 0 to rows - 1, as the contract counts them."""
    return list(range(ev.CONTRACT.rows))


@pytest.fixture(scope="session")
def labels(ids) -> dict[int, int]:
    """The tests' own truth: a class for every index."""
    rng = random.Random(7)
    return {i: rng.randrange(2) for i in ids}


def write_csv(path: Path, rows, header: str = "index,class") -> Path:
    path.write_text(header + "\n" + "".join(f"{i},{value}\n" for i, value in rows), encoding="utf-8")
    return path


@pytest.fixture
def truth_file(tmp_path, labels) -> Path:
    return write_csv(tmp_path / "ground_truth.csv", labels.items())


@pytest.fixture(scope="session")
def small_data(tmp_path_factory, ids) -> Path:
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
        "https://compete.example", "mail [at] compete [punkt] example", ("Musterstr. 1", "12345 Ort"), True, submit=True
    )


@pytest.fixture
def public_site(staging_site) -> Site:
    return replace(staging_site, staging=False)


def first(pattern: str, text: str) -> str:
    """What the pattern's first group matched at its first place in *text*. A page without such
    a place fails the test here, with the pattern in the message, and not later as a None."""
    found = re.search(pattern, text)
    assert found is not None, pattern
    return found.group(1)


def form(
    fields: dict[str, str], files: list[tuple[str, str, bytes]], boundary: str = "----testboundary7MA4YWxk"
) -> tuple[str, bytes]:
    """A multipart/form-data body the way a browser writes it: (Content-Type, body)."""
    out = []
    for name, value in fields.items():
        out.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'.encode() + value.encode("utf-8")
        )
    for name, filename, data in files:
        head = f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
        out.append(head.encode("utf-8") + b"Content-Type: application/octet-stream\r\n\r\n" + data)
    return f"multipart/form-data; boundary={boundary}", b"\r\n".join(out) + f"\r\n--{boundary}--\r\n".encode()


def csv_bytes(rows, header: str = "index,class") -> bytes:
    return (header + "\n" + "".join(f"{i},{value}\n" for i, value in rows)).encode("utf-8")

"""Shared fixtures. No test needs the real, git-ignored ground truth: each one builds its own
labels over the ids of the tracked sample submission, so the suite runs on a fresh clone."""

from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import build as build_module  # noqa: E402
from sitelib import Site  # noqa: E402

SAMPLE = ROOT / "geomforms1" / "data" / "sample_submission.csv"


@pytest.fixture(scope="session")
def ev():
    """geomforms1/evaluate.py as a module."""
    return build_module.load_competition("geomforms1")


@pytest.fixture(scope="session")
def ids() -> list[str]:
    with SAMPLE.open(newline="", encoding="utf-8") as f:
        return [row["id"] for row in csv.DictReader(f)]


@pytest.fixture(scope="session")
def labels(ids) -> dict[str, str]:
    rng = random.Random(7)
    return {i: rng.choice(["triangle", "square"]) for i in ids}


def write_csv(path: Path, rows, header: str = "id,label") -> Path:
    path.write_text(header + "\n" + "".join(f"{i},{label}\n" for i, label in rows), encoding="utf-8")
    return path


@pytest.fixture
def truth_file(tmp_path, labels) -> Path:
    return write_csv(tmp_path / "ground_truth.csv", labels.items())


@pytest.fixture
def staging_site() -> Site:
    return Site("https://compete.example", "mail [at] compete [punkt] example", ("Musterstr. 1", "12345 Ort"), True)


@pytest.fixture
def public_site(staging_site) -> Site:
    return Site(staging_site.origin, staging_site.kontakt, staging_site.anschrift, False)

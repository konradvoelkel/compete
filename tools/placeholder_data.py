#!/usr/bin/env python3
"""Create placeholder data for geomforms1 (200 ids, 0–199) until the real test set exists.

    uv run python tools/placeholder_data.py

Writes geomforms1/data/ground_truth.csv (random labels, git-ignored) and
geomforms1/data/sample_submission.csv (all "triangle", public).

It never overwrites: the real ground truth is git-ignored, so a clobbered file would be gone.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "geomforms1" / "data"
SEED = 20261117
N = 200


def main() -> int:
    truth, sample = DATA / "ground_truth.csv", DATA / "sample_submission.csv"
    existing = [p for p in (truth, sample) if p.exists()]
    if existing:
        names = ", ".join(p.name for p in existing)
        print(f"placeholder_data.py: {names} already there, nothing written", file=sys.stderr)
        return 1
    DATA.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    ids = np.arange(N)
    pd.DataFrame({"id": ids, "label": rng.choice(["triangle", "square"], N)}).to_csv(truth, index=False)
    pd.DataFrame({"id": ids, "label": "triangle"}).to_csv(sample, index=False)
    print(f"placeholder_data.py: wrote {truth.name} and {sample.name} ({N} ids, seed {SEED})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

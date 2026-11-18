#!/usr/bin/env python3
"""Write placeholder labels for a checkout that has none: a fresh clone, a worktree.

    uv run python tools/placeholder_data.py

The hidden labels are git-ignored, so a checkout other than the owner's has none, and without them
neither the site builds nor the tools run. This writes random labels for the ids of the tracked
sample submission into geomforms1/data/ground_truth.csv. Every score computed with them is
meaningless.

It never overwrites: the real labels are git-ignored too, so a clobbered file would be gone.
"""

from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "geomforms1" / "data"
SEED = 20261117


def main(data: Path = DATA) -> int:
    truth, sample = data / "ground_truth.csv", data / "sample_submission.csv"
    if truth.exists():
        print(f"placeholder_data.py: {truth.name} is there already, nothing written", file=sys.stderr)
        return 1
    if not sample.is_file():
        print(f"placeholder_data.py: {sample} is missing; it names the ids", file=sys.stderr)
        return 1
    with sample.open(newline="", encoding="utf-8") as f:
        ids = [row["id"] for row in csv.DictReader(f)]
    rng = random.Random(SEED)
    with truth.open("x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["id", "label"])
        writer.writerows((i, rng.choice(["triangle", "square"])) for i in ids)
    print(f"placeholder_data.py: wrote {truth.name} with random labels for {len(ids)} ids (seed {SEED})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

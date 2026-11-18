#!/usr/bin/env python3
"""Write placeholder labels for a checkout that has none: a fresh clone, a worktree.

    uv run python tools/placeholder_data.py

The hidden labels are git-ignored, so a checkout other than the owner's has none, and without them
neither the site builds nor the tools run. This writes random classes, one for each test case of
the competition's contract, into geomforms1/data/ground_truth.csv. Every score computed with
them is meaningless.

It never overwrites: the real labels are git-ignored too, so a clobbered file would be gone.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build import load_competition  # noqa: E402

SLUG = "geomforms1"
DATA = Path(__file__).resolve().parent.parent / SLUG / "data"
SEED = 20261117


def main(data: Path = DATA) -> int:
    truth = data / "ground_truth.csv"
    if truth.exists():
        print(
            f"placeholder_data.py: {truth.name} is there already, nothing written",
            file=sys.stderr,
        )
        return 1
    contract = load_competition(SLUG).CONTRACT
    rng = random.Random(SEED)
    content = contract.write(
        rng.randrange(contract.classes) for _ in range(contract.rows)
    )
    with truth.open("xb") as out:
        out.write(content)
    print(
        f"placeholder_data.py: wrote {truth.name} with random classes for {contract.rows} test cases (seed {SEED})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""The *geomforms1* competition from the command line: score a directory of submissions and write
its pages, for run 1, the set that came with the repository.

Usage
-----
    python geomforms1/evaluate.py [--ground-truth PATH] [--submissions DIR] [--out DIR]

Since §47.6 geomforms1 is a challenge like every other: its entry.json names the template
vorlagen/geomforms1 (generator, example, texts) and holds the facts of its data; tools/challenge.py
makes the competition object of it (CONTEST below), and every name of that object
(COMPETITION, load_ground_truth(), board_files(), ...) is reachable as a name of this module, as
before. On the server the draw keeps the entry in the directory of the challenges, where the
moderation page changes it.

The hidden labels are git-ignored and never part of the built site.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))

import challenge  # noqa: E402
from sitelib import ROOT, load_site  # noqa: E402

CONTEST = challenge.make(challenge.repo_entry(HERE), HERE)
COMPETITION = CONTEST.COMPETITION
CONTRACT = COMPETITION.contract


def __getattr__(name: str) -> Any:
    """Every name of the competition object as a name of this module: load_ground_truth(),
    board_files(), ... (PEP 562)."""
    return getattr(CONTEST, name)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    p.add_argument(
        "--ground-truth", type=Path, default=CONTEST.default_ground_truth()
    )
    p.add_argument("--submissions", type=Path, default=HERE / "submissions")
    p.add_argument(
        "--training",
        type=Path,
        default=HERE / "data" / "geomforms1.npz",
        help="the pictures of run 1 (the set that came with the repository)",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=ROOT / "dist" / COMPETITION.slug,
        help="output directory",
    )
    args = p.parse_args(argv)

    results, _ = CONTEST.build(
        args.out,
        load_site(),
        args.ground_truth,
        args.submissions,
        training=args.training,
    )
    CONTEST.report(results)
    print(f"[evaluate] -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

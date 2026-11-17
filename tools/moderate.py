#!/usr/bin/env python3
"""Score what has been submitted, and write the table the leaderboard is built from.

    uv run python tools/moderate.py --repo DIR [--prune] [--no-pull] [--table FILE]

This is the one place where a submission meets the hidden labels, and it runs on the owner's
machine (DEVELOPMENT_PLAN.md §5, §15.6.1). *DIR* is a clone of the submissions repository on its
`submissions` branch. Each directory `<slug>/submissions/<team key>/<id>/` is one submission.

Without --prune nothing is changed in the repository; the run only says what the rule would
discard. With --prune the rule of §4.9 is applied -- a team keeps its four best and its newest --
as one commit that deletes the rest, and that commit is pushed.

The table goes to `<slug>/data/scores.json` in this repository. Build and deploy afterwards:

    uv run python tools/build.py
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import rules  # noqa: E402
from build import COMPETITIONS, load_competition  # noqa: E402


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def read_submissions(repo: Path, slug: str) -> list[tuple[dict, Path]]:
    """(record, directory) of every submission in the clone's working tree, oldest first."""
    found = []
    for meta_file in sorted((repo / slug / "submissions").glob("*/*/meta.json")):
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        directory = meta_file.parent
        if (meta["key"], meta["id"]) != (directory.parent.name, directory.name) or meta["competition"] != slug:
            raise SystemExit(f"moderate.py: {meta_file} does not describe the directory it lies in")
        found.append((meta, directory))
    return sorted(found, key=lambda pair: (pair[0]["received"], pair[0]["id"]))


def score(repo: Path, slug: str, truth) -> list[dict]:
    """One row of the table per submission (§15.6): who, which commit, when, the two scores,
    valid or why not, and its size."""
    module = load_competition(slug)
    rows = []
    for meta, directory in read_submissions(repo, slug):
        result = module.score_submission(
            directory / "submission.csv", truth, participant=meta["team"], submitted=meta["received"]
        )
        relative = directory.relative_to(repo).as_posix()
        rows.append(
            {
                "team": meta["team"],
                "key": meta["key"],
                "id": meta["id"],
                # The commit that brought the directory in names exactly the bytes that were scored.
                "commit": git(repo, "log", "--diff-filter=A", "--format=%H", "-1", "--", relative),
                "submitted": meta["received"],
                "accuracy": result.accuracy,
                "macro_f1": result.macro_f1,
                "valid": result.valid,
                "problems": [{"key": p.key, "params": p.params} for p in result.problems],
                "bytes": meta["bytes"],
            }
        )
    return rows


def to_drop(rows: list[dict]) -> list[dict]:
    """§4.9: a team keeps the KEEP_BEST best ranked of its submissions and, on top, the newest.

    Rank is accuracy, then macro F1, then the earlier submission (§1.6). A rejected submission
    has no rank and goes first -- unless it is the newest, which always stays, so its reason
    stays readable.
    """
    teams: dict[str, list[dict]] = {}
    for row in rows:
        teams.setdefault(row["key"], []).append(row)
    dropped = []
    for group in teams.values():
        ranked = sorted(
            (r for r in group if r["valid"]), key=lambda r: (-r["accuracy"], -r["macro_f1"], r["submitted"], r["id"])
        )
        newest = max(group, key=lambda r: (r["submitted"], r["id"]))
        keep = {r["id"] for r in ranked[: rules.KEEP_BEST]} | {newest["id"]}
        dropped += [r for r in group if r["id"] not in keep]
    return sorted(dropped, key=lambda r: (r["key"], r["id"]))


def write_table(path: Path, slug: str, n_test: int, rows: list[dict]) -> None:
    payload = {"competition": slug, "n_test": n_test, "scored": sorted(rows, key=lambda r: (r["key"], r["id"]))}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def moderate(
    repo: Path, slug: str, truth_path: Path, table: Path, prune: bool = False, push: bool = True
) -> tuple[list[dict], list[dict]]:
    """Score, optionally discard, write the table. Returns (rows kept in the table, rows dropped)."""
    module = load_competition(slug)
    truth = module.load_ground_truth(truth_path)
    rows = score(repo, slug, truth)
    dropped = to_drop(rows)
    if prune and dropped:
        for row in dropped:
            git(repo, "rm", "-r", "--quiet", "--", f"{slug}/submissions/{row['key']}/{row['id']}")
        git(repo, "commit", "--quiet", "-m", f"{slug}: {len(dropped)} verworfen (vier beste und die neuste bleiben)")
        if push:
            git(repo, "push", "--quiet", "origin", "HEAD")
        gone = {row["id"] for row in dropped}
        rows = [row for row in rows if row["id"] not in gone]
    write_table(table, slug, len(truth), rows)
    return rows, dropped


def report(slug: str, rows: list[dict], dropped: list[dict], pruned: bool) -> None:
    teams = {row["key"] for row in rows}
    print(f"[moderate] {slug}: {len(rows)} submission(s) of {len(teams)} team(s) in the table")
    for row in rows:
        if row["valid"]:
            print(f"  {row['team']:<30} {row['id']}  acc={row['accuracy']:.4f} f1={row['macro_f1']:.4f}")
        else:
            print(f"  {row['team']:<30} {row['id']}  REJECTED ({', '.join(p['key'] for p in row['problems'])})")
    if dropped:
        print(f"[moderate] {'discarded' if pruned else 'would discard with --prune'}: {len(dropped)}")
        for row in dropped:
            print(f"  {row['team']:<30} {row['id']}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--repo", type=Path, required=True, help="clone of the submissions repository")
    p.add_argument("--slug", default=COMPETITIONS[0], choices=COMPETITIONS)
    p.add_argument("--ground-truth", type=Path)
    p.add_argument("--table", type=Path, help="default: <slug>/data/scores.json")
    p.add_argument("--prune", action="store_true", help="discard what §4.9 does not keep, and push that")
    p.add_argument("--no-pull", action="store_true", help="score the clone as it stands")
    args = p.parse_args(argv)

    module = load_competition(args.slug)
    if not args.no_pull:
        git(args.repo, "pull", "--quiet", "--ff-only")
    rows, dropped = moderate(
        args.repo,
        args.slug,
        args.ground_truth or module.default_ground_truth(),
        args.table or module.SCORES,
        prune=args.prune,
    )
    report(args.slug, rows, dropped, args.prune)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

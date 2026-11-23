#!/usr/bin/env python3
"""Score what has been submitted, and write the table the leaderboard is built from.

    uv run python tools/moderate.py --repo DIR [--prune] [--no-pull] [--table FILE]
    uv run python tools/moderate.py --repo DIR --serve [--port 8773]

This is the one place where a submission meets the hidden labels, and it runs on the owner's
machine (DEVELOPMENT_PLAN.md §5, §15.6.1). *DIR* is a clone of the submissions repository on its
`submissions` branch. Each directory `<slug>/submissions/<team key>/<id>/` is one submission.

Without --prune nothing is changed in the repository; the run only says what the rule would
discard. With --prune the rule of §4.9 is applied -- a team keeps its four best and its newest --
as one commit that deletes the rest, and that commit is pushed.

The table goes to `<slug>/data/scores.json` in this repository. Build and deploy afterwards:

    uv run python tools/build.py

With --serve the same is a page on 127.0.0.1 (service/mod.py, DEVELOPMENT_PLAN.md §22): the list
of submissions, their code to read, one button that pulls and scores, and one that discards after
the list of what goes has been confirmed. The page gets its numbers from the Desk below and never
opens the label file itself.

Discarding and erasing are two things. Discarding (§4.9) is a commit that deletes directories;
the history keeps them. Erasing (erase(), the bin on the page, §23) takes one submission, or
everything of a team, out of the history itself: the branch is written anew without it and
pushed with force (service/history.py). That is what a request for deletion needs, and it is not
undone.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(
    1, str(Path(__file__).resolve().parent.parent)
)  # the package service/, for --serve

import rules  # noqa: E402
from build import COMPETITIONS, load_competition  # noqa: E402

from service import erasure, history, scoring  # noqa: E402


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def read_submissions(repo: Path, slug: str) -> list[tuple[dict, Path]]:
    """(record, directory) of every submission in the clone's working tree, oldest first."""
    found = []
    for meta_file in sorted(
        (repo / slug / "submissions").glob("*/*/meta.json")
    ):
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        directory = meta_file.parent
        if (meta["key"], meta["id"]) != (
            directory.parent.name,
            directory.name,
        ) or meta["competition"] != slug:
            raise SystemExit(
                f"moderate.py: {meta_file} does not describe the directory it lies in"
            )
        found.append((meta, directory))
    return sorted(found, key=lambda pair: (pair[0]["received"], pair[0]["id"]))


def score(repo: Path, slug: str, truth: np.ndarray) -> list[dict]:
    """One row of the table per submission in the clone (§15.6), built where the scorer on the
    server builds its rows (service/scoring.py), so that a row means the same in both tables.
    Here the row also names the commit that brought the submission in: it names exactly the
    bytes that were scored."""
    module = load_competition(slug)
    rows = []
    for meta, directory in read_submissions(repo, slug):
        relative = directory.relative_to(repo).as_posix()
        commit = git(
            repo, "log", "--diff-filter=A", "--format=%H", "-1", "--", relative
        )
        data = (directory / "submission.csv").read_bytes()
        rows.append(scoring.row(module, meta, data, truth, commit=commit))
    return rows


def to_drop(rows: list[dict]) -> list[dict]:
    """§4.9: a team keeps the KEEP_BEST best ranked of its submissions and, on top, the newest.

    Rank is accuracy, then macro F1, then the earlier submission (§1.6); for an inclusive
    classification Hamming accuracy, then macro F1; for a regression MSE, then MAE, smaller
    first (§43.7, §47.2). A rejected submission has no rank and goes first --
    unless it is the newest, which always stays, so its reason stays readable.
    """

    def rank_of(r: dict) -> tuple:
        if "mse" in r:
            return (r["mse"], r["mae"], r["submitted"], r["id"])
        first = r["hamming"] if "hamming" in r else r["accuracy"]
        return (-first, -r["macro_f1"], r["submitted"], r["id"])

    teams: dict[str, list[dict]] = {}
    for row in rows:
        teams.setdefault(row["key"], []).append(row)
    dropped = []
    for group in teams.values():
        ranked = sorted((r for r in group if r["valid"]), key=rank_of)
        newest = max(group, key=lambda r: (r["submitted"], r["id"]))
        keep = {r["id"] for r in ranked[: rules.KEEP_BEST]} | {newest["id"]}
        dropped += [r for r in group if r["id"] not in keep]
    return sorted(dropped, key=lambda r: (r["key"], r["id"]))


# A name for exactly one set of submissions: the page shows a list, somebody confirms it, and
# discarding or erasing happens only if the list is still the same after pulling again.
fingerprint = erasure.fingerprint


def moderate(
    repo: Path,
    slug: str,
    truth_path: Path,
    table: Path,
    prune: bool = False,
    push: bool = True,
    confirmed: str | None = None,
) -> tuple[list[dict], list[dict]]:
    """Score, optionally discard, write the table. Returns (rows kept in the table, rows dropped).

    With *confirmed* (a fingerprint()), nothing is discarded unless what the rule would discard is
    exactly the confirmed set; the table is then written as scored.
    """
    module = load_competition(slug)
    truth = module.load_ground_truth(truth_path)
    rows = score(repo, slug, truth)
    dropped = to_drop(rows)
    if prune and dropped and confirmed in (None, fingerprint(dropped)):
        for row in dropped:
            git(
                repo,
                "rm",
                "-r",
                "--quiet",
                "--",
                f"{slug}/submissions/{row['key']}/{row['id']}",
            )
        git(
            repo,
            "commit",
            "--quiet",
            "-m",
            f"{slug}: {len(dropped)} verworfen (vier beste und die neuste bleiben)",
        )
        if push:
            git(repo, "push", "--quiet", "origin", "HEAD")
        gone = {row["id"] for row in dropped}
        rows = [row for row in rows if row["id"] not in gone]
    scoring.write_table(table, module, rows)
    return rows, dropped


def runner(repo: Path) -> Callable[..., Any]:
    """How service/history.py calls git in this clone: with the owner's own configuration and
    access, output as bytes, a failure as CalledProcessError."""

    def run(
        *args: str, env: dict | None = None, data: bytes | None = None
    ) -> bytes:
        done = subprocess.run(
            ["git", "-C", str(repo), *args],
            env={**os.environ, **(env or {})},
            input=data,
            capture_output=True,
            check=True,
        )
        return done.stdout

    return run


def follow(repo: Path) -> bool:
    """Pull, also if the branch was written anew (the server erased something): a clone with
    nothing of its own is put where the repository stands. Returns whether it was written anew."""
    try:
        return history.follow(
            runner(repo),
            repo / ".git",
            git(repo, "symbolic-ref", "--short", "HEAD"),
        )
    except history.NotErased as refusal:
        raise SystemExit(f"moderate.py: {refusal}; nothing pulled") from None


def erase(
    repo: Path, slug: str, key: str, sid: str | None = None, push: bool = True
) -> dict:
    """Take one submission out of the repository and out of its history; without *sid*,
    everything this team ever submitted, also what was discarded and lies in the history only.

    The work is service/history.py's (erase_path): the branch written anew without the path,
    pushed with a lease on the state that was rewritten, the old commits forgotten here at once.

    What this cannot reach: the worker's clone on the server follows at its next run and purges
    there, and takes the rows off the service's ledger (service/worker.py); the host of the
    repository may keep unreachable commits for a while. The page says so.
    """
    path = f"{slug}/submissions/{key}" + (f"/{sid}" if sid else "")
    if git(repo, "status", "--porcelain"):
        raise SystemExit(
            "moderate.py: the clone has changes of its own; nothing erased"
        )
    branch = git(repo, "symbolic-ref", "--short", "HEAD")
    try:
        result = history.erase_path(
            runner(repo), repo / ".git", branch, path, push=push
        )
    except history.NotErased as refusal:
        raise SystemExit(
            f"moderate.py: {refusal}. Nothing more was done"
        ) from None
    if result is None:
        what = "this submission" if sid else "this team"
        raise SystemExit(
            f"moderate.py: nothing of {what} is in the history; nothing erased"
        )
    return {"key": key, "id": sid, **result}


def report(
    slug: str, rows: list[dict], dropped: list[dict], pruned: bool
) -> None:
    teams = {row["key"] for row in rows}
    print(
        f"[moderate] {slug}: {len(rows)} submission(s) of {len(teams)} team(s) in the table"
    )
    for row in rows:
        if row["valid"]:
            print(
                f"  {row['team']:<30} {row['id']}  acc={row['accuracy']:.4f} f1={row['macro_f1']:.4f}"
            )
        else:
            print(
                f"  {row['team']:<30} {row['id']}  REJECTED ({', '.join(p['key'] for p in row['problems'])})"
            )
    if dropped:
        print(
            f"[moderate] {'discarded' if pruned else 'would discard with --prune'}: {len(dropped)}"
        )
        for row in dropped:
            print(f"  {row['team']:<30} {row['id']}")


class Desk:
    """The moderation at one clone, as the page needs it (service/mod.py): the steps of main(),
    one call each. It is the only thing the page talks to that knows where the labels are, and
    what it hands back are rows of the table, never a label.

    What goes wrong is said here, on the terminal the page was started from; the page itself
    names only the kind of error, because a message may quote a file.
    """

    def __init__(
        self,
        repo: Path,
        *,
        truths: dict[str, Path] | None = None,
        tables: dict[str, Path] | None = None,
        pull: bool = True,
        push: bool = True,
    ) -> None:
        self.repo = repo
        self.truths = truths or {}
        self.tables = tables or {}
        self.pull = pull
        self.push = push

    def truth(self, slug: str) -> Path:
        return (
            self.truths.get(slug)
            or load_competition(slug).default_ground_truth()
        )

    def table(self, slug: str) -> Path:
        return self.tables.get(slug) or load_competition(slug).SCORES

    def fetch(self) -> None:
        if self.pull:
            follow(self.repo)

    # Whether done() rebuilds the pages. Here it does not: building and deploying stay commands.
    rebuilds = False

    def done(self, slug: str, dropped: list[dict]) -> None:
        """After every run; *dropped* is what was discarded, empty if nothing was."""

    would_drop = staticmethod(to_drop)
    fingerprint = staticmethod(fingerprint)

    def sound(self, slug: str) -> None:
        """Refuse a clone in which something lies that the service did not write. Scoring reads
        by path; a link there could score the label file itself, as somebody's submission."""
        from service import mod

        odd = [
            entry.where
            for entry in mod.read_clone(self.repo, slug)
            if entry.record is None
        ]
        if odd:
            raise SystemExit(
                f"moderate.py: {len(odd)} place(s) under {slug}/submissions/ are not submissions as the service "
                "writes them; nothing was scored:\n  " + "\n  ".join(odd)
            )

    def ever(self, slug: str, key: str) -> list[str]:
        """The id of every submission this team ever had in the repository, discarded ones too."""
        return sorted(
            history.ids_ever(
                runner(self.repo), "HEAD", f"{slug}/submissions/{key}"
            )
        )

    def past(self, slug: str, key: str) -> int:
        """How many submissions of this team are no longer in the tree and still in the history:
        what was discarded. The bin on one submission does not take them; the one on the team does."""
        root = self.repo / slug / "submissions" / key
        now = {p.name for p in root.iterdir()} if root.is_dir() else set()
        return len(set(self.ever(slug, key)) - now)

    def team_print(self, slug: str, key: str) -> str:
        """A name for everything of one team as it is now, history included: what the page
        showed when "everything of this team" was confirmed."""
        return fingerprint(
            [{"key": key, "id": sid} for sid in [*self.ever(slug, key), "*"]]
        )

    def said(self, step: Any) -> Any:
        """Run one step; what goes wrong in it is said on the terminal before it is passed on."""
        try:
            return step()
        except subprocess.CalledProcessError as failure:
            name = next(
                (
                    arg
                    for arg in failure.cmd[1:]
                    if not arg.startswith("-") and arg != str(self.repo)
                ),
                "",
            )
            print(
                f"moderate.py: git {name} failed with status {failure.returncode}",
                file=sys.stderr,
            )
            stderr = (
                failure.stderr.decode(errors="replace")
                if isinstance(failure.stderr, bytes)
                else failure.stderr
            )
            print((stderr or "").rstrip(), file=sys.stderr, flush=True)
            raise
        except SystemExit as stop:
            print(stop.code, file=sys.stderr, flush=True)
            raise

    def run(
        self, slug: str, prune: bool, confirmed: str | None = None
    ) -> tuple[list[dict], list[dict], bool]:
        """(rows in the table, what the rule drops, whether it was dropped)."""

        def step() -> Any:
            self.fetch()
            self.sound(slug)
            return moderate(
                self.repo,
                slug,
                self.truth(slug),
                self.table(slug),
                prune=prune,
                push=self.push,
                confirmed=confirmed,
            )

        rows, dropped = self.said(step)
        gone = bool(prune and dropped) and confirmed in (
            None,
            fingerprint(dropped),
        )
        self.done(slug, dropped if gone else [])
        return rows, dropped, gone

    def erase(
        self, slug: str, key: str, sid: str | None, confirmed: str
    ) -> dict | None:
        """Pull, and if what was confirmed is still what is there, take it out of the repository
        and its history (erase()): one submission, or without *sid* everything of the team. Then
        score again: the commits after it have new names, and the table names commits. Returns
        what erase() says, or None if there was nothing to do (it had changed or is gone)."""

        def step() -> Any:
            self.fetch()
            self.sound(slug)
            team = self.repo / slug / "submissions" / key
            if sid is None:
                if confirmed != self.team_print(slug, key) or not team.is_dir():
                    return None
            elif (
                confirmed != fingerprint([{"key": key, "id": sid}])
                or not (team / sid).is_dir()
            ):
                return None
            result = erase(self.repo, slug, key, sid, push=self.push)
            moderate(
                self.repo, slug, self.truth(slug), self.table(slug), prune=False
            )
            return result

        result = self.said(step)
        if result:
            self.done(
                slug, [{"key": key, "id": gone} for gone in result["ids"]]
            )
        return result

    def evaluate(self, slug: str) -> tuple[list[dict], list[dict]]:
        """Pull, score, write the table. Returns (rows, what the rule would discard)."""
        rows, dropped, _ = self.run(slug, prune=False)
        return rows, dropped

    def discard(self, slug: str, confirmed: str) -> list[dict] | None:
        """Pull, score, and discard if what would go is exactly the confirmed set. Returns what
        was discarded, or None if the set had changed (then only the table is written)."""
        _, dropped, gone = self.run(slug, prune=True, confirmed=confirmed)
        return dropped if gone else None


def serve(desk: Desk, slug: str, port: int) -> int:
    import sitelib

    from service import mod

    tables = {name: desk.table(name) for name in COMPETITIONS}
    page = mod.Mod(desk.repo, sitelib.load_site(), scores=tables, desk=desk)
    server = mod.serve(page, port, assets=sitelib.ROOT)
    print(
        f"moderate.py: http://127.0.0.1:{port}/{slug}/mod/   (Ctrl-C ends it)",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument(
        "--repo",
        type=Path,
        required=True,
        help="clone of the submissions repository",
    )
    p.add_argument("--slug", default=COMPETITIONS[0], choices=COMPETITIONS)
    p.add_argument("--ground-truth", type=Path)
    p.add_argument(
        "--table", type=Path, help="default: <slug>/data/scores.json"
    )
    p.add_argument(
        "--prune",
        action="store_true",
        help="discard what §4.9 does not keep, and push that",
    )
    p.add_argument(
        "--no-pull", action="store_true", help="score the clone as it stands"
    )
    p.add_argument(
        "--serve",
        action="store_true",
        help="the same as a page on 127.0.0.1, with two buttons",
    )
    p.add_argument("--port", type=int, default=8773, help="with --serve")
    args = p.parse_args(argv)

    if args.serve:
        if args.prune:
            p.error(
                "--serve discards by a button on the page, after a confirmation; leave --prune out"
            )
        if not (args.repo / ".git").exists():
            p.error(f"{args.repo} is not a clone")
        desk = Desk(
            args.repo,
            truths={args.slug: args.ground_truth}
            if args.ground_truth
            else None,
            tables={args.slug: args.table} if args.table else None,
            pull=not args.no_pull,
        )
        return serve(desk, args.slug, args.port)

    module = load_competition(args.slug)
    if not args.no_pull:
        follow(args.repo)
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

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
the history keeps them. Erasing (erase(), the bin on the page, §23) takes one submission out of
the history itself: the branch is written anew without it and pushed with force. That is what a
request for deletion needs, and it is not undone.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parent.parent))  # the package service/, for --serve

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


def fingerprint(rows: list[dict]) -> str:
    """A name for exactly this set of submissions. The page shows a list, somebody confirms it,
    and discarding happens only if the list is still the same after pulling and scoring again."""
    lines = sorted(f"{row['key']}/{row['id']}" for row in rows)
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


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
            git(repo, "rm", "-r", "--quiet", "--", f"{slug}/submissions/{row['key']}/{row['id']}")
        git(repo, "commit", "--quiet", "-m", f"{slug}: {len(dropped)} verworfen (vier beste und die neuste bleiben)")
        if push:
            git(repo, "push", "--quiet", "origin", "HEAD")
        gone = {row["id"] for row in dropped}
        rows = [row for row in rows if row["id"] not in gone]
    write_table(table, slug, len(truth), rows)
    return rows, dropped


def raw_git(repo: Path, *args: str, env: dict | None = None, data: bytes | None = None) -> bytes:
    done = subprocess.run(
        ["git", "-C", str(repo), *args], env={**os.environ, **(env or {})}, input=data, capture_output=True, check=True
    )
    return done.stdout


def rewrite_without(repo: Path, tip: str, path: str) -> tuple[str, int, int]:
    """The history up to *tip* once more, without anything under *path*.

    Returns (new tip, commits left out, commits written anew). A commit that did nothing but
    bring the path in or take it out is left out. Every other commit keeps its author, its
    dates and its message byte for byte; only its tree and its parent are new, and so is its
    name. Commits before the path first appeared stay the very same objects.
    """
    listed = [line.split() for line in git(repo, "rev-list", "--reverse", "--parents", tip).splitlines()]
    if any(len(entry) > 2 for entry in listed):
        raise SystemExit("moderate.py: the history has a merge in it; nothing erased")
    touching = set(git(repo, "rev-list", tip, "--", path).split())
    tree_of: dict[str, str] = {}

    def tree(commit: str) -> str:
        if commit not in tree_of:
            tree_of[commit] = git(repo, "rev-parse", f"{commit}^{{tree}}")
        return tree_of[commit]

    new_of: dict[str, str] = {}
    left_out = written = 0
    seen = False
    with tempfile.TemporaryDirectory(prefix="erase-", dir=repo / ".git") as scratch:
        index = {"GIT_INDEX_FILE": str(Path(scratch) / "index")}
        for commit, *parents in listed:
            seen = seen or commit in touching
            if not seen:
                new_of[commit] = commit
                continue
            parent = new_of[parents[0]] if parents else None
            raw_git(repo, "read-tree", commit, env=index)
            raw_git(repo, "rm", "-r", "--cached", "--quiet", "--ignore-unmatch", "--", path, env=index)
            cleaned = raw_git(repo, "write-tree", env=index).decode().strip()
            if parent is not None and cleaned == tree(parent):
                new_of[commit] = parent
                left_out += 1
                continue
            header, _, message = raw_git(repo, "cat-file", "commit", commit).partition(b"\n\n")
            kept = [line for line in header.split(b"\n") if not line.startswith((b"tree ", b"parent "))]
            if any(line.startswith((b"gpgsig", b"mergetag", b" ")) for line in kept):
                raise SystemExit("moderate.py: a commit carries a signature; nothing erased")
            lines = [b"tree " + cleaned.encode()] + ([b"parent " + parent.encode()] if parent else []) + kept
            fresh = raw_git(
                repo, "hash-object", "-t", "commit", "-w", "--stdin", data=b"\n".join(lines) + b"\n\n" + message
            )
            new_of[commit] = fresh.decode().strip()
            tree_of[new_of[commit]] = cleaned
            written += 1
    return new_of[tip], left_out, written


def purge(repo: Path) -> None:
    """Throw away what no branch reaches any more, now: a clone keeps old commits in its reflog
    and in loose objects for weeks, and an erased submission would lie there."""
    for leftover in ("ORIG_HEAD", "FETCH_HEAD"):
        (repo / ".git" / leftover).unlink(missing_ok=True)
    git(repo, "reflog", "expire", "--expire=now", "--expire-unreachable=now", "--all")
    git(repo, "gc", "--quiet", "--prune=now")


def erase(repo: Path, slug: str, key: str, sid: str, push: bool = True) -> dict:
    """Take one submission out of the repository and out of its history.

    The clone must stand on the branch, clean, and where the remote stands. The branch is written
    anew without `<slug>/submissions/<key>/<sid>/` (rewrite_without), pushed with a lease on the
    state that was rewritten -- a submission that arrived meanwhile makes the push fail, and then
    nothing has happened -- and the clone forgets the old commits at once (purge).

    What this cannot reach: the worker's clone on the server follows at its next run and purges
    there (service/worker.py); the service's ledger keeps its row; and the host of the repository
    may keep unreachable commits for a while. The page says all three.
    """
    path = f"{slug}/submissions/{key}/{sid}"
    if git(repo, "status", "--porcelain"):
        raise SystemExit("moderate.py: the clone has changes of its own; nothing erased")
    branch = git(repo, "symbolic-ref", "--short", "HEAD")
    old = git(repo, "rev-parse", "HEAD")
    remote = f"refs/remotes/origin/{branch}"
    if push and git(repo, "rev-parse", remote) != old:
        raise SystemExit("moderate.py: the clone is not where the repository is; pull first. Nothing erased")
    # What is to go, by content: every file that ever lay under the path.
    doomed = set()
    for commit in git(repo, "rev-list", old, "--", path).split():
        for line in git(repo, "ls-tree", "-r", commit, "--", path).splitlines():
            doomed.add(line.split()[2])
    new, left_out, written = rewrite_without(repo, old, path)
    if new == old:
        raise SystemExit("moderate.py: nothing of this submission is in the history; nothing erased")
    git(repo, "update-ref", f"refs/heads/{branch}", new, old)
    git(repo, "reset", "--hard", "--quiet", new)
    if push:
        try:
            git(repo, "push", "--quiet", f"--force-with-lease={branch}:{old}", "origin", f"{new}:refs/heads/{branch}")
        except subprocess.CalledProcessError:
            # The repository moved (a submission arrived): back to where the clone was.
            git(repo, "update-ref", f"refs/heads/{branch}", old, new)
            git(repo, "reset", "--hard", "--quiet", old)
            raise
        purge(repo)
        # Held against the clone itself: no commit of any branch knows the path, and no file
        # that only this submission had is still an object.
        if git(repo, "rev-list", "--all", "--", path):
            raise SystemExit("moderate.py: pushed, but the clone still has a commit with this submission")
        alive = set(git(repo, "rev-list", "--all", "--objects", "--no-object-names").split())
        still = [blob for blob in doomed - alive if not subprocess.run(
            ["git", "-C", str(repo), "cat-file", "-e", blob], capture_output=True).returncode]  # fmt: skip
        if still:
            raise SystemExit(f"moderate.py: pushed, but {len(still)} file(s) of this submission are still objects here")
    return {"key": key, "id": sid, "left_out": left_out, "written": written, "old": old, "new": new}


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
    ):
        self.repo = repo
        self.truths = truths or {}
        self.tables = tables or {}
        self.pull = pull
        self.push = push

    def truth(self, slug: str) -> Path:
        return self.truths.get(slug) or load_competition(slug).default_ground_truth()

    def table(self, slug: str) -> Path:
        return self.tables.get(slug) or load_competition(slug).SCORES

    def fetch(self) -> None:
        if self.pull:
            git(self.repo, "pull", "--quiet", "--ff-only")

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

        odd = [entry.where for entry in mod.read_clone(self.repo, slug) if entry.record is None]
        if odd:
            raise SystemExit(
                f"moderate.py: {len(odd)} place(s) under {slug}/submissions/ are not submissions as the service "
                "writes them; nothing was scored:\n  " + "\n  ".join(odd)
            )

    def past(self, slug: str, key: str) -> int:
        """How many submissions of this team are no longer in the tree and still in the history:
        what was discarded. The bin on one submission does not take them."""
        root = f"{slug}/submissions/{key}"
        added = git(self.repo, "log", "--diff-filter=A", "--name-only", "--format=", "--", root).splitlines()
        ever = {line.removeprefix(root + "/").split("/")[0] for line in added if line.startswith(root + "/")}
        now = {p.name for p in (self.repo / root).iterdir()} if (self.repo / root).is_dir() else set()
        return len(ever - now)

    def said(self, step):
        """Run one step; what goes wrong in it is said on the terminal before it is passed on."""
        try:
            return step()
        except subprocess.CalledProcessError as failure:
            name = next((arg for arg in failure.cmd[1:] if not arg.startswith("-") and arg != str(self.repo)), "")
            print(f"moderate.py: git {name} failed with status {failure.returncode}", file=sys.stderr)
            stderr = failure.stderr.decode(errors="replace") if isinstance(failure.stderr, bytes) else failure.stderr
            print((stderr or "").rstrip(), file=sys.stderr, flush=True)
            raise
        except SystemExit as stop:
            print(stop.code, file=sys.stderr, flush=True)
            raise

    def run(self, slug: str, prune: bool, confirmed: str | None = None) -> tuple[list[dict], list[dict], bool]:
        """(rows in the table, what the rule drops, whether it was dropped)."""

        def step():
            self.fetch()
            self.sound(slug)
            return moderate(
                self.repo, slug, self.truth(slug), self.table(slug), prune=prune, push=self.push, confirmed=confirmed
            )

        rows, dropped = self.said(step)
        gone = bool(prune and dropped) and confirmed in (None, fingerprint(dropped))
        self.done(slug, dropped if gone else [])
        return rows, dropped, gone

    def erase(self, slug: str, key: str, sid: str, confirmed: str) -> dict | None:
        """Pull, and if the submission that was confirmed is still there, take it out of the
        repository and its history (erase()), then score again: the commits after it have new
        names, and the table names commits. Returns what erase() says, or None if there was
        nothing to do (the set had changed or the submission is gone)."""

        def step():
            self.fetch()
            self.sound(slug)
            if confirmed != fingerprint([{"key": key, "id": sid}]):
                return None
            if not (self.repo / slug / "submissions" / key / sid).is_dir():
                return None
            result = erase(self.repo, slug, key, sid, push=self.push)
            moderate(self.repo, slug, self.truth(slug), self.table(slug), prune=False)
            return result

        result = self.said(step)
        if result:
            self.done(slug, [{"key": key, "id": sid}])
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
    print(f"moderate.py: http://127.0.0.1:{port}/{slug}/mod/   (Ctrl-C ends it)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--repo", type=Path, required=True, help="clone of the submissions repository")
    p.add_argument("--slug", default=COMPETITIONS[0], choices=COMPETITIONS)
    p.add_argument("--ground-truth", type=Path)
    p.add_argument("--table", type=Path, help="default: <slug>/data/scores.json")
    p.add_argument("--prune", action="store_true", help="discard what §4.9 does not keep, and push that")
    p.add_argument("--no-pull", action="store_true", help="score the clone as it stands")
    p.add_argument("--serve", action="store_true", help="the same as a page on 127.0.0.1, with two buttons")
    p.add_argument("--port", type=int, default=8773, help="with --serve")
    args = p.parse_args(argv)

    if args.serve:
        if args.prune:
            p.error("--serve discards by a button on the page, after a confirmation; leave --prune out")
        if not (args.repo / ".git").exists():
            p.error(f"{args.repo} is not a clone")
        desk = Desk(
            args.repo,
            truths={args.slug: args.ground_truth} if args.ground_truth else None,
            tables={args.slug: args.table} if args.table else None,
            pull=not args.no_pull,
        )
        return serve(desk, args.slug, args.port)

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

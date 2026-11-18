"""The history of the submissions branch: taking something out of it, and following a history
that somebody else has written anew (DEVELOPMENT_PLAN.md §23).

Two places do this. The owner's desk (tools/moderate.py) erases with the owner's own access to the
repository; the worker (service/worker.py) erases what the moderation page on the server was
asked to, with the key it holds. Both hand in how they call git -- `git(*args, env=None,
data=None)` gives the output as bytes and raises on failure -- so that each keeps its own
hardening and its own way of saying what failed.

Erasing is not discarding. Discarding (§4.9) is a commit that deletes directories; the history
keeps them. Erasing writes the branch anew without a path and pushes that with force: what a
request for deletion needs. It is not undone.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any


class NotErased(Exception):
    """Erasing was refused before anything changed, or the result did not hold. The text says
    which and names no team."""


def text(git: Any, *args: str) -> str:
    return git(*args).decode().strip()


def is_ancestor(git: Any, older: str, newer: str) -> bool:
    try:
        git("merge-base", "--is-ancestor", older, newer)
    except Exception:  # noqa: BLE001  (each caller's git raises its own kind)
        return False
    return True


def ids_in_tree(git: Any, rev: str = "HEAD") -> set[tuple[str, str, str]]:
    """(competition, team key, id) of every submission in the tree of *rev*."""
    found = set()
    for line in git("ls-tree", "-r", "-d", "-z", "--name-only", rev).split(
        b"\0"
    ):
        parts = line.decode("utf-8", "surrogateescape").split("/")
        if len(parts) == 4 and parts[1] == "submissions":
            found.add((parts[0], parts[2], parts[3]))
    return found


def ids_ever(git: Any, tip: str, path: str) -> set[str]:
    """The id of every submission that ever lay under *path* (a team's directory or one
    submission's) in the history of *tip*: also the discarded ones."""
    depth = path.count("/")  # <slug>/submissions/<key> is 2, with the id 3
    found = set()
    listed = git(
        "log",
        "--diff-filter=A",
        "--name-only",
        "--format=",
        "-z",
        tip,
        "--",
        path,
    )
    for line in listed.split(b"\0"):
        parts = line.decode("utf-8", "surrogateescape").split("/")
        if len(parts) > 3 and "/".join(parts[: depth + 1]) == path:
            found.add(parts[3])
    return found


def rewrite_without(
    git: Any, git_dir: Path, tip: str, path: str
) -> tuple[str, int, int]:
    """The history up to *tip* once more, without anything under *path*.

    Returns (new tip, commits left out, commits written anew). A commit that did nothing but
    bring the path in or take it out is left out. Every other commit keeps its author, its
    dates and its message byte for byte; only its tree and its parent are new, and so is its
    name. Commits before the path first appeared stay the very same objects.
    """
    listed = [
        line.split()
        for line in text(
            git, "rev-list", "--reverse", "--parents", tip
        ).splitlines()
    ]
    if any(len(entry) > 2 for entry in listed):
        raise NotErased("the history has a merge in it")
    touching = set(text(git, "rev-list", tip, "--", path).split())
    tree_of: dict[str, str] = {}

    def tree(commit: str) -> str:
        if commit not in tree_of:
            tree_of[commit] = text(git, "rev-parse", f"{commit}^{{tree}}")
        return tree_of[commit]

    new_of: dict[str, str] = {}
    left_out = written = 0
    seen = False
    with tempfile.TemporaryDirectory(prefix="erase-", dir=git_dir) as scratch:
        index = {"GIT_INDEX_FILE": str(Path(scratch) / "index")}
        for commit, *parents in listed:
            seen = seen or commit in touching
            if not seen:
                new_of[commit] = commit
                continue
            parent = new_of[parents[0]] if parents else None
            git("read-tree", commit, env=index)
            git(
                "rm",
                "-r",
                "--cached",
                "--quiet",
                "--ignore-unmatch",
                "--",
                path,
                env=index,
            )
            cleaned = git("write-tree", env=index).decode().strip()
            if parent is not None and cleaned == tree(parent):
                new_of[commit] = parent
                left_out += 1
                continue
            header, _, message = git("cat-file", "commit", commit).partition(
                b"\n\n"
            )
            kept = [
                line
                for line in header.split(b"\n")
                if not line.startswith((b"tree ", b"parent "))
            ]
            if any(
                line.startswith((b"gpgsig", b"mergetag", b" ")) for line in kept
            ):
                raise NotErased("a commit carries a signature")
            lines = (
                [b"tree " + cleaned.encode()]
                + ([b"parent " + parent.encode()] if parent else [])
                + kept
            )
            fresh = git(
                "hash-object",
                "-t",
                "commit",
                "-w",
                "--stdin",
                data=b"\n".join(lines) + b"\n\n" + message,
            )
            new_of[commit] = fresh.decode().strip()
            tree_of[new_of[commit]] = cleaned
            written += 1
    return new_of[tip], left_out, written


def purge(git: Any, git_dir: Path) -> None:
    """Throw away what no branch reaches any more, now. git keeps old commits in the reflog and
    as loose objects for weeks; an erased submission would lie there until then."""
    for leftover in ("ORIG_HEAD", "FETCH_HEAD"):
        (git_dir / leftover).unlink(missing_ok=True)
    git("reflog", "expire", "--expire=now", "--expire-unreachable=now", "--all")
    git("gc", "--quiet", "--prune=now")


def erase_path(
    git: Any, git_dir: Path, branch: str, path: str, push: bool = True
) -> dict | None:
    """Take everything under *path* out of the branch and its history, push that with force, and
    forget the old commits here. None if nothing of the path is in the history.

    The clone must stand on the branch, clean, and (to push) where the remote stands. The push
    carries a lease on exactly the state that was rewritten: if the repository moved meanwhile,
    it fails, and the clone is put back where it stood before the failure is passed on.
    """
    old = text(git, "rev-parse", "HEAD")
    if push and text(git, "rev-parse", f"refs/remotes/origin/{branch}") != old:
        raise NotErased("the clone is not where the repository is")
    ids = ids_ever(git, old, path)
    # What is to go, by content: every file that ever lay under the path.
    doomed = set()
    for commit in text(git, "rev-list", old, "--", path).split():
        for line in text(git, "ls-tree", "-r", commit, "--", path).splitlines():
            doomed.add(line.split()[2])
    new, left_out, written = rewrite_without(git, git_dir, old, path)
    if new == old:
        return None
    git("update-ref", f"refs/heads/{branch}", new, old)
    git("reset", "--hard", "--quiet", new)
    if push:
        try:
            git(
                "push",
                "--quiet",
                f"--force-with-lease={branch}:{old}",
                "origin",
                f"{new}:refs/heads/{branch}",
            )
        except BaseException:
            git("update-ref", f"refs/heads/{branch}", old, new)
            git("reset", "--hard", "--quiet", old)
            raise
        purge(git, git_dir)
        # Held against the clone itself: no commit of any branch knows the path, and no file
        # that only this path had is still an object.
        if text(git, "rev-list", "--all", "--", path):
            raise NotErased(
                "pushed, but the clone still has a commit with what was erased"
            )
        alive = set(
            text(
                git, "rev-list", "--all", "--objects", "--no-object-names"
            ).split()
        )
        if any(known(git, blob) for blob in doomed - alive):
            raise NotErased(
                "pushed, but files of what was erased are still objects in the clone"
            )
    return {
        "ids": sorted(ids),
        "left_out": left_out,
        "written": written,
        "old": old,
        "new": new,
    }


def known(git: Any, name: str) -> bool:
    try:
        git("cat-file", "-e", name)
    except Exception:  # noqa: BLE001
        return False
    return True


def follow(git: Any, git_dir: Path, branch: str) -> bool:
    """Fetch, and put a clone that has nothing of its own where the remote branch now stands,
    also if that is not ahead of where it stood: somebody erased something. Returns whether the
    branch was written anew; then the old commits are forgotten here as well.

    A clone with commits of its own that were never pushed is left to its caller.
    """
    tracking = f"refs/remotes/origin/{branch}"
    before = text(git, "rev-parse", tracking)
    git("fetch", "--quiet", "origin")
    after = text(git, "rev-parse", tracking)
    if text(git, "rev-parse", "HEAD") != before:
        raise NotErased("the clone has commits of its own that were not pushed")
    if after == before:
        return False
    git("reset", "--hard", "--quiet", after)
    rewritten = not is_ancestor(git, before, after)
    if rewritten:
        purge(git, git_dir)
    return rewritten

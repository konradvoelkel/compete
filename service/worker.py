"""The worker: what is queued becomes commits in the submissions repository.

    uv run python -m service.worker --state DIR --clone DIR --remote URL [--branch submissions]

One commit per submission (DEVELOPMENT_PLAN.md §15.6), on a branch of its own, with the time the
web process received it as author and committer date -- the time is set on this side, not by a
stranger's clock (§15.1). Each submission is a directory of its own:

    <slug>/submissions/<team key>/<id>/submission.csv, code/..., meta.json

A queued submission is removed only after the push has succeeded. A run that dies in between is
repeated without harm: what is already committed is not committed twice, and the push is retried.

This is the only process that talks to the outside, and the only one that holds the key
(§15.5.3); how git finds it (GIT_SSH_COMMAND) is the unit's business, not this file's.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

IDENTITY = {
    "GIT_AUTHOR_NAME": "compete",
    "GIT_AUTHOR_EMAIL": "compete@noreply.invalid",
    "GIT_COMMITTER_NAME": "compete",
    "GIT_COMMITTER_EMAIL": "compete@noreply.invalid",
}
# The submissions repository is another repository: the one of the code does not protect it.
GITIGNORE = (
    "# The hidden labels never belong here, not even for a moment (DEVELOPMENT_PLAN.md §15.5.2).\nground_truth.csv\n"
)


def git(clone: Path, *args: str, date: str = "", check: bool = True) -> subprocess.CompletedProcess:
    env = {**os.environ, **IDENTITY}
    if date:
        env |= {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
    return subprocess.run(["git", "-C", str(clone), *args], env=env, capture_output=True, text=True, check=check)


def has(clone: Path, ref: str) -> bool:
    return git(clone, "rev-parse", "--verify", "--quiet", ref, check=False).returncode == 0


def prepare(clone: Path, remote: str, branch: str) -> None:
    """A clone that stands on the remote branch, with anything not yet pushed on top of it."""
    if not (clone / ".git").is_dir():
        clone.mkdir(parents=True, exist_ok=True)
        git(clone, "init", "--quiet", "--initial-branch", branch)
        git(clone, "remote", "add", "origin", remote)
    git(clone, "fetch", "--quiet", "origin")
    if has(clone, f"refs/remotes/origin/{branch}"):
        if has(clone, "HEAD"):
            # The moderation discards on the same branch; its commits come first.
            git(clone, "rebase", "--quiet", f"origin/{branch}")
        else:
            git(clone, "checkout", "--quiet", "-B", branch, f"origin/{branch}")
    elif not has(clone, "HEAD"):
        (clone / ".gitignore").write_text(GITIGNORE, encoding="utf-8")
        git(clone, "add", "--", ".gitignore")
        git(clone, "commit", "--quiet", "-m", "Abgabe-Depot angelegt")


def run(queue: Path, clone: Path, remote: str, branch: str = "submissions") -> list[str]:
    """Commit and push everything queued. Returns the ids that are now in the repository."""
    waiting = sorted(d for d in queue.iterdir() if (d / "meta.json").is_file())
    if not waiting:
        return []
    prepare(clone, remote, branch)
    for item in waiting:
        meta = json.loads((item / "meta.json").read_text(encoding="utf-8"))
        relative = Path(meta["competition"]) / "submissions" / meta["key"] / meta["id"]
        target = clone / relative
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(item, target)
        git(clone, "add", "--", relative.as_posix())
        if git(clone, "diff", "--cached", "--quiet", check=False).returncode:
            message = f"{meta['competition']}: {meta['key']} {meta['id']}"
            git(clone, "commit", "--quiet", "-m", message, date=meta["received"])
    git(clone, "push", "--quiet", "origin", f"HEAD:refs/heads/{branch}")
    for item in waiting:
        shutil.rmtree(item)
    return [item.name for item in waiting]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--state", type=Path, required=True, help="the web process's state directory (its queue/)")
    p.add_argument("--clone", type=Path, required=True, help="working clone of the submissions repository")
    p.add_argument("--remote", required=True, help="where to push")
    p.add_argument("--branch", default="submissions")
    args = p.parse_args(argv)
    done = run(args.state / "queue", args.clone, args.remote, args.branch)
    print(f"service.worker: {len(done)} submission(s) pushed", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

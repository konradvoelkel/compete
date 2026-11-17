#!/usr/bin/env python3
"""What the submit service needs on the server, file by file.

    uv run python tools/app_files.py               prints the list
    uv run python tools/app_files.py --copy DIR    copies exactly these files into the empty DIR

site/deploy-app.sh ships what --copy writes and nothing else: an allowlist by name, like the one
tools/build.py keeps for dist/. The hidden labels are not on it and cannot get onto it -- the list
is refused if a name on it looks like them or a file on it contains them. tests/test_deploy.py
starts the service from such a copy, with scikit-learn made unimportable, so a module that is
missing here fails there and not on the server.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build import COMPETITIONS, load_competition  # noqa: E402
from sitelib import ROOT  # noqa: E402

SERVICE = (
    "service/__init__.py",
    "service/app.py",
    "service/multipart.py",
    "service/shape.py",
    "service/store.py",
    "service/teams.py",
    "service/web.py",
    "service/worker.py",
    # What `uv pip sync --require-hashes` installs on the server (pyproject.toml, group "service").
    "service/requirements.txt",
)
# What the service imports from the site's own tools: the page shell and its catalogue, the
# numbers of the rules, and the list of competitions (build.py, which draws in brand and palette).
TOOLS = ("tools/sitelib.py", "tools/rules.py", "tools/build.py", "tools/brand.py", "tools/palette.py")
# Address and contact for the answer pages.
SETTINGS = ("site/site.env",)


def files() -> list[str]:
    """Paths relative to the repository, sorted. Per competition: its evaluate.py, for the check
    of a file's shape, and the public sample, for the ids to check against."""
    per_competition = [
        f"{slug}/{name}" for slug in COMPETITIONS for name in ("evaluate.py", "data/sample_submission.csv")
    ]
    return sorted([*SERVICE, *TOOLS, *SETTINGS, *per_competition])


def problems() -> list[str]:
    found = []
    secrets = [load_competition(slug).default_ground_truth() for slug in COMPETITIONS]
    needles = [(secret, secret.read_bytes().strip()) for secret in secrets if secret.is_file()]
    for rel in files():
        path = ROOT / rel
        if "ground_truth" in rel:
            found.append(f"{rel}: the hidden labels must not be shipped")
        if not path.is_file():
            found.append(f"{rel}: missing")
            continue
        data = path.read_bytes()
        for secret, needle in needles:
            if needle and needle in data:
                found.append(f"{rel}: contains the content of {secret.name}")
    return found


def copy(target: Path) -> list[str]:
    found = problems()
    if found:
        raise SystemExit("app_files.py: refusing this list:\n  " + "\n  ".join(found))
    if target.exists() and any(target.iterdir()):
        raise SystemExit(f"app_files.py: {target} is not empty")
    for rel in files():
        (target / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, target / rel)
    return files()


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 2 and args[0] == "--copy":
        copied = copy(Path(args[1]))
        print(f"app_files.py: {len(copied)} files -> {args[1]}")
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    found = problems()
    for line in found:
        print(f"app_files.py: {line}", file=sys.stderr)
    print("\n".join(files()))
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())

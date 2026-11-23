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

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import challenge  # noqa: E402
from build import COMPETITIONS, load_competition  # noqa: E402
from sitelib import ROOT, SITE_ENV, read_env  # noqa: E402

SERVICE = (
    "service/__init__.py",
    "service/app.py",
    # A new run (DEVELOPMENT_PLAN.md §40): the moderation page leaves a request (draws.py), the
    # draw carries it out as the scorer's user, with the competition's generator and
    # tools/make_data.py, the same recipe as run 1's. No seed is on this list or in these files.
    "service/draw.py",
    "service/draws.py",
    # A challenge's generator, run in a process of its own (§47.4): on the server by a unit of
    # its own, started for each connection on a socket.
    "service/generate.py",
    # Requests to erase: the moderation page writes them, the worker carries them out with
    # service/history.py, which writes the branch anew without a submission (§23).
    "service/erasure.py",
    "service/history.py",
    # The moderation page, as it runs on the server: it reads, and it can ask for a submission
    # to be erased. What scores (tools/moderate.py) is not on this list and must not get onto it.
    "service/mod.py",
    "service/multipart.py",
    # The runs of a competition: which there are, where their labels lie, and which run a
    # submission belongs to (DEVELOPMENT_PLAN.md §40). The seeds it reads are never on this list.
    "service/runs.py",
    # The competitions made on the moderation page (§43.7): read by everyone, written by the draw.
    "service/competitions.py",
    # The scorer: the one process that reads the hidden labels, and scoring.py, the rows it
    # writes (DEVELOPMENT_PLAN.md §24). The labels themselves are never on this list: the
    # role puts them where only the scorer reads.
    "service/score.py",
    "service/scoring.py",
    "service/shape.py",
    "service/store.py",
    "service/teams.py",
    "service/web.py",
    "service/worker.py",
    # What `uv pip sync --require-hashes` installs on the server (pyproject.toml, group "service").
    "service/requirements.txt",
)
# What the service imports from the site's own tools: the page shell and its catalogue, the
# numbers of the rules, the contract of a submission file, and the list of competitions
# (build.py, which draws in brand and palette). pyodide_files.py is on the list because the
# page shell names the versions the submit page runs code with; the service runs nothing.
TOOLS = (
    "tools/sitelib.py",
    "tools/rules.py",
    "tools/contract.py",
    # Scoring, ranking and the pages of any competition (DEVELOPMENT_PLAN.md §43.7), and the
    # challenges made on the moderation page (§47): their entries, what is derived from them.
    "tools/contest.py",
    "tools/challenge.py",
    "tools/build.py",
    "tools/brand.py",
    # The lettering of the sharing cards, which the scorer draws for every competition (§44).
    "tools/lettering.py",
    "tools/palette.py",
    "tools/pyodide_files.py",
    "tools/make_data.py",
)
# Address and contact for the answer pages.
SETTINGS = ("site/site.env",)
# Written by tools/moderate.py. Shipped only if site.env says MOD_TABLE=1 (see ship_table()).
TABLE = "data/scores.json"


def ship_table(env: Path = SITE_ENV) -> bool:
    """Whether the score table goes to the server, for the moderation page to show its numbers
    (DEVELOPMENT_PLAN.md §22.5). Off unless site.env says MOD_TABLE=1, and for a reason that is
    not in this repository: the table names every scored submission with team, time and size,
    /srv on the server is backed up, and the privacy text says none of that reaches a backup.
    So: first the role takes the file out of the backup (or the text says otherwise), then the
    switch. No label is in the table either way; it was scored on the owner's machine."""
    return read_env(env).get("MOD_TABLE", "0") == "1"


def files() -> list[str]:
    """Paths relative to the repository, sorted. Per competition: its evaluate.py, which brings
    the contract a file is checked against, its generator and its example models, and, behind
    its switch and once there is one, the score table."""
    per_competition = [f"{slug}/evaluate.py" for slug in COMPETITIONS]
    # The generator a new run is drawn with (§40), where the competition has one.
    per_competition += [
        f"{slug}/generator.py"
        for slug in COMPETITIONS
        if (ROOT / slug / "generator.py").is_file()
    ]
    # Run 1's manifest, for its training seed: a typed seed must not be one a run had (§40.4).
    # It names the generator's Config, which the server has anyway, and no hidden seed.
    per_competition += [
        f"{slug}/data/manifest.json"
        for slug in COMPETITIONS
        if (ROOT / slug / "data" / "manifest.json").is_file()
    ]
    # The examples the develop page starts from: since the runs (§40) the scorer renders that
    # page too, because it names the current run.
    per_competition += [
        f"{slug}/{example}"
        for slug in COMPETITIONS
        for example in sorted(
            set((load_competition(slug).COMPETITION.example or {}).values())
        )
    ]
    # The templates the moderation page offers for a new challenge (§47.5): read by the page,
    # never run there; their generators run only in the generator's own unit (§47.4).
    per_competition += sorted(
        str(path.relative_to(ROOT))
        for path in challenge.TEMPLATES.glob("*/*")
        if path.suffix in (".json", ".py")
    )
    tables = [
        f"{slug}/{TABLE}"
        for slug in COMPETITIONS
        if ship_table() and (ROOT / slug / TABLE).is_file()
    ]
    return sorted([*SERVICE, *TOOLS, *SETTINGS, *per_competition, *tables])


def problems() -> list[str]:
    found = []
    secrets = [
        load_competition(slug).default_ground_truth() for slug in COMPETITIONS
    ]
    needles = [
        (secret, secret.read_bytes().strip())
        for secret in secrets
        if secret.is_file()
    ]
    # The seed of run 1's test set next to them: whoever has it draws the labels again.
    for secret in secrets:
        seed = secret.with_name("ground_truth.seed.json")
        if seed.is_file():
            needles.append(
                (
                    seed,
                    str(
                        json.loads(seed.read_text("utf-8"))["test_seed"]
                    ).encode(),
                )
            )
    for rel in files():
        path = ROOT / rel
        if "ground_truth" in rel or "seed" in rel:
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
        raise SystemExit(
            "app_files.py: refusing this list:\n  " + "\n  ".join(found)
        )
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

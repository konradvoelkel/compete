"""One row of the score table per submission, and the table itself (DEVELOPMENT_PLAN.md §15.6).

Two places score. The owner's desk (tools/moderate.py) does, and since §24 the scorer on the
server (service/score.py). Both build their rows here, so a row means the same wherever it was
written, and the build reads either table the same way (load_scores() in evaluate.py).

A row is scored from the bytes of the submission's CSV as the reader returned them, never from a
path a second time.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
from sitelib import Run


def row(
    module: Any,
    record: dict,
    data: bytes,
    truth: np.ndarray,
    commit: str = "",
    run: int = 1,
) -> dict:
    """Who, when, the two scores, valid or why not, and the size. *record* is the submission's
    own (meta.json, checked by its reader), *data* its submission.csv, *truth* the labels of
    *run*, the run it was received in (DEVELOPMENT_PLAN.md §40). *commit* names the commit
    that brought it into the repository, where the caller can ask git; the scorer on the server
    reads a working tree that is another user's and leaves it empty."""
    result = module.score_bytes(
        data, truth, participant=record["team"], submitted=record["received"]
    )
    # The two metrics under their own names: accuracy and macro_f1 for a classification,
    # hamming and macro_f1 for an inclusive one, mse and mae for a regression (METRICS in
    # tools/contest.py).
    first, second = module.metrics
    return {
        "team": record["team"],
        "key": record["key"],
        "id": record["id"],
        "commit": commit,
        "submitted": record["received"],
        first.key: result.score,
        second.key: result.score2,
        # The same two on the half of the test set the leaderboard shows (shown_half()).
        f"shown_{first.key}": result.shown_score,
        f"shown_{second.key}": result.shown_score2,
        "valid": result.valid,
        "problems": [
            {"key": p.key, "params": p.params} for p in result.problems
        ],
        "bytes": record["bytes"],
        "run": run,
    }


def write_table(
    path: Path,
    module: Any,
    rows: list[dict],
    mode: int | None = None,
    runs: list[Run] | None = None,
) -> bool:
    """Write the table of *module*'s competition in one step, so that a reader never sees half
    of it. Returns whether the file changed. The table names the contract its rows were scored
    under: a table of another contract is not read (load_scores()). *mode*, where another user
    has to read it: set on the file itself, not left to the umask. *runs*, oldest first, are
    the competition's runs by number and beginning, never by seed: the moderation page says
    them from here (runs_of() in evaluate.py)."""
    contract = module.CONTRACT
    payload = {
        "competition": module.COMPETITION.slug,
        "n_test": contract.rows,
        "contract": contract.as_json(),
        # How many test cases the shown numbers are counted on: a table without them is not read.
        "shown": contract.rows // 2,
        "runs": [
            run.as_json() for run in (runs if runs is not None else [Run()])
        ],
        # A competition without a run (§43.6) says so: an empty list alone reads as run 1.
        **({"no_run": True} if runs == [] else {}),
        "scored": sorted(rows, key=lambda r: (r["key"], r["id"])),
    }
    content = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode(
        "utf-8"
    )
    if path.is_file() and path.read_bytes() == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_suffix(".json.tmp")
    with open(fresh, "wb") as out:
        if mode is not None:
            os.fchmod(out.fileno(), mode)
        out.write(content)
    fresh.replace(path)
    return True

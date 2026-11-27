"""Discarding by the rule of §4.9 on the server (DEVELOPMENT_PLAN.md §50): the scorer decides,
the worker carries it out.

A team keeps at most KEEP_PER_TEAM submissions: its KEEP_BEST best ranked and its newest. To
rank takes the labels, which only the scorer has; to remove takes the key, which only the worker
has. So the scorer writes, after every competition it scored, the list of what the rule
discards from what lies in the clone now: `<discards>/<slug>.json`, in a directory only it may
write to and the worker may read. The worker reads the lists on each run and removes, in one
commit per competition, what they name and what still lies in its tree. A discarded submission
leaves the current state of the repository and stays in its history: discarded, not erased, as
texte/datenschutz-abgabe-an.html says. Erasing is service/erasure.py.

The worker takes a list's word for no more than a request's (§19.10, §23): a list is a file of a
known shape under a name that is a slug, read through its directory's descriptor, every entry
checked like a request to erase, and the path built from the checked parts. Whatever a list
says, the worker never discards the newest submission of a team (the highest id in the tree),
and never anything that is not a submission in its tree. What a hostile list could still do is
discard what the rule would have kept, and that stays in the history.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import rules

from service import shape, teams

# A list is named after its competition; anything else in the directory is no list.
NAME = re.compile(r"([a-z0-9]+)\.json")
# One entry is a team's key and an id, some eighty bytes; a competition holds STORED_MAX at most.
MAX = 128 * rules.STORED_MAX
# For the worker, another user of the group: owner writes, group reads.
MODE = 0o640


def rank_of(row: dict) -> tuple:
    """The order of §4.9 among a team's valid submissions, best first. Within a run by the two
    metrics, then the earlier submission (§1.6): accuracy and macro F1, for an inclusive
    classification Hamming accuracy and macro F1, for a regression MSE and MAE, smaller first
    (§43.7, §47.2). Across runs the later run comes first: two runs are never ranked against
    each other (§40), and the one going is the one a team works on."""
    run = -row.get("run", 1)
    if "mse" in row:
        return (run, row["mse"], row["mae"], row["submitted"], row["id"])
    first = row["hamming"] if "hamming" in row else row["accuracy"]
    return (run, -first, -row["macro_f1"], row["submitted"], row["id"])


def to_drop(rows: list[dict]) -> list[dict]:
    """§4.9: a team keeps the KEEP_BEST best ranked of its submissions and, on top, the newest.

    A rejected submission has no rank and goes first, unless it is the newest, which always
    stays, so that its reason stays readable. So does one received before the first run of its
    competition (§43.6), which has no score: the scorer hands it in as rejected. The cap is per
    team, over all runs, as the privacy text says it.
    """
    by_team: dict[str, list[dict]] = {}
    for row in rows:
        by_team.setdefault(row["key"], []).append(row)
    dropped = []
    for group in by_team.values():
        ranked = sorted((r for r in group if r["valid"]), key=rank_of)
        newest = max(group, key=lambda r: (r["submitted"], r["id"]))
        keep = {r["id"] for r in ranked[: rules.KEEP_BEST]} | {newest["id"]}
        dropped += [r for r in group if r["id"] not in keep]
    return sorted(dropped, key=lambda r: (r["key"], r["id"]))


def entry_ok(entry: object) -> bool:
    """One entry of a list: a team's key and an id, checked as service/erasure.py checks them."""
    if not isinstance(entry, dict) or set(entry) != {"key", "id"}:
        return False
    key, sid = entry["key"], entry["id"]
    return (
        isinstance(key, str)
        and teams.normalise(key)[:2] == (key, key)
        and isinstance(sid, str)
        and bool(shape.SID.fullmatch(sid))
    )


def content(slug: str, rows: list[dict]) -> bytes:
    """The list of *slug* for the submissions in *rows*: what the rule discards."""
    drop = [{"key": row["key"], "id": row["id"]} for row in to_drop(rows)]
    return (
        json.dumps(
            {"competition": slug, "drop": drop}, indent=1, ensure_ascii=False
        )
        + "\n"
    ).encode("utf-8")


def write(directory: Path, slug: str, rows: list[dict]) -> bool:
    """Write the list of *slug* into *directory* in one rename, readable for the group.
    Returns whether it changed."""
    target = directory / f"{slug}.json"
    data = content(slug, rows)
    if target.is_file() and target.read_bytes() == data:
        return False
    fresh = directory / f".{slug}.json.new"
    with open(fresh, "wb") as out:
        os.fchmod(out.fileno(), MODE)
        out.write(data)
    os.replace(fresh, target)
    return True


def parse(name: str, data: bytes) -> list[tuple[str, str]] | None:
    """The (key, id) a list under the file name *name* asks to discard; None for what is no
    list: another name, other bytes, a competition that is not the one the name says, an entry
    of another shape."""
    found = NAME.fullmatch(name)
    if not found or not shape.SLUG.fullmatch(found.group(1)) or len(data) > MAX:
        return None
    try:
        record = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    if (
        not isinstance(record, dict)
        or set(record) != {"competition", "drop"}
        or record["competition"] != found.group(1)
        or not isinstance(record["drop"], list)
        or len(record["drop"]) > rules.STORED_MAX
        or not all(entry_ok(entry) for entry in record["drop"])
    ):
        return None
    return [(entry["key"], entry["id"]) for entry in record["drop"]]

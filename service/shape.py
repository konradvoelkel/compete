"""The shape of a submission on disk, for both sides of the queue.

The web process writes a queued submission, the worker reads it. The worker holds the key and the
web process faces the outside, so the worker does not take the web process's word for anything
(DEVELOPMENT_PLAN.md §19.10): every name it uses is matched here first. The web process uses the
same rules when it writes, so the two cannot drift apart.
"""

from __future__ import annotations

import re

import rules

# A competition's directory name, as in the address /api/<slug>/submit.
SLUG = re.compile(r"[a-z0-9]+")
# A submission's id: the second it was received and six hex digits (service/app.py).
SID = re.compile(r"\d{8}T\d{6}Z-[0-9a-f]{6}")
# The wording of the terms a submission accepted, by its date (rules.TERMS_VERSION).
TERMS = re.compile(r"\d{4}-\d{2}-\d{2}")
# The files with a fixed name, and how large each may be.
STORED = {"submission.csv": rules.CSV_MAX, "margins.csv": rules.MARGINS_MAX, "UMGEBUNG.md": rules.ENVIRONMENT_MAX}
CODE_DIR = "code"
META = "meta.json"
META_MAX = 8_000


def code_name_ok(name: str) -> bool:
    """A file name inside code/: a positive list of characters, flat, not hidden."""
    return (
        0 < len(name) <= rules.CODE_NAME_MAX_LEN
        and not name.startswith(".")
        and all(ch in rules.CODE_NAME_CHARS for ch in name)
    )


def cap_of(stored: str) -> int | None:
    """How large the file stored under this name may be; None for a name no submission has."""
    if stored in STORED:
        return STORED[stored]
    directory, slash, name = stored.partition("/")
    if directory == CODE_DIR and slash and code_name_ok(name):
        return rules.CODE_MAX
    return None

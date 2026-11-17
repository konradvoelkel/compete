"""Team names (DEVELOPMENT_PLAN.md §4.1): one free-text field that is three things at once -- the
key of the quota, a directory name in the submissions repository, and public text on the
leaderboard. So it is normalised once, here, and everything else uses the result.
"""

from __future__ import annotations

import unicodedata

import rules
from sitelib import Problem


def normalise(raw: str) -> tuple[str, str, list[Problem]]:
    """(what is shown, the key, problems).

    Shown: NFC, trimmed, runs of whitespace as one space. Key: the same, case-folded, so that
    "Team Alpha", "team  alpha" and "TEAM ALPHA " count as one team and land in one directory --
    also on a file system that does not tell upper from lower case. Allowed is a positive list:
    letters, digits, space, hyphen, underscore. No dot and no slash, so the key is a safe path
    segment by construction and not by escaping.
    """
    shown = " ".join(unicodedata.normalize("NFC", raw).split())
    if not shown:
        return "", "", [Problem("sub.team.empty")]
    if len(shown) > rules.TEAM_MAX_LEN:
        return "", "", [Problem("sub.team.long", {"n": rules.TEAM_MAX_LEN})]
    if any(not (ch.isalnum() or ch in rules.TEAM_EXTRA_CHARS) for ch in shown):
        return "", "", [Problem("sub.team.chars")]
    key = unicodedata.normalize("NFC", shown.casefold())
    return shown, key, []

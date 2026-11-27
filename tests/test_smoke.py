"""tools/smoke.py against the local stack (DEVELOPMENT_PLAN.md §49.4).

The smoke test is meant for the live site, and a tool that only ever runs by hand rots: here it
runs over the whole local stack, which sends the role's headers from the same mirror
(tools/dev.py), so a pass means it finds every page and does every step; and its judgement of
headers is held against spoiled answers.
"""

from __future__ import annotations

from typing import Any

import dev
import smoke
from conftest import IN_PYODIDE
from test_browser import developing  # noqa: F401  (a fixture)
from test_workflow import stack  # noqa: F401  (a fixture)

ROLE = {name.lower(): value for name, value in dev.HEADERS.items()}


def test_the_quick_pass_finds_every_page_and_nothing_wrong_on_the_local_stack(
    stack: Any,  # noqa: F811
) -> None:
    done = smoke.smoke(stack.url, quick=True)
    assert done.problems == []
    paths = {url.removeprefix(stack.url) for url in done.pages}
    assert {
        "/",
        "/en/",
        "/geomforms1/",
        "/geomforms1/check/",
        "/ueber/",
    } <= paths
    assert not any("/mod/" in path for path in paths)
    assert f"{stack.url}/geomforms1/data/sample_submission.csv" in done.files


@IN_PYODIDE
def test_the_whole_pass_runs_a_model_and_pages_through_the_pictures(
    developing: str,  # noqa: F811
) -> None:
    done = smoke.smoke(developing)
    assert done.problems == []
    assert smoke.Smoke.first_per_competition(done, "develop") == [
        f"{developing}/geomforms1/develop/"
    ]


def test_an_answer_without_the_roles_headers_is_reported() -> None:
    origin = "https://compete.example"
    good = {**ROLE, "content-security-policy": dev.NARROW}
    assert smoke.header_problems(origin, origin + "/", good) == [
        "/: strict-transport-security missing"
    ]
    good["strict-transport-security"] = "max-age=31536000"
    assert smoke.header_problems(origin, origin + "/", good) == []

    spoiled = {
        name: value
        for name, value in good.items()
        if name != "cross-origin-resource-policy"
    }
    assert smoke.header_problems(origin, origin + "/", spoiled) == [
        "/: cross-origin-resource-policy: 'missing', not 'same-origin'"
    ]
    # The narrow line on a check page is a difference between the mirror and the server.
    assert smoke.header_problems(
        origin, origin + "/geomforms1/check/", good
    ) == [
        f"/geomforms1/check/: content-security-policy: {dev.NARROW!r}, not {dev.CHECK!r}"
    ]
    assert smoke.header_problems(
        origin, origin + "/", {**good, "x-robots-tag": "noindex"}
    ) == ["/: x-robots-tag 'noindex'"]

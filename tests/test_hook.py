""".githooks/pre-push against .github/workflows/tests.yml.

"The hook runs what CI runs" is a sentence until something holds it: a step added to the workflow
and forgotten in the hook is a push that is green here and red there.
"""

from __future__ import annotations

import os
import re

from conftest import ROOT

HOOK = ROOT / ".githooks" / "pre-push"
WORKFLOW = ROOT / ".github" / "workflows" / "tests.yml"


def workflow_commands() -> list[str]:
    """Every command of every `run:` step, one-liners and `run: |` blocks alike."""
    commands, block_indent = [], None
    for line in WORKFLOW.read_text(encoding="utf-8").splitlines():
        indent = len(line) - len(line.lstrip())
        if block_indent is not None:
            if line.strip() and indent > block_indent:
                commands.append(line.strip())
                continue
            block_indent = None
        found = re.match(r"\s*(?:- )?run:\s*(.*)$", line)
        if not found:
            continue
        if found.group(1) in ("|", ">"):
            block_indent = indent
        elif found.group(1):
            commands.append(found.group(1))
    return commands


def test_the_workflow_is_read_at_all() -> None:
    assert workflow_commands() == [
        "uv sync --frozen",
        "uv run ruff check .",
        "uv run ruff format --check .",
        "uv run mypy .",
        "uv run ty check",
        "node --version",
        "uv run playwright install chromium-headless-shell",
        "uv run python tools/fetch_pyodide.py",
        "uv run pytest",
    ]


def test_the_hook_runs_every_command_of_the_workflow_in_order() -> None:
    hook = [
        line.strip() for line in HOOK.read_text(encoding="utf-8").splitlines()
    ]
    hook = [line for line in hook if line and not line.startswith("#")]
    positions = []
    for command in workflow_commands():
        # The hook may add flags that only change the noise (--quiet), never drop a word.
        matches = [
            n
            for n, line in enumerate(hook)
            if line == command or line.startswith(command + " ")
        ]
        assert matches, f"the hook does not run: {command}"
        positions.append(matches[0])
    assert positions == sorted(positions)
    assert "set -euo pipefail" in hook


def test_the_hook_is_executable() -> None:
    assert os.access(HOOK, os.X_OK)

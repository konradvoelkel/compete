"""What goes to the server for the submit service: the list of files, the pinned requirements,
and the script that ships them.

The script itself cannot run here (it needs the server). What can be held: that the list is
complete and carries no label, that the service starts from exactly these files without
scikit-learn, and that the script refuses the one value of DRY_RUN that looks like a real run.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys

import app_files
import pytest
from conftest import ROOT, csv_bytes, form

SCRIPT = ROOT / "site" / "deploy-app.sh"
REQUIREMENTS = ROOT / "service" / "requirements.txt"

# Run inside a copy of the shipped files only. scikit-learn is installed on this machine, so it
# is made unimportable: the server does not have it, and the service must not want it. The same
# for pandas, which the server had until the evaluator moved to polars.
ISOLATED = """
import json, sys
sys.modules["sklearn"] = None
sys.modules["pandas"] = None
from pathlib import Path
import service.mod, service.web, service.worker
from service.app import App
from service.store import Store
import sitelib

assert Path(sitelib.ROOT).resolve() == Path.cwd().resolve(), sitelib.ROOT
app = App(Store(Path(sys.argv[1])), sitelib.load_site())
content_type, body = sys.argv[2], Path(sys.argv[3]).read_bytes()
response = app.submit("geomforms1", content_type, body)
queued = sorted(p.name for p in (Path(sys.argv[1]) / "queue").iterdir())
heavy = sorted(m for m in sys.modules if m.split(".")[0] in ("sklearn", "scipy", "pytest"))
print(json.dumps({"status": response.status, "queued": len(queued), "modules": heavy}))
"""


def test_the_list_is_whole_and_carries_no_label():
    listed = app_files.files()
    assert listed == sorted(set(listed)) and app_files.problems() == []
    for rel in listed:
        assert (ROOT / rel).is_file(), rel
        assert "ground_truth" not in rel and not rel.startswith(("tests/", ".")), rel
        # The one table that may ship is the published one (tests/test_mod.py); nothing else by that name.
        assert "scores" not in rel or rel.endswith("/data/scores.json"), rel
        # What scores stays on the owner's machine.
        assert "moderate" not in rel and "dev.py" not in rel, rel
    # Every module of the package is on the list by name; a new one has to be entered.
    assert {p.relative_to(ROOT).as_posix() for p in (ROOT / "service").glob("*.py")} <= set(listed)


def test_a_label_file_on_the_list_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(app_files, "SETTINGS", ("site/site.env", "geomforms1/data/ground_truth.csv"))
    assert any("hidden labels must not be shipped" in line for line in app_files.problems())
    with pytest.raises(SystemExit, match="refusing this list"):
        app_files.copy(tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_the_content_of_the_labels_on_the_list_is_refused(tmp_path, monkeypatch, labels, ev):
    """The gate reads content, not only names: a copy of the labels under another name is caught."""
    truth = tmp_path / "truth.csv"
    truth.write_text("id,label\n" + "".join(f"{i},{x}\n" for i, x in labels.items()), encoding="utf-8")
    monkeypatch.setenv("GROUND_TRUTH_PATH", str(truth))
    leak = ROOT / "service" / "leak-for-test.txt"
    leak.write_bytes(b"prefix\n" + truth.read_bytes())
    try:
        monkeypatch.setattr(app_files, "SETTINGS", ("site/site.env", "service/leak-for-test.txt"))
        assert any("contains the content of truth.csv" in line for line in app_files.problems())
    finally:
        leak.unlink()


def test_the_service_starts_from_exactly_the_shipped_files_and_without_scikit_learn(tmp_path, ids):
    copy = tmp_path / "app"
    assert app_files.copy(copy) == app_files.files()
    assert sorted(p.relative_to(copy).as_posix() for p in copy.rglob("*") if p.is_file()) == app_files.files()

    import rules

    fields = {"team": "Team Server", "terms": rules.TERMS_VERSION}
    content_type, body = form(fields, [("submission", "s.csv", csv_bytes((i, "square") for i in ids))])
    (tmp_path / "body").write_bytes(body)
    (tmp_path / "probe.py").write_text(ISOLATED, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "GROUND_TRUTH_PATH")}
    run = subprocess.run(
        [sys.executable, str(tmp_path / "probe.py"), str(tmp_path / "state"), content_type, str(tmp_path / "body")],
        cwd=copy,
        env={**env, "PYTHONPATH": str(copy), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert run.returncode == 0, run.stderr
    assert run.stdout.strip() == '{"status": 200, "queued": 1, "modules": ["sklearn"]}', run.stdout
    # "sklearn" is there only as the None that blocks it; nothing was written into the copy.
    assert sorted(p.relative_to(copy).as_posix() for p in copy.rglob("*") if p.is_file()) == app_files.files()


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is not on the path")
def test_the_requirements_are_the_lockfiles_service_group():
    """service/requirements.txt is output. Changing a dependency means: uv lock, then the export
    command in the file's own header."""
    header = REQUIREMENTS.read_text(encoding="utf-8").splitlines()[1]
    command = header.removeprefix("#").split()
    assert command[:4] == ["uv", "export", "--frozen", "--only-group"] and command[-2:] == [
        "-o",
        "service/requirements.txt",
    ]
    fresh = subprocess.run(command[:-2], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    current = REQUIREMENTS.read_text(encoding="utf-8")
    assert fresh.splitlines()[2:] == current.splitlines()[2:]
    names = re.findall(r"^([a-z0-9_-]+)==", current, re.MULTILINE)
    assert {"polars", "numpy"} <= set(names) and not {"pandas", "scikit-learn", "scipy"} & set(names)
    # Every requirement is pinned by hash, or `uv pip sync --require-hashes` would refuse it.
    assert all("--hash=sha256:" in block for block in current.split("\n\n") if "==" in block)
    assert current.count("==") == len(names)


def test_the_script_is_sound_and_refuses_a_dry_run_that_is_not_one(tmp_path):
    assert os.access(SCRIPT, os.X_OK)
    assert subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True).returncode == 0
    for value in ("0", "no", "true"):
        run = subprocess.run(
            [str(SCRIPT)], env={**os.environ, "DRY_RUN": value}, capture_output=True, text=True, timeout=20
        )
        assert run.returncode == 2 and "DRY_RUN kennt nur den Wert 1" in run.stderr, (value, run.stderr)
        assert run.stdout == ""
    text = SCRIPT.read_text(encoding="utf-8")
    # The canonical line (Playbook §3.10), and nothing piped behind rsync.
    assert "rsync -a" in text and "--chmod=D755,F644 --delete --itemize-changes ${DRY_RUN:+--dry-run}" in text
    calls = [line for line in text.splitlines() if line.lstrip().startswith("rsync ")]
    assert len(calls) == 1 and "--no-perms" not in calls[0] and "|" not in calls[0]
    assert "tools/app_files.py --copy" in text and "--require-hashes" in text and "UV_PYTHON_DOWNLOADS=never" in text
    # The moderation page is loaded in the same check as the rest, and restarted only where the
    # role has set it up: before that, the unit does not exist and the script must not fail on it.
    assert "import service.app, service.mod, service.score, service.web, service.worker" in text
    # The scorer runs once with the new code, where the role has set its unit up.
    assert "sudo systemctl start compete-score" in text and "systemctl cat compete-score" in text
    assert "systemctl cat compete-mod" in text and "sudo systemctl restart compete-mod" in text

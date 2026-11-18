"""What goes to the server for the submit service: the list of files, the pinned requirements,
and the script that ships them.

The script itself cannot run here (it needs the server). What can be held: that the list is
complete and carries no label, that the service starts from exactly these files without
scikit-learn, and that the script refuses the one value of DRY_RUN that looks like a real run.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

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

# The tasks of a service process besides its handlers, whatever the machine has. Measured on
# Linux with polars 2.1 and numpy 2: ten to fourteen. (The libraries let two or three threads go
# when nothing is read for a while and start them again with the next file.) Without the caps
# in service/__init__.py a process had 15 on 2 CPUs, 23 on 4 and 71 on 16. The limit on tasks of
# a unit is held against this plus one per handler (AT_ONCE in service/web.py).
OWN_TASKS = 16

# Started as the server starts them, on the first CPUs this process may use. The affinity is
# set before anything is imported: both libraries count the CPUs when they are loaded.
COUNTING = """
import json, os, sys
os.sched_setaffinity(0, set(sorted(os.sched_getaffinity(0))[: int(sys.argv[2])]))
from pathlib import Path
import service
import numpy
after_numpy = len(os.listdir("/proc/self/task"))
import service.mod, service.score, service.web, service.worker
from service.app import App
from service.store import Store
import sitelib
import polars

app = App(Store(Path(sys.argv[1])), sitelib.load_site())
module = app.competitions["geomforms1"]
contract = module.CONTRACT
good = contract.write(0 for _ in range(contract.rows))
assert module.check_submission(good) == []
# What the scorer does with every valid file, and what starts the libraries' threads.
assert len(contract.values(good)) == contract.rows
tasks = len(os.listdir("/proc/self/task"))
print(json.dumps({"numpy": after_numpy, "pool": polars.thread_pool_size(), "tasks": tasks}))
"""

# What the libraries add while many callers have polars read a file at the same moment:
# measured 1 to 2 with the lock in tools/contract.py and up to 6 without it (32 callers). Before
# the contract, when polars also read the files that are not valid, it was up to 19.
SPARE = 4

# Every Python thread stays alive while the tasks are counted, so the difference is the
# libraries' own.
CROWD = """
import json, os, sys, threading
os.sched_setaffinity(0, set(sorted(os.sched_getaffinity(0))[: int(sys.argv[2])]))
from pathlib import Path
from service.app import App
from service.store import Store
import sitelib

app = App(Store(Path(sys.argv[1])), sitelib.load_site())
contract = app.competitions["geomforms1"].CONTRACT
good = contract.write(n % 2 for n in range(contract.rows))
crlf = good.replace(b"\\n", b"\\r\\n")

def foreign():
    return len(os.listdir("/proc/self/task")) - threading.active_count()

callers, turns = 32, 40
before, seen = foreign(), []
go, done = threading.Barrier(callers), threading.Event()

def work(n):
    go.wait()
    for turn in range(turns):
        contract.values((good, crlf)[(n + turn) % 2])
        seen.append(foreign())
    done.wait()

crowd = [threading.Thread(target=work, args=(n,)) for n in range(callers)]
for thread in crowd:
    thread.start()
while len(seen) < callers * turns:
    done.wait(0.01)
print(json.dumps({"before": before, "more": max(seen) - before}))
done.set()
"""

WORKER_ALONE = """
import json, os, sys
import service.erasure, service.history, service.worker
heavy = sorted(m for m in sys.modules if m.split(".")[0] in ("polars", "numpy", "build"))
print(json.dumps({"modules": heavy, "tasks": len(os.listdir("/proc/self/task"))}))
"""


def shipped(
    tmp_path: Path, script: str, *args: str, env: dict[str, str] | None = None
) -> dict:
    """What a script prints as JSON when it runs inside a copy of the shipped files, with no
    thread setting of this shell in its way."""
    copy = tmp_path / "app"
    if not copy.is_dir():
        app_files.copy(copy)
    probe = tmp_path / "probe.py"
    probe.write_text(script, encoding="utf-8")
    kept = {
        name: value
        for name, value in os.environ.items()
        if name not in ("PYTHONPATH", "GROUND_TRUTH_PATH")
        and "THREADS" not in name
    }
    run = subprocess.run(
        [sys.executable, str(probe), *args],
        cwd=copy,
        env={
            **kept,
            "PYTHONPATH": str(copy),
            "PYTHONDONTWRITEBYTECODE": "1",
            **(env or {}),
        },
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_the_list_is_whole_and_carries_no_label() -> None:
    listed = app_files.files()
    assert listed == sorted(set(listed)) and app_files.problems() == []
    for rel in listed:
        assert (ROOT / rel).is_file(), rel
        assert "ground_truth" not in rel and not rel.startswith(
            ("tests/", ".")
        ), rel
        # The one table that may ship is the published one (tests/test_mod.py); nothing else by that name.
        assert "scores" not in rel or rel.endswith("/data/scores.json"), rel
        # What scores stays on the owner's machine.
        assert "moderate" not in rel and "dev.py" not in rel, rel
    # Every module of the package is on the list by name; a new one has to be entered.
    assert {
        p.relative_to(ROOT).as_posix() for p in (ROOT / "service").glob("*.py")
    } <= set(listed)


def test_a_label_file_on_the_list_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        app_files,
        "SETTINGS",
        ("site/site.env", "geomforms1/data/ground_truth.csv"),
    )
    assert any(
        "hidden labels must not be shipped" in line
        for line in app_files.problems()
    )
    with pytest.raises(SystemExit, match="refusing this list"):
        app_files.copy(tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_the_content_of_the_labels_on_the_list_is_refused(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    labels: dict[int, int],
    ev: ModuleType,
) -> None:
    """The gate reads content, not only names: a copy of the labels under another name is caught."""
    truth = tmp_path / "truth.csv"
    truth.write_text(
        "index,class\n" + "".join(f"{i},{x}\n" for i, x in labels.items()),
        encoding="utf-8",
    )
    monkeypatch.setenv("GROUND_TRUTH_PATH", str(truth))
    leak = ROOT / "service" / "leak-for-test.txt"
    leak.write_bytes(b"prefix\n" + truth.read_bytes())
    try:
        monkeypatch.setattr(
            app_files,
            "SETTINGS",
            ("site/site.env", "service/leak-for-test.txt"),
        )
        assert any(
            "contains the content of truth.csv" in line
            for line in app_files.problems()
        )
    finally:
        leak.unlink()


def test_the_service_starts_from_exactly_the_shipped_files_and_without_scikit_learn(
    tmp_path: Path, ids: list[int]
) -> None:
    copy = tmp_path / "app"
    assert app_files.copy(copy) == app_files.files()
    assert (
        sorted(
            p.relative_to(copy).as_posix()
            for p in copy.rglob("*")
            if p.is_file()
        )
        == app_files.files()
    )

    import rules

    fields = {"team": "Team Server", "terms": rules.TERMS_VERSION}
    content_type, body = form(
        fields, [("submission", "s.csv", csv_bytes((i, 1) for i in ids))]
    )
    (tmp_path / "body").write_bytes(body)
    (tmp_path / "probe.py").write_text(ISOLATED, encoding="utf-8")
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("PYTHONPATH", "GROUND_TRUTH_PATH")
    }
    run = subprocess.run(
        [
            sys.executable,
            str(tmp_path / "probe.py"),
            str(tmp_path / "state"),
            content_type,
            str(tmp_path / "body"),
        ],
        cwd=copy,
        env={**env, "PYTHONPATH": str(copy), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert run.returncode == 0, run.stderr
    assert (
        run.stdout.strip()
        == '{"status": 200, "queued": 1, "modules": ["sklearn"]}'
    ), run.stdout
    # "sklearn" is there only as the None that blocks it; nothing was written into the copy.
    assert (
        sorted(
            p.relative_to(copy).as_posix()
            for p in copy.rglob("*")
            if p.is_file()
        )
        == app_files.files()
    )


@pytest.mark.skipif(
    not hasattr(os, "sched_setaffinity"),
    reason="needs Linux: affinity and /proc",
)
def test_the_service_starts_no_thread_per_cpu(tmp_path: Path) -> None:
    """polars and numpy's OpenBLAS each start threads by the number of CPUs, and the units on
    the server have a limit on tasks: at that limit polars does not refuse a request, it
    panics and the process is gone (found in the server repository's VM, 2026-11-18)."""
    available = len(os.sched_getaffinity(0))
    for cpus in sorted({min(2, available), available}):
        found = shipped(
            tmp_path, COUNTING, str(tmp_path / f"state-{cpus}"), str(cpus)
        )
        # numpy alone starts a thread per further CPU, and polars a pool as large as the machine.
        assert found["numpy"] == 1 and found["pool"] == 1, (cpus, found)
        assert found["tasks"] <= OWN_TASKS, (cpus, found)


@pytest.mark.skipif(
    not hasattr(os, "sched_setaffinity"),
    reason="needs Linux: affinity and /proc",
)
def test_a_thread_setting_of_the_unit_wins_over_the_services_own(
    tmp_path: Path,
) -> None:
    available = len(os.sched_getaffinity(0))
    asked = {"POLARS_MAX_THREADS": "2"}
    found = shipped(
        tmp_path, COUNTING, str(tmp_path / "state"), str(available), env=asked
    )
    assert found["pool"] == 2, found


@pytest.mark.skipif(
    not hasattr(os, "sched_setaffinity"),
    reason="needs Linux: affinity and /proc",
)
def test_a_crowd_of_callers_starts_hardly_a_thread_more(tmp_path: Path) -> None:
    """polars starts a further thread for every caller that reads a CSV at the same moment.
    With one reader at a time (READING in tools/contract.py) a process stays within OWN_TASKS
    under any number of callers (DEVELOPMENT_PLAN.md §24.10)."""
    available = len(os.sched_getaffinity(0))
    for cpus in sorted({min(2, available), available}):
        found = shipped(
            tmp_path, CROWD, str(tmp_path / f"state-{cpus}"), str(cpus)
        )
        assert found["more"] <= SPARE, (cpus, found)
        # One more for the thread the process itself is.
        assert found["before"] + found["more"] + 1 <= OWN_TASKS, (cpus, found)


def test_the_worker_loads_neither_polars_nor_numpy(tmp_path: Path) -> None:
    """The process with the key reads no table: it has one task and nothing to cap."""
    assert shipped(tmp_path, WORKER_ALONE) == {"modules": [], "tasks": 1}


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is not on the path")
def test_the_requirements_are_the_lockfiles_service_group() -> None:
    """service/requirements.txt is output. Changing a dependency means: uv lock, then the export
    command in the file's own header."""
    header = REQUIREMENTS.read_text(encoding="utf-8").splitlines()[1]
    command = header.removeprefix("#").split()
    assert command[:4] == [
        "uv",
        "export",
        "--frozen",
        "--only-group",
    ] and command[-2:] == [
        "-o",
        "service/requirements.txt",
    ]
    fresh = subprocess.run(
        command[:-2], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    current = REQUIREMENTS.read_text(encoding="utf-8")
    assert fresh.splitlines()[2:] == current.splitlines()[2:]
    names = re.findall(r"^([a-z0-9_-]+)==", current, re.MULTILINE)
    assert {"polars", "numpy"} <= set(names) and not {
        "pandas",
        "scikit-learn",
        "scipy",
    } & set(names)
    # Every requirement is pinned by hash, or `uv pip sync --require-hashes` would refuse it.
    assert all(
        "--hash=sha256:" in block
        for block in current.split("\n\n")
        if "==" in block
    )
    assert current.count("==") == len(names)


def test_the_script_is_sound_and_refuses_a_dry_run_that_is_not_one(
    tmp_path: Path,
) -> None:
    assert os.access(SCRIPT, os.X_OK)
    assert (
        subprocess.run(
            ["bash", "-n", str(SCRIPT)], capture_output=True
        ).returncode
        == 0
    )
    for value in ("0", "no", "true"):
        run = subprocess.run(
            [str(SCRIPT)],
            env={**os.environ, "DRY_RUN": value},
            capture_output=True,
            text=True,
            timeout=20,
        )
        assert (
            run.returncode == 2 and "DRY_RUN kennt nur den Wert 1" in run.stderr
        ), (value, run.stderr)
        assert run.stdout == ""
    text = SCRIPT.read_text(encoding="utf-8")
    # The canonical line (Playbook §3.10), and nothing piped behind rsync.
    assert (
        "rsync -a" in text
        and "--chmod=D755,F644 --delete --itemize-changes ${DRY_RUN:+--dry-run}"
        in text
    )
    calls = [
        line for line in text.splitlines() if line.lstrip().startswith("rsync ")
    ]
    assert (
        len(calls) == 1 and "--no-perms" not in calls[0] and "|" not in calls[0]
    )
    assert (
        "tools/app_files.py --copy" in text
        and "--require-hashes" in text
        and "UV_PYTHON_DOWNLOADS=never" in text
    )
    # The moderation page is loaded in the same check as the rest, and restarted only where the
    # role has set it up: before that, the unit does not exist and the script must not fail on it.
    assert (
        "import service.app, service.mod, service.score, service.web, service.worker"
        in text
    )
    # The scorer runs once with the new code, where the role has set its unit up.
    assert (
        "sudo systemctl start compete-score" in text
        and "systemctl cat compete-score" in text
    )
    assert (
        "systemctl cat compete-mod" in text
        and "sudo systemctl restart compete-mod" in text
    )

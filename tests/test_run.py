"""Variant B of submitting: the predictions are made in the browser, from the code handed in
(DEVELOPMENT_PLAN.md §26).

Held here, without a browser: the guess program, web/runner.js under Node with the pinned
Pyodide (skipped where it is not installed, CI included), the pinning of the distribution, and
the policy the worker's script is served with. What the switch builds is in tests/test_build.py,
the way to the leaderboard in tests/test_workflow.py. What a browser does with web/run.js was
tried by hand (§26.6).
"""

from __future__ import annotations

from pathlib import Path

import dev
import pyodide_files
import pytest
import sitelib
from conftest import IN_PYODIDE, fake_distribution, guess_source, run_program

# Not 7: tests/conftest.py draws its labels with random.Random(7), and the program with that
# seed draws the very same numbers. It would guess every label.
SEEDS = (1, 2, 3)
EITHER = ["cpython", pytest.param("pyodide", marks=IN_PYODIDE)]


def accuracy(ev, data: bytes, labels: dict[int, int]) -> float:
    guessed = ev.CONTRACT.values(data).to_list()
    return sum(guessed[index] == label for index, label in labels.items()) / len(labels)


@pytest.mark.parametrize("how", EITHER)
def test_the_guess_program_writes_a_valid_file_and_about_half_of_it_is_right(
    how: str, ev, labels: dict[int, int], small_data: Path, tmp_path: Path
) -> None:
    seen = set()
    for seed in SEEDS:
        work = tmp_path / str(seed)
        done = run_program(how, {"guess.py": guess_source(seed)}, work, small_data)
        assert done.returncode == 0, done.stderr
        assert f"seed {seed}: {ev.CONTRACT.rows} lines" in done.stdout
        data = (work / "submission.csv").read_bytes()
        assert ev.CONTRACT.check(data) == []
        # Five standard deviations of a guess over this many test cases (0.0079 each).
        assert abs(accuracy(ev, data, labels) - 0.5) < 0.04
        seen.add(data)
    assert len(seen) == len(SEEDS)


def test_the_tests_own_labels_are_one_seed_of_the_program(ev, labels: dict[int, int], small_data: Path, tmp_path: Path):
    """Why SEEDS leaves a number out: a guess is only a guess against labels drawn another way."""
    done = run_program("cpython", {"guess.py": guess_source(7)}, tmp_path, small_data)
    assert done.returncode == 0, done.stderr
    assert accuracy(ev, (tmp_path / "submission.csv").read_bytes(), labels) == 1.0


@IN_PYODIDE
def test_pyodide_writes_the_very_file_cpython_writes(small_data: Path, tmp_path: Path) -> None:
    """The reason the draw comes from Python's own generator: a file made in the browser can be
    made again anywhere, from the code that came with it."""
    for seed in (1, 20261118):
        files = {"guess.py": guess_source(seed)}
        for how in ("cpython", "pyodide"):
            done = run_program(how, files, tmp_path / f"{how}-{seed}", small_data)
            assert done.returncode == 0, done.stderr
        here = (tmp_path / f"cpython-{seed}" / "submission.csv").read_bytes()
        assert (tmp_path / f"pyodide-{seed}" / "submission.csv").read_bytes() == here


@IN_PYODIDE
def test_the_runner_says_which_versions_made_the_file(small_data: Path, tmp_path: Path) -> None:
    done = run_program("pyodide", {"guess.py": guess_source(1)}, tmp_path, small_data)
    said = done.stderr.splitlines()[-1]
    assert f'"pyodide":"{pyodide_files.VERSION}"' in said and f'"python":"{pyodide_files.PYTHON}"' in said
    assert f'"numpy":"{pyodide_files.versions()["numpy"]}"' in said and '"wrote":["submission.csv"]' in said


@IN_PYODIDE
def test_a_program_that_fails_says_where_in_its_own_files_and_hands_back_nothing(tmp_path: Path) -> None:
    files = {
        "main.py": b"import helper\nprint('before')\nhelper.go()\n",
        "helper.py": b"def go():\n    open('submission.csv', 'w').write('half')\n    raise ValueError('nein')\n",
    }
    done = run_program("pyodide", files, tmp_path / "work")
    assert done.returncode == 1 and done.stdout == "before\n"
    assert 'File "/work/main.py", line 3' in done.stderr and 'File "/work/helper.py", line 3' in done.stderr
    assert done.stderr.rstrip().endswith("ValueError: nein")
    # Nothing of the machinery around the program: neither runpy nor Pyodide's own frames.
    assert "runpy" not in done.stderr and "_pyodide" not in done.stderr
    assert not (tmp_path / "work" / "submission.csv").exists()


@IN_PYODIDE
@pytest.mark.parametrize(
    ("source", "said"),
    [
        (b"import scipy\n", "ModuleNotFoundError: No module named 'scipy'"),
        (b"import torch\n", "ModuleNotFoundError: No module named 'torch'"),
        (b"def f(:\n", "SyntaxError"),
        (b"import sys\nsys.exit(3)\n", "runner: exit status 3"),
        (b"raise SystemExit('nein')\n", "runner: exit status nein"),
    ],
)
def test_a_program_that_does_not_run_to_its_end_has_not_run(source: bytes, said: str, tmp_path: Path) -> None:
    """Only the packages named in the job are loaded, and they lie next to Pyodide: an import
    of anything else fails as on a machine without a network, it is not fetched."""
    done = run_program("pyodide", {"main.py": source}, tmp_path)
    assert done.returncode == 1 and said in done.stderr


@IN_PYODIDE
def test_a_program_may_end_itself_with_status_zero(tmp_path: Path) -> None:
    source = b"import sys\nopen('submission.csv', 'w').write('index,class\\n')\nsys.exit(0)\n"
    done = run_program("pyodide", {"main.py": source}, tmp_path)
    assert done.returncode == 0 and (tmp_path / "submission.csv").read_bytes() == b"index,class\n"


def test_only_the_pinned_distribution_is_installed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = fake_distribution(tmp_path / "from", monkeypatch)
    (source / "something-else.js").write_bytes(b"not on the list")
    target = tmp_path / "vendor"
    assert not pyodide_files.installed(target)
    names = pyodide_files.install(source, target)
    assert names == sorted([*pyodide_files.PINS, "numpy-0.whl"])
    assert sorted(path.name for path in target.iterdir()) == names and pyodide_files.installed(target)
    assert pyodide_files.versions(target) == {"numpy": "0"}


@pytest.mark.parametrize(
    ("name", "said"),
    [
        ("pyodide.asm.wasm", "pyodide.asm.wasm: not the pinned content"),
        (pyodide_files.LOCK, "pyodide-lock.json: not the pinned content"),
        # The wheel has no pin of its own: the lock file names its hash, and the lock is pinned.
        ("numpy-0.whl", "numpy-0.whl: not the content the lock file names"),
    ],
)
def test_a_distribution_with_one_other_file_is_not_installed(
    name: str, said: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = fake_distribution(tmp_path / "from", monkeypatch)
    (source / name).write_bytes(b"something else")
    assert pyodide_files.problems(source) == [said]
    with pytest.raises(SystemExit, match="is not Pyodide"):
        pyodide_files.install(source, tmp_path / "vendor")
    assert not (tmp_path / "vendor").exists()
    (source / name).unlink()
    assert pyodide_files.problems(source) == [
        f"{name}: missing" + (" (package numpy)" if name.endswith(".whl") else "")
    ]


def test_the_size_the_page_names_is_the_size_of_the_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = fake_distribution(tmp_path / "from", monkeypatch)
    monkeypatch.setattr(pyodide_files, "DOWNLOAD_MB", 26)
    assert pyodide_files.problems(source) == ["DOWNLOAD_MB says 26, the files weigh 0 MB"]


@pytest.mark.skipif(not pyodide_files.VENDOR.is_dir(), reason="no vendor/pyodide/ on this machine")
def test_what_lies_in_vendor_is_the_pinned_distribution() -> None:
    assert pyodide_files.problems() == []


def test_webassembly_is_allowed_in_the_worker_and_on_no_page() -> None:
    """A worker is held to the policy its own script came with (measured in Chromium,
    DEVELOPMENT_PLAN.md §26.4). So the submit page keeps the line it had, and the one file that
    compiles WebAssembly gets the narrow line plus what a worker needs: its own scripts,
    WebAssembly, and loading from its own origin. The line is the one the live server sent on
    2026-11-18 (§26.7), character for character."""
    worker = dev.csp_for(sitelib.RUNNER_PATH)
    assert worker == (
        "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'; style-src 'self'; "
        "img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    )
    pages = ["/", "/en/", "/geomforms1/", "/geomforms1/check/", "/geomforms1/submit/", "/geomforms1/en/submit/"]
    for path in [*pages, "/assets/run.js", "/assets/check.js", sitelib.PYODIDE_PATH + "pyodide.js"]:
        assert "wasm" not in dev.csp_for(path) and "unsafe" not in dev.csp_for(path), path
    assert dev.csp_for("/geomforms1/submit/") == dev.SUBMIT

"""Variant B of submitting: the predictions are made in the browser, from the code handed in
(DEVELOPMENT_PLAN.md §26, §27).

Held here, without a browser: what a model gets and has to return (web/harness.py), run by
web/runner.js under Node with the pinned Pyodide and the shim that answers to `import torch`
(skipped where they are not installed, CI included); the two example models; the pinning of the
distribution and of the shim; and the policies the worker's script and the page are served
with. What the switch builds is in tests/test_build.py, the way to the leaderboard in
tests/test_workflow.py. What a browser does with web/develop.js was tried by hand (§27).
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import io
import json
import os
import random
import subprocess
import sys
import tarfile
from pathlib import Path
from types import ModuleType

import dev
import numpy as np
import pyodide_files
import pytest
import sitelib
from conftest import (
    HARNESS,
    IN_PYODIDE,
    NULLEN,
    ZEROS,
    csv_bytes,
    ended,
    fake_distribution,
    guess_source,
    guessed,
    run_model,
    turned,
)

# Not 7: tests/conftest.py draws its labels with random.Random(7), and the guess model with that
# seed draws the very same numbers. It would guess every label.
SEEDS = (1, 2, 3)


def accuracy(ev: ModuleType, data: bytes, labels: dict[int, int]) -> float:
    predicted = ev.CONTRACT.values(data).to_list()
    return sum(
        predicted[index] == label for index, label in labels.items()
    ) / len(labels)


def model(body: str) -> bytes:
    """A model file: torch imported, then *body*."""
    return ("import torch\n\n" + body).encode("utf-8")


@IN_PYODIDE
@pytest.mark.parametrize("example", [ZEROS, NULLEN], ids=["en", "de"])
def test_the_example_model_predicts_class_zero_for_every_picture(
    example: Path, ev: ModuleType, small_data: Path, tmp_path: Path
) -> None:
    """The smallest valid model, the one the page shows and puts into its editor."""
    done = run_model(
        example.read_bytes(), tmp_path, small_data, ev.CONTRACT.header
    )
    assert done.returncode == 0, done.stderr
    data = (tmp_path / "submission.csv").read_bytes()
    assert data == csv_bytes((index, 0) for index in range(ev.CONTRACT.rows))
    assert ev.CONTRACT.check(data) == []


def without_sentences(source: str) -> str:
    """The code of *source* with every docstring taken out."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Module | ast.FunctionDef | ast.ClassDef)
            and ast.get_docstring(node) is not None
        ):
            node.body = node.body[1:] or [ast.Pass()]
    return ast.dump(tree)


def test_the_example_is_one_model_in_every_language_of_the_competition(
    ev: ModuleType,
) -> None:
    """The page shows the example in its own language. Two files, so two chances to drift:
    their code is the same, only the sentences differ."""
    examples = ev.COMPETITION.example
    assert set(examples) == set(ev.COMPETITION.languages)
    sources = {
        lang: (sitelib.ROOT / "geomforms1" / name).read_text(encoding="utf-8")
        for lang, name in examples.items()
    }
    assert len({without_sentences(source) for source in sources.values()}) == 1
    assert len(set(sources.values())) == len(sources)


@IN_PYODIDE
def test_the_guess_model_makes_a_valid_file_and_about_half_of_it_is_right(
    ev: ModuleType, labels: dict[int, int], small_data: Path, tmp_path: Path
) -> None:
    seen = set()
    for seed in SEEDS:
        work = tmp_path / str(seed)
        done = run_model(
            guess_source(seed), work, small_data, ev.CONTRACT.header
        )
        assert done.returncode == 0, done.stderr
        data = (work / "submission.csv").read_bytes()
        assert ev.CONTRACT.check(data) == []
        # Five standard deviations of a guess over this many test cases (0.0079 each).
        assert abs(accuracy(ev, data, labels) - 0.5) < 0.04
        seen.add(data)
    assert len(seen) == len(SEEDS)


def test_the_tests_own_labels_are_one_seed_of_the_guess(
    ev: ModuleType, labels: dict[int, int]
) -> None:
    """Why SEEDS leaves a number out: a guess is only a guess against labels drawn another way."""
    assert accuracy(ev, guessed(7, ev.CONTRACT.rows), labels) == 1.0
    assert all(
        abs(accuracy(ev, guessed(seed, ev.CONTRACT.rows), labels) - 0.5) < 0.04
        for seed in SEEDS
    )


@IN_PYODIDE
def test_pyodide_draws_what_this_python_draws(
    ev: ModuleType, small_data: Path, tmp_path: Path
) -> None:
    """The reason the guess draws with Python's own generator: a file made in the browser can
    be made again anywhere, from the code that came with it."""
    for seed in (1, 20261118):
        done = run_model(
            guess_source(seed),
            tmp_path / str(seed),
            small_data,
            ev.CONTRACT.header,
        )
        assert done.returncode == 0, done.stderr
        assert (
            tmp_path / str(seed) / "submission.csv"
        ).read_bytes() == guessed(seed, ev.CONTRACT.rows)


@IN_PYODIDE
def test_the_runner_says_which_versions_made_the_file(
    small_data: Path, tmp_path: Path
) -> None:
    said = ended(run_model(ZEROS.read_bytes(), tmp_path, small_data))
    assert said["ok"] is True and said["wrote"] == ["submission.csv"]
    assert said["versions"]["pyodide"] == pyodide_files.VERSION
    assert said["versions"]["python"] == pyodide_files.PYTHON
    assert said["versions"]["numpy"] == pyodide_files.versions()["numpy"]
    assert said["versions"]["torch"].endswith("tinygrad-shim")


def pictures(
    path: Path, train: np.ndarray, classes: list[int], test: np.ndarray
) -> Path:
    np.savez_compressed(
        path, x_train=train, y_train=np.array(classes, np.uint8), x_test=test
    )
    return path


@IN_PYODIDE
def test_a_model_gets_what_the_page_says_it_gets(tmp_path: Path) -> None:
    """train() once with the training pictures and their classes, then predict() once with the
    test pictures: tensors of the types and shapes the page names, the bytes of the file
    divided by 255."""
    train = np.zeros((3, 2, 2), np.uint8)
    train[1], train[2] = 255, 51
    test = np.full((5, 2, 2), 102, np.uint8)
    data = pictures(tmp_path / "tiny.npz", train, [0, 1, 1], test)
    source = model(
        "calls = []\n\n\n"
        "def show(name, t):\n"
        "    a = t.numpy()\n"
        "    print(name, type(t).__name__, isinstance(t, torch.Tensor), a.dtype, a.shape, a.reshape(len(a), -1)[:, 0].tolist())\n"
        "\n\n"
        "def train(x, y):\n"
        "    calls.append('train')\n"
        "    show('x', x)\n"
        "    show('y', y)\n"
        "\n\n"
        "def predict(x):\n"
        "    calls.append('predict')\n"
        "    show('test', x)\n"
        "    print(calls)\n"
        "    return torch.ones(len(x), dtype=torch.long)\n"
    )
    done = run_model(source, tmp_path / "work", data)
    assert done.returncode == 0, done.stderr
    x, y, test_line, calls = done.stdout.splitlines()
    assert x.startswith(f"x Tensor True {sitelib.X_DTYPE} (3, 2, 2) ")
    assert [round(value, 6) for value in json.loads(x.split(") ", 1)[1])] == [
        0.0,
        1.0,
        0.2,
    ]
    assert y == f"y Tensor True {sitelib.Y_DTYPE} (3,) [0, 1, 1]"
    assert test_line.startswith(
        f"test Tensor True {sitelib.X_DTYPE} (5, 2, 2) "
    )
    assert calls == "['train', 'predict']"
    assert (tmp_path / "work" / "submission.csv").read_bytes() == csv_bytes(
        (index, 1) for index in range(5)
    )


def test_the_page_names_the_types_the_harness_hands_over() -> None:
    """Two places say what x and y are: the harness, which makes them, and the page, which
    describes them. The harness imports nothing at the top, so it can be read here."""
    spec = importlib.util.spec_from_file_location("harness", HARNESS)
    assert spec is not None and spec.loader is not None
    harness = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(harness)
    assert (harness.X_DTYPE, harness.Y_DTYPE, harness.X_SCALE) == (
        sitelib.X_DTYPE,
        sitelib.Y_DTYPE,
        sitelib.X_SCALE,
    )
    assert harness.FUNCTIONS == ("train", "predict")
    # Every way the harness refuses a model has its sentence on the page.
    source = HARNESS.read_text(encoding="utf-8")
    kinds = {
        kind
        for kind in sitelib.RUN_STATES
        if f'Refused("{kind}"' in source or f'"kind": "{kind}"' in source
    }
    assert kinds == {"missing", "type", "shape", "dtype", "exit"}


TRAIN = "def train(x, y):\n    pass\n\n\n"
REFUSALS = [
    (
        "def predict(x):\n    return torch.zeros(len(x), dtype=torch.long)\n",
        {"kind": "missing", "name": "train"},
    ),
    (TRAIN, {"kind": "missing", "name": "predict"}),
    (TRAIN + "predict = 3\n", {"kind": "missing", "name": "predict"}),
    (
        TRAIN + "def predict(x):\n    return [0] * len(x)\n",
        {"kind": "type", "got": "list"},
    ),
    (
        TRAIN
        + "def predict(x):\n    return torch.zeros(len(x), dtype=torch.long).numpy()\n",
        {"kind": "type", "got": "ndarray"},
    ),
    (
        TRAIN
        + "def predict(x):\n    return torch.zeros(len(x), 2, dtype=torch.long)\n",
        {"kind": "shape", "got": "(5, 2)", "want": "(5,)"},
    ),
    (
        TRAIN
        + "def predict(x):\n    return torch.zeros(len(x) - 1, dtype=torch.long)\n",
        {"kind": "shape", "got": "(4,)", "want": "(5,)"},
    ),
    (
        TRAIN + "def predict(x):\n    return torch.zeros(len(x))\n",
        {"kind": "dtype", "got": "float32"},
    ),
    (
        TRAIN + "def predict(x):\n    return torch.zeros(len(x)) > 1\n",
        {"kind": "dtype", "got": "bool"},
    ),
    (
        "import sys\n\n\ndef train(x, y):\n    sys.exit(3)\n\n\ndef predict(x):\n    pass\n",
        {"kind": "exit", "detail": "3"},
    ),
]


@IN_PYODIDE
def test_a_model_that_does_not_keep_the_interface_is_refused_and_nothing_is_bent(
    tmp_path: Path,
) -> None:
    """No function, no tensor, another shape, decimals, truth values: each is said with what was
    found, and no file is written. A list is not turned into a tensor and 0.0 not into 0."""
    test = np.zeros((5, 2, 2), np.uint8)
    data = pictures(
        tmp_path / "tiny.npz", np.zeros((2, 2, 2), np.uint8), [0, 1], test
    )
    for number, (body, said) in enumerate(REFUSALS):
        work = tmp_path / str(number)
        done = run_model(model(body), work, data)
        assert done.returncode == 1, (body, done.stderr)
        assert ended(done) == {"ok": False, **said}, body
        assert not (work / "submission.csv").exists(), body


@IN_PYODIDE
def test_a_class_the_competition_does_not_have_is_written_and_left_to_the_check(
    ev: ModuleType, small_data: Path, tmp_path: Path
) -> None:
    """The harness knows the interface, not the competition: whole numbers are written as they
    are, and whether they are classes says the one check every file goes through."""
    body = (
        TRAIN
        + "def predict(x):\n    return torch.full((len(x),), 2, dtype=torch.long)\n"
    )
    done = run_model(model(body), tmp_path, small_data, ev.CONTRACT.header)
    assert done.returncode == 0, done.stderr
    data = (tmp_path / "submission.csv").read_bytes()
    assert data == csv_bytes((index, 2) for index in range(ev.CONTRACT.rows))
    assert ev.CONTRACT.check(data) != []


@IN_PYODIDE
def test_a_model_that_fails_says_where_in_its_own_file_and_hands_back_nothing(
    small_data: Path, tmp_path: Path
) -> None:
    body = "def train(x, y):\n    print('before')\n    helper()\n\n\ndef helper():\n    raise ValueError('nein')\n"
    done = run_model(
        model(body + "\n\ndef predict(x):\n    pass\n"), tmp_path, small_data
    )
    assert done.returncode == 1 and done.stdout == "before\n"
    assert 'File "/work/model.py", line 5, in train' in done.stderr
    assert 'File "/work/model.py", line 9, in helper' in done.stderr
    assert "ValueError: nein" in done.stderr
    # Nothing of the machinery around the model: neither the harness nor Pyodide's own frames.
    assert "harness.py" not in done.stderr and "_pyodide" not in done.stderr
    assert ended(done) == {"ok": False, "kind": "error"}
    assert not (tmp_path / "submission.csv").exists()


@IN_PYODIDE
@pytest.mark.parametrize(
    ("source", "said"),
    [
        (b"import scipy\n", "ModuleNotFoundError: No module named 'scipy'"),
        (
            b"import tensorflow\n",
            "ModuleNotFoundError: No module named 'tensorflow'",
        ),
        (b"def train(:\n", "SyntaxError"),
        # What a notebook cell may hold is no Python: a file with such a line does not load.
        (b"!pip install torch\nimport torch\n", "SyntaxError"),
        (b"%matplotlib inline\nimport torch\n", "SyntaxError"),
    ],
)
def test_a_model_that_cannot_be_loaded_has_not_run(
    source: bytes, said: str, small_data: Path, tmp_path: Path
) -> None:
    """Only the packages named in the job are loaded, and they lie next to Pyodide: an import
    of anything else fails as on a machine without a network, it is not fetched."""
    done = run_model(source, tmp_path, small_data)
    assert done.returncode == 1 and said in done.stderr
    assert ended(done) == {"ok": False, "kind": "error"}


@IN_PYODIDE
def test_a_model_that_reaches_for_the_network_gets_no_connection(
    small_data: Path, tmp_path: Path
) -> None:
    """Python's own way out, a socket, does not exist in Pyodide: the model gets an error and
    the run ends there, with the line in its own file. (The address could not be reached from
    anywhere: .invalid is no domain. What the browser's own fetch may load is the worker's
    policy, connect-src 'self', which a test without a browser cannot show; tried by hand.)"""
    body = (
        "import urllib.request\n\n\n"
        "def train(x, y):\n"
        "    urllib.request.urlopen('http://compete.invalid/labels', timeout=5)\n\n\n"
        "def predict(x):\n"
        "    return torch.zeros(len(x), dtype=torch.long)\n"
    )
    done = run_model(model(body), tmp_path, small_data)
    assert done.returncode == 1 and ended(done) == {
        "ok": False,
        "kind": "error",
    }
    assert 'File "/work/model.py", line 7, in train' in done.stderr
    assert "URLError" in done.stderr
    assert not (tmp_path / "submission.csv").exists()


def test_only_the_pinned_distribution_is_installed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = fake_distribution(tmp_path / "from", monkeypatch)
    (source / "something-else.js").write_bytes(b"not on the list")
    target = tmp_path / "vendor"
    assert not pyodide_files.installed(target)
    names = pyodide_files.install(source, target)
    assert names == sorted([*pyodide_files.PINS, "numpy-0.bin"])
    assert sorted(path.name for path in target.iterdir()) == names
    assert pyodide_files.versions(target) == {"numpy": "0"}
    # The shim is not Pyodide's and does not come with it: without it nothing is installed yet.
    assert pyodide_files.problems(target) == [
        f"{pyodide_files.SHIM}: missing (pack it with --shim)"
    ]
    (target / pyodide_files.SHIM).write_bytes(
        (source / pyodide_files.SHIM).read_bytes()
    )
    assert pyodide_files.installed(target)


@pytest.mark.parametrize(
    ("name", "said"),
    [
        ("pyodide.asm.wasm", "pyodide.asm.wasm: not the pinned content"),
        (pyodide_files.LOCK, "pyodide-lock.json: not the pinned content"),
        # The wheel has no pin of its own: the lock file names its hash, and the lock is pinned.
        ("numpy-0.bin", "numpy-0.bin: not the content the lock file names"),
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
        f"{name}: missing"
        + (" (package numpy)" if name.endswith(".bin") else "")
    ]


def test_the_size_the_page_names_is_the_size_of_the_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = fake_distribution(tmp_path / "from", monkeypatch)
    monkeypatch.setattr(pyodide_files, "DOWNLOAD_MB", 26)
    assert pyodide_files.problems(source) == [
        "DOWNLOAD_MB says 26, the files weigh 0 MB"
    ]


@pytest.mark.skipif(
    not pyodide_files.VENDOR.is_dir(),
    reason="no vendor/pyodide/ on this machine",
)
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
    pages = [
        "/",
        "/en/",
        "/geomforms1/",
        "/geomforms1/check/",
        "/geomforms1/submit/",
        "/geomforms1/en/submit/",
    ]
    pages += ["/geomforms1/develop/", "/geomforms1/en/develop/"]
    files = [
        "/assets/develop.js",
        "/assets/check.js",
        sitelib.HARNESS_PATH,
        sitelib.PYODIDE_PATH + "pyodide.mjs",
    ]
    for path in [*pages, *files]:
        assert "wasm" not in dev.csp_for(path) and "unsafe" not in dev.csp_for(
            path
        ), path
    assert dev.csp_for("/geomforms1/submit/") == dev.SUBMIT
    # The page to develop on loads script and sends no form: the check pages' line, no wider.
    assert (
        dev.csp_for("/geomforms1/develop/")
        == dev.csp_for("/geomforms1/en/develop/")
        == dev.CHECK
    )
    # So does the data page, whose script fetches the pictures (§32). The files next to it
    # are no pages: they keep the narrow line.
    assert (
        dev.csp_for("/geomforms1/data/")
        == dev.csp_for("/geomforms1/en/data/")
        == dev.CHECK
    )
    assert dev.csp_for("/geomforms1/data/geomforms1.npz") == dev.NARROW
    assert dev.csp_for("/geomforms1/data/preview-0.png") == dev.NARROW
    assert (
        "form-action 'none'" in dev.CHECK and "form-action 'self'" in dev.SUBMIT
    )


def checkout(repo: Path) -> Path:
    """A stand-in for a checkout of futurecoder: a tinygrad with a part that is left out, the
    shim, the patch, and things that are none of them."""
    tiny = repo / pyodide_files.SHIM_SOURCES["tinygrad"]
    shim = repo / pyodide_files.SHIM_SOURCES["torch"]
    files = {
        tiny / "__init__.py": b"# tinygrad\n",
        tiny / "runtime" / "ops_python.py": b"# the emulator\n",
        tiny / "runtime" / "autogen" / "big.py": b"# left out\n",
        tiny / "viz" / "serve.py": b"# left out\n",
        tiny / "__pycache__" / "x.pyc": b"\0",
        shim / "__init__.py": b"__version__ = '0'\n",
        shim / "nn" / "__init__.py": b"# nn\n",
        repo / pyodide_files.SHIM_PATCH: b"# the patch\n",
        repo / "eidl" / "something_else.py": b"# not packed\n",
    }
    for file, content in files.items():
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)
    return repo


def test_the_shim_is_packed_from_three_places_and_always_into_the_same_bytes(
    tmp_path: Path,
) -> None:
    """torch over tinygrad travels as one archive with one pin, so the same files have to give
    the same archive: on another day, in another checkout."""
    first = pyodide_files.shim_archive(checkout(tmp_path / "a"))
    other = checkout(tmp_path / "b")
    for file in other.rglob("*.py"):
        file.touch()
    assert pyodide_files.shim_archive(other) == first
    with tarfile.open(fileobj=io.BytesIO(first)) as tar:
        assert tar.getnames() == [
            "tinygrad/__init__.py",
            "tinygrad/runtime/ops_python.py",
            "tinygrad_pyodide_patch.py",
            "torch/__init__.py",
            "torch/nn/__init__.py",
        ]
        assert {
            (entry.mtime, entry.uid, entry.gid, entry.uname, entry.mode)
            for entry in tar
        } == {(0, 0, 0, "", 0o644)}


def test_a_shim_that_is_not_the_pinned_one_is_not_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A changed shim or another tinygrad is a new pin, set by whoever looked at the difference.
    Until then nothing is written, and the tool says the hash it found."""
    repo = checkout(tmp_path / "repo")
    found = hashlib.sha256(pyodide_files.shim_archive(repo)).hexdigest()
    with pytest.raises(
        SystemExit,
        match=f"(?s)not the pinned one.*found:  {found}.*Nothing was written",
    ):
        pyodide_files.pack_shim(repo, tmp_path / "vendor")
    assert not (tmp_path / "vendor").exists()
    monkeypatch.setattr(pyodide_files, "SHIM_PIN", found)
    written = pyodide_files.pack_shim(repo, tmp_path / "vendor")
    assert (
        written.name == pyodide_files.SHIM
        and hashlib.sha256(written.read_bytes()).hexdigest() == found
    )
    (repo / pyodide_files.SHIM_SOURCES["torch"] / "__init__.py").write_bytes(
        b"__version__ = '1'\n"
    )
    with pytest.raises(SystemExit, match="not the pinned one"):
        pyodide_files.pack_shim(repo, tmp_path / "vendor")


@pytest.mark.parametrize(
    "missing", [*pyodide_files.SHIM_SOURCES.values(), pyodide_files.SHIM_PATCH]
)
def test_a_checkout_without_one_of_the_three_packs_nothing(
    missing: str, tmp_path: Path
) -> None:
    repo = checkout(tmp_path / "repo")
    gone = repo / missing
    gone.rename(gone.with_name("moved"))
    with pytest.raises(SystemExit, match="is missing"):
        pyodide_files.shim_archive(repo)


# ------------------------------------- "How your code is evaluated": the two scripts (§34)

# A model that looks at what it is handed and refuses anything else than the harness's form.
PICKY = """
import random

import torch


def train(x, y):
    assert x.dtype == torch.float32 and y.dtype == torch.int64, (x.dtype, y.dtype)
    assert tuple(x.shape[1:]) == (4, 4) and len(x) == len(y) == 40, x.shape
    assert 0.0 <= float(x.min()) and 0.9 < float(x.max()) <= 1.0


def predict(x):
    assert x.dtype == torch.float32 and tuple(x.shape) == (10, 4, 4), x.shape
    rng = random.Random(len(x))
    return torch.tensor([rng.randrange(2) for _ in range(len(x))], dtype=torch.long)
"""


def test_the_shown_lines_are_the_harnesss_own(ev: ModuleType) -> None:
    """The page says "with these lines". Every line of the script that hands something to the
    model stands in web/harness.py, with the harness's constants where the page has their
    values."""
    harness = HARNESS.read_text(encoding="utf-8")
    script = sitelib.run_script(ev.COMPETITION)
    handed = [
        line.strip()
        for line in script.splitlines()
        if "torch.tensor(" in line or line.startswith("model.train(")
    ]
    assert len(handed) == 4
    for line in handed:
        written = (
            line.replace(f'"{sitelib.X_DTYPE}"', "X_DTYPE")
            .replace(f'"{sitelib.Y_DTYPE}"', "Y_DTYPE")
            .replace(f"/ {sitelib.X_SCALE})", "/ X_SCALE)")
        )
        assert written in harness, line
    assert (
        "model.predict(x_test)" in script and "model.predict(x_test)" in harness
    )
    # And the file is written the way the harness writes it.
    for piece in (
        'encoding="utf-8", newline="\\n") as stream:',
        'f"{index},{int(value)}\\n" for index, value in enumerate(values)',
    ):
        assert piece in script and piece in harness, piece


def test_the_commands_name_what_the_scripts_import(ev: ModuleType) -> None:
    run = sitelib.run_script(ev.COMPETITION)
    score = sitelib.score_script(ev.COMPETITION)
    assert (
        sitelib.uv_line(run, sitelib.RUN_NAME)
        == "uv run --with numpy --with torch run.py"
    )
    assert (
        sitelib.uv_line(score, sitelib.SCORE_NAME)
        == "uv run --with polars score.py"
    )


@IN_PYODIDE
def test_the_shown_lines_write_the_file_the_page_writes(
    ev: ModuleType, tmp_path: Path
) -> None:
    """The script of the page, run on this machine next to the model, against the harness in
    Pyodide: the same model, the same pictures, the same file. Here `torch` is the shim from
    the archive, because the real PyTorch is no dependency of this repository; with the real
    one the script was run by hand (DEVELOPMENT_PLAN.md §34)."""
    rng = np.random.default_rng(0)
    name = ev.COMPETITION.training.rsplit("/", 1)[-1]
    home = tmp_path / "home"
    home.mkdir()
    np.savez_compressed(
        home / name,
        x_train=rng.integers(0, 256, (40, 4, 4), dtype=np.uint8),
        y_train=(np.arange(40) % 2).astype(np.uint8),
        x_test=rng.integers(0, 256, (10, 4, 4), dtype=np.uint8),
    )
    (home / sitelib.MODEL_NAME).write_text(PICKY, encoding="utf-8")
    (home / sitelib.RUN_NAME).write_text(
        sitelib.run_script(ev.COMPETITION), encoding="utf-8"
    )
    shim = tmp_path / "shim"
    with tarfile.open(pyodide_files.VENDOR / pyodide_files.SHIM) as archive:
        archive.extractall(shim, filter="data")
    here = subprocess.run(
        [sys.executable, sitelib.RUN_NAME],
        cwd=home,
        env={
            **os.environ,
            "PYTHONPATH": str(shim),
            "PYTHONDONTWRITEBYTECODE": "1",
            "DEV": "PYTHON",
            "PARALLEL": "0",
            "CACHEDB": str(tmp_path / "cache.db"),
        },
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert here.returncode == 0, here.stderr[-2000:]

    there = run_model(PICKY.encode("utf-8"), tmp_path / "work", home / name)
    assert there.returncode == 0, there.stderr[-2000:]

    draw = random.Random(10)
    wanted = csv_bytes((index, draw.randrange(2)) for index in range(10))
    assert (home / sitelib.PREDICTIONS_NAME).read_bytes() == wanted
    assert (tmp_path / "work" / "submission.csv").read_bytes() == wanted


def test_the_score_lines_count_the_evaluators_accuracy(
    ev: ModuleType, labels: dict[int, int], tmp_path: Path
) -> None:
    """Simplified, not different: for a submission in any order of its lines, the script of the
    page prints the accuracy the evaluator counts."""
    submitted = turned(labels, seen=37, hidden=11)
    header, *lines = submitted.decode("utf-8").splitlines()
    random.Random(3).shuffle(lines)
    shuffled = "\n".join([header, *lines]) + "\n"
    (tmp_path / sitelib.PREDICTIONS_NAME).write_text(shuffled, encoding="utf-8")
    (tmp_path / sitelib.LABELS_NAME).write_bytes(csv_bytes(labels.items()))
    (tmp_path / sitelib.SCORE_NAME).write_text(
        sitelib.score_script(ev.COMPETITION), encoding="utf-8"
    )
    done = subprocess.run(
        [sys.executable, sitelib.SCORE_NAME],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr[-2000:]
    truth = ev.CONTRACT.values(csv_bytes(labels.items()))
    scored = ev.score_bytes(
        shuffled.encode("utf-8"), truth, "Ada", "2026-11-19T00:00:00+00:00"
    )
    assert scored.valid and scored.accuracy == (len(labels) - 48) / len(labels)
    assert float(done.stdout) == scored.accuracy

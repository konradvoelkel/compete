"""web/npkernels.py: tinygrad's kernels run with NumPy, held against tinygrad's own emulator
(DEVELOPMENT_PLAN.md §28).

The emulator is the definition of what a kernel computes, and it is what npkernels replaces. So
the test is the emulator itself: tests/kernel_cases.py runs operations through tinygrad and
through the torch shim, and every single kernel is computed twice, on the same bytes. Whole
numbers and everything without a sum of floats have to come out the same to the bit; a sum of
floats may differ in its last digits, because it is added in another order.

tinygrad and the shim are not dependencies of this repository: they come from the pinned
archive in vendor/pyodide/ (tools/pyodide_files.py --shim REPO). Where it is missing, CI
included, these tests are skipped, like those that run a model in Pyodide.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import numpy as np
import pyodide_files
import pytest
from conftest import IN_PYODIDE, ROOT, csv_bytes, run_model

SHIM = pyodide_files.VENDOR / pyodide_files.SHIM
pytestmark = pytest.mark.skipif(
    not SHIM.is_file(), reason="needs the pinned torch shim in vendor/pyodide/"
)

# Cases in which no kernel sums floats: there the two results are the same bytes.
EXACT = (
    "comparisons",
    "whole_numbers",
    "positions",
    "movements",
    "indexing",
    "assigning",
)


@pytest.fixture(scope="session")
def report(tmp_path_factory: pytest.TempPathFactory) -> dict[str, dict]:
    """What tests/kernel_cases.py found, per case, in a Python that has tinygrad from the archive."""
    home = tmp_path_factory.mktemp("shim")
    with tarfile.open(SHIM) as archive:
        archive.extractall(home, filter="data")
    paths = [str(home), str(ROOT / "web"), str(ROOT / "tests")]
    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(paths),
        "PYTHONDONTWRITEBYTECODE": "1",
        # As web/harness.py sets them in the browser; and tinygrad's cache of kernels stays here.
        "DEV": "PYTHON",
        "PARALLEL": "0",
        "NOOPT": "1",
        "CACHEDB": str(home / "cache.db"),
    }
    done = subprocess.run(
        [sys.executable, str(ROOT / "tests" / "kernel_cases.py")],
        env=env,
        capture_output=True,
        text=True,
        timeout=900,
    )
    assert done.returncode == 0, done.stderr[-3000:]
    return json.loads(done.stdout.splitlines()[-1])


def test_no_case_breaks_and_no_result_is_wrong(report: dict[str, dict]) -> None:
    assert len(report) >= 20
    for name, found in report.items():
        assert found["error"] == "", (name, found["error"])
        assert found["wrong"] == [], (name, found["wrong"])
        assert found["numpy"] > 0 and found["equal"] > 0, name


def test_no_kernel_of_the_cases_is_left_to_the_emulator(
    report: dict[str, dict],
) -> None:
    """Arithmetic, sums, matrix products, convolutions, pooling, random numbers, SGD and Adam
    through the shim: all of it is run here. A kernel that falls back is not wrong, but it is
    as slow as before, and a model that meets one in every step is back where it started."""
    for name, found in report.items():
        assert (found["emulator"], found["why"]) == (0, {}), name


def test_without_a_sum_of_floats_the_result_is_the_emulators_bit_for_bit(
    report: dict[str, dict],
) -> None:
    for name in EXACT:
        assert report[name]["close"] == 0, name
    # And where sums of floats are, most buffers are still the same bytes: only the sums differ.
    assert sum(found["equal"] for found in report.values()) > 10 * sum(
        found["close"] for found in report.values()
    )


def test_with_little_room_the_same_kernels_run_in_slices(
    report: dict[str, dict],
) -> None:
    """A hundred numbers per array: matrix products, convolutions and a training run still come
    out right, cut along the global indices and, where that does not do, loop pass by loop pass."""
    found = report["tight_memory"]
    assert found["numpy"] > 100 and (found["wrong"], found["error"]) == ([], "")


MODEL = """
import npkernels
import torch

torch.manual_seed(0)
model = torch.nn.Sequential(torch.nn.Flatten(), torch.nn.Linear(16, 2))


def train(x, y):
    optimiser = torch.optim.SGD(model.parameters(), lr=0.5)
    loader = torch.utils.data.DataLoader(torch.utils.data.TensorDataset(x, y), batch_size=20, shuffle=True)
    for _ in range(5):
        for xb, yb in loader:
            loss = torch.nn.functional.cross_entropy(model(xb), yb)
            optimiser.zero_grad()
            loss.backward()
            optimiser.step()


def predict(x):
    with torch.no_grad():
        out = model(x).argmax(dim=1)
    values = out.numpy()
    print("kernels", npkernels.STATS["numpy"], npkernels.STATS["emulator"], sorted(npkernels.STATS["why"]))
    return torch.tensor(values)
"""


@IN_PYODIDE
def test_a_model_learns_in_pyodide_and_no_kernel_goes_to_the_emulator(
    tmp_path: Path,
) -> None:
    """The whole way as on the page "Develop": the harness puts npkernels in the emulator's
    place, a model trains with batches from a DataLoader, and what it predicts is right. Dark
    pictures are class 0 and bright ones class 1, which a linear layer learns in a few steps."""
    rng = np.random.default_rng(0)
    classes = np.arange(40) % 2
    train = (
        rng.integers(0, 60, (40, 4, 4)) + 190 * classes[:, None, None]
    ).astype(np.uint8)
    wanted = np.array([0, 1, 1, 0, 1, 0, 0, 1, 1, 0])
    test = (
        rng.integers(0, 60, (10, 4, 4)) + 190 * wanted[:, None, None]
    ).astype(np.uint8)
    pictures = tmp_path / "tiny.npz"
    np.savez_compressed(
        pictures, x_train=train, y_train=classes.astype(np.uint8), x_test=test
    )
    done = run_model(MODEL.encode("utf-8"), tmp_path / "work", pictures)
    assert done.returncode == 0, done.stderr
    said = done.stdout.splitlines()[-1].split()
    assert (
        said[0] == "kernels" and int(said[1]) > 50 and said[2:] == ["0", "[]"]
    ), done.stdout
    assert (tmp_path / "work" / "submission.csv").read_bytes() == csv_bytes(
        enumerate(wanted.tolist())
    )

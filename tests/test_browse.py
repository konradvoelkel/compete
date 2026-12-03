"""web/browse.js: the reader behind the data page's browser, held against NumPy.

The page pages through the very file the participants download, so its script reads a NumPy
archive itself: a ZIP file with one .npy file per array (DEVELOPMENT_PLAN.md §32). What it
draws from them a browser shows and no test here sees; what it reads is checked here, under
Node, array by array against what NumPy reads from the same bytes.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest
import sitelib

NODE = shutil.which("node")
BROWSE = sitelib.ROOT / "web" / "browse.js"

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

# Reads the archive named on the command line and prints what came out of it, as one line.
DRIVER = r"""
const fs = require('node:fs');
const crypto = require('node:crypto');
const { read } = require(process.argv[2]);
read(new Uint8Array(fs.readFileSync(process.argv[3]))).then(function (arrays) {
  const found = {};
  for (const name of Object.keys(arrays)) {
    const values = arrays[name].values;
    const bytes = Buffer.from(values.buffer, values.byteOffset, values.byteLength);
    found[name] = {
      shape: arrays[name].shape,
      type: values.constructor.name,
      sha256: crypto.createHash('sha256').update(bytes).digest('hex'),
    };
  }
  console.log(JSON.stringify({ arrays: found }));
}, function (error) {
  console.log(JSON.stringify({ kind: error.kind || null }));
});
"""


def read(archive: Path, tmp_path: Path) -> dict[str, Any]:
    """What web/browse.js makes of the file *archive*: {"arrays": ...} or {"kind": ...}."""
    driver = tmp_path / "driver.js"
    driver.write_text(DRIVER, encoding="utf-8")
    run = subprocess.run(
        [NODE or "node", str(driver), str(BROWSE), str(archive)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def expected(arrays: dict[str, np.ndarray], types: dict[str, str]) -> Any:
    return {
        "arrays": {
            name: {
                "shape": list(values.shape),
                "type": types[name],
                "sha256": hashlib.sha256(values.tobytes()).hexdigest(),
            }
            for name, values in arrays.items()
        }
    }


def test_the_reader_gets_the_published_pictures_as_numpy_does(
    ev: ModuleType, tmp_path: Path
) -> None:
    """The file that is shipped, deflated as tools/make_data.py writes it: the three arrays,
    their shapes, and every byte."""
    path = ev.HERE / ev.COMPETITION.training
    with np.load(path) as archive:
        arrays = {name: archive[name] for name in archive.files}
    assert set(arrays) == set(ev.DATA_ARRAYS)
    assert read(path, tmp_path) == expected(
        arrays, dict.fromkeys(arrays, "Uint8Array")
    )


def test_the_reader_takes_an_archive_that_is_not_deflated_and_wider_numbers(
    tmp_path: Path,
) -> None:
    """np.savez stores without packing, and labels need not be bytes: both are read."""
    rng = np.random.default_rng(5)
    arrays = {
        "x_train": rng.integers(0, 256, (3, 4, 5), dtype=np.uint8),
        "y_train": np.array([2, 0, 1], np.int32),
        "target": rng.random(7, dtype=np.float32),
    }
    types = {
        "x_train": "Uint8Array",
        "y_train": "Int32Array",
        "target": "Float32Array",
    }
    stored, packed = tmp_path / "stored.npz", tmp_path / "packed.npz"
    np.savez(stored, **arrays)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]  # numpy's stub wants every keyword to be allow_pickle
    np.savez_compressed(packed, **arrays)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]  # as above
    assert read(stored, tmp_path) == expected(arrays, types)
    assert read(packed, tmp_path) == expected(arrays, types)


def test_the_reader_takes_the_labels_a_challenge_may_have(
    tmp_path: Path,
) -> None:
    """§47.2: rows of 0 and 1 as booleans, classes as whole numbers of 64 bits, values as
    float16. The reader gives them as numbers: bytes, and doubles and floats of 32 bits, which
    hold every int64 class and every float16 value exactly."""
    rng = np.random.default_rng(6)
    arrays = {
        "rows": rng.integers(0, 2, (5, 3)).astype(bool),
        "classes": np.array([3, 0, 2**40], np.int64),
        "halves": np.array([0.1, -2.5, 65504, 6e-8], np.float16),
    }
    stored = tmp_path / "labels.npz"
    np.savez(stored, **arrays)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]  # numpy's stub wants every keyword to be allow_pickle
    seen = {
        "rows": arrays["rows"].astype(np.uint8),
        "classes": arrays["classes"].astype(np.float64),
        "halves": arrays["halves"].astype(np.float32),
    }
    assert read(stored, tmp_path) == expected(
        seen,
        {
            "rows": "Uint8Array",
            "classes": "Float64Array",
            "halves": "Float32Array",
        },
    )


def test_the_reader_says_broken_for_what_is_no_such_file(
    ev: ModuleType, tmp_path: Path
) -> None:
    """Half a file, bytes that are no archive, and numbers it has no array for: each is told
    apart from a browser that cannot unpack, and the page then says that the file is not built
    as expected."""
    whole = (ev.HERE / ev.COMPETITION.training).read_bytes()
    cases = {
        "half.npz": whole[: len(whole) // 2],
        "noise.npz": bytes(range(256)) * 8,
        "empty.npz": b"",
    }
    # Numbers it has no array for: unsigned of 64 bits, complex ones.
    wide = tmp_path / "wide.npz"
    np.savez_compressed(wide, y_train=np.array([1, 0], np.uint64))
    for name, content in cases.items():
        (tmp_path / name).write_bytes(content)
        assert read(tmp_path / name, tmp_path) == {"kind": "broken"}, name
    assert read(wide, tmp_path) == {"kind": "broken"}

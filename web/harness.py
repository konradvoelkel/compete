"""harness.py - calls a participant's train() and predict() and writes the submission file
(DEVELOPMENT_PLAN.md §27).

The page "Develop" runs this in Pyodide, through web/runner.js: in the browser in a module worker,
under Node for the tests. It is the one place that says what a model gets and what it has to
give back:

    train(x, y)    x: the training pictures as a torch tensor, float32, (n, height, width),
                      the bytes of the file divided by 255; y: their classes, int64, (n,)
    predict(x)     x: the test pictures, in the same form; returns a tensor of whole numbers,
                      (n,), one class per picture and in their order

train() is called once, then predict() once. The file is written here, from what predict()
returned, and nothing is bent into shape on the way: a list, a tensor of decimals or of truth
values, or another shape is refused and said. Whether the classes are ones the competition
has is not decided here: the page checks the written file with tools/validate.js, like any
other, and the service after it.

`torch` is the owner's shim over tinygrad (tools/pyodide_files.py), a teaching subset. In
Pyodide tinygrad has no compiler and would compute with its emulator, one number at a time;
web/npkernels.py runs the same kernels with NumPy and is put in its place here, before a model
is loaded. No word of this file reaches a visitor: what it refuses goes back as a kind and its
values, and the page has the sentence (tools/sitelib.py).
"""

from __future__ import annotations

import importlib
import os
import sys
import traceback
from typing import Any

# What train() and predict() get. tools/sitelib.py says the same on the page; a test holds the
# two against each other.
X_DTYPE = "float32"
Y_DTYPE = "int64"
X_SCALE = 255
FUNCTIONS = ("train", "predict")


class Refused(Exception):
    """The module does not keep the interface: *kind* names how, *values* what was found."""

    def __init__(self, kind: str, **values: str) -> None:
        super().__init__(kind)
        self.kind = kind
        self.values = values


def own_traceback(error: BaseException, home: str) -> str:
    """The traceback of *error* with the frames of the participant's files only: those under
    *home*. What this file and the libraries did on the way says nothing to them."""
    frames = [
        frame
        for frame in traceback.extract_tb(error.__traceback__)
        if frame.filename.startswith(home + "/")
    ]
    head = ["Traceback (most recent call last):\n"]
    return "".join(
        [
            *head,
            *traceback.format_list(frames),
            *traceback.format_exception_only(error),
        ]
    )


def classes(result: Any, rows: int) -> Any:
    """What predict() returned, as a NumPy array of whole numbers with one entry per test
    picture. Raises Refused for anything else."""
    import numpy as np
    import torch

    if not isinstance(result, torch.Tensor):
        raise Refused("type", got=type(result).__name__)
    shape = tuple(int(n) for n in result.shape)
    if shape != (rows,):
        raise Refused("shape", got=str(shape), want=str((rows,)))
    values = result.numpy()
    if not np.issubdtype(values.dtype, np.integer):
        raise Refused("dtype", got=str(values.dtype))
    return values


def versions() -> dict[str, str]:
    """What computed, by name: the interpreter, NumPy and the shim that answers to `torch`."""
    import numpy as np
    import torch

    return {
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "torch": torch.__version__,
        "kernels": "numpy",
    }


def run(module: str, data: str, out: str, header: str) -> dict[str, Any]:
    """Train the model in the module named *module* on the pictures in the file *data*, let it
    predict the test pictures, and write the file *out* under *header*.

    Returns {"ok": True, "versions": ...}, or {"ok": False, "kind": ..., ...} with the kind of
    failure: "error" with the traceback as "detail", "exit" with the status, or what Refused
    carries.
    """
    # tinygrad reads these when it is first imported: no compiler and no processes in Pyodide,
    # and kernels in their plain form, which is the one web/npkernels.py runs.
    os.environ.setdefault("DEV", "PYTHON")
    os.environ.setdefault("PARALLEL", "0")
    os.environ.setdefault("NOOPT", "1")
    import npkernels
    import numpy as np
    import tinygrad_pyodide_patch  # noqa: F401  (must be imported before torch computes anything)
    import torch

    npkernels.install()

    home = os.getcwd()
    with np.load(data, allow_pickle=False) as archive:
        x_train = torch.tensor(archive["x_train"].astype(X_DTYPE) / X_SCALE)
        y_train = torch.tensor(archive["y_train"].astype(Y_DTYPE))
        x_test = torch.tensor(archive["x_test"].astype(X_DTYPE) / X_SCALE)
    rows = int(x_test.shape[0])
    try:
        model = importlib.import_module(module)
        for name in FUNCTIONS:
            if not callable(getattr(model, name, None)):
                raise Refused("missing", name=name)
        model.train(x_train, y_train)
        values = classes(model.predict(x_test), rows)
    except Refused as refused:
        return {"ok": False, "kind": refused.kind, **refused.values}
    except SystemExit as stop:
        return {"ok": False, "kind": "exit", "detail": str(stop.code)}
    except BaseException as error:  # noqa: BLE001  (whatever a participant's code raises is said to them)
        return {
            "ok": False,
            "kind": "error",
            "detail": own_traceback(error, home),
        }
    with open(out, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(header + "\n")
        stream.writelines(
            f"{index},{int(value)}\n" for index, value in enumerate(values)
        )
    return {"ok": True, "versions": versions()}

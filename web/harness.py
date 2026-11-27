"""harness.py - calls a participant's train() and predict() and writes the submission file
(DEVELOPMENT_PLAN.md §27).

The page "Develop" runs this in Pyodide, through web/runner.js: in the browser in a module worker,
under Node for the tests. It is the one place that says what a model gets and what it has to
give back:

    train(x, y)    x: the training pictures as a torch tensor, float32, (n, height, width),
                      the bytes of the file divided by 255; y: their classes, int64, (n,)
    predict(x)     x: the test pictures, in the same form; returns a tensor of whole numbers,
                      (n,), one class per picture and in their order

In a regression (the header's column is `target`, DEVELOPMENT_PLAN.md §43.7) y holds the values,
float32, and predict() returns a tensor of floating-point numbers, one value per picture; each is
written as the float32 it is. With d values per picture (columns `target_0` to `target_{d-1}`,
§47) both have the shape (n, d). Where each of k classes is there or not (columns `class_0` to
`class_{k-1}`), y holds rows of 0 and 1 as float32, (n, k), what a loss on each class takes, and
predict() returns whole numbers of that shape.

Pictures are bytes, uint8, and come divided by 255; data of any other number type comes as it is,
as float32 (§47.2).

train() is called once, then predict() once. The file is written here, from what predict()
returned, and nothing is bent into shape on the way: a list, a tensor of decimals or of truth
values, or another shape is refused and said. Whether the classes are ones the competition
has is not decided here: the page checks the written file with tools/validate.js, like any
other, and the service after it.

`torch` is the real PyTorch, a WebAssembly build pinned in tools/pyodide_files.py
(DEVELOPMENT_PLAN.md §38): CPU only, one thread. The lines that load the pictures, call the model
and write the file are the ones the page shows under "How your code is evaluated", for a
participant to run at home (run_script() in tools/sitelib.py; a test holds the two together).
No word of this file reaches a visitor: what it refuses goes back as a kind and its values, and
the page has the sentence (tools/sitelib.py).
"""

from __future__ import annotations

import importlib
import os
import sys
import traceback
from collections.abc import Callable
from typing import Any

# What train() and predict() get. tools/sitelib.py says the same on the page; a test holds the
# two against each other.
X_DTYPE = "float32"
Y_DTYPE = "int64"
TARGET_DTYPE = "float32"
LABELS_DTYPE = "float32"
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


def classes(
    result: Any, rows: int, target: bool = False, width: int = 1
) -> Any:
    """What predict() returned, as a NumPy array with one entry per test picture, or a row of
    *width* where a file has that many columns of predictions: whole numbers, or floating-point
    numbers where *target* (a regression). Raises Refused for anything else."""
    import numpy as np
    import torch

    if not isinstance(result, torch.Tensor):
        raise Refused("type", got=type(result).__name__)
    shape = tuple(int(n) for n in result.shape)
    want = (rows,) if width == 1 else (rows, width)
    if shape != want:
        raise Refused("shape", got=str(shape), want=str(want))
    # detach(): a tensor of decimals that still carries its gradient would raise in numpy()
    # before its type could be said. Nothing about the values changes.
    values = result.detach().numpy()
    wanted = np.floating if target else np.integer
    if not np.issubdtype(values.dtype, wanted):
        raise Refused("dtype", got=str(values.dtype))
    return values


def versions() -> dict[str, str]:
    """What computed, by name: the interpreter, NumPy and PyTorch."""
    import numpy as np
    import torch

    return {
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "torch": torch.__version__,
    }


def run(
    module: str,
    data: str,
    out: str,
    header: str,
    phase: Callable[[str], object] | None = None,
) -> dict[str, Any]:
    """Train the model in the module named *module* on the pictures in the file *data*, let it
    predict the test pictures, and write the file *out* under *header*. *phase*, where given, is
    told "train" right before train() and "predict" right before predict(): the page says which
    of the two runs (DEVELOPMENT_PLAN.md §53).

    Returns {"ok": True, "versions": ...}, or {"ok": False, "kind": ..., ...} with the kind of
    failure: "error" with the traceback as "detail", "exit" with the status, or what Refused
    carries.
    """
    import numpy as np
    import torch

    home = os.getcwd()
    # What is predicted, from the header (tools/contract.py): class, class_0 ..., target, target_0 ...
    columns = header.split(",")[1:]
    width = len(columns)
    target = columns[0].startswith("target")
    labels = columns[0].startswith("class_")
    y_dtype = TARGET_DTYPE if target else Y_DTYPE
    if labels:
        y_dtype = LABELS_DTYPE
    with np.load(data, allow_pickle=False) as archive:
        if archive["x_train"].dtype == np.uint8:
            x_train = torch.tensor(archive["x_train"].astype(X_DTYPE) / X_SCALE)
            x_test = torch.tensor(archive["x_test"].astype(X_DTYPE) / X_SCALE)
        else:
            x_train = torch.tensor(archive["x_train"].astype(X_DTYPE))
            x_test = torch.tensor(archive["x_test"].astype(X_DTYPE))
        y_train = torch.tensor(archive["y_train"].astype(y_dtype))
    rows = int(x_test.shape[0])
    try:
        model = importlib.import_module(module)
        for name in FUNCTIONS:
            if not callable(getattr(model, name, None)):
                raise Refused("missing", name=name)
        if phase is not None:
            phase("train")
        model.train(x_train, y_train)
        if phase is not None:
            phase("predict")
        values = classes(model.predict(x_test), rows, target, width)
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
        if width > 1 and target:
            stream.writelines(
                f"{index},{','.join(str(np.float32(value)) for value in row)}\n"
                for index, row in enumerate(values)
            )
        elif width > 1:
            stream.writelines(
                f"{index},{','.join(str(int(value)) for value in row)}\n"
                for index, row in enumerate(values)
            )
        elif target:
            stream.writelines(
                f"{index},{np.float32(value)}\n"
                for index, value in enumerate(values)
            )
        else:
            stream.writelines(
                f"{index},{int(value)}\n" for index, value in enumerate(values)
            )
    return {"ok": True, "versions": versions()}

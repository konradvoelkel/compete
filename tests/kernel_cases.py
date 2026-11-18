"""What tests/test_npkernels.py runs in a process of its own: operations through tinygrad and
through the torch shim, every kernel computed twice.

web/npkernels.py runs each kernel with NumPy; right after, tinygrad's own emulator runs the same
kernel on the same bytes, and the two results are compared buffer by buffer. The emulator's
result is the one that stays, so a case is a chain of kernels each of which started from the
emulator's numbers: a difference never builds up.

Prints one JSON object: per case, how many kernels ran with NumPy, how many stayed with the
emulator and why, how many results were equal to the bit, how many only up to rounding, and
which were wrong. Needs tinygrad and the shim on the path (the archive of tools/pyodide_files.py,
unpacked) and DEV=PYTHON, PARALLEL=0 and NOOPT=1 in the environment.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from typing import Any

import npkernels
import numpy as np
import tinygrad_pyodide_patch  # noqa: F401  (before anything is computed)
import torch
from tinygrad import Tensor, dtypes
from tinygrad.uop.ops import Ops

FOUND: dict[str, Any] = {}


def compare(
    program: Any, made: Any, ours: list[bytes], theirs: list[bytes]
) -> None:
    """Our buffers against the emulator's, each read as the type the kernel gives it."""
    params = [
        u
        for u in program.uops
        if u.op is Ops.PARAM and u.addrspace.name != "ALU"
    ]
    for param, mine, right in zip(params, ours, theirs, strict=True):
        if mine == right:
            FOUND["equal"] += 1
            continue
        kind = npkernels.number(param.dtype)
        a, b = np.frombuffer(mine, kind), np.frombuffer(right, kind)
        if np.issubdtype(kind, np.floating) and np.allclose(
            a, b, rtol=2e-5, atol=1e-6, equal_nan=True
        ):
            FOUND["close"] += 1
        else:
            differ = np.flatnonzero(a != b)[:3]
            FOUND["wrong"].append(
                [len(program.uops), a[differ].tolist(), b[differ].tolist()]
            )


def data(
    *shape: int, low: float = -1.0, high: float = 1.0, seed: int = 0
) -> np.ndarray:
    return (
        np.random.default_rng(seed).uniform(low, high, shape).astype(np.float32)
    )


def whole(
    *shape: int, low: int = -9, high: int = 9, seed: int = 0
) -> np.ndarray:
    return (
        np.random.default_rng(seed).integers(low, high, shape).astype(np.int32)
    )


def t(array: np.ndarray) -> Tensor:
    return Tensor(array).realize()


def arithmetic() -> Any:
    a, b, c = (
        t(data(4, 3)),
        t(data(1, 3, seed=1)),
        t(data(4, 1, low=0.5, high=2.0, seed=2)),
    )
    return (
        (a + b) * c
        - a / c
        + (-a).abs()
        + a.maximum(b)
        + a.minimum(b)
        + c**2
        + a.clip(-0.5, 0.5)
    ).realize()


def comparisons() -> Any:
    a, b = t(data(5, 4)), t(data(5, 4, seed=1))
    mask = (a < b) | (a == b) & (a != 0) | (a >= 0.5) | (a <= -0.5)
    return [
        mask.realize(),
        mask.where(a, b).realize(),
        (a > 0).sum().realize(),
        (a > b).all().realize(),
    ]


def whole_numbers() -> Any:
    a, b = t(whole(6, 5)), t(whole(6, 5, low=1, high=7, seed=1))
    out = [
        (a + b * a - b).realize(),
        (a // b).realize(),
        (a % b).realize(),
        (a * 1000003).realize(),
    ]
    out += [
        (b << 3).realize(),
        (a >> 1).realize(),
        (a & b).realize(),
        (a | b).realize(),
        (a ^ b).realize(),
    ]
    out += [
        a.sum().realize(),
        a.max(axis=0).realize(),
        a.min().realize(),
        a.prod(axis=1).realize(),
        a.abs().realize(),
    ]
    small = t(np.arange(40, dtype=np.uint8).reshape(8, 5))
    return [*out, (small * 7 + 250).realize(), small.sum(axis=1).realize()]


def casts() -> Any:
    a, n = t(data(4, 5, low=-4.0, high=4.0)), t(whole(4, 5))
    out = [
        a.cast(dtypes.int32).realize(),
        n.cast(dtypes.float32).realize(),
        a.cast(dtypes.bool).realize(),
    ]
    out += [
        n.cast(dtypes.uint8).realize(),
        a.cast(dtypes.float64).realize(),
        (n > 0).cast(dtypes.float32).realize(),
    ]
    return [
        *out,
        a.floor().realize(),
        a.ceil().realize(),
        a.round().realize(),
        a.trunc().realize(),
        a.sign().realize(),
    ]


def functions() -> Any:
    a, p = (
        t(data(6, 4, low=-2.0, high=2.0)),
        t(data(6, 4, low=0.1, high=3.0, seed=1)),
    )
    out = [
        a.exp().realize(),
        p.log().realize(),
        p.sqrt().realize(),
        a.sin().realize(),
        a.cos().realize(),
    ]
    out += [
        a.tanh().realize(),
        a.sigmoid().realize(),
        a.relu().realize(),
        p.reciprocal().realize(),
        a.square().realize(),
    ]
    return [
        *out,
        a.gelu().realize(),
        a.silu().realize(),
        a.leaky_relu().realize(),
        p.rsqrt().realize(),
        a.softplus().realize(),
    ]


def sums() -> Any:
    a = t(data(5, 6, 4))
    out = [
        a.sum().realize(),
        a.sum(axis=1).realize(),
        a.sum(axis=(0, 2), keepdim=True).realize(),
        a.mean(axis=0).realize(),
    ]
    out += [
        a.max().realize(),
        a.max(axis=2).realize(),
        a.min(axis=(0, 1)).realize(),
        a.std().realize(),
        a.var(axis=1).realize(),
    ]
    return [
        *out,
        t(data(3, 4, low=0.5, high=1.5)).prod(axis=1).realize(),
        a.cumsum(axis=1).realize(),
    ]


def positions() -> Any:
    a = t(data(7, 5))
    return [
        a.argmax().realize(),
        a.argmax(axis=1).realize(),
        a.argmin(axis=0).realize(),
        t(whole(4, 6)).argmax(axis=1).realize(),
    ]


def matrices() -> Any:
    a, b, v = t(data(6, 5)), t(data(5, 4, seed=1)), t(data(5, seed=2))
    out = [
        (a @ b).realize(),
        (a @ v).realize(),
        (v @ b).realize(),
        a.T.realize(),
        (a.T @ a).realize(),
    ]
    batch = t(data(3, 4, 5, seed=3))
    return [
        *out,
        (batch @ b).realize(),
        (batch @ batch.transpose(1, 2)).realize(),
        v.dot(v).realize(),
    ]


def convolutions() -> Any:
    x, k = t(data(2, 3, 8, 8)), t(data(4, 3, 3, 3, seed=1))
    out = [
        x.conv2d(k).realize(),
        x.conv2d(k, padding=1).realize(),
        x.conv2d(k, stride=2, padding=1).realize(),
    ]
    out += [
        x.conv2d(t(data(6, 1, 3, 3, seed=2)), groups=3).realize(),
        x.conv2d(k, bias=t(data(4, seed=3))).realize(),
    ]
    line = t(data(2, 3, 12, seed=4))
    return [*out, line.conv2d(t(data(5, 3, 3, seed=5))).realize()]


def pools() -> Any:
    x = t(data(2, 3, 8, 8))
    return [
        x.max_pool2d().realize(),
        x.avg_pool2d().realize(),
        x.max_pool2d(kernel_size=3, stride=1).realize(),
    ]


def movements() -> Any:
    a = t(data(4, 5, 6))
    out = [
        a.permute(2, 0, 1).realize(),
        a.reshape(10, 12).realize(),
        a.flip(1).realize(),
        a[1:3, ::2, -2:].realize(),
    ]
    out += [
        a.pad(((1, 2), (0, 0), (3, 0))).realize(),
        a.expand(2, 4, 5, 6).realize(),
        a.repeat(2, 1, 1).realize(),
    ]
    out += [
        Tensor.cat(a, a * 2, dim=1).realize(),
        Tensor.stack(a, a + 1).realize(),
        a[:, :, None].squeeze().realize(),
    ]
    return [
        *out,
        a.tril().realize(),
        a.triu().realize(),
        a.transpose(0, 2).contiguous().realize(),
    ]


def indexing() -> Any:
    a, at = t(data(6, 5)), t(np.array([4, 0, 2, 2], np.int32))
    out = [
        a[at].realize(),
        a[:, at].realize(),
        a[2].realize(),
        a[at, at].realize(),
    ]
    return [
        *out,
        at.one_hot(5).realize(),
        a.gather(
            1, t(np.array([[0], [1], [2], [3], [4], [0]], np.int32))
        ).realize(),
    ]


def losses() -> Any:
    logits, target = (
        t(data(8, 5, low=-3.0, high=3.0)),
        t(np.array([0, 1, 2, 3, 4, 0, 1, 2], np.int32)),
    )
    out = [
        logits.softmax().realize(),
        logits.log_softmax().realize(),
        logits.sparse_categorical_crossentropy(target).realize(),
    ]
    one = t(data(8, low=-3.0, high=3.0, seed=1))
    return [
        *out,
        one.binary_crossentropy_logits(
            t((data(8, seed=2) > 0).astype(np.float32))
        ).realize(),
    ]


def made_up() -> Any:
    Tensor.manual_seed(3)
    out = [
        Tensor.rand(4, 5).realize(),
        Tensor.randn(3, 6).realize(),
        Tensor.randint(5, 4, low=0, high=9).realize(),
    ]
    return [
        *out,
        Tensor.arange(12).realize(),
        Tensor.linspace(0, 1, 7).realize(),
        Tensor.eye(4).realize(),
        Tensor.full((2, 3), 7.5).realize(),
    ]


def assigning() -> Any:
    w, g = t(data(5, 4)), t(data(5, 4, seed=1))
    w.assign(w - 0.1 * g).realize()
    w.assign(w * 0.5).realize()
    return w.numpy()


def steps(
    optimiser: Callable[[Any], Any],
    model: Any,
    x: Any,
    y: Any,
    loss_of: Callable[[Any, Any], Any],
    n: int = 2,
) -> Any:
    seen = []
    opt = optimiser(model.parameters())
    for _ in range(n):
        loss = loss_of(model(x), y)
        opt.zero_grad()
        loss.backward()
        opt.step()
        seen.append(float(loss.item()))
    return seen


def linear_sgd() -> Any:
    torch.manual_seed(1)
    x, y = (
        torch.tensor(data(12, 10)),
        torch.tensor((data(12, seed=1) > 0).astype(np.float32)),
    )
    model = torch.nn.Linear(10, 1)
    loss = torch.nn.BCEWithLogitsLoss()
    return steps(
        lambda p: torch.optim.SGD(p, lr=0.1, momentum=0.9),
        model,
        x,
        y,
        lambda out, t_: loss(out.reshape(12), t_),
    )


def mlp_adam() -> Any:
    torch.manual_seed(2)
    x, y = (
        torch.tensor(data(16, 20)),
        torch.tensor(np.arange(16, dtype=np.int64) % 3),
    )
    model = torch.nn.Sequential(
        torch.nn.Linear(20, 8), torch.nn.ReLU(), torch.nn.Linear(8, 3)
    )
    return steps(
        lambda p: torch.optim.Adam(p, lr=0.01),
        model,
        x,
        y,
        torch.nn.CrossEntropyLoss(),
        n=3,
    )


def cnn_adam() -> Any:
    torch.manual_seed(3)
    x, y = (
        torch.tensor(data(4, 8, 8)),
        torch.tensor(np.array([0, 1, 1, 0], np.int64)),
    )
    layers = [
        torch.nn.Conv2d(1, 3, 3, padding=1),
        torch.nn.ReLU(),
        torch.nn.MaxPool2d(2),
        torch.nn.Flatten(),
        torch.nn.Linear(48, 2),
    ]
    model = torch.nn.Sequential(*layers)
    return steps(
        lambda p: torch.optim.Adam(p, lr=0.01),
        model,
        x.reshape(4, 1, 8, 8),
        y,
        torch.nn.CrossEntropyLoss(),
    )


def regression() -> Any:
    torch.manual_seed(4)
    x, y = torch.tensor(data(10, 4)), torch.tensor(data(10, 1, seed=1))
    model = torch.nn.Sequential(
        torch.nn.Linear(4, 6), torch.nn.Tanh(), torch.nn.Linear(6, 1)
    )
    return steps(
        lambda p: torch.optim.SGD(p, lr=0.05), model, x, y, torch.nn.MSELoss()
    )


def batches() -> Any:
    torch.manual_seed(5)
    x, y = (
        torch.tensor(data(10, 6)),
        torch.tensor(np.arange(10, dtype=np.int64) % 2),
    )
    loader = torch.utils.data.DataLoader(
        torch.utils.data.TensorDataset(x, y), batch_size=4, shuffle=True
    )
    model = torch.nn.Linear(6, 2)
    opt = torch.optim.SGD(model.parameters(), lr=0.1)
    seen = []
    for xb, yb in loader:
        loss = torch.nn.functional.cross_entropy(model(xb), yb)
        opt.zero_grad()
        loss.backward()
        opt.step()
        seen.append(float(loss.item()))
    return seen


def predicting() -> Any:
    torch.manual_seed(6)
    model = torch.nn.Sequential(
        torch.nn.Flatten(),
        torch.nn.Linear(16, 5),
        torch.nn.Dropout(0.5),
        torch.nn.Linear(5, 2),
    )
    x = torch.tensor(data(9, 4, 4))
    out = [model(x).argmax(dim=1).numpy().tolist()]
    model.eval()
    with torch.no_grad():
        out.append(model(x).argmax(dim=1).long().numpy().tolist())
        out.append(
            (torch.sigmoid(model(x)[:, 0]) > 0.5).long().numpy().tolist()
        )
    return out


def tight_memory() -> Any:
    """The same kinds of kernels with room for a hundred numbers per array: a kernel then runs in
    slices of its global indices, and where that is not enough, with a loop pass by pass."""
    kept = npkernels.LIMIT
    npkernels.LIMIT = 100
    try:
        return [
            matrices(),
            convolutions(),
            sums(),
            pools(),
            losses(),
            mlp_adam(),
        ]
    finally:
        npkernels.LIMIT = kept


CASES = [
    arithmetic,
    comparisons,
    whole_numbers,
    casts,
    functions,
    sums,
    positions,
    matrices,
    convolutions,
    pools,
]
CASES += [movements, indexing, losses, made_up, assigning]
CASES += [
    linear_sgd,
    mlp_adam,
    cnn_adam,
    regression,
    batches,
    predicting,
    tight_memory,
]


def main() -> int:
    npkernels.install(check=compare)
    report = {}
    for case in CASES:
        if len(sys.argv) > 1 and case.__name__ not in sys.argv[1:]:
            continue
        FOUND.clear()
        FOUND.update(equal=0, close=0, wrong=[])
        before = dict(npkernels.STATS, why=dict(npkernels.STATS["why"]))
        error = ""
        try:
            case()
        except Exception as problem:  # noqa: BLE001  (the report says which case broke, and how)
            error = f"{type(problem).__name__}: {problem}"[:300]
        why = {
            k: v - before["why"].get(k, 0)
            for k, v in npkernels.STATS["why"].items()
            if v != before["why"].get(k, 0)
        }
        report[case.__name__] = {
            "numpy": npkernels.STATS["numpy"] - before["numpy"],
            "emulator": npkernels.STATS["emulator"] - before["emulator"],
            "why": why,
            "equal": FOUND["equal"],
            "close": FOUND["close"],
            "wrong": FOUND["wrong"][:5],
            "error": error,
        }
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

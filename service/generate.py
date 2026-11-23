"""One call of a challenge's generator, in a process of its own (DEVELOPMENT_PLAN.md §47.4).

The generator is code from a form of the moderation page. It must never run in a process that
can read a label or a seed: not in the draw, not in the scorer, not in the moderation page. So
the draw sends it here, with the seed, and gets the four arrays back:

    request    one line of JSON on standard input: {"seed": n, "code": "..."}
    answer     one line of JSON on standard output, {"ok": true, "bytes": N}, then N bytes of an
               .npz with x_train, y_train, x_test, y_test; or {"ok": false, "kind": ..., "said": ...}

**On the server** this file runs as a unit of its own, started for each connection on a socket
(the role compete, §47.4): an own user for every call, no network, a read-only system, no way to
the labels, the seed history, the clone or the site, and limits on memory, time and tasks. The
draw connects to the socket (call(..., socket=...)).

**In the local stack and in the tests** it runs as a subprocess (call() without a socket), with no
walls around it: there the code is one's own.

This file imports numpy and Python's own modules only, and nothing of this repository: it runs
with `python -I`, without the paths of the application. What generate() prints goes to standard
error, so that it cannot mix into the answer; what goes wrong comes back as the kind of the error
and the traceback of the generator's own lines, which only the moderation page shows (§47.5),
never the journal.
"""

from __future__ import annotations

import contextlib
import io
import json
import socket
import subprocess
import sys
import traceback
import types
from pathlib import Path
from typing import BinaryIO

import numpy as np

# The four arrays of a draw.
ARRAYS = ("x_train", "y_train", "x_test", "y_test")
# A request is a generator of at most 100 kB (tools/challenge.py, CODE_MAX) and a seed, as JSON.
REQUEST_MAX = 1_000_000
# The arrays of a draw take at most 50 MB (tools/challenge.py, DATA_MAX); the .npz around them a
# little more.
ANSWER_MAX = 51_000_000
# How long one call may take (§47.8 Nr. 7).
SECONDS = 600
# The name the generator's code has in a traceback.
FILENAME = "generator.py"
HERE = Path(__file__).resolve()


class Failed(Exception):
    """The generator did not draw: its error (kind and what it said), or an answer that is
    none."""

    def __init__(self, kind: str, said: str = "") -> None:
        super().__init__(f"{kind}: {said}" if said else kind)
        self.kind = kind
        self.said = said


# ------------------------------------------------------------------ the sandbox's side


def own_lines(error: BaseException) -> str:
    """The traceback of *error* with the generator's own frames only."""
    frames = [
        frame
        for frame in traceback.extract_tb(error.__traceback__)
        if frame.filename == FILENAME
    ]
    return "".join(
        [
            *traceback.format_list(frames),
            *traceback.format_exception_only(error),
        ]
    )[-4000:]


def drawn(code: str, seed: int) -> dict[str, np.ndarray]:
    """generate(seed) of *code*, checked to be the four arrays and nothing a file could not
    hold. Raises Failed."""
    # A module of its own, known to sys.modules: dataclasses and pickle look a class's module up
    # there.
    module = types.ModuleType("generator")
    module.__file__ = FILENAME
    sys.modules["generator"] = module
    with contextlib.redirect_stdout(sys.stderr):
        try:
            exec(compile(code, FILENAME, "exec"), module.__dict__)  # noqa: S102  (this process is the wall, §47.4)
            result = module.generate(seed)
        except BaseException as error:  # noqa: BLE001  (whatever the code raises is said to its author)
            raise Failed(type(error).__name__, own_lines(error)) from None
    if not isinstance(result, dict) or set(result) != set(ARRAYS):
        raise Failed(
            "shape",
            "generate() returns a dict of exactly x_train, y_train, x_test, y_test",
        )
    for name in ARRAYS:
        value = result[name]
        if not isinstance(value, np.ndarray) or value.dtype.kind not in "biuf":
            raise Failed("shape", f"{name}: not a numpy array of numbers")
    if sum(result[name].nbytes for name in ARRAYS) > ANSWER_MAX:
        raise Failed("size", f"the arrays take more than {ANSWER_MAX} bytes")
    return result


def serve(source: BinaryIO, out: BinaryIO) -> int:
    """Answer one request from *source* on *out*. Returns the exit status."""
    try:
        request = json.loads(source.readline(REQUEST_MAX + 1))
        if not (
            isinstance(request, dict)
            and set(request) == {"seed", "code"}
            and type(request["seed"]) is int
            and request["seed"] >= 0
            and isinstance(request["code"], str)
        ):
            raise ValueError("not a request")
    except ValueError:
        out.write(b'{"ok": false, "kind": "request", "said": ""}\n')
        return 2
    try:
        arrays = drawn(request["code"], request["seed"])
    except Failed as failed:
        out.write(
            json.dumps(
                {"ok": False, "kind": failed.kind, "said": failed.said}
            ).encode("utf-8")
            + b"\n"
        )
        return 1
    buffer = io.BytesIO()
    np.savez(buffer, allow_pickle=False, **arrays)
    content = buffer.getvalue()
    out.write(json.dumps({"ok": True, "bytes": len(content)}).encode() + b"\n")
    out.write(content)
    out.flush()
    return 0


# ------------------------------------------------------------------- the draw's side


def answer_of(data: bytes) -> dict[str, np.ndarray]:
    """The arrays in an answer. Raises Failed for an error the generator had, or an answer that
    is none."""
    line, _, rest = data.partition(b"\n")
    try:
        head = json.loads(line)
    except ValueError:
        raise Failed(
            "answer", "no answer from the generator's process"
        ) from None
    if not isinstance(head, dict):
        raise Failed("answer", "no answer from the generator's process")
    if head.get("ok") is not True:
        kind, said = head.get("kind"), head.get("said")
        raise Failed(
            kind if isinstance(kind, str) else "answer",
            said if isinstance(said, str) else "",
        )
    size = head.get("bytes")
    if type(size) is not int or size != len(rest) or size > ANSWER_MAX:
        raise Failed("answer", "the generator's process sent a broken answer")
    try:
        with np.load(io.BytesIO(rest), allow_pickle=False) as archive:
            if sorted(archive.files) != sorted(ARRAYS):
                raise Failed("answer", "not the four arrays")
            return {name: archive[name] for name in ARRAYS}
    except (ValueError, OSError, EOFError) as error:
        raise Failed("answer", type(error).__name__) from None


def call(
    code: str,
    seed: int,
    *,
    socket_path: Path | None = None,
    seconds: float = SECONDS,
) -> dict[str, np.ndarray]:
    """generate(seed) of *code*, in the process of its own: over *socket_path* where the server
    has one (§47.4), else as a subprocess of this one. Raises Failed."""
    request = json.dumps({"seed": seed, "code": code}).encode("utf-8") + b"\n"
    if socket_path is None:
        try:
            done = subprocess.run(
                [sys.executable, "-I", str(HERE)],
                input=request,
                capture_output=True,
                timeout=seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise Failed("time", f"more than {seconds:.0f} seconds") from None
        return answer_of(done.stdout[: ANSWER_MAX + 4096])
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(seconds)
        try:
            connection.connect(str(socket_path))
            connection.sendall(request)
            connection.shutdown(socket.SHUT_WR)
            parts, size = [], 0
            while chunk := connection.recv(1 << 16):
                parts.append(chunk)
                size += len(chunk)
                if size > ANSWER_MAX + 4096:
                    raise Failed("answer", "too large an answer")
        except TimeoutError:
            raise Failed("time", f"more than {seconds:.0f} seconds") from None
        except OSError as error:
            raise Failed("socket", type(error).__name__) from None
    return answer_of(b"".join(parts))


if __name__ == "__main__":
    sys.exit(serve(sys.stdin.buffer, sys.stdout.buffer))

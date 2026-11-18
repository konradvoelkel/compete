"""The contract of a submission file, said once (DEVELOPMENT_PLAN.md §25).

A submission is a text file in UTF-8 of exactly ``rows + 1`` lines:

    index,class      the header: exactly these bytes
    0,1              one line for each test case: its index, a comma, the prediction
    1,0
    ...

* ``index`` is the number of the test case, a whole number from 0 to ``rows - 1``. Every one of
  them appears exactly once, in any order.
* The prediction depends on the kind of task:

  - classification with k classes: the column is ``class``, a whole number from 0 to k - 1
    (binary: 0 or 1);
  - regression: the column is ``target``, a decimal number that is finite as a float32,
    such as ``-1.5``, ``3`` or ``2.5e-3``.

* A whole number is written the one way there is: digits, no sign, no leading zero. Nothing else
  is on a line: no spaces, no quotes, no further column. No blank lines.
* Lines end with LF or CRLF; the last line may end the file without one. No byte order mark.

What is valid is decided here, line by line, in plain Python: tools/validate.js is the same
rules in JavaScript for the student's browser and command line, and tests/test_parity.py holds
the two against each other by the key and the count of every problem. polars reads a file only
after it has passed, so the native reader never sees bytes that are not digits, commas and line
ends.

The hidden labels are a file under the same contract: the submission that is right everywhere.
"""

from __future__ import annotations

import io
import math
import operator
import re
import struct
import threading
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

import polars as pl
from sitelib import Problem

INDEX = "index"
BOM = b"\xef\xbb\xbf"
# A whole number as there is one way to write it: no sign, no leading zero. ([0-9], not \d: the
# latter takes digits of every script.)
WHOLE = re.compile(r"0|[1-9][0-9]*")
# A decimal number: an optional minus, digits, an optional fraction, an optional exponent.
DECIMAL = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?")
# A whole number with more digits than this is not read as a number at all: it is out of every
# range here, and JavaScript would no longer count it exactly.
DIGITS_MAX = 9

# One caller reads at a time. polars starts a further thread for every caller that reads at the
# same moment (measured: 32 callers, up to 31 threads more), and a process on the server may
# only have so many tasks (DEVELOPMENT_PLAN.md §24.10).
READING = threading.Lock()


class Kind(Enum):
    CLASSIFICATION = "classification"
    REGRESSION = "regression"


def whole_below(text: str, limit: int) -> bool:
    """Whether *text* is a whole number, written the one way, and smaller than *limit*."""
    return (
        WHOLE.fullmatch(text) is not None
        and len(text) <= DIGITS_MAX
        and int(text) < limit
    )


def finite_float32(text: str) -> bool:
    """Whether *text* is a decimal number that stays finite when it is stored as a float32."""
    if DECIMAL.fullmatch(text) is None:
        return False
    value = float(text)
    if not math.isfinite(value):
        return False
    try:
        struct.pack("<f", value)
    except OverflowError:
        return False
    return True


@dataclass(frozen=True)
class Contract:
    """What a submission file of one competition is: how many test cases, and what is predicted.

    A competition declares one (COMPETITION.contract in its evaluate.py). The pages describe
    it, the service and the scorer check against it, and tools/validate.js carries the same
    numbers for the command line (a test holds them together).
    """

    rows: int
    kind: Kind = Kind.CLASSIFICATION
    # k, for a classification; 0 for a regression.
    classes: int = 2

    def __post_init__(self) -> None:
        if not 1 <= self.rows < 10**DIGITS_MAX:
            raise ValueError(
                f"a contract needs between 1 and {10**DIGITS_MAX - 1} test cases, not {self.rows}"
            )
        if (
            self.kind is Kind.CLASSIFICATION
            and not 2 <= self.classes < 10**DIGITS_MAX
        ):
            raise ValueError(
                f"a classification needs at least two classes, not {self.classes}"
            )
        if self.kind is Kind.REGRESSION and self.classes != 0:
            raise ValueError("a regression has no classes")

    @classmethod
    def classification(cls, rows: int, classes: int = 2) -> Contract:
        """*rows* test cases, each predicted as one of *classes* classes, 0 to classes - 1."""
        return cls(rows=rows, kind=Kind.CLASSIFICATION, classes=classes)

    @classmethod
    def regression(cls, rows: int) -> Contract:
        """*rows* test cases, each predicted as a number."""
        return cls(rows=rows, kind=Kind.REGRESSION, classes=0)

    @property
    def column(self) -> str:
        """The name of the second column: what is predicted."""
        return "class" if self.kind is Kind.CLASSIFICATION else "target"

    @property
    def header(self) -> str:
        """The first line of every file, without its line end."""
        return f"{INDEX},{self.column}"

    @property
    def lines(self) -> int:
        """How many lines a file has: the header and one per test case."""
        return self.rows + 1

    def as_json(self) -> dict:
        """The contract as tools/validate.js reads it, and as a score table records it."""
        return {
            "rows": self.rows,
            "column": self.column,
            "classes": self.classes,
        }

    def value_fits(self, text: str) -> bool:
        """Whether *text* is a prediction as this contract writes one."""
        if self.kind is Kind.CLASSIFICATION:
            return whole_below(text, self.classes)
        return finite_float32(text)

    def check(self, data: bytes) -> list[Problem]:
        """Everything that is wrong with *data* as a file under this contract, all of it at once.
        An empty list means the file is valid.

        Three things end the check early, because nothing after them can be judged: an empty
        file, bytes that are not UTF-8, and a first line that is not the header.
        """
        if not data:
            return [Problem("err.empty")]
        problems = []
        if data.startswith(BOM):
            problems.append(Problem("err.bom"))
            data = data[len(BOM) :]
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return [*problems, Problem("err.encoding")]
        lines = text.split("\n")
        if lines[-1] == "":
            lines.pop()
        lines = [line.removesuffix("\r") for line in lines]
        if not lines or lines[0] != self.header:
            return [*problems, Problem("err.header", {"header": self.header})]

        rows = lines[1:]
        if len(rows) != self.rows:
            problems.append(
                Problem("err.rows", {"rows": self.rows, "found": len(rows)})
            )
        seen: set[int] = set()
        # For each kind of mistake: how many lines make it, and the first of them.
        found: dict[str, list[int]] = {
            "err.line": [],
            f"err.{self.column}": [],
            "err.index": [],
            "err.duplicate": [],
        }
        for number, line in enumerate(rows, start=2):
            parts = line.split(",")
            if len(parts) != 2 or WHOLE.fullmatch(parts[0]) is None:
                found["err.line"].append(number)
                continue
            index = int(parts[0]) if whole_below(parts[0], self.rows) else None
            if not self.value_fits(parts[1]):
                found[f"err.{self.column}"].append(number)
                # The test case was named, only its prediction is wrong: it is not missing too.
                if index is not None:
                    seen.add(index)
            elif index is None:
                found["err.index"].append(number)
            elif index in seen:
                found["err.duplicate"].append(number)
            else:
                seen.add(index)
        top = {
            "err.class": {"max": self.classes - 1},
            "err.index": {"max": self.rows - 1},
        }
        for key, numbers in found.items():
            if numbers:
                problems.append(
                    Problem(
                        key,
                        {
                            "n": len(numbers),
                            "line": numbers[0],
                            **top.get(key, {}),
                        },
                    )
                )
        missing = [index for index in range(self.rows) if index not in seen]
        if missing:
            problems.append(
                Problem("err.missing", {"n": len(missing), "index": missing[0]})
            )
        return problems

    def table(self, data: bytes) -> pl.DataFrame:
        """A valid file as a table with the columns ``index`` and ``class`` or ``target``, sorted
        by index, so that row i is test case i.

        Raises ValueError for a file check() has something to say about: only bytes that passed
        are handed to polars.
        """
        if self.check(data):
            raise ValueError("not a file under this contract")
        kind = pl.Int64 if self.kind is Kind.CLASSIFICATION else pl.Float32
        with READING:
            frame = pl.read_csv(
                io.BytesIO(data), schema={INDEX: pl.Int64, self.column: kind}
            )
        if frame.height != self.rows or frame.null_count().row(0) != (0, 0):
            # check() and polars read the same bytes; where they disagree, nothing is scored.
            raise ValueError(
                "polars read another table than the contract describes"
            )
        return frame.sort(INDEX)

    def values(self, data: bytes) -> pl.Series:
        """The predictions of a valid file by index: element i belongs to test case i."""
        return self.table(data)[self.column]

    def write(self, values: Iterable[int] | Iterable[float]) -> bytes:
        """The file that predicts values[i] for test case i, as polars writes it: the header,
        ascending indices, LF. Raises ValueError if that is no valid file (a value out of range,
        the wrong number of them)."""
        try:
            # Nothing is made to fit: 0.5 is no class, and it does not become class 0 here either.
            if self.kind is Kind.CLASSIFICATION:
                whole = [operator.index(value) for value in values]  # type: ignore[arg-type]  # a float is refused here, at run time
                series = pl.Series(whole, dtype=pl.Int64)
            else:
                series = pl.Series(
                    [float(value) for value in values], dtype=pl.Float32
                )
        except (TypeError, OverflowError) as error:
            raise ValueError(
                f"these values make no valid file: {type(error).__name__}"
            ) from None
        frame = pl.DataFrame({INDEX: range(len(series)), self.column: series})
        data = frame.write_csv().encode("utf-8")
        problems = self.check(data)
        if problems:
            raise ValueError(
                "these values make no valid file: "
                + ", ".join(p.key for p in problems)
            )
        return data

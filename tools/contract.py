"""The contract of a submission file, said once (DEVELOPMENT_PLAN.md §25, §47).

A submission is a text file in UTF-8 of exactly ``rows + 1`` lines:

    index,class      the header: exactly these bytes
    0,1              one line for each test case: its index, a comma, the prediction
    1,0
    ...

* ``index`` is the number of the test case, a whole number from 0 to ``rows - 1``. Every one of
  them appears exactly once, in any order.
* The prediction depends on the kind of task (§47.2):

  - exclusive classification with k classes: one column ``class``, a whole number from 0 to
    k - 1 (binary: 0 or 1);
  - inclusive classification with k classes, each one there or not: k columns ``class_0`` to
    ``class_{k-1}``, each 0 or 1;
  - regression with d values: one column ``target``, or d columns ``target_0`` to
    ``target_{d-1}``, each a decimal number that is finite in the labels' type (float16, float32
    or float64), such as ``-1.5``, ``3`` or ``2.5e-3``.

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

import numpy as np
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
    # Exactly one of k classes per test case ("exklusiv" on the moderation page).
    CLASSIFICATION = "classification"
    # Each of k classes there or not, independently ("inklusiv").
    INCLUSIVE = "inclusive"
    # d numbers per test case.
    REGRESSION = "regression"


# The types a regression's labels may have, and how struct packs one: a value is valid where it
# stays finite in it. float64 is every finite double.
FLOATS = {"float16": "<e", "float32": "<f", "float64": ""}
# The most columns of predictions a file may have: k for an inclusive classification, d for a
# regression.
WIDTH_MAX = 1000


def whole_below(text: str, limit: int) -> bool:
    """Whether *text* is a whole number, written the one way, and smaller than *limit*."""
    return (
        WHOLE.fullmatch(text) is not None
        and len(text) <= DIGITS_MAX
        and int(text) < limit
    )


def finite_as(text: str, dtype: str) -> bool:
    """Whether *text* is a decimal number that stays finite when it is stored as *dtype*, one of
    FLOATS."""
    if DECIMAL.fullmatch(text) is None:
        return False
    value = float(text)
    if not math.isfinite(value):
        return False
    code = FLOATS[dtype]
    if not code:
        return True
    try:
        struct.pack(code, value)
    except OverflowError:
        return False
    return True


def finite_float32(text: str) -> bool:
    """Whether *text* is a decimal number that stays finite when it is stored as a float32."""
    return finite_as(text, "float32")


@dataclass(frozen=True)
class Contract:
    """What a submission file of one competition is: how many test cases, and what is predicted.

    A competition declares one (COMPETITION.contract). The pages describe it, the service and
    the scorer check against it, and tools/validate.js carries the same numbers for the command
    line (a test holds them together).
    """

    rows: int
    kind: Kind = Kind.CLASSIFICATION
    # k, for a classification of either kind; 0 for a regression.
    classes: int = 2
    # d, for a regression: how many values each test case has. 1 for a classification.
    targets: int = 1
    # The type of a regression's labels (FLOATS), "" for a classification: a class is a class.
    dtype: str = ""

    def __post_init__(self) -> None:
        if not 1 <= self.rows < 10**DIGITS_MAX:
            raise ValueError(
                f"a contract needs between 1 and {10**DIGITS_MAX - 1} test cases, not {self.rows}"
            )
        if self.kind is Kind.REGRESSION:
            if self.classes != 0:
                raise ValueError("a regression has no classes")
            if not 1 <= self.targets <= WIDTH_MAX:
                raise ValueError(
                    f"a regression has 1 to {WIDTH_MAX} values per test case, not {self.targets}"
                )
            if self.dtype == "":
                object.__setattr__(self, "dtype", "float32")
            if self.dtype not in FLOATS:
                raise ValueError(
                    f"a regression's labels are one of {', '.join(FLOATS)}, not {self.dtype!r}"
                )
            return
        top = WIDTH_MAX if self.kind is Kind.INCLUSIVE else 10**DIGITS_MAX - 1
        if not 2 <= self.classes <= top:
            raise ValueError(
                f"a classification needs at least two classes, not {self.classes}"
            )
        if self.targets != 1 or self.dtype:
            raise ValueError(
                "a classification has one prediction and no float type"
            )

    @classmethod
    def classification(cls, rows: int, classes: int = 2) -> Contract:
        """*rows* test cases, each predicted as one of *classes* classes, 0 to classes - 1."""
        return cls(rows=rows, kind=Kind.CLASSIFICATION, classes=classes)

    @classmethod
    def inclusive(cls, rows: int, classes: int) -> Contract:
        """*rows* test cases, each with *classes* columns of 0 or 1: which classes it has."""
        return cls(rows=rows, kind=Kind.INCLUSIVE, classes=classes)

    @classmethod
    def regression(
        cls, rows: int, targets: int = 1, dtype: str = "float32"
    ) -> Contract:
        """*rows* test cases, each predicted as *targets* numbers, finite as *dtype*."""
        return cls(
            rows=rows,
            kind=Kind.REGRESSION,
            classes=0,
            targets=targets,
            dtype=dtype,
        )

    @property
    def column(self) -> str:
        """What is predicted, by the name of its column or the stem of its columns: ``class``
        for a classification of either kind, ``target`` for a regression."""
        return "target" if self.kind is Kind.REGRESSION else "class"

    @property
    def columns(self) -> tuple[str, ...]:
        """The columns after the index, in their order."""
        width = self.width
        if width == 1:
            return (self.column,)
        return tuple(f"{self.column}_{number}" for number in range(width))

    @property
    def width(self) -> int:
        """How many predictions a line has."""
        if self.kind is Kind.INCLUSIVE:
            return self.classes
        return self.targets if self.kind is Kind.REGRESSION else 1

    @property
    def value_key(self) -> str:
        """The name of a prediction that does not fit, in its problem's key: ``err.class``,
        ``err.label`` (an inclusive classification's 0 or 1) or ``err.target``."""
        return {
            Kind.CLASSIFICATION: "class",
            Kind.INCLUSIVE: "label",
            Kind.REGRESSION: "target",
        }[self.kind]

    @property
    def header(self) -> str:
        """The first line of every file, without its line end."""
        return ",".join((INDEX, *self.columns))

    @property
    def lines(self) -> int:
        """How many lines a file has: the header and one per test case."""
        return self.rows + 1

    def as_json(self) -> dict:
        """The contract as tools/validate.js reads it, and as a score table records it. The
        contracts from before §47 keep their three fields, so that their tables still match."""
        found: dict = {
            "rows": self.rows,
            "column": self.column,
            "classes": self.classes,
        }
        if self.kind is Kind.INCLUSIVE:
            found["kind"] = self.kind.value
        if self.targets != 1:
            found["targets"] = self.targets
        if self.kind is Kind.REGRESSION and self.dtype != "float32":
            found["dtype"] = self.dtype
        return found

    def value_fits(self, text: str) -> bool:
        """Whether *text* is one prediction as this contract writes one."""
        if self.kind is Kind.CLASSIFICATION:
            return whole_below(text, self.classes)
        if self.kind is Kind.INCLUSIVE:
            return text in ("0", "1")
        return finite_as(text, self.dtype)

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
        value_key = f"err.{self.value_key}"
        # For each kind of mistake: how many lines make it, and the first of them.
        found: dict[str, list[int]] = {
            "err.line": [],
            value_key: [],
            "err.index": [],
            "err.duplicate": [],
        }
        fields = 1 + self.width
        for number, line in enumerate(rows, start=2):
            parts = line.split(",")
            if len(parts) != fields or WHOLE.fullmatch(parts[0]) is None:
                found["err.line"].append(number)
                continue
            index = int(parts[0]) if whole_below(parts[0], self.rows) else None
            if not all(self.value_fits(part) for part in parts[1:]):
                found[value_key].append(number)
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

    @property
    def polars_type(self) -> type[pl.DataType]:
        """How polars reads a prediction: a whole number, or a float as wide as the labels'
        type (float16 is read as float32, which holds every float16 exactly)."""
        if self.kind is not Kind.REGRESSION:
            return pl.Int64
        return pl.Float64 if self.dtype == "float64" else pl.Float32

    def table(self, data: bytes) -> pl.DataFrame:
        """A valid file as a table with the columns ``index`` and those of the predictions,
        sorted by index, so that row i is test case i.

        Raises ValueError for a file check() has something to say about: only bytes that passed
        are handed to polars.
        """
        if self.check(data):
            raise ValueError("not a file under this contract")
        kind = self.polars_type
        with READING:
            frame = pl.read_csv(
                io.BytesIO(data),
                schema={INDEX: pl.Int64, **dict.fromkeys(self.columns, kind)},
            )
        if frame.height != self.rows or any(frame.null_count().row(0)):
            # check() and polars read the same bytes; where they disagree, nothing is scored.
            raise ValueError(
                "polars read another table than the contract describes"
            )
        return frame.sort(INDEX)

    def values(self, data: bytes) -> np.ndarray:
        """The predictions of a valid file by index: row i belongs to test case i. One value per
        row where the file has one column of predictions, else a row of them: shape (rows,) or
        (rows, width). Whole numbers as int64, values as float32 or float64."""
        frame = self.table(data).select(self.columns)
        if self.width == 1:
            return frame.to_series().to_numpy()
        return frame.to_numpy()

    def write(self, values: Iterable) -> bytes:
        """The file that predicts values[i] for test case i, as polars writes it: the header,
        ascending indices, LF. A value is one number where the file has one column of
        predictions, else a row of them. Raises ValueError if that is no valid file (a value out
        of range, the wrong number of them)."""
        try:
            rows = [
                [value] if self.width == 1 else list(value) for value in values
            ]
            if any(len(row) != self.width for row in rows):
                raise ValueError(
                    f"these values make no valid file: rows of {self.width} expected"
                )
            # Nothing is made to fit: 0.5 is no class, and it does not become class 0 here either.
            if self.kind is Kind.REGRESSION:
                columns = [
                    pl.Series(
                        [float(row[at]) for row in rows], dtype=self.polars_type
                    )
                    for at in range(self.width)
                ]
            else:
                columns = [
                    pl.Series(
                        [operator.index(row[at]) for row in rows],
                        dtype=pl.Int64,
                    )
                    for at in range(self.width)
                ]
        except (TypeError, OverflowError) as error:
            raise ValueError(
                f"these values make no valid file: {type(error).__name__}"
            ) from None
        frame = pl.DataFrame(
            {
                INDEX: range(len(rows)),
                **dict(zip(self.columns, columns, strict=True)),
            }
        )
        data = frame.write_csv().encode("utf-8")
        problems = self.check(data)
        if problems:
            raise ValueError(
                "these values make no valid file: "
                + ", ".join(p.key for p in problems)
            )
        return data

"""tools/contract.py: what a submission file is, for each kind of task.

What the two validators say about a broken file is tests/test_parity.py. Here: the contract as
an object, the files it writes and reads, and that polars only ever sees a file that passed.
"""

from __future__ import annotations

import random
from types import ModuleType
from typing import Any

import contract as contract_module
import numpy as np
import polars as pl
import pytest
import sitelib
from contract import Contract, Kind

BINARY = Contract.classification(rows=12)
FIVE = Contract.classification(rows=12, classes=5)
REGRESSION = Contract.regression(rows=6)
INCLUSIVE = Contract.inclusive(rows=5, classes=3)
TWO_VALUES = Contract.regression(rows=5, targets=2, dtype="float64")


def test_a_contract_says_its_header_and_its_size() -> None:
    assert (BINARY.header, BINARY.column, BINARY.lines) == (
        "index,class",
        "class",
        13,
    )
    assert (REGRESSION.header, REGRESSION.column, REGRESSION.lines) == (
        "index,target",
        "target",
        7,
    )
    assert BINARY.as_json() == {"rows": 12, "column": "class", "classes": 2}
    assert FIVE.as_json() == {"rows": 12, "column": "class", "classes": 5}
    assert REGRESSION.as_json() == {"rows": 6, "column": "target", "classes": 0}
    assert (
        BINARY.kind is Kind.CLASSIFICATION
        and REGRESSION.kind is Kind.REGRESSION
    )
    # §47: the contracts from before keep their three fields (score tables are read by them),
    # the new ones say what is different.
    assert (INCLUSIVE.header, INCLUSIVE.width, INCLUSIVE.value_key) == (
        "index,class_0,class_1,class_2",
        3,
        "label",
    )
    assert INCLUSIVE.as_json() == {
        "rows": 5,
        "column": "class",
        "classes": 3,
        "kind": "inclusive",
    }
    assert (TWO_VALUES.header, TWO_VALUES.width, TWO_VALUES.dtype) == (
        "index,target_0,target_1",
        2,
        "float64",
    )
    assert TWO_VALUES.as_json() == {
        "rows": 5,
        "column": "target",
        "classes": 0,
        "targets": 2,
        "dtype": "float64",
    }
    assert (
        REGRESSION.dtype == "float32" == Contract(6, Kind.REGRESSION, 0).dtype
    )


def test_rows_of_predictions_are_written_and_read_back() -> None:
    """An inclusive classification and a regression with two values: one row of predictions per
    test case, back as an array of that shape."""
    import numpy as np

    rows = [[1, 0, 1], [0, 0, 0], [1, 1, 1], [0, 1, 0], [0, 0, 1]]
    data = INCLUSIVE.write(rows)
    assert data.startswith(b"index,class_0,class_1,class_2\n0,1,0,1\n")
    assert INCLUSIVE.values(data).tolist() == rows
    pairs = [[0.5, -1.0], [1e300, 2.0], [3.0, 4.0], [0.0, 0.25], [7.0, 8.0]]
    data = TWO_VALUES.write(pairs)
    assert TWO_VALUES.values(data).tolist() == pairs
    assert TWO_VALUES.values(data).dtype == np.float64
    for wrong in ([[1, 0]] * 5, [[1, 0, 2]] * 5, [[0.5, 0, 1]] * 5):
        with pytest.raises(ValueError, match="no valid file"):
            INCLUSIVE.write(wrong)


@pytest.mark.parametrize(
    "arguments",
    [
        {"rows": 0},
        {"rows": -1},
        {"rows": 10**9},
        {"rows": 5, "classes": 1},
        {"rows": 5, "classes": 0},
        {"rows": 5, "kind": Kind.REGRESSION, "classes": 2},
        {"rows": 5, "kind": Kind.INCLUSIVE, "classes": 1},
        {"rows": 5, "kind": Kind.INCLUSIVE, "classes": 1001},
        {"rows": 5, "kind": Kind.REGRESSION, "classes": 0, "targets": 0},
        {"rows": 5, "kind": Kind.REGRESSION, "classes": 0, "targets": 1001},
        {"rows": 5, "kind": Kind.REGRESSION, "classes": 0, "dtype": "float8"},
        {"rows": 5, "kind": Kind.REGRESSION, "classes": 0, "dtype": "int8"},
        {"rows": 5, "classes": 2, "dtype": "float32"},
        {"rows": 5, "classes": 2, "targets": 2},
    ],
)
def test_a_contract_that_makes_no_sense_cannot_be_declared(
    arguments: dict,
) -> None:
    with pytest.raises(ValueError):
        Contract(**arguments)


def test_the_competition_declares_a_binary_contract_for_every_test_picture(
    ev: ModuleType, ids: list[int]
) -> None:
    assert ev.COMPETITION.contract is ev.CONTRACT
    assert ev.CONTRACT == Contract.classification(rows=len(ids), classes=2)


def test_what_is_written_is_valid_and_reads_back(ids: list[int]) -> None:
    classes = [index % 2 for index in range(BINARY.rows)]
    data = BINARY.write(classes)
    assert data == b"index,class\n" + b"".join(
        f"{i},{c}\n".encode() for i, c in enumerate(classes)
    )
    assert BINARY.check(data) == [] and BINARY.values(data).tolist() == classes
    assert BINARY.table(data).columns == ["index", "class"] and BINARY.table(
        data
    )["index"].to_list() == list(range(12))

    targets = [0.25, -1.5, 3, 2.5e-3, 1e30, -0.0]
    written = REGRESSION.write(targets)
    assert (
        written.startswith(b"index,target\n0,0.25\n1,-1.5\n")
        and REGRESSION.check(written) == []
    )
    read = REGRESSION.values(written)
    assert read.dtype == "float32" and read.tolist() == pytest.approx(
        targets, rel=1e-6
    )


@pytest.mark.parametrize(
    ("contract", "values"),
    [
        (BINARY, [0] * 11),  # one too few
        (BINARY, [0] * 13),
        (BINARY, [0] * 11 + [2]),  # no such class
        (BINARY, [0] * 11 + [-1]),
        (BINARY, [0.5] * 12),
        (FIVE, [5] * 12),
        (REGRESSION, [1.0] * 5 + [float("nan")]),
        (REGRESSION, [1.0] * 5 + [float("inf")]),
        (REGRESSION, [1.0] * 5 + [1e39]),  # too large for a float32
    ],
)
def test_values_that_make_no_valid_file_are_not_written(
    contract: Contract, values: list
) -> None:
    with pytest.raises(ValueError, match="no valid file"):
        contract.write(values)


def test_the_line_on_the_page_writes_a_valid_file(ev: ModuleType) -> None:
    """The competition's page tells participants how to write the file with polars. What that
    line writes has to pass, for a list and for a NumPy array of whole numbers; and where the
    predictions are not whole numbers, the file is refused instead of read as something."""
    line = 'pl.DataFrame({{"index": range(len(pred)), "class": pred}}).write_csv("submission.csv")'
    assert all(line in text for text in ev.TEXT.values())
    rows = ev.CONTRACT.rows

    def written(pred: object) -> bytes:
        return (
            pl.DataFrame({"index": range(rows), "class": pred})
            .write_csv()
            .encode("utf-8")
        )

    rng = np.random.default_rng(1)
    whole = rng.integers(0, 2, rows)
    for pred in (
        whole.tolist(),
        whole,
        whole.astype(np.uint8),
        whole.astype(np.int32),
    ):
        assert ev.CONTRACT.check(written(pred)) == []
        assert ev.CONTRACT.values(written(pred)).tolist() == whole.tolist()
    for pred in (
        whole.astype(np.float32),
        whole.astype(bool),
        rng.random(rows),
    ):
        assert [p.key for p in ev.CONTRACT.check(written(pred))] == [
            "err.class"
        ]


def test_polars_never_sees_a_file_that_did_not_pass(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The native reader gets digits, commas and line ends, and nothing a stranger chose."""
    seen = []
    real = pl.read_csv

    def watched(source: Any, **options: Any) -> Any:
        seen.append(source.getvalue())
        return real(source, **options)

    monkeypatch.setattr(contract_module.pl, "read_csv", watched)
    good = BINARY.write([0] * 12)
    for bad in (
        b"",
        b"\xff\xfe",
        good.replace(b"index", b"id"),
        good.replace(b"\n5,0", b"\n5,x"),
        good[:-4],
        good + b'"',
    ):
        assert BINARY.check(bad) != []
        with pytest.raises(ValueError, match="not a file under this contract"):
            BINARY.table(bad)
    assert seen == []
    assert BINARY.values(good).tolist() == [0] * 12 and seen == [good]


def test_polars_reads_what_the_contract_checked() -> None:
    """Two readers go over a valid file: the line check here and then polars. They must agree
    on every value, whatever the order of the lines and their ends."""
    rng = random.Random(4)
    for _ in range(40):
        classes = [rng.randrange(5) for _ in range(FIVE.rows)]
        lines = [f"{index},{value}" for index, value in enumerate(classes)]
        rng.shuffle(lines)
        end = rng.choice(["\n", "\r\n"])
        data = (end.join([FIVE.header, *lines]) + rng.choice(["", end])).encode(
            "utf-8"
        )
        assert FIVE.check(data) == [], data
        assert FIVE.values(data).tolist() == classes
    numbers = [
        "0",
        "-0",
        "7",
        "0.5",
        "-12.25",
        "1e3",
        "2.5E-3",
        "3.4028235e38",
        "1e-50",
    ]
    for _ in range(40):
        chosen = [rng.choice(numbers) for _ in range(REGRESSION.rows)]
        data = (
            "index,target\n"
            + "".join(f"{i},{text}\n" for i, text in enumerate(chosen))
        ).encode("utf-8")
        assert REGRESSION.check(data) == [], data
        wanted = (
            np.array([float(text) for text in chosen])
            .astype(np.float32)
            .tolist()
        )
        assert REGRESSION.values(data).tolist() == wanted


def spoiled(contract: Contract) -> list[bytes]:
    """Files that make every kind of mistake the contract names, between them."""
    one = "1.5" if contract.kind is Kind.REGRESSION else "0"
    value = ",".join([one] * contract.width)
    good = (
        contract.header
        + "\n"
        + "".join(f"{i},{value}\n" for i in range(contract.rows))
    ).encode()
    lines = good.split(b"\n")
    return [
        b"",
        b"\xef\xbb\xbf" + good,
        b"\xff\xfe" + good,
        good.replace(b"index", b"id", 1),
        good + b"\n",
        b"\n".join([*lines[:3], b"1, " + value.encode(), *lines[4:]]),
        b"\n".join([*lines[:3], b"1,x", *lines[4:]]),
        b"\n".join([*lines[:3], b"99," + value.encode(), *lines[4:]]),
        b"\n".join([*lines[:3], b"0," + value.encode(), *lines[4:]]),
    ]


@pytest.mark.parametrize(
    "contract",
    [BINARY, FIVE, REGRESSION, INCLUSIVE, TWO_VALUES],
    ids=["binary", "five", "regression", "inclusive", "two_values"],
)
def test_every_problem_can_be_said_in_every_language(
    contract: Contract,
) -> None:
    """A problem is a key of the catalogue plus its numbers. A key without a sentence, or a
    sentence that asks for a number the check does not give, would only show on the day
    somebody makes that mistake."""
    keys = set()
    for data in spoiled(contract):
        for problem in contract.check(data):
            keys.add(problem.key)
            for lang in sitelib.STRINGS:
                assert problem.text(lang).strip(), (problem.key, lang)
    value_key = f"err.{contract.value_key}"
    named = {
        "err.empty",
        "err.bom",
        "err.encoding",
        "err.header",
        "err.rows",
        "err.line",
        "err.index",
    }
    assert keys == named | {value_key, "err.duplicate", "err.missing"}
    # And no sentence is left over for a mistake nobody can make any more.
    for lang, catalogue in sitelib.STRINGS.items():
        said = {key for key in catalogue if key.startswith("err.")}
        assert said == named | {
            "err.class",
            "err.label",
            "err.target",
            "err.duplicate",
            "err.missing",
        }, lang

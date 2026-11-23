"""tools/validate.js (what students run) against tools/contract.py (what decides).

The two are the same rules written twice, so they are held to the same answer: for every case
both must name the same problems, by key and by number (DEVELOPMENT_PLAN.md §25). The dangerous
direction is a file the validator accepts and the evaluator rejects, where the student was told
it is fine; with one answer for both, neither direction is left.
"""

from __future__ import annotations

import json
import random
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import build as build_module
import pytest
import sitelib
from conftest import ROOT, SAMPLE
from contract import Contract

VALIDATOR = ROOT / "tools" / "validate.js"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

BINARY = Contract.classification(rows=12)
FIVE = Contract.classification(rows=12, classes=5)
REGRESSION = Contract.regression(rows=6)
# §47: each of k classes there or not; d values per case; the labels' type decides what is finite.
INCLUSIVE = Contract.inclusive(rows=8, classes=3)
TWO_VALUES = Contract.regression(rows=6, targets=2)
HALF = Contract.regression(rows=6, dtype="float16")
DOUBLE = Contract.regression(rows=6, dtype="float64")

Case = tuple[Contract, bytes, bool]


def file_of(
    contract: Contract,
    rows: Sequence[tuple[object, object]],
    header: str | None = None,
    eol: str = "\n",
) -> str:
    header = contract.header if header is None else header
    return (
        header + eol + "".join(f"{index},{value}{eol}" for index, value in rows)
    )


def cases() -> dict[str, Case]:
    """name -> (the contract, the file's bytes, whether it is valid)."""
    rows: list[tuple[object, object]] = [
        (index, index % 2) for index in range(BINARY.rows)
    ]
    good = file_of(BINARY, rows)

    def changed(at: int, row: tuple[object, object]) -> str:
        return file_of(BINARY, [*rows[:at], row, *rows[at + 1 :]])

    def line(text: str) -> str:
        """The good file with its sixth line replaced by *text*."""
        lines = good.split("\n")
        return "\n".join([*lines[:5], text, *lines[6:]])

    table: dict[str, tuple[Contract, str | bytes, bool]] = {
        # ---- what the contract leaves open
        "valid": (BINARY, good, True),
        "crlf": (BINARY, file_of(BINARY, rows, eol="\r\n"), True),
        "mixed_line_ends": (BINARY, good.replace("\n", "\r\n", 3), True),
        "no_final_line_end": (BINARY, good.removesuffix("\n"), True),
        "shuffled": (BINARY, file_of(BINARY, list(reversed(rows))), True),
        "all_one_class": (
            BINARY,
            file_of(BINARY, [(index, 1) for index in range(12)]),
            True,
        ),
        # ---- the file as a whole
        "empty_file": (BINARY, "", False),
        "only_a_line_end": (BINARY, "\n", False),
        "header_only": (BINARY, "index,class\n", False),
        "header_without_line_end": (BINARY, "index,class", False),
        "byte_order_mark": (BINARY, "﻿" + good, False),
        "byte_order_mark_and_more": (BINARY, "﻿" + changed(0, (0, "x")), False),
        "utf16": (BINARY, good.encode("utf-16"), False),
        "latin1_byte": (BINARY, good.encode() + b"\xe4\n", False),
        "overlong_utf8": (BINARY, good.encode() + b"\xc0\xaf\n", False),
        "lone_surrogate": (BINARY, good.encode() + b"\xed\xa0\x80\n", False),
        "nul_byte": (BINARY, line("4,\x000"), False),
        "lone_carriage_returns": (BINARY, good.replace("\n", "\r"), False),
        "cr_cr_lf": (BINARY, line("4,0\r\r"), False),
        # ---- the header
        "format_of_before": (
            BINARY,
            file_of(
                BINARY,
                [(i, ("triangle", "square")[i % 2]) for i in range(12)],
                "id,label",
            ),
            False,
        ),
        "old_header_new_rows": (
            BINARY,
            file_of(BINARY, rows, "id,label"),
            False,
        ),
        "upper_case_header": (
            BINARY,
            file_of(BINARY, rows, "Index,Class"),
            False,
        ),
        "header_with_a_space": (
            BINARY,
            file_of(BINARY, rows, "index, class"),
            False,
        ),
        "quoted_header": (
            BINARY,
            file_of(BINARY, rows, '"index","class"'),
            False,
        ),
        "reordered_columns": (
            BINARY,
            file_of(BINARY, [(c, i) for i, c in rows], "class,index"),
            False,
        ),
        "pandas_index_column": (
            BINARY,
            file_of(BINARY, [(f"{i},{i}", c) for i, c in rows], ",index,class"),
            False,
        ),
        "semicolons": (BINARY, good.replace(",", ";"), False),
        "tabs": (BINARY, good.replace(",", "\t"), False),
        "no_header": (BINARY, good.split("\n", 1)[1], False),
        "header_of_a_regression": (
            BINARY,
            file_of(BINARY, rows, "index,target"),
            False,
        ),
        # ---- the number of lines
        "one_line_missing": (BINARY, file_of(BINARY, rows[:-1]), False),
        "one_line_too_many": (BINARY, file_of(BINARY, [*rows, (12, 0)]), False),
        "blank_line_at_the_end": (BINARY, good + "\n", False),
        "blank_line_inside": (BINARY, line("4,0\n"), False),
        "twice_the_file": (BINARY, good + good.split("\n", 1)[1], False),
        # ---- the index
        "duplicate_index": (BINARY, changed(4, (3, 0)), False),
        "index_out_of_range": (BINARY, changed(4, (12, 0)), False),
        "index_beyond_counting": (BINARY, changed(4, ("9" * 30, 0)), False),
        "index_of_ten_digits": (BINARY, changed(4, ("1000000000", 0)), False),
        "negative_index": (BINARY, changed(4, (-4, 0)), False),
        "index_with_a_plus": (BINARY, changed(4, ("+4", 0)), False),
        "index_with_a_leading_zero": (BINARY, changed(4, ("04", 0)), False),
        "float_index": (BINARY, changed(4, ("4.0", 0)), False),
        "index_with_a_space": (BINARY, changed(4, (" 4", 0)), False),
        "empty_index": (BINARY, changed(4, ("", 0)), False),
        "index_in_other_digits": (
            BINARY,
            changed(4, ("٤", 0)),
            False,
        ),  # ARABIC-INDIC DIGIT FOUR
        "index_in_wide_digits": (
            BINARY,
            changed(4, ("４", 0)),
            False,
        ),  # FULLWIDTH DIGIT FOUR
        # ---- the class
        "class_as_a_word": (BINARY, changed(4, (4, "square")), False),
        "class_as_a_float": (BINARY, changed(4, (4, "1.0")), False),
        "class_as_a_probability": (BINARY, changed(4, (4, "0.73")), False),
        "class_as_a_truth_value": (BINARY, changed(4, (4, "True")), False),
        "no_such_class": (BINARY, changed(4, (4, 2)), False),
        "negative_class": (BINARY, changed(4, (4, -1)), False),
        "empty_class": (BINARY, changed(4, (4, "")), False),
        "class_nan": (BINARY, changed(4, (4, "NaN")), False),
        "class_with_a_leading_zero": (BINARY, changed(4, (4, "01")), False),
        "class_with_a_space_before": (BINARY, changed(4, (4, " 1")), False),
        "class_with_a_space_after": (BINARY, changed(4, (4, "1 ")), False),
        "class_of_many_zeros": (BINARY, changed(4, (4, "0" * 12)), False),
        "class_beyond_counting": (BINARY, changed(4, (4, "1" * 30)), False),
        # Names of Object.prototype members: `value in table` is true for them in JavaScript.
        "class_constructor": (BINARY, changed(4, (4, "constructor")), False),
        "class_proto": (BINARY, changed(4, (4, "__proto__")), False),
        "bad_class_and_out_of_range": (BINARY, changed(4, (99, "x")), False),
        # ---- the line
        "three_fields": (BINARY, changed(4, (4, "0,0")), False),
        "one_field": (BINARY, line("4"), False),
        "trailing_comma": (BINARY, changed(4, (4, "0,")), False),
        "quoted_fields": (BINARY, changed(4, ('"4"', '"0"')), False),
        "tab_in_a_line": (BINARY, changed(4, (4, "\t0")), False),
        "no_break_space": (BINARY, changed(4, (4, " 0")), False),
        # Line breaks that are none: Python's splitlines() would take them, the contract does not.
        "vertical_tab": (BINARY, line("4,0\x0b5,1"), False),
        "unicode_line_separator": (BINARY, line("4,0 5,1"), False),
        "many_mistakes_at_once": (
            BINARY,
            file_of(
                BINARY,
                [
                    (0, 0),
                    (0, 1),
                    (1, "x"),
                    (50, 1),
                    ("z", 1),
                    (2, 1),
                    (2, 0),
                    (3, 3),
                ],
            )
            + "\n",
            False,
        ),
        # ---- more classes than two
        "five_classes": (
            FIVE,
            file_of(FIVE, [(index, index % 5) for index in range(12)]),
            True,
        ),
        "five_classes_and_a_sixth": (
            FIVE,
            file_of(FIVE, [(index, index % 6) for index in range(12)]),
            False,
        ),
        "five_classes_and_a_tenth": (
            FIVE,
            file_of(
                FIVE, [(index, 10 if index == 7 else 0) for index in range(12)]
            ),
            False,
        ),
        "five_classes_under_the_binary_contract": (
            BINARY,
            file_of(FIVE, [(i, i % 5) for i in range(12)]),
            False,
        ),
    }

    def target(text: str) -> str:
        return file_of(
            REGRESSION,
            [
                (index, text if index == 3 else "0.5")
                for index in range(REGRESSION.rows)
            ],
        )

    valid_targets = {
        "fraction": "0.25",
        "negative": "-1.5",
        "whole": "3",
        "exponent": "2.5e-3",
        "capital_exponent": "1E5",
        "signed_exponent": "1e+5",
        "minus_zero": "-0",
        "largest_float32": "3.4028235e38",
        "rounded_down_to_the_largest_float32": "3.40282356e38",
        "too_small_to_tell_from_zero": "1e-999",
        "many_digits": "0." + "123456789" * 5,
    }
    broken_targets = {
        "nan": "nan",
        "NaN": "NaN",
        "inf": "inf",
        "minus_infinity": "-Infinity",
        "too_large_for_float32": "1e39",
        "just_too_large": "3.5e38",
        "on_the_rounding_edge": "3.40282356779733661637539395458142568447e38",
        "too_large_for_any_float": "1e999",
        "no_digit_before_the_point": ".5",
        "no_digit_after_the_point": "5.",
        "plus_sign": "+1",
        "decimal_comma": "1,5",
        "hexadecimal": "0x10",
        "exponent_without_digits": "1e",
        "underscore": "1_000",
        "leading_zero": "01.5",
        "space": " 1.5",
        "empty": "",
        "other_digits": "١.٥",
        "word": "high",
    }
    for name, text in valid_targets.items():
        table[f"target_{name}"] = (REGRESSION, target(text), True)
    for name, text in broken_targets.items():
        table[f"target_{name}"] = (REGRESSION, target(text), False)
    table["class_column_under_a_regression"] = (
        REGRESSION,
        file_of(BINARY, [(i, 0) for i in range(6)]),
        False,
    )

    # ---- §47: an inclusive classification, d values, the labels' float type
    labels = [(index, f"{index % 2},{index // 2 % 2},0") for index in range(8)]

    def label_line(text: str) -> str:
        return file_of(
            INCLUSIVE,
            [(index, text if index == 5 else value) for index, value in labels],
        )

    table["labels_valid"] = (INCLUSIVE, file_of(INCLUSIVE, labels), True)
    table["labels_none_and_all"] = (
        INCLUSIVE,
        file_of(
            INCLUSIVE,
            [(i, "0,0,0" if i % 2 else "1,1,1") for i in range(8)],
        ),
        True,
    )
    for name, text in {
        "two": "0,2,0",
        "float": "0,1.0,0",
        "truth_value": "0,True,0",
        "minus_one": "-1,0,0",
        "empty_entry": "0,,0",
        "space": "0, 1,0",
        "nan": "nan,0,0",
        "leading_zero": "00,1,0",
    }.items():
        table[f"labels_{name}"] = (INCLUSIVE, label_line(text), False)
    table["labels_too_few_columns"] = (INCLUSIVE, label_line("0,1"), False)
    table["labels_too_many_columns"] = (INCLUSIVE, label_line("0,1,0,1"), False)
    table["labels_one_class_column"] = (
        INCLUSIVE,
        file_of(BINARY, [(i, 0) for i in range(8)]),
        False,
    )
    table["labels_header_without_numbers"] = (
        INCLUSIVE,
        file_of(INCLUSIVE, labels, header="index,class,class,class"),
        False,
    )
    table["labels_two_wrong_lines"] = (
        INCLUSIVE,
        file_of(
            INCLUSIVE,
            [
                (index, "1,1,2" if index in (2, 6) else value)
                for index, value in labels
            ],
        ),
        False,
    )

    pairs = [(index, f"{index}.5,-{index}") for index in range(6)]

    def pair_line(text: str) -> str:
        return file_of(
            TWO_VALUES,
            [(index, text if index == 3 else value) for index, value in pairs],
        )

    table["values_valid"] = (TWO_VALUES, file_of(TWO_VALUES, pairs), True)
    for name, text in {
        "one_missing": "1.5",
        "one_too_many": "1.5,2,3",
        "nan_second": "1.5,nan",
        "too_large_first": "1e39,0",
        "empty_second": "1.5,",
    }.items():
        table[f"values_{name}"] = (TWO_VALUES, pair_line(text), False)

    def typed(contract: Contract, text: str) -> str:
        return file_of(
            contract,
            [(index, text if index == 2 else "0.5") for index in range(6)],
        )

    for name, (text, valid) in {
        "largest": ("65504", True),
        "rounds_down_to_the_largest": ("65519.99", True),
        "rounds_to_infinity": ("65520", False),
        "minus_rounds_to_infinity": ("-65520", False),
        "too_large": ("1e5", False),
        "tiny": ("1e-30", True),
    }.items():
        table[f"float16_{name}"] = (HALF, typed(HALF, text), valid)
    for name, (text, valid) in {
        "beyond_float32": ("1e39", True),
        "largest_double": ("1.7976931348623157e308", True),
        "beyond_double": ("1e309", False),
        "nan": ("nan", False),
    }.items():
        table[f"float64_{name}"] = (DOUBLE, typed(DOUBLE, text), valid)

    return {
        name: (
            contract,
            content if isinstance(content, bytes) else content.encode("utf-8"),
            valid,
        )
        for name, (contract, content, valid) in table.items()
    }


CASES = cases()

# Every case goes through the core in one run of node: the bytes of each file and its contract.
CORE_DRIVER = """
const core = require(process.argv[2]);
const fs = require('fs');
const out = {};
for (const [name, file, contract] of JSON.parse(fs.readFileSync(process.argv[3], 'utf8'))) {
  const result = core.validateBytes(fs.readFileSync(file), contract, { fileName: 'submission.csv' });
  out[name] = {
    problems: result.errors.map((e) => [e.key, e.params]),
    messages: result.errors.map((e) => e.msg),
    warnings: result.warnings.length,
  };
}
console.log(JSON.stringify(out));
"""


def through_the_core(
    directory: Path, files: dict[str, tuple[Contract, bytes]]
) -> dict[str, dict]:
    """What tools/validate.js says about each file when called as a library, the way the browser
    calls it."""
    directory.mkdir(parents=True, exist_ok=True)
    listed = []
    for number, (name, (contract, data)) in enumerate(files.items()):
        path = directory / f"{number}.csv"
        path.write_bytes(data)
        listed.append([name, str(path), contract.as_json()])
    (directory / "cases.json").write_text(json.dumps(listed), encoding="utf-8")
    (directory / "driver.js").write_text(CORE_DRIVER, encoding="utf-8")
    run = subprocess.run(
        [
            NODE or "node",
            str(directory / "driver.js"),
            str(VALIDATOR),
            str(directory / "cases.json"),
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert run.returncode == 0, run.stdout + run.stderr
    return json.loads(run.stdout)


def said_here(contract: Contract, data: bytes) -> list[list]:
    """The problems tools/contract.py names, in the shape the core's come in."""
    return [[problem.key, problem.params] for problem in contract.check(data)]


@pytest.fixture(scope="module")
def core(tmp_path_factory: pytest.TempPathFactory) -> dict[str, dict]:
    files = {
        name: (contract, data) for name, (contract, data, _) in CASES.items()
    }
    return through_the_core(tmp_path_factory.mktemp("parity"), files)


@pytest.mark.parametrize("name", sorted(CASES))
def test_validator_and_contract_say_the_same(
    core: dict[str, dict], name: str
) -> None:
    contract, data, valid = CASES[name]
    here = said_here(contract, data)
    assert (here == []) == valid, here
    assert core[name]["problems"] == here
    # Every problem comes with a sentence for the person, and a good file with no complaint.
    assert (
        all(message.strip() for message in core[name]["messages"])
        and core[name]["warnings"] == 0
    )


def test_a_thousand_spoiled_files_get_the_same_answer_from_both(
    tmp_path: Path,
) -> None:
    """Beyond the cases somebody thought of: valid files with random bytes put in, taken out
    and swapped, under each kind of contract. Whatever comes out, both sides name the same
    problems with the same numbers."""
    rng = random.Random(20261118)
    pieces = [bytes([b]) for b in b'0123456789,,,\n\n\r .-+eE"x\t'] + [
        b"\xef\xbb\xbf",
        b"\xc3\xa4",
        b"\xff",
        b"\r\n",
        b"10",
        b"index",
        b"class",
        b"target",
        b"_1",
        b"",
    ]
    starts = {
        BINARY: BINARY.write(index % 2 for index in range(BINARY.rows)),
        FIVE: FIVE.write(index % 5 for index in range(FIVE.rows)),
        REGRESSION: REGRESSION.write([0.5, -1.25, 3, 2.5e-3, 1e30, 0]),
        INCLUSIVE: INCLUSIVE.write(
            [index % 2, index // 2 % 2, 1] for index in range(INCLUSIVE.rows)
        ),
        TWO_VALUES: TWO_VALUES.write(
            [index * 0.5, 1e30] for index in range(TWO_VALUES.rows)
        ),
        HALF: HALF.write([0.5, -1.25, 3, 2.5e-3, 60000, 0]),
        DOUBLE: DOUBLE.write([0.5, -1.25, 3, 2.5e-3, 1e300, 0]),
    }
    files: dict[str, tuple[Contract, bytes]] = {}
    for number in range(1000):
        contract = rng.choice(list(starts))
        spoiled = bytearray(starts[contract])
        for _ in range(rng.choice([1, 1, 1, 2, 3, 6])):
            at = rng.randrange(len(spoiled) + 1)
            spoiled[at : at + rng.choice([0, 0, 1, 1, 2, 5])] = rng.choice(
                pieces
            )
        files[str(number)] = (contract, bytes(spoiled))
    answers = through_the_core(tmp_path / "spoiled", files)
    valid = 0
    for name, (contract, data) in files.items():
        here = said_here(contract, data)
        assert answers[name]["problems"] == here, (contract, data)
        valid += not here
    # The spoiling is worth something only if it breaks most files and leaves some whole.
    assert 20 < valid < 500, valid


# ------------------------------------------------------------- the command line


def on_the_command_line(
    path: Path, *arguments: str
) -> subprocess.CompletedProcess:
    return subprocess.run(
        [NODE or "node", str(VALIDATOR), str(path), *arguments],
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_the_validators_table_is_the_competitions_own_contracts() -> None:
    """CONTRACTS in tools/validate.js is a second writing of every competition's contract, for
    the command line, which has no page to read it from. It is held against the first."""
    printed = subprocess.run(
        [
            NODE or "node",
            "-e",
            f"console.log(JSON.stringify(require({json.dumps(str(VALIDATOR))}).CONTRACTS))",
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    ours = {
        slug: build_module.load_competition(slug).CONTRACT.as_json()
        for slug in build_module.COMPETITIONS
    }
    assert json.loads(printed.stdout) == ours


def test_the_sample_submission_validates() -> None:
    run = on_the_command_line(SAMPLE)
    assert (
        run.returncode == 0
        and "is a valid submission for geomforms1" in run.stdout
    ), run.stdout


def test_the_command_line_says_what_the_core_says(
    tmp_path: Path, ev: ModuleType, labels: dict[int, int]
) -> None:
    """One core, two shells (DEVELOPMENT_PLAN.md §18.1): the command line is driven as a
    program, the core as a library, and both must agree, verdict and wording. And the verdict
    is the evaluator's."""
    good = "index,class\n" + "".join(
        f"{index},{value}\n" for index, value in labels.items()
    )
    files = {
        "valid": good,
        "crlf": good.replace("\n", "\r\n"),
        "format_of_before": "id,label\n"
        + "".join(
            f"{i},{('triangle', 'square')[x]}\n" for i, x in labels.items()
        ),
        "class_words": good.replace(",0\n", ",triangle\n"),
        "one_line_missing": good.rsplit("\n", 2)[0] + "\n",
        "byte_order_mark": "﻿" + good,
        "floats": good.replace(",1\n", ",1.0\n"),
        "empty": "",
    }
    encoded = {
        name: (ev.CONTRACT, text.encode("utf-8"))
        for name, text in files.items()
    }
    core = through_the_core(tmp_path / "core", encoded)
    for name, (_, data) in encoded.items():
        path = tmp_path / f"{name}.csv"
        path.write_bytes(data)
        run = on_the_command_line(path)
        assert run.returncode in (0, 1), run.stdout + run.stderr
        assert (
            (run.returncode == 0)
            == (ev.check_submission(data) == [])
            == (core[name]["problems"] == [])
        ), name
        printed = [
            line.removeprefix("[ERROR] ")
            for line in run.stdout.splitlines()
            if line.startswith("[ERROR] ")
        ]
        assert printed == core[name]["messages"], name
        if run.returncode:
            # A refusal ends with the whole contract in one sentence.
            assert (
                'The contract: header "index,class", then 4000 lines'
                in run.stdout
            ), name


def test_the_command_line_knows_its_competitions_and_nothing_else(
    tmp_path: Path,
) -> None:
    path = tmp_path / "s.csv"
    path.write_bytes(SAMPLE.read_bytes())
    assert (
        on_the_command_line(path, "--competition", "geomforms1").returncode == 0
    )
    for unknown in ("geomforms9", "constructor", "__proto__"):
        run = on_the_command_line(path, "--competition", unknown)
        assert run.returncode == 2 and "no such competition" in run.stderr, (
            unknown
        )
    assert on_the_command_line(path, "--sample", "x.csv").returncode == 2
    # A name that does not end in .csv is a warning, not a refusal.
    other = tmp_path / "s.txt"
    other.write_bytes(SAMPLE.read_bytes())
    run = on_the_command_line(other)
    assert (
        run.returncode == 0
        and "[WARNING] File does not end in .csv: s.txt" in run.stdout
    )


def test_the_command_line_takes_a_contract_named_in_full(
    tmp_path: Path,
) -> None:
    """What the check page of every competition prints (sitelib.cli_line()): the contract by
    rows and classes, or rows and a regression, for a competition the validator's own table
    does not know (§43.7). The same verdict as the contract's own check."""
    regression = Contract.regression(rows=3)
    three = Contract.classification(rows=3, classes=3)
    labels = Contract.inclusive(rows=3, classes=2)
    pairs = Contract.regression(rows=3, targets=2, dtype="float16")
    cases = {
        "values": (b"index,target\n0,1.5\n1,-2\n2,3e-2\n", regression),
        "classes": (b"index,class\n0,2\n1,0\n2,1\n", three),
        "a class too far": (b"index,class\n0,3\n1,0\n2,1\n", three),
        "labels": (b"index,class_0,class_1\n0,1,1\n1,0,0\n2,1,0\n", labels),
        "a label of 2": (
            b"index,class_0,class_1\n0,1,2\n1,0,0\n2,1,0\n",
            labels,
        ),
        "pairs": (b"index,target_0,target_1\n0,1,2\n1,3,4\n2,5,6\n", pairs),
        "a pair too large for float16": (
            b"index,target_0,target_1\n0,1,2\n1,3,70000\n2,5,6\n",
            pairs,
        ),
    }
    for name, (data, contract) in cases.items():
        path = tmp_path / "s.csv"
        path.write_bytes(data)
        command = sitelib.cli_line(contract).split()[3:]
        run = on_the_command_line(path, *command)
        assert run.returncode == (1 if contract.check(data) else 0), name
        assert "for this contract" in run.stdout, name
    path = tmp_path / "s.csv"
    for wrong in (
        ["--rows", "3"],
        ["--rows", "3", "--classes", "3", "--regression"],
        ["--rows", "3", "--classes", "1"],
        ["--rows", "03", "--regression"],
        ["--rows", "-3", "--regression"],
        ["--rows", "3", "--regression", "--competition", "geomforms1"],
        ["--classes", "3"],
        ["--rows", "3", "--regression", "--inclusive"],
        ["--rows", "3", "--classes", "3", "--targets", "2"],
        ["--rows", "3", "--classes", "3", "--dtype", "float16"],
        ["--rows", "3", "--regression", "--dtype", "float8"],
        ["--rows", "3", "--regression", "--targets", "0"],
        ["--rows", "3", "--regression", "--targets", "1001"],
        ["--rows", "3", "--classes", "1001", "--inclusive"],
    ):
        run = on_the_command_line(path, *wrong)
        assert run.returncode == 2 and "a contract is --rows N" in run.stderr, (
            wrong
        )


def test_the_browser_shell_carries_no_checking_of_its_own() -> None:
    """web/check.js may read a file and paint messages; deciding what is valid is the core's job,
    and what a file is checked against is the page's contract."""
    glue = (ROOT / "web" / "check.js").read_text(encoding="utf-8")
    assert "CompeteValidator.validateBytes" in glue and "arrayBuffer()" in glue
    code = "\n".join(
        line
        for line in glue.splitlines()
        if not line.lstrip().startswith(("*", "/*", "//"))
    )
    for own in (
        "index,class",
        "TextDecoder",
        ".split(",
        "err.",
        "fetch(",
        ".text()",
    ):
        assert own not in code, own

"""tools/validate.js (what students run) against geomforms1/evaluate.py (what decides).

The dangerous direction is a file the validator accepts and the evaluator rejects: the student
was told it is fine. The validator may be stricter, and the cases where it is are named below.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest
from conftest import ROOT, SAMPLE, write_csv

VALIDATOR = ROOT / "tools" / "validate.js"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def cases(labels: dict[str, str]) -> dict[str, tuple[str | bytes, bool, bool]]:
    """name -> (file content, evaluator accepts, validator accepts)."""
    rows = list(labels.items())
    number = {"triangle": "0", "square": "1"}

    def body(rs, header="id,label", eol="\n"):
        return header + eol + "".join(f"{i},{label}{eol}" for i, label in rs)

    def changed(index, row):
        return [*rows[:index], row, *rows[index + 1 :]]

    return {
        "names": (body(rows), True, True),
        "numbers": (body((i, number[x]) for i, x in rows), True, True),
        "mixed_forms": (body((i, number[x] if n % 2 else x) for n, (i, x) in enumerate(rows)), True, True),
        "crlf_and_bom": ("﻿" + body(rows, eol="\r\n"), True, True),
        "upper_case": (body(((i, x.upper()) for i, x in rows), header="ID,Label"), True, True),
        "quoted": (body(((f'"{i}"', f'"{x}"') for i, x in rows), header='"id","label"'), True, True),
        "extra_column": (body(((f"{n},{i}", x) for n, (i, x) in enumerate(rows)), header=",id,label"), True, True),
        "reordered_columns": (body(((x, i) for i, x in rows), header="label,id"), True, True),
        "shuffled_rows": (body(reversed(rows)), True, True),
        "no_header": (body(rows[1:], header=",".join(rows[0])), False, False),
        "semicolons": (body(rows).replace(",", ";"), False, False),
        "tabs": (body(rows).replace(",", "\t"), False, False),
        "empty_file": ("", False, False),
        "header_only": ("id,label\n", False, False),
        "one_row_missing": (body(rows[:-1]), False, False),
        "duplicate_id": (body(changed(0, rows[1])), False, False),
        "unknown_id": (body(changed(0, ("9999", "square"))), False, False),
        "float_id": (body(changed(0, (rows[0][0] + ".0", rows[0][1]))), False, False),
        "bad_label": (body(changed(0, (rows[0][0], "circle"))), False, False),
        "float_label": (body(changed(0, (rows[0][0], "1.0"))), False, False),
        "empty_label": (body(changed(0, (rows[0][0], ""))), False, False),
        "nan_label": (body(changed(0, (rows[0][0], "NaN"))), False, False),
        # Names of Object.prototype members: `label in ALIASES` is true for them in JavaScript.
        "label_constructor": (body(changed(0, (rows[0][0], "constructor"))), False, False),
        "label_proto": (body(changed(0, (rows[0][0], "__proto__"))), False, False),
        # The validator is stricter here, which is the harmless direction.
        "blank_line_inside": (body(rows[:3]) + "\n" + body(rows[3:], header="").lstrip("\n"), True, False),
    }


@pytest.fixture(scope="module")
def case_table(labels):
    return cases(labels)


CASE_NAMES = sorted(cases({"0": "triangle", "1": "square", "2": "triangle", "3": "square"}))


def run_validator(path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [NODE or "node", str(VALIDATOR), str(path), "--sample", str(SAMPLE)],
        capture_output=True,
        text=True,
        timeout=30,
    )


@pytest.mark.parametrize("name", CASE_NAMES)
def test_validator_and_evaluator(ev, tmp_path, truth_file, case_table, name):
    content, evaluator_accepts, validator_accepts = case_table[name]
    path = tmp_path / f"{name}.csv"
    path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))

    result = ev.score_submission(path, ev.load_ground_truth(truth_file))
    run = run_validator(path)
    assert run.returncode in (0, 1), run.stdout + run.stderr

    assert result.valid == evaluator_accepts, result.errors
    assert (run.returncode == 0) == validator_accepts, run.stdout
    # Whatever the table says: the validator never passes a file the evaluator rejects.
    assert not (run.returncode == 0 and not result.valid), run.stdout


def test_expected_rows_is_the_size_of_the_test_set(ids):
    """EXPECTED_ROWS is the fallback when a student runs the validator without --sample:
    a second definition of the test-set size, so it is held against the first."""
    found = re.search(r"^const EXPECTED_ROWS = (\d+);$", VALIDATOR.read_text(encoding="utf-8"), re.MULTILINE)
    assert found, "EXPECTED_ROWS not found in tools/validate.js"
    assert int(found.group(1)) == len(ids)


def test_the_sample_submission_validates(tmp_path, ids):
    path = write_csv(tmp_path / "copy.csv", ((i, "triangle") for i in ids))
    run = run_validator(path)
    assert run.returncode == 0, run.stdout


# ------------------------------------------------- the core against its own shell

CORE_DRIVER = """
const core = require(process.argv[2]);
const fs = require('fs');
const text = fs.readFileSync(process.argv[3], 'utf8');
const ids = core.idsFromText(fs.readFileSync(process.argv[4], 'utf8'));
const r = core.validateText(text, {
  fileName: process.argv[3], expectedIds: ids, sampleName: process.argv[4],
});
console.log(JSON.stringify({ errors: r.errors.map((e) => e.msg), ok: r.errors.length === 0 }));
"""


def run_core(tmp_path, path) -> dict:
    """What tools/validate.js reports when called as a library, the way the browser calls it."""
    driver = tmp_path / "core_driver.js"
    driver.write_text(CORE_DRIVER, encoding="utf-8")
    run = subprocess.run(
        [NODE or "node", str(driver), str(VALIDATOR), str(path), str(SAMPLE)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert run.returncode == 0, run.stdout + run.stderr
    return json.loads(run.stdout)


@pytest.mark.parametrize("name", CASE_NAMES)
def test_the_core_says_the_same_as_the_command_line(tmp_path, case_table, name):
    """One core, two shells (DEVELOPMENT_PLAN.md §18.1): the browser must not be a third
    definition of "valid". The command line is driven as a program, the core as a library,
    and both must agree -- verdict and wording."""
    content, _, validator_accepts = case_table[name]
    path = tmp_path / f"{name}.csv"
    path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))

    core = run_core(tmp_path, path)
    cli = run_validator(path)
    assert cli.returncode in (0, 1), cli.stdout + cli.stderr

    assert core["ok"] == (cli.returncode == 0) == validator_accepts, (core, cli.stdout)
    from_cli = [line.removeprefix("[ERROR] ") for line in cli.stdout.splitlines() if line.startswith("[ERROR] ")]
    assert core["errors"] == from_cli, (core["errors"], from_cli)


def test_the_browser_shell_carries_no_checking_of_its_own(tmp_path):
    """web/check.js may read a file and paint messages; deciding what is valid is the core's job."""
    glue = (ROOT / "web" / "check.js").read_text(encoding="utf-8")
    assert "CompeteValidator.validateText" in glue
    for own in ("triangle", "square", "id,label", "NULLISH", "parseLine"):
        assert own not in glue, own

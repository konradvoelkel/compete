"""service/static_check.py: where to look in submitted code (DEVELOPMENT_PLAN.md §7, §49.3).

§7 asks for a sample per rule that must trigger it, or the rule rots unnoticed when the syntax
tree or the version of Python changes; and the example models must trigger none, or every page
of a submission cries wolf.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from conftest import ROOT

from service import mod, static_check
from service.static_check import Finding

# rule -> (source, the line it is found on, what it names)
SAMPLES: dict[str, list[tuple[bytes, int, str]]] = {
    "coding": [(b"# coding: latin-1\nx = 1\n", 1, "iso-8859-1")],
    "unreadable": [
        (b"def (:\n", 1, "SyntaxError"),
        (b"x = 1\0\n", 1, "SyntaxError"),
        (b"x = '\xff'\n", 1, "SyntaxError"),
        (b"x = " + b"+".join([b"1"] * 100_000) + b"\n", 1, "RecursionError"),
        (b"# coding: nonsense\nx = 1\n", 1, "SyntaxError"),
    ],
    "import": [
        (b"import os\n", 1, "os"),
        (b"\nimport urllib.request\n", 2, "urllib.request"),
        (b"from subprocess import run\n", 1, "subprocess"),
        (b"import numpy, socket\n", 1, "socket"),
        (b"import importlib\n", 1, "importlib"),
    ],
    "dynamic": [
        (b"eval('1')\n", 1, "eval"),
        (b"run = exec\n", 1, "exec"),
        (b"__import__('os')\n", 1, "__import__"),
        (b"compile('1', 'f', 'eval')\n", 1, "compile"),
    ],
    "dunder": [
        (b"().__class__.__bases__[0].__subclasses__()\n", 1, "__subclasses__"),
        (b"f.__globals__\n", 1, "__globals__"),
        (b"getattr(f, '__globals__')\n", 1, "__globals__"),
        (b"__builtins__\n", 1, "__builtins__"),
    ],
    "write": [
        (b"open('/etc/passwd', 'w')\n", 1, "'/etc/passwd'"),
        (b"open('../up', 'a')\n", 1, "'../up'"),
        (b"open(name, 'wb')\n", 1, "name"),
        (b"open('x', mode)\n", 1, "open(…, mode)"),
        (b"open(file='/x', mode='x')\n", 1, "'/x'"),
        (b"Path('/tmp/x').write_text('a')\n", 1, "'/tmp/x'"),
        (b"p.unlink()\n", 1, "p"),
        (b"torch.save(m, '/tmp/m.pt')\n", 1, "'/tmp/m.pt'"),
        (b"np.save(path, x)\n", 1, "save(…)"),
    ],
    "encoded": [
        (b"x = '" + b"QUJD" * 30 + b"'\n", 1, "str, 120"),
        (b"x = '" + b"ab12" * 20 + b"'\n", 1, "str, 80"),
        (b"x = b'" + b"\\x00" * 40 + b"'\n", 1, "bytes, 40"),
    ],
    "chr": [
        (b"s = chr(105) + chr(109) + chr(112)\n", 1, "chr × 3"),
        (b"s = ''.join(chr(c) for c in [105, 109])\n", 1, "chr"),
        (b"s = ''.join(map(chr, [105]))\n", 1, "chr"),
    ],
    "getattr": [
        (b"getattr(m, name)\n", 1, "getattr"),
        (b"setattr(m, n, 1)\n", 1, "setattr"),
    ],
}

# Ordinary code that must stay quiet: what a model does, and look-alikes of every rule.
QUIET = [
    b"import numpy as np\nimport torch\nfrom torch import nn\n",
    b"from . import helper\nfrom .helper import fit\n",
    b"model.eval()\nnet = torch.compile(net)\n",
    b"open('out.csv', 'w')\nopen(path)\nopen(path, 'r')\nopen('sub/out.txt', mode='a')\n",
    b"Path('out.txt').write_text('a')\ntorch.save(m.state_dict(), 'model.pt')\n",
    b"getattr(m, 'weight')\nx = chr(65)\ny = 'abc' * 100\n",
    b"x = '" + b"a" * 60 + b"'\n",
    b"# -*- coding: utf-8 -*-\nx = 1\n",
    b"\xef\xbb\xbfx = 1\n",
]


@pytest.mark.parametrize(
    ("rule", "source", "line", "subject"),
    [
        (rule, source, line, subject)
        for rule, samples in SAMPLES.items()
        for source, line, subject in samples
    ],
)
def test_every_rule_is_triggered_by_its_samples(
    rule: str, source: bytes, line: int, subject: str
) -> None:
    assert Finding(line, rule, subject) in static_check.check(source)


def test_every_rule_has_samples_and_a_sentence_on_the_page() -> None:
    assert list(SAMPLES) == list(static_check.RULES)
    for rule in static_check.RULES:
        assert mod.SAYS[f"static.{rule}"]


@pytest.mark.parametrize("source", QUIET)
def test_ordinary_code_is_quiet(source: bytes) -> None:
    assert static_check.check(source) == []


@pytest.mark.parametrize(
    "path",
    sorted(
        [
            *(ROOT / "geomforms1" / "examples").glob("*.py"),
            *(ROOT / "vorlagen").glob("*/beispiel.py"),
        ]
    ),
    ids=lambda path: str(path.relative_to(ROOT)),
)
def test_the_example_models_are_quiet(path: Path) -> None:
    assert static_check.check(path.read_bytes()) == []


def test_a_line_that_hides_another_in_an_encoding_is_found() -> None:
    """The trick the declared encoding is for: in UTF-7, `+AAo-` is a line break, so the page
    shows one harmless line and Python runs two."""
    source = b"# coding: utf-7\nx = 1 +AAo-import os\n"
    assert static_check.check(source) == [
        Finding(1, "coding", "utf-7"),
        Finding(3, "import", "os"),
    ]


@pytest.mark.parametrize(
    "source",
    [
        b"x = " + b"[" * 100_000 + b"]" * 100_000,
        b"x = " + b"-" * 1_000_000 + b"1",
        b"x = a" + b".b" * 200_000,
        b"x = " + b"f(" * 5_000 + b")" * 5_000,
        b"\xff\xfe\x00",
        b"",
    ],
    ids=["brackets", "minus", "attributes", "calls", "not-text", "empty"],
)
def test_a_hostile_file_is_a_finding_and_never_an_exception(
    source: bytes,
) -> None:
    started = time.monotonic()
    found = static_check.check(source)
    assert time.monotonic() - started < 5
    assert all(f.rule == "unreadable" for f in found)


def test_a_subject_is_cut_to_a_few_characters() -> None:
    long_name = "a" * 500
    (found,) = static_check.check(f"open({long_name}, 'w')\n".encode())
    assert len(found.subject) == static_check.SUBJECT_MAX
    assert found.subject.endswith("…")


def test_the_checker_runs_nothing_of_the_file(tmp_path: Path) -> None:
    """Parsing only: a file that would write on import or at definition writes nothing."""
    marker = tmp_path / "ran"
    source = (
        f"open({str(marker)!r}, 'w').write('x')\n"
        f"def f(x=open({str(marker)!r}, 'w')): pass\n"
        f"class C:\n    open({str(marker)!r}, 'w')\n"
    ).encode()
    assert {f.rule for f in static_check.check(source)} == {"write"}
    assert not marker.exists()

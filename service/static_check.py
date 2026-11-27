"""The static checker for submitted code (DEVELOPMENT_PLAN.md §7, built §49.3): where to look.

It reads the syntax tree of a Python file and names the places a reader should look at first:
imports of modules for processes, files, the network or code from bytes; code run from a
string; the interpreter's insides; writes whose target is not a path in the working directory;
and what hiding looks like (long encoded literals, text built from numbers, attributes by a
computed name, a declared encoding other than UTF-8). It never says that code is harmless: a
file without a finding is a file in which these rules found nothing, and obfuscated code is
made to read harmless (§8.3).

Nothing of the file is run, imported or compiled to bytecode: `ast.parse` and `ast.walk` only,
both over bytes of somebody else, so every way they can fail is a finding of its own
("unreadable"), never an exception on the moderation page. The tree is walked without
recursion; `ast.unparse`, which recurses, only names small parts and is cut off.

Each rule has a sample in tests/test_static_check.py that must trigger it, and the example
models must trigger none: a rule that stops firing, or starts firing on ordinary code, fails a
test instead of rotting.
"""

from __future__ import annotations

import ast
import io
import re
import tokenize
from dataclasses import dataclass

# Modules that start processes, touch the file system, open the network, or make code from
# bytes. By the first part of the dotted name: `import os.path` is `os`.
MODULES = frozenset(
    {
        "builtins",
        "ctypes",
        "ftplib",
        "http",
        "importlib",
        "marshal",
        "multiprocessing",
        "os",
        "pickle",
        "pty",
        "requests",
        "shutil",
        "smtplib",
        "socket",
        "ssl",
        "subprocess",
        "urllib",
    }
)
# Names that run code from a string or import by a computed name. Only as bare names:
# `model.eval()` and `torch.compile` are attributes and nobody's business here.
DYNAMIC = frozenset({"__import__", "compile", "eval", "exec"})
# The interpreter's insides: the way from any object to every other, the builtins included.
DUNDERS = frozenset(
    {
        "__bases__",
        "__builtins__",
        "__closure__",
        "__code__",
        "__getattribute__",
        "__globals__",
        "__import__",
        "__mro__",
        "__subclasses__",
    }
)
# Calls that write or remove, by their name, and where their target stands.
OPENERS = frozenset({"open"})
PATH_WRITERS = frozenset(
    {
        "chmod",
        "hardlink_to",
        "mkdir",
        "rename",
        "rmdir",
        "symlink_to",
        "touch",
        "unlink",
        "write_bytes",
        "write_text",
    }
)
SAVERS = frozenset({"save", "savetxt", "savez", "savez_compressed", "tofile"})
ACCESSORS = frozenset({"delattr", "getattr", "hasattr", "setattr"})
# What an encoded literal looks like: long runs of base64 or of hex digits, or bytes that are
# mostly not text.
BASE64 = re.compile(r"[A-Za-z0-9+/=_-]{100,}")
HEX = re.compile(r"(?:0x)?[0-9a-fA-F]{64,}")
BINARY_MIN = 32
# chr() three times in one statement, or once inside a comprehension or map(), builds text.
CHR_MIN = 3
SUBJECT_MAX = 80

RULES = (
    "coding",
    "unreadable",
    "import",
    "dynamic",
    "dunder",
    "write",
    "encoded",
    "chr",
    "getattr",
)


@dataclass(frozen=True)
class Finding:
    """Line *line* (1-based) is worth a look because of *rule*; *subject* names what was found,
    in a few characters of the file itself."""

    line: int
    rule: str
    subject: str


def check(data: bytes) -> list[Finding]:
    """Every place in the Python file *data* the rules point at, ordered by line."""
    found = []
    try:
        encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
    except (SyntaxError, LookupError) as error:
        return [Finding(1, "unreadable", type(error).__name__)]
    if encoding not in ("utf-8", "utf-8-sig"):
        found.append(Finding(1, "coding", encoding))
    try:
        tree = ast.parse(data)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        line = getattr(error, "lineno", None)
        return [*found, Finding(line or 1, "unreadable", type(error).__name__)]
    parents = {
        child: node
        for node in ast.walk(tree)
        for child in ast.iter_child_nodes(node)
    }
    for node in ast.walk(tree):
        found.extend(look(node))
    found.extend(chr_chains(tree, parents))
    return sorted(
        set(found), key=lambda f: (f.line, RULES.index(f.rule), f.subject)
    )


def look(node: ast.AST) -> list[Finding]:
    """What one node is worth a look for, apart from chr() chains."""
    line = getattr(node, "lineno", 1)
    if isinstance(node, ast.Import):
        return [
            Finding(line, "import", alias.name)
            for alias in node.names
            if alias.name.partition(".")[0] in MODULES
        ]
    if isinstance(node, ast.ImportFrom):
        module = node.module or ""
        if node.level == 0 and module.partition(".")[0] in MODULES:
            return [Finding(line, "import", module)]
        return []
    if isinstance(node, ast.Name):
        if node.id in DYNAMIC:
            return [Finding(line, "dynamic", node.id)]
        if node.id in DUNDERS:
            return [Finding(line, "dunder", node.id)]
        return []
    if isinstance(node, ast.Attribute) and node.attr in DUNDERS:
        return [Finding(line, "dunder", node.attr)]
    if isinstance(node, ast.Constant):
        return constant(node, line)
    if isinstance(node, ast.Call):
        return call(node, line)
    return []


def constant(node: ast.Constant, line: int) -> list[Finding]:
    value = node.value
    if isinstance(value, str) and value in DUNDERS:
        return [Finding(line, "dunder", value)]
    if isinstance(value, bytes):
        text = value.decode("latin-1")
        unreadable = sum(
            1 for ch in text if not (ch.isprintable() or ch.isspace())
        )
        if len(text) >= BINARY_MIN and unreadable * 2 > len(text):
            return [Finding(line, "encoded", f"bytes, {len(value)}")]
    elif isinstance(value, str):
        text = value
    else:
        return []
    if BASE64.search(text) or HEX.search(text):
        return [
            Finding(line, "encoded", f"{type(value).__name__}, {len(value)}")
        ]
    return []


def call(node: ast.Call, line: int) -> list[Finding]:
    name = called(node)
    if name in ACCESSORS:
        if len(node.args) < 2 or not (
            isinstance(node.args[1], ast.Constant)
            and isinstance(node.args[1].value, str)
        ):
            return [Finding(line, "getattr", name)]
        return []
    if name in OPENERS and isinstance(node.func, ast.Name):
        mode = argument(node, 1, "mode")
        if mode is None:
            return []  # reading, the default
        if not (isinstance(mode, ast.Constant) and isinstance(mode.value, str)):
            return [Finding(line, "write", f"open(…, {subject(mode)})")]
        if not set(mode.value) & set("wax+"):
            return []
        return outside(argument(node, 0, "file"), line)
    if isinstance(node.func, ast.Attribute):
        if name in PATH_WRITERS:
            return outside(receiver(node.func.value), line)
        if name in SAVERS:
            paths = [
                arg
                for arg in [*node.args, *(kw.value for kw in node.keywords)]
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
            ]
            if not paths:
                return [Finding(line, "write", f"{name}(…)")]
            return [f for path in paths for f in outside(path, line)]
    return []


def called(node: ast.Call) -> str:
    """The name a call is made by: `f` of `f(…)`, `save` of `torch.save(…)`."""
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return ""


def argument(node: ast.Call, position: int, keyword: str) -> ast.expr | None:
    if len(node.args) > position:
        return node.args[position]
    for kw in node.keywords:
        if kw.arg == keyword:
            return kw.value
    return None


def receiver(node: ast.expr) -> ast.expr:
    """The path a method of pathlib is called on: the argument of `Path("…")`, else the object."""
    if (
        isinstance(node, ast.Call)
        and called(node) in ("Path", "PurePath")
        and len(node.args) == 1
        and not node.keywords
    ):
        return node.args[0]
    return node


def outside(target: ast.expr | None, line: int) -> list[Finding]:
    """A finding unless *target* is a relative path, written out, that stays in the working
    directory."""
    if (
        isinstance(target, ast.Constant)
        and isinstance(target.value, str)
        and target.value
        and not target.value.startswith(("/", "~", "\\"))
        and ":" not in target.value
        and ".." not in re.split(r"[/\\]", target.value)
    ):
        return []
    return [Finding(line, "write", subject(target) if target else "?")]


def chr_chains(tree: ast.AST, parents: dict[ast.AST, ast.AST]) -> list[Finding]:
    """chr() CHR_MIN times in one statement, or once where it runs over many numbers: inside a
    comprehension, or handed to map()."""
    found = []
    per_statement: dict[ast.AST, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == "chr":
            above = parents.get(node)
            looped = False
            while above is not None and not isinstance(above, ast.stmt):
                if isinstance(
                    above,
                    (ast.GeneratorExp, ast.ListComp, ast.SetComp, ast.DictComp),
                ) or (isinstance(above, ast.Call) and called(above) == "map"):
                    looped = True
                above = parents.get(above)
            if looped:
                found.append(Finding(node.lineno, "chr", "chr"))
            elif above is not None:
                per_statement[above] = per_statement.get(above, 0) + 1
    found.extend(
        Finding(getattr(statement, "lineno", 1), "chr", f"chr × {count}")
        for statement, count in per_statement.items()
        if count >= CHR_MIN
    )
    return found


def subject(node: ast.AST) -> str:
    """A few characters of the file that name *node*."""
    try:
        text = ast.unparse(node)
    except (RecursionError, ValueError):
        return "…"
    return text if len(text) <= SUBJECT_MAX else text[: SUBJECT_MAX - 1] + "…"

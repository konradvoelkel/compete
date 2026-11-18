"""npkernels.py - runs the kernels of tinygrad's PYTHON device with NumPy
(DEVELOPMENT_PLAN.md §27.8, §28).

In Pyodide there is no compiler, so tinygrad computes with its PYTHON device, and that device is
an emulator: it walks a kernel's list of instructions once for every output value and keeps each
intermediate value as a Python list. A training step on sixteen pictures is 200 000 interpreted
instructions. Nothing is wrong with the kernels; only with running them one number at a time.

This file runs the same instruction lists with arrays. Every index a kernel counts through gets
an axis of its own: the three global indices, and every loop. A value is an array that has its
full length only along the axes it depends on, so NumPy's broadcasting does the rest, and a loop
is walked once, with its counter as an array.

What a loop carries from one pass to the next is a register it adds into (or takes the maximum
or the product into). Such a register is not computed pass by pass here: what the passes
contribute is collected and reduced along the loop's axis at once. A sum of products of two
loaded values, which is what a matrix product and a convolution are, goes to numpy.einsum and
never exists as an array of all its terms.

Whatever this file does not know stays with the emulator, kernel by kernel: an instruction that
is missing here, a loop that ends by a computed condition, and a kernel on which this file
fails for a reason of its own. A loop whose registers do not fit the pattern is walked pass by
pass, with arrays for everything else.

Faithfulness: whole numbers and every kernel without a sum come out as the emulator's, bit for
bit. A sum of floats is added in another order than one after the other, so its last digits
can differ; tests/test_npkernels.py holds both against the emulator.

install() needs tinygrad 0.14.0 as pinned in tools/pyodide_files.py and NOOPT=1 in the
environment before tinygrad is imported: without its hand-written optimisations a kernel has
exactly the plain form described above.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from tinygrad.dtype import AddrSpace, dtypes
from tinygrad.runtime import ops_python
from tinygrad.uop.ops import GroupOp, Ops

# How many numbers one intermediate array may hold. Beyond it a kernel is run in slices of its
# global indices, so that a product over a whole data set does not have to fit into memory.
LIMIT = 1 << 23
# What happened since install(): kernels run here, kernels left to the emulator and why.
STATS: dict[str, Any] = {"numpy": 0, "emulator": 0, "why": {}}

GLOBAL_AXES = 3
SKIPPED = (Ops.BARRIER, Ops.SINK, Ops.NOOP, Ops.GROUP, Ops.END)
REDUCERS = {Ops.ADD: "add", Ops.MULACC: "add", Ops.MAX: "max", Ops.MUL: "mul"}
NUMBERS = {
    dtypes.bool: np.bool_,
    dtypes.int8: np.int8,
    dtypes.int16: np.int16,
    dtypes.int32: np.int32,
    dtypes.int64: np.int64,
    dtypes.uint8: np.uint8,
    dtypes.uint16: np.uint16,
    dtypes.uint32: np.uint32,
    dtypes.uint64: np.uint64,
    dtypes.float32: np.float32,
    dtypes.float64: np.float64,
    # The types of constants before they are cast to one of the above.
    dtypes.weakint: np.int64,
    dtypes.weakfloat: np.float64,
}


class Unsupported(Exception):
    """A kernel, or a way of running it, that this file leaves alone."""


class TooBig(Exception):
    """An intermediate array would hold more than LIMIT numbers."""


def number(dtype: Any) -> Any:
    """The NumPy type of a tinygrad type, for one number of it. A value of several numbers (what
    a kernel loads at once, or stacks) is a list of arrays here, each of this type."""
    one = (
        dtype.scalar() if getattr(dtype, "count", 1) not in (1, None) else dtype
    )
    found = NUMBERS.get(one.base if hasattr(one, "base") else one)
    if found is None:
        raise Unsupported(f"type {dtype}")
    return found


def cdiv(x: Any, y: Any) -> Any:
    """Division of whole numbers as C does it, towards zero; by zero it is 0, as in the emulator."""
    safe = np.where(y != 0, y, 1)
    quotient = (np.abs(x) // np.abs(safe)) * np.where((x < 0) != (y < 0), -1, 1)
    return np.where(y != 0, quotient, 0)


def floordiv(x: Any, y: Any) -> Any:
    return np.where(y != 0, x // np.where(y != 0, y, 1), 0)


def in_double(fxn: Any) -> Any:
    """*fxn* computed as the emulator computes it: in Python's floats, which are doubles."""
    return lambda *xs: fxn(*[np.asarray(x, dtype=np.float64) for x in xs])


# The arithmetic of a kernel. Sum, difference and product of two floats of one type are the
# same number whether computed in that type or in doubles and then rounded, so they stay in
# their type; what is not (a root, a logarithm, a product with a sum) is computed in doubles.
ALU = {
    Ops.ADD: lambda x, y: x + y,
    Ops.SUB: lambda x, y: x - y,
    Ops.MUL: lambda x, y: x * y,
    Ops.NEG: lambda x: -x,
    Ops.CMPNE: lambda x, y: x != y,
    Ops.CMPLT: lambda x, y: x < y,
    Ops.CMPEQ: lambda x, y: x == y,
    Ops.XOR: lambda x, y: x ^ y,
    Ops.OR: lambda x, y: x | y,
    Ops.AND: lambda x, y: x & y,
    Ops.SHR: lambda x, y: x >> y,
    Ops.SHL: lambda x, y: x << y,
    Ops.MAX: np.maximum,
    Ops.WHERE: np.where,
    Ops.CDIV: cdiv,
    Ops.CMOD: lambda x, y: x - cdiv(x, y) * y,
    Ops.FLOORDIV: floordiv,
    Ops.FLOORMOD: lambda x, y: x - floordiv(x, y) * y,
    Ops.RECIPROCAL: in_double(lambda x: 1.0 / x),
    Ops.SQRT: in_double(np.sqrt),
    Ops.EXP2: in_double(np.exp2),
    Ops.LOG2: in_double(np.log2),
    Ops.SIN: in_double(np.sin),
    Ops.TRUNC: in_double(np.trunc),
    Ops.POW: in_double(np.power),
}
KNOWN = {
    *ALU,
    *SKIPPED,
    Ops.MULACC,
    Ops.IF,
    Ops.ENDIF,
    Ops.STORE,
    Ops.LOAD,
    Ops.AFTER,
    Ops.PARAM,
    Ops.BUFFER,
    Ops.SPECIAL,
    Ops.CONST,
    Ops.INDEX,
    Ops.RANGE,
    Ops.CAST,
    Ops.BITCAST,
    Ops.SHRINK,
    Ops.STACK,
}


@dataclass
class Carried:
    """What a register that a loop adds into has been given in one walk through the loop: plain
    terms, and products of two values that are not multiplied out."""

    how: str | None = None
    terms: list[tuple[Any, ...]] = field(default_factory=list)

    def with_term(self, how: str, *term: Any) -> Carried:
        if self.how not in (None, how):
            raise Unsupported("a register reduced in two ways")
        return Carried(how, [*self.terms, term])


@dataclass
class Loop:
    """One loop of a kernel: where it starts and ends, its axis, and the registers it carries
    from pass to pass (None if it has to be walked pass by pass)."""

    start: int
    end: int
    axis: int
    carried: frozenset[tuple[Any, int]] | None


@dataclass
class Plan:
    """What is worked out once per kernel, from its instructions alone."""

    uops: list[Any]
    loops: dict[int, Loop]
    slots: dict[Any, tuple[Any, int] | None]
    free_at: dict[int, list[Any]]
    written: list[int]
    ndim: int


def constant(u: Any) -> int | None:
    """The whole number *u* is, if it is one that is known without running the kernel."""
    while u.op is Ops.CAST:
        u = u.src[0]
    return int(u.arg) if u.op is Ops.CONST and isinstance(u.arg, int) else None


def buffer_of(u: Any) -> Any:
    """The buffer an address is in: AFTER only says what has to be done before it is used."""
    while u.op is Ops.AFTER or (
        u.op is Ops.BITCAST
        and u.addrspace in (AddrSpace.GLOBAL, AddrSpace.LOCAL)
    ):
        u = u.src[0]
    return u


def plan(uops: list[Any]) -> Plan:
    """Read a kernel: is every instruction known, where are its loops, which registers do they
    carry, and when is a value used for the last time. Raises Unsupported for a kernel that
    stays with the emulator."""
    index = {u: i for i, u in enumerate(uops)}
    uses: dict[Any, list[Any]] = {u: [] for u in uops}
    for u in uops:
        if u.op not in KNOWN:
            raise Unsupported(f"instruction {u.op.name}")
        if u.op is Ops.END and len(u.src) != 2:
            raise Unsupported("a loop that ends by a condition")
        if u.op in GroupOp.ALU and getattr(u.dtype, "count", 1) not in (
            1,
            None,
        ):
            raise Unsupported("arithmetic on several numbers at once")
        if u.dtype is not dtypes.void:
            number(u.dtype)
        for s in u.src:
            uses.setdefault(s, []).append(u)

    # A register (or a buffer of the kernel's own) at a fixed place is a variable: a slot.
    slots: dict[Any, tuple[Any, int] | None] = {}
    written = []
    params = [
        u
        for u in uops
        if u.op is Ops.PARAM and u.addrspace is not AddrSpace.ALU
    ]
    for u in uops:
        if (
            u.op not in (Ops.INDEX, Ops.SHRINK)
            or u.src[0].addrspace == AddrSpace.ALU
        ):
            continue  # the second is the pick of one number out of several, no address
        base = buffer_of(u.src[0])
        if base.op is Ops.BUFFER:
            place = constant(u.src[1])
            if place is None:
                raise Unsupported("a register at a computed place")
            slots[u] = (base, place)
        elif base.op is Ops.PARAM:
            slots[u] = None
            if any(use.op is Ops.STORE and use.src[0] is u for use in uses[u]):
                written.append(params.index(base))
        else:
            raise Unsupported(
                "an address that is neither a buffer nor a register"
            )

    loops: dict[int, Loop] = {}
    ends = {index[u.src[1]]: i for i, u in enumerate(uops) if u.op is Ops.END}
    for axis, (start, end) in enumerate(sorted(ends.items()), GLOBAL_AXES):
        registers = carried(uops[start + 1 : end], slots, uses)
        if registers is not None and read_after(
            uops, start, end, slots, registers
        ):
            registers = None
        loops[start] = Loop(start, end, axis, registers)

    # After its last use a value is dropped: a kernel over a data set has no room for all of them.
    free_at: dict[int, list[Any]] = {}
    for u in uops:
        if not uses[u] or u.op is Ops.RANGE:
            continue
        last = max(index[use] for use in uses[u])
        for loop in loops.values():
            if (
                not loop.start < index[u] < loop.end
                and loop.start < last < loop.end
            ):
                last = max(last, loop.end)
        free_at.setdefault(last, []).append(u)
    return Plan(
        uops,
        loops,
        slots,
        free_at,
        sorted(set(written)),
        GLOBAL_AXES + len(loops),
    )


def carried(
    body: list[Any], slots: dict[Any, Any], uses: dict[Any, list[Any]]
) -> frozenset[tuple[Any, int]] | None:
    """The registers the loop with this *body* carries from pass to pass, if each of them is only
    ever added into (or maximised or multiplied into): then the loop can be walked once. None
    if a register is carried in another way, or if the loop writes a buffer that it also reads."""
    first: dict[tuple[Any, int], Any] = {}
    stored_buffers: set[Any] = set()
    loaded_buffers: set[Any] = set()
    for u in body:
        if u.op not in (Ops.LOAD, Ops.STORE):
            continue
        if u.src[0] not in slots:
            raise Unsupported("an address of another kind")
        slot = slots[u.src[0]]
        if slot is None:
            (stored_buffers if u.op is Ops.STORE else loaded_buffers).add(
                buffer_of(u.src[0].src[0])
            )
        else:
            first.setdefault(slot, u.op)
    if stored_buffers & loaded_buffers:
        return None
    found = frozenset(slot for slot, op in first.items() if op is Ops.LOAD)
    stored = {slots[u.src[0]] for u in body if u.op is Ops.STORE}
    for u in body:
        if u.op is not Ops.LOAD or slots[u.src[0]] not in found:
            continue
        if slots[u.src[0]] not in stored:
            continue  # only read here: an ordinary value from outside the loop
        how, value = None, u
        while True:
            if len(uses[value]) != 1:
                return None
            use = uses[value][0]
            if use.op is Ops.STORE:
                if (
                    use.src[1] is not value
                    or slots[use.src[0]] != slots[u.src[0]]
                ):
                    return None
                break
            kind = REDUCERS.get(use.op)
            if (
                kind is None
                or how not in (None, kind)
                or (use.op is Ops.MULACC and use.src[2] is not value)
            ):
                return None
            if sum(s is value for s in use.src) != 1:
                return None
            how, value = kind, use
    return frozenset(slot for slot in found if slot in stored)


def read_after(
    uops: list[Any],
    start: int,
    end: int,
    slots: dict[Any, Any],
    registers: frozenset,
) -> bool:
    """Whether a register that the loop from *start* to *end* sets anew in each pass (and so
    does not carry) is read after the loop before it is set again: it then holds what the last
    pass left, which a walk with arrays does not have."""
    own = {
        slots[u.src[0]]
        for u in uops[start + 1 : end]
        if u.op is Ops.STORE and slots[u.src[0]] is not None
    }
    waiting = own - registers
    for u in uops[end + 1 :]:
        if u.op not in (Ops.LOAD, Ops.STORE) or slots[u.src[0]] not in waiting:
            continue
        if u.op is Ops.LOAD:
            return True
        waiting = waiting - {slots[u.src[0]]}
    return False


class Run:
    """One walk through a kernel, for a slice of its global indices."""

    def __init__(
        self,
        made: Plan,
        bufs: tuple,
        vals: tuple,
        bounds: list[tuple[int, int]],
        one_by_one: set[int],
    ) -> None:
        self.plan = made
        self.values: dict[Any, Any] = {}
        self.slots: dict[tuple[Any, int], Any] = {}
        self.buffers = list(bufs)
        self.vals = list(vals)
        self.bounds = bounds
        self.one_by_one = one_by_one
        self.masks: list[Any] = [True]
        # The loops being walked once, innermost last: (axis, passes, registers carried).
        self.walking: list[tuple[int, int, frozenset]] = []

    def along(self, axis: int, low: int, high: int) -> Any:
        """The whole numbers from *low* up to *high* as an array along one axis."""
        shape = [1] * self.plan.ndim
        shape[axis] = high - low
        return np.arange(low, high, dtype=np.int32).reshape(shape)

    def fits(self, *parts: Any) -> None:
        shapes = [np.shape(part) for part in parts]
        if int(np.prod(np.broadcast_shapes(*shapes), dtype=np.int64)) > LIMIT:
            raise TooBig

    def block(self, start: int, stop: int) -> None:
        uops, loops = self.plan.uops, self.plan.loops
        i = start
        while i < stop:
            u = uops[i]
            if u.op is Ops.RANGE and u.dtype != dtypes.void:
                loop = loops[i]
                self.loop(u, loop)
                i = loop.end
            elif u.op not in SKIPPED and u.op is not Ops.RANGE:
                self.step(u)
            for done in self.plan.free_at.get(i, ()):
                self.values.pop(done, None)
            i += 1

    def loop(self, u: Any, loop: Loop) -> None:
        passes = self.values[u.src[0]]
        if np.size(passes) != 1:
            raise Unsupported("a loop of another length per output value")
        passes = int(np.asarray(passes).flat[0])
        if passes <= 0:
            return
        if loop.carried is None or loop.start in self.one_by_one:
            for count in range(passes):
                self.values[u] = np.int32(count)
                self.block(loop.start + 1, loop.end)
        else:
            self.values[u] = self.along(loop.axis, 0, passes)
            self.walking.append((loop.axis, passes, loop.carried))
            try:
                self.block(loop.start + 1, loop.end)
            finally:
                self.walking.pop()
        self.values.pop(u, None)

    def step(self, u: Any) -> None:
        op, values = u.op, self.values
        src = [values[v] for v in u.src if v.dtype is not dtypes.void]
        if op is Ops.IF:
            self.masks.append(np.logical_and(self.masks[-1], src[0]))
        elif op is Ops.ENDIF:
            self.masks.pop()
        elif op is Ops.STORE:
            self.store(u, src[0], src[1])
        elif op is Ops.LOAD:
            values[u] = self.load(u, src)
        elif op is Ops.AFTER or (
            op is Ops.BITCAST
            and u.addrspace in (AddrSpace.GLOBAL, AddrSpace.LOCAL)
        ):
            values[u] = src[0]
        elif op is Ops.PARAM and u.addrspace is AddrSpace.ALU:
            values[u] = self.vals.pop(0)
        elif op is Ops.PARAM:
            values[u] = np.frombuffer(
                self.buffers.pop(0), dtype=number(u.dtype)
            )
        elif op is Ops.BUFFER:
            values[u] = u
        elif op is Ops.SPECIAL:
            if u.arg[0] != "g":
                raise Unsupported("local indices")
            axis = int(u.arg[-1])
            values[u] = self.along(axis, *self.bounds[axis])
        elif op is Ops.CONST:
            values[u] = u.val
        elif op is Ops.STACK:
            values[u] = src
        elif op is Ops.INDEX and u.src[0].addrspace == AddrSpace.ALU:
            if np.size(src[1]) != 1:
                raise Unsupported("another number picked per output value")
            values[u] = src[0][int(np.asarray(src[1]).flat[0])]
        elif op in (Ops.INDEX, Ops.SHRINK):
            slot = self.plan.slots[u]
            if slot is not None:
                values[u] = slot
            else:
                scale = (
                    u.src[0].dtype.itemsize // u.src[0].src[0].dtype.itemsize
                    if u.src[0].op is Ops.BITCAST
                    else 1
                )
                values[u] = (src[0], src[1] * scale if scale != 1 else src[1])
        elif op is Ops.CAST:
            with np.errstate(invalid="ignore", over="ignore"):
                values[u] = np.asarray(src[0]).astype(number(u.dtype))
        elif op is Ops.BITCAST:
            kind, before = number(u.dtype), number(u.src[0].dtype)
            values[u] = np.ascontiguousarray(
                np.asarray(src[0]).astype(before)
            ).view(kind)
        elif op in REDUCERS and any(isinstance(x, Carried) for x in src):
            how = REDUCERS[op]
            rest = [x for x in src if not isinstance(x, Carried)]
            into = next(x for x in src if isinstance(x, Carried))
            values[u] = into.with_term(how, *rest)
        elif op is Ops.MULACC:
            self.fits(*src)
            kind = number(u.dtype)
            if np.issubdtype(kind, np.floating):
                with np.errstate(all="ignore"):
                    a = np.asarray(src[0], dtype=np.float64)
                    values[u] = (a * src[1] + src[2]).astype(kind)
            else:
                with np.errstate(over="ignore"):
                    values[u] = np.asarray(src[0] * src[1] + src[2]).astype(
                        kind
                    )
        else:
            if any(isinstance(x, Carried) for x in src):
                raise Unsupported("a register used half-way through its sum")
            self.fits(*src)
            with np.errstate(all="ignore"):
                values[u] = np.asarray(ALU[op](*src)).astype(
                    number(u.dtype), copy=False
                )

    def load(self, u: Any, src: list[Any]) -> Any:
        where = src[0]
        if (
            isinstance(where, tuple)
            and isinstance(where[1], int)
            and not isinstance(where[0], np.ndarray)
        ):
            if any(where in registers for _, _, registers in self.walking):
                return Carried()
            return self.slots.get(where, number(u.dtype)(0))
        buffer, first = where
        fallback, gate = (
            (src[1], src[2])
            if len(src) >= 3 and u.max_numel() == 1
            else (None, None)
        )
        if len(src) >= 3 and gate is None:
            raise Unsupported("several numbers loaded behind a gate")
        self.fits(first, gate) if gate is not None else self.fits(first)
        loaded = []
        for j in range(u.max_numel()):
            at = np.asarray(first) + j
            if gate is not None:
                at = np.where(gate, at, 0)
            if at.size and (at.min() < 0 or at.max() >= len(buffer)):
                raise IndexError("load out of bounds")
            got = buffer[at]
            if gate is not None:
                got = np.asarray(np.where(gate, got, fallback)).astype(
                    buffer.dtype, copy=False
                )
            loaded.append(got)
        return loaded if u.max_numel() > 1 else loaded[0]

    def store(self, u: Any, where: Any, value: Any) -> None:
        gate = self.masks[-1]
        if (
            isinstance(where, tuple)
            and isinstance(where[1], int)
            and not isinstance(where[0], np.ndarray)
        ):
            kind = number(where[0].dtype)
            if isinstance(value, Carried):
                value = self.reduced(where, value, gate, kind)
            elif gate is not True:
                value = np.where(gate, value, self.slots.get(where, kind(0)))
            self.slots[where] = np.asarray(value).astype(kind, copy=False)
            return
        if isinstance(value, Carried):
            raise Unsupported("a sum stored half-way")
        buffer, first = where
        for j, part in enumerate(value if u.max_numel() > 1 else [value]):
            at = np.asarray(first) + j
            self.fits(at, part, gate)
            if gate is True:
                places, numbers = np.broadcast_arrays(at, np.asarray(part))
            else:
                places, numbers, open_ = np.broadcast_arrays(
                    at, np.asarray(part), np.asarray(gate)
                )
                places, numbers = places[open_], numbers[open_]
            if places.size and (
                places.min() < 0 or places.max() >= len(buffer)
            ):
                raise IndexError("store out of bounds")
            buffer[places] = numbers.astype(buffer.dtype, copy=False)

    def reduced(self, where: tuple, into: Carried, gate: Any, kind: Any) -> Any:
        """The register at *where* after the loops that carry it: what it held before, combined
        with what all their passes gave it."""
        axes = {
            axis: passes
            for axis, passes, registers in self.walking
            if where in registers
        }
        before = self.slots.get(where, kind(0))
        floats = np.issubdtype(kind, np.floating)
        total: Any = None
        for term in into.terms:
            if into.how == "add" and len(term) == 2:
                part = self.sum_of_products(term[0], term[1], gate, axes)
            else:
                (value,) = term
                self.fits(value, gate)
                value = np.asarray(value)
                if gate is not True:
                    lowest = -np.inf if floats else np.iinfo(kind).min
                    neutral = {"add": 0, "mul": 1, "max": lowest}[str(into.how)]
                    value = np.where(gate, value, neutral)
                over = tuple(
                    axis
                    for axis in axes
                    if value.ndim and value.shape[axis] != 1
                )
                times = int(
                    np.prod(
                        [
                            passes
                            for axis, passes in axes.items()
                            if axis not in over
                        ],
                        dtype=np.int64,
                    )
                )
                with np.errstate(all="ignore"):
                    if into.how == "add":
                        wide = np.float64 if floats else kind
                        part = (
                            np.add.reduce(
                                value, axis=over, keepdims=True, dtype=wide
                            )
                            if over
                            else value
                        )
                        part = part * times if times != 1 else part
                    elif into.how == "max":
                        part = (
                            np.maximum.reduce(value, axis=over, keepdims=True)
                            if over
                            else value
                        )
                    else:
                        part = (
                            np.multiply.reduce(value, axis=over, keepdims=True)
                            if over
                            else value
                        )
                        part = part**times if times != 1 else part
            with np.errstate(all="ignore"):
                if total is None:
                    total = part
                elif into.how == "add":
                    total = total + part
                elif into.how == "max":
                    total = np.maximum(total, part)
                else:
                    total = total * part
        if total is None:
            return before
        with np.errstate(all="ignore"):
            if into.how == "add":
                return np.asarray(before + total).astype(kind)
            if into.how == "max":
                return np.maximum(before, total)
            return np.asarray(before * total).astype(kind)

    def sum_of_products(
        self, a: Any, b: Any, gate: Any, axes: dict[int, int]
    ) -> Any:
        """The sum of a * b along *axes*, without the array of all the products."""
        a, b = np.asarray(a), np.asarray(b)
        if gate is not True:
            self.fits(a, gate)
            a = np.where(gate, a, 0)
        ndim = self.plan.ndim

        def squeezed(x: np.ndarray) -> tuple[np.ndarray, list[int]]:
            if x.ndim == 0:
                return x, []
            keep = [axis for axis in range(ndim) if x.shape[axis] != 1]
            return x.reshape([x.shape[axis] for axis in keep]), keep

        (a_small, a_axes), (b_small, b_axes) = squeezed(a), squeezed(b)
        present = sorted({*a_axes, *b_axes})
        out_axes = [axis for axis in present if axis not in axes]
        shape = [1] * ndim
        for x, labels in ((a_small, a_axes), (b_small, b_axes)):
            for size, axis in zip(x.shape, labels, strict=True):
                shape[axis] = size
        if (
            int(np.prod([shape[axis] for axis in out_axes], dtype=np.int64))
            > LIMIT
        ):
            raise TooBig
        with np.errstate(all="ignore"):
            summed = np.einsum(
                a_small, a_axes, b_small, b_axes, out_axes, optimize=True
            )
        times = int(
            np.prod(
                [
                    passes
                    for axis, passes in axes.items()
                    if axis not in present
                ],
                dtype=np.int64,
            )
        )
        for axis in axes:
            shape[axis] = 1
        summed = np.asarray(summed).reshape(shape)
        return summed * times if times != 1 else summed


def sliced(global_size: tuple, pieces: int) -> list[list[tuple[int, int]]]:
    """The global indices cut into about *pieces* slices along their longest axis."""
    axis = int(np.argmax(global_size))
    step = max(1, -(-global_size[axis] // pieces))
    whole = [(0, n) for n in global_size]
    return [
        [
            *whole[:axis],
            (low, min(low + step, global_size[axis])),
            *whole[axis + 1 :],
        ]
        for low in range(0, global_size[axis], step)
    ]


def run(made: Plan, bufs: tuple, global_size: tuple, vals: tuple) -> None:
    """Run a kernel on its buffers. What it has written is taken back before another try: in
    slices if an array would be too big, and with its largest loop pass by pass if even one
    output value is."""
    kept = [bytes(bufs[k]) for k in made.written]
    pieces = 1
    one_by_one: set[int] = set()
    while True:
        try:
            for bounds in sliced(global_size, pieces):
                Run(made, bufs, vals, bounds, one_by_one).block(
                    0, len(made.uops)
                )
            return
        except TooBig:
            for k, old in zip(made.written, kept, strict=True):
                bufs[k][:] = old
            if pieces < max(global_size):
                pieces *= 4
                continue
            rest = [
                loop
                for loop in made.loops.values()
                if loop.carried is not None and loop.start not in one_by_one
            ]
            if not rest:
                raise Unsupported(
                    "a kernel too big for arrays"
                ) from None  # nothing is written at this point
            one_by_one.add(min(rest, key=lambda loop: loop.start).start)
            pieces = 1
        except Exception:
            # Whatever went wrong half-way: the buffers are as they were, for whoever runs it next.
            for k, old in zip(made.written, kept, strict=True):
                bufs[k][:] = old
            raise


def install(check: Any = None) -> None:
    """Let tinygrad's PYTHON device run its kernels here. With *check*, a function of (kernel,
    our buffers, the emulator's buffers), every kernel is also run by the emulator on the same
    bytes, the two results are handed to it, and the emulator's are the ones that stay."""
    emulator = ops_python.PythonProgram.__call__

    def call(
        self: Any,
        *bufs: Any,
        global_size: Any = (1, 1, 1),
        local_size: Any = (1, 1, 1),
        vals: Any = (),
        wait: Any = False,
        **kw: Any,
    ) -> float:
        started = time.perf_counter()
        made = getattr(self, "_np_plan", None)
        if made is None:
            try:
                if tuple(local_size) != (1, 1, 1):
                    raise Unsupported("local indices")
                made = plan(self.uops)
            except Unsupported as reason:
                made = str(reason)
            self._np_plan = made
        before = [bytes(buf) for buf in bufs] if check else []
        if not isinstance(made, str):
            try:
                run(made, bufs, tuple(global_size), tuple(vals))
            except Unsupported as reason:
                made = self._np_plan = str(reason)
            except Exception as problem:  # noqa: BLE001  (the emulator decides what this kernel does)
                # A kernel that reads beyond its buffer fails in the emulator as well, with the
                # emulator's own error; anything else is a gap of this file and costs only time.
                made = self._np_plan = f"failed here: {type(problem).__name__}"
        if isinstance(made, str):
            STATS["emulator"] += 1
            STATS["why"][made] = STATS["why"].get(made, 0) + 1
            return emulator(
                self,
                *bufs,
                global_size=global_size,
                local_size=local_size,
                vals=vals,
                wait=wait,
                **kw,
            )
        STATS["numpy"] += 1
        if check:
            ours = [bytes(buf) for buf in bufs]
            for buf, old in zip(bufs, before, strict=True):
                buf[:] = old
            emulator(
                self,
                *bufs,
                global_size=global_size,
                local_size=local_size,
                vals=vals,
                wait=wait,
                **kw,
            )
            check(self, made, ours, [bytes(buf) for buf in bufs])
        return time.perf_counter() - started

    ops_python.PythonProgram.__call__ = call

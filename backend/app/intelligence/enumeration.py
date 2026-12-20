"""Generate bounded arithmetic trees. No scoring or execution happens here."""
from collections.abc import Iterator
from itertools import zip_longest
from math import frexp
from typing import Protocol

from ..dsl import Program
from ..dsl.grammar import MAX_NUMBER, PROPERTIES
from ..models import Building


class Example(Protocol):
    """Manual edits and separately stored human clarifications share these inputs."""
    before: Building
    after: Building
    changedProperties: list[str]

READ = {field: {"op": op} for op, field in PROPERTIES.items()}


def constant(n: float) -> dict:
    # Remove binary arithmetic noise, retaining more than the six assigned digits.
    return {"op": "CONSTANT", "value": round(n, 12) or 0}


def binary(op: str, left: dict, right: dict) -> dict:
    return {"op": op, "left": left, "right": right}


def offset(expr: dict, delta: float) -> dict:
    return binary("SUBTRACT" if delta < 0 else "ADD", expr, constant(abs(delta)))


def expressions(actions: list[Example], field: str, relative: bool) -> Iterator[dict]:
    """First example seeds numeric literals. A second distinct input can seed a slope."""
    def target(action):
        value = getattr(action.after, field)
        return value - getattr(action.before, field) if relative else value

    first = actions[0]
    y = target(first)
    yield constant(y)
    sources = [field, *(k for k in READ if k != field)]
    for key in sources:
        yield READ[key]
    for key in sources:
        x, ref = getattr(first.before, key), READ[key]
        if y != x:
            yield offset(ref, y - x)
        other = next((a for a in actions[1:] if getattr(a.before, key) != x), None)
        # A 0 → 0 component of a two-axis move gives no scale information.
        # The first nonzero observation on that axis can still determine it.
        sx, sy = x, y
        if not x and not y and other:
            sx, sy = getattr(other.before, key), target(other)
        if sx and sy and sx != sy:
            factor, divisor = sy / sx, sx / sy
            # Scaling by a binary power and dividing by its reciprocal are
            # identical even in floating point. Prefer the larger literal.
            reciprocal = frexp(abs(factor))[0] == .5 and abs(factor) * abs(divisor) == 1
            if abs(factor) <= MAX_NUMBER and (not reciprocal or abs(factor) >= 1):
                yield binary("MULTIPLY", ref, constant(factor))
            if (abs(divisor) <= MAX_NUMBER and round(divisor, 12)
                    and (not reciprocal or abs(divisor) > 1)):
                yield binary("DIVIDE", ref, constant(divisor))
        # Enumerate a two-operation tree (a * property) ± b.
        if other:
            slope = (target(other) - y) / (getattr(other.before, key) - x)
            intercept = y - slope * x
            if (0 < abs(slope) <= MAX_NUMBER and abs(intercept) <= MAX_NUMBER
                    and round(slope, 12) not in (0, 1) and round(intercept, 12)):
                yield offset(binary("MULTIPLY", ref, constant(slope)), intercept)

    for i, key in enumerate(sources):
        for j, other in enumerate(sources):
            if i == j:
                continue
            left, right = READ[key], READ[other]
            # One canonical order for the commutative operators.
            if i < j:
                yield binary("ADD", left, right)
                yield binary("MULTIPLY", left, right)
            yield binary("SUBTRACT", left, right)
            yield binary("DIVIDE", left, right)


def coordinates(actions: list[Example], fields: set[str], relative: bool) -> Iterator[dict]:
    def choices(axis):
        if axis not in fields:
            return [constant(0) if relative else READ[axis]]
        return list(expressions(actions, axis, relative))

    xs, zs = choices("x"), choices("z")
    # Diagonal traversal avoids exhausting the search on one coordinate.
    for total in range(len(xs) + len(zs) - 1):
        for i in range(max(0, total - len(zs) + 1), min(total + 1, len(xs))):
            yield {"op": "MOVE" if relative else "SET_POSITION", "x": xs[i], "z": zs[total-i]}


def instructions(actions: list[Example]) -> Iterator[dict]:
    fields = set().union(*(a.changedProperties for a in actions))
    if fields <= {"x", "z"}:
        for pair in zip_longest(coordinates(actions, fields, True), coordinates(actions, fields, False)):
            yield from (node for node in pair if node)
    elif fields == {"rotation"}:
        # ROTATE is relative. To assign an absolute expression, subtract the angle.
        for relative, absolute in zip_longest(expressions(actions, "rotation", True),
                                              expressions(actions, "rotation", False)):
            if relative:
                yield {"op": "ROTATE", "value": relative}
            if absolute:
                yield {"op": "ROTATE", "value": binary("SUBTRACT", absolute, READ["rotation"])}
    else:
        field = next(iter(fields))
        for expr in expressions(actions, field, False):
            yield {"op": "SET_" + field.upper(), "value": expr}


def programs(actions: list[Example], limit: int) -> Iterator[Program]:
    # Structural equality only. Identical training outputs never collapse ASTs.
    seen = set()
    for raw in instructions(actions):
        program = Program.model_validate(raw)
        if program.root not in seen:
            seen.add(program.root)
            yield program
            if len(seen) >= limit:
                return

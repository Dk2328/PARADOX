"""Task statistics and typed syntax only. No interpretation or training labels."""
from dataclasses import dataclass
from math import sqrt

from ...dsl.ast import (
    Arithmetic, Branch, Comparison, Constant, Coordinates, Logical, Negation,
    Program, Property, Scalar, Sequence,
)
from ...dsl.grammar import PROPERTIES
from ...models import Action

SCHEMA = "paradox.features.v1"
_KEYS = ("height", "width", "depth", "x", "z", "rotation")
_EPS = 1e-6
_STRUCTURE = (
    "nodes", "depth", "operations", "constants", "add", "subtract", "multiply", "divide",
    "branches", "move", "set_position", "rotate", "max_literal", "integer_literals",
    "short_literals", *("read_" + k for k in _KEYS),
)
_TASK = (
    "examples", *("changed_" + k for k in _KEYS), *("span_" + k for k in _KEYS),
    "output_span", "delta_mean", "delta_span", "ratio_mean", "ratio_coverage",
    "fixed_output", "fixed_delta", "fixed_ratio",
)
_LINKS = (
    "direct_literal", "direct_read", "read_pair", "affine", "same_field", "varying_source",
    "output_correlation", "delta_correlation", "equals_output", "equals_delta",
    "response_correlation", "equals_response", "fixed_offset", "fixed_factor",
    "literal_level", "literal_offset", "literal_factor", "pair_mean", "pair_span",
)
NAMES = _STRUCTURE + _TASK + _LINKS
_READ = {op: _STRUCTURE.index("read_" + k) for op, k in PROPERTIES.items()}
_ARITH = {op: _STRUCTURE.index(op.lower()) for op in ("ADD", "SUBTRACT", "MULTIPLY", "DIVIDE")}
_FIELDS = {"SET_HEIGHT": "height", "SET_WIDTH": "width", "SET_DEPTH": "depth", "ROTATE": "rotation"}


def _syntax(root) -> list[float]:
    row = [0.] * len(_STRUCTURE)
    row[9:12] = [float(root.op == op) for op in ("MOVE", "SET_POSITION", "ROTATE")]
    stack = [(root, 1)]
    while stack:
        node, depth = stack.pop()
        row[0] += 1
        if depth > row[1]:
            row[1] = float(depth)
        if isinstance(node, Constant):
            n = abs(node.value)
            row[3] += 1
            row[12] = max(row[12], n)
            row[13] += n.is_integer()
            row[14] += abs(n - round(n, 2)) <= 1e-10
        elif isinstance(node, Property):
            row[_READ[node.op]] += 1
        else:
            row[2] += 1
            child = depth + 1
            if isinstance(node, Arithmetic):
                row[_ARITH[node.op]] += 1
                stack.extend(((node.left, child), (node.right, child)))
            elif isinstance(node, Scalar):
                stack.append((node.value, child))
            elif isinstance(node, Coordinates):
                stack.extend(((node.x, child), (node.z, child)))
            elif isinstance(node, Branch):
                row[8] += 1
                stack.extend(((node.condition, child), (node.then, child)))
                if node.otherwise:
                    stack.append((node.otherwise, child))
            elif isinstance(node, Sequence):
                stack.extend((step, child) for step in node.steps)
            elif isinstance(node, (Logical, Comparison)):
                stack.extend(((node.left, child), (node.right, child)))
            elif isinstance(node, Negation):
                stack.append((node.condition, child))
    return row


def _span(xs):
    return max(xs) - min(xs)


def _mean(xs):
    return sum(xs) / len(xs)


@dataclass(slots=True)
class _Relation:
    corr: float
    equal: bool
    offset: float
    offset_span: float
    ratio: float
    ratio_span: float
    coverage: float
    proportional: bool


def _relation(xs, ys):
    """Statistics shared by every program looking at a given source and target."""
    mx, my = _mean(xs), _mean(ys)
    xx = yy = xy = 0.
    offsets, ratios = [], []
    zero_ok = True
    for x, y in zip(xs, ys):
        xx += (x - mx) ** 2
        yy += (y - my) ** 2
        xy += (x - mx) * (y - my)
        offsets.append(y - x)
        if abs(x) > _EPS:
            ratios.append(y / x)
        elif abs(y) > _EPS:
            zero_ok = False
    corr = xy / sqrt(xx * yy) if xx * yy > 1e-24 else 0.
    spread = _span(ratios) if ratios else 0.
    return _Relation(max(-1., min(1., corr)), all(abs(v) <= _EPS for v in offsets),
                     _mean(offsets), _span(offsets), _mean(ratios) if ratios else 0.,
                     spread, len(ratios) / len(xs), bool(ratios) and zero_ok and spread <= _EPS)


class _Evidence:
    def __init__(self, actions):
        if not actions or any(a.before is None or a.after is None for a in actions):
            raise ValueError("Feature extraction requires complete before and after examples.")
        changed = {k for a in actions for k in a.changedProperties}
        if not changed or not changed.issubset(_KEYS):
            raise ValueError("Only numeric edits have ranking features.")
        self.inputs = {k: [getattr(a.before, k) for a in actions] for k in _KEYS}
        self.spans = {k: _span(xs) for k, xs in self.inputs.items()}
        self.relations = {}
        self.means = {}
        self.inverses = {}
        self.responses = {}
        stats = []
        for field in _KEYS:
            if field not in changed:
                continue
            values = [getattr(a.after, field) for a in actions]
            delta = [v - x for v, x in zip(values, self.inputs[field])]
            for relative, response in ((False, values), (True, delta)):
                self.responses[field, relative] = response
                self.means[field, relative] = _mean(response)
                self.relations[field, relative] = {
                    k: _relation(xs, response) for k, xs in self.inputs.items()
                }
            base = self.relations[field, False][field]
            stats.append((_span(values), base.offset, base.offset_span, base.ratio, base.coverage,
                          _span(values) <= _EPS, base.offset_span <= _EPS, base.proportional))
        self.shared = [float(len(actions)), *(float(k in changed) for k in _KEYS),
                       *self.spans.values(), *(_mean(col) for col in zip(*stats))]

    def links(self, root):
        if isinstance(root, Scalar) and root.op in _FIELDS:
            return self.axis(_FIELDS[root.op], root.op == "ROTATE", root.value)
        if isinstance(root, Coordinates):
            axes = [self.axis(k, root.op == "MOVE", getattr(root, k))
                    for k in ("x", "z") if (k, False) in self.means]
            if axes:
                return axes[0] if len(axes) == 1 else [(a + b) / 2 for a, b in zip(*axes)]
        return [0.] * len(_LINKS)

    def axis(self, field, relative, expr):
        row = [0.] * len(_LINKS)
        if (field, False) not in self.means:
            return row
        # Enumeration encodes absolute angles as ROTATE(expression - rotation).
        if (field == "rotation" and expr.op == "SUBTRACT"
                and expr.right.op == "BUILDING_ROTATION"):
            relative, expr = False, expr.left
        if isinstance(expr, Constant):
            row[0] = 1.
            row[14] = float(abs(expr.value - self.means[field, relative]) <= _EPS)
            return row
        source = expr
        if isinstance(expr, Arithmetic):
            source = expr.left
            if isinstance(source, Arithmetic):
                row[3] = 1.
                source = source.left
        key = PROPERTIES.get(source.op)
        if not key:
            return row
        output = self.relations[field, False][key]
        delta = self.relations[field, True][key]
        rel = delta if relative else output
        row[1] = float(isinstance(expr, Property))
        row[4:14] = [float(key == field), float(self.spans[key] > _EPS), output.corr, delta.corr,
                     float(output.equal), float(delta.equal), rel.corr, float(rel.equal),
                     float(rel.offset_span <= _EPS), float(rel.proportional)]
        if isinstance(expr, Arithmetic) and isinstance(expr.right, Constant):
            n = expr.right.value
            if expr.op in ("ADD", "SUBTRACT"):
                shift = n if expr.op == "ADD" else -n
                row[15] = float(abs(shift - rel.offset) <= _EPS)
            elif rel.coverage and (expr.op != "DIVIDE" or abs(n) > 1e-12):
                factor = n if expr.op == "MULTIPLY" else 1 / n
                row[16] = float(abs(factor - rel.ratio) <= _EPS)
        elif isinstance(expr, Arithmetic) and isinstance(expr.right, Property):
            # Compare only aggregate moments. The source columns are never
            # combined row by row to produce predicted building values.
            row[2] = 1.
            other = PROPERTIES[expr.right.op]
            if expr.op in ("ADD", "SUBTRACT"):
                mean, span = rel.offset, rel.offset_span
                sign = 1 if expr.op == "ADD" else -1
            elif expr.op == "MULTIPLY":
                mean, span, sign = rel.ratio, rel.ratio_span, 1
            else:
                # For A/B, compare the mean and span of A/response to B.
                # The inverse profile is shared by all possible denominators.
                inv = self.inverse(field, relative, key)
                mean, span, sign = inv.ratio, inv.ratio_span, 1
            row[17] = float(abs(mean - sign * _mean(self.inputs[other])) <= _EPS)
            row[18] = float(abs(span - self.spans[other]) <= _EPS)
        return row

    def inverse(self, field, relative, key):
        k = field, relative, key
        if k not in self.inverses:
            self.inverses[k] = _relation(self.responses[field, relative], self.inputs[key])
        return self.inverses[k]


def matrix(actions: list[Action], programs: list[Program]) -> list[list[float]]:
    """Return one row per candidate in caller order. No state crosses tasks."""
    task = _Evidence(actions)
    return [_syntax(p.root) + task.shared + task.links(p.root) for p in programs]

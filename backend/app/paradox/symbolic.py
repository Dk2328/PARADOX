"""Exact symbolic execution on the integer search domain. Each job owns a Z3 context.

All supported numeric values are dyadic with <= 6 fractional bits: their
six-decimal interpreter rounding is an identity and 1/64 is larger than the
numeric comparison tolerance. Unknown or unrepresentable cases never prove safety.
"""
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import combinations
from math import ceil, sqrt
from time import perf_counter
from typing import Literal

import z3

from ..dsl import Program
from ..dsl.ast import Branch, Color, Comparison, Constant, Coordinates, Logical, Negation, Property, Sequence, TypeCheck
from ..dsl.grammar import MAX_NUMBER, PROPERTIES
from ..models import Building, MATERIALS
from .constraints import Constraint, PAIR_KINDS, TOLERANCE
from .domain import Domain, LIMITS


@dataclass
class Solution:
    status: Literal["sat", "unsat", "empty", "unsupported", "unknown"]
    reason: str
    buildings: list[Building] = field(default_factory=list)


class Unsupported(ValueError):
    pass


@dataclass(frozen=True)
class Number:
    term: z3.ArithRef
    bits: int = 0

    def __post_init__(self):
        if self.bits > 6:
            raise Unsupported("Z3 requires exact multiples of 1/64 at every arithmetic step.")

    def plus(self, other, sign=1):
        return Number(self.term + sign * other.term, max(self.bits, other.bits))

    def times(self, other):
        return Number(self.term * other.term, self.bits + other.bits)


State = dict[str, Number]


class Query:
    def __init__(self, domain: Domain, templates: list[Building], timeout_ms: int):
        self.deadline = perf_counter() + timeout_ms/1000
        self.ctx = z3.Context()
        self.solver = z3.Solver(ctx=self.ctx)
        self.true = z3.BoolVal(True, self.ctx)
        self.false = z3.BoolVal(False, self.ctx)
        self.domain = domain
        self.templates = templates
        self.initial = [self.variables(i, b) for i, b in enumerate(templates)]
        self.goals = []
        self.invalid = []
        self.scopes = []
        self.rotates = domain.rotation != (0, 0)

    def variables(self, index: int, building: Building) -> State:
        data = {}
        for key in (*LIMITS, "category"):
            lo, hi = (0, len(self.domain.categories)-1) if key == "category" else getattr(self.domain, key)
            v = z3.Int(f"b{index}_{key}", self.ctx)
            self.solver.add(v >= lo, v <= hi)
            data[key] = Number(v)
        data["color"] = self.color(building.color)
        return data

    def color(self, value):
        # Preserve case-sensitive identity without exposing text to a parser.
        return Number(z3.IntVal(int.from_bytes(value.encode("ascii"), "big"), self.ctx))

    def value(self, n):
        q = Fraction(n)
        if q.denominator > 64 or q.denominator & (q.denominator - 1):
            raise Unsupported("Z3 supports exact dyadic constants and reciprocals through 1/64.")
        return Number(z3.RealVal(str(q), self.ctx), q.denominator.bit_length()-1)

    def category(self, state, name):
        if name not in self.domain.categories:
            return self.false
        return state["category"].term == self.domain.categories.index(name)

    def expr(self, node, state, guard, checks):
        if isinstance(node, Constant):
            return self.value(node.value)
        if isinstance(node, Property):
            return state[PROPERTIES[node.op]]
        left = self.expr(node.left, state, guard, checks)
        if node.op == "DIVIDE":
            if not isinstance(node.right, Constant) or not node.right.value:
                raise Unsupported("Z3 division requires a nonzero constant with an exact dyadic reciprocal.")
            self.value(node.right.value)  # Both operands must be representable.
            result = left.times(self.value(1 / Fraction(node.right.value)))
        else:
            right = self.expr(node.right, state, guard, checks)
            if node.op == "MULTIPLY":
                result = left.times(right)
            elif node.op in ("ADD", "SUBTRACT"):
                result = left.plus(right, 1 if node.op == "ADD" else -1)
            else:
                raise Unsupported(f"Unsupported expression {node.op}.")
        checks.append(z3.Implies(guard, z3.Abs(result.term) <= MAX_NUMBER))
        return result

    def condition(self, node, state, guard, checks):
        if isinstance(node, TypeCheck):
            return self.category(state, node.category)
        if isinstance(node, Comparison):
            a = self.expr(node.left, state, guard, checks).term
            b = self.expr(node.right, state, guard, checks).term
            return {"EQUAL_TO": a == b, "LESS_THAN": a < b, "GREATER_THAN": a > b}[node.op]
        if isinstance(node, Negation):
            return z3.Not(self.condition(node.condition, state, guard, checks))
        if isinstance(node, Logical):
            left = self.condition(node.left, state, guard, checks)
            needed = left if node.op == "AND" else z3.Not(left)
            right = self.condition(node.right, state, z3.And(guard, needed), checks)
            return z3.And(left, right) if node.op == "AND" else z3.Or(left, right)
        raise Unsupported("Unsupported predicate.")

    def execute(self, node, state: State, guard, checks) -> State:
        self.remaining_ms()
        if isinstance(node, Sequence):
            for child in node.steps:
                state = self.execute(child, state, guard, checks)
            return state
        if isinstance(node, Branch):
            test = self.condition(node.condition, state, guard, checks)
            yes = self.execute(node.then, state, z3.And(guard, test), checks)
            no = self.execute(node.otherwise, state, z3.And(guard, z3.Not(test)), checks) if node.otherwise else state
            return {k: Number(z3.If(test, yes[k].term, no[k].term), max(yes[k].bits, no[k].bits))
                    for k in state}
        if isinstance(node, Color):
            return {**state, "color": self.color(node.color)}
        if isinstance(node, Coordinates):
            patch = {k:self.expr(getattr(node,k), state, guard, checks) for k in ("x","z")}
            if node.op == "MOVE":
                patch = {k:state[k].plus(v) for k,v in patch.items()}
        else:
            value = self.expr(node.value, state, guard, checks)
            if node.op == "SCALE":
                patch = {k:state[k].times(value) for k in ("height","width","depth")}
            elif node.op == "ROTATE":
                self.rotates = True
                patch = {"rotation":state["rotation"].plus(value)}
            elif node.op in ("SET_WIDTH","SET_HEIGHT","SET_DEPTH"):
                patch = {node.op[4:].lower():value}
            else:
                raise Unsupported(f"Unsupported operation {node.op}.")
        for key, v in patch.items():
            low, high = LIMITS[key]
            checks.append(z3.Implies(guard, z3.And(v.term >= low, v.term <= high)))
        return {**state, **patch}

    def pair(self, c, a, b):
        # Doubled axial edge gaps avoid integer division. Strict penetration
        # on both axes excludes touching faces and corners.
        gx = 2*z3.Abs(a["x"]-b["x"]) - a["width"] - b["width"]
        gz = 2*z3.Abs(a["z"]-b["z"]) - a["depth"] - b["depth"]
        if c.kind == "noOverlap":
            return z3.And(gx < 0, gz < 0)
        self.value(c.limit)
        if c.limit <= 0:
            return self.false
        # Squared clearance * 128^2 is integral. Decline thresholds too
        # close to a lattice distance for reliable concrete float replay.
        threshold = Fraction(c.limit) - Fraction(str(TOLERANCE))
        cutoff = (threshold*128)**2
        if abs(sqrt(round(cutoff))/128-float(threshold)) < 1e-10:
            raise Unsupported("Clearance is too close to the geometry tolerance.")
        dx, dz = (z3.If(g > 0, g*64, 0) for g in (gx,gz))
        return dx*dx + dz*dz <= ceil(cutoff)-1

    def single(self, c, original: State, final: State, applies):
        a = {k:v.term for k,v in original.items()}
        b = {k:v.term for k,v in final.items()}
        if c.kind in ("min","max"):
            bound = self.value(c.limit).term
            return b[c.field] < bound if c.kind == "min" else b[c.field] > bound
        if c.kind in ("originalWidth","finalWidth"):
            width = a["width"] if c.kind == "originalWidth" else b["width"]
            return z3.Abs(b["x"]-a["x"]) != width
        if c.kind == "heightFormula":
            checks = []
            result = self.expr(c.expr, original, applies, checks)
            valid = z3.And(self.true, *checks)
            self.invalid.append(z3.Not(valid))
            return z3.And(valid, b["height"] != result.term)
        if c.kind in ("preserveCategory","preserveDimensions","preservePosition","unchanged"):
            fields = {"preserveCategory":["category"], "preservePosition":["x","z"],
                      "preserveDimensions":["width","height","depth"], "unchanged":[c.field]}[c.kind]
            # The current DSL cannot change a name or derived facade material.
            return z3.Or(self.false, *(a[k] != b[k] for k in fields if k not in ("name", "material")))
        if c.kind in ("district","position","restricted"):
            x0,x1,z0,z1 = (2*self.value(v).term for v in (c.box.minX,c.box.maxX,c.box.minZ,c.box.maxZ))
            x,z = 2*b["x"],2*b["z"]
            w,d = (0,0) if c.kind == "position" else (b["width"], b["depth"])
            if c.kind == "restricted":
                return z3.And(x+w > x0, x-w < x1, z+d > z0, z-d < z1)
            return z3.Or(x-w < x0, x+w > x1, z-d < z0, z+d > z1)
        raise Unsupported(f"No symbolic translation of {c.kind}.")

    def require(self, c: Constraint, states: list[State]):
        self.remaining_ms()
        if c.kind in ("district","restricted","noOverlap","spacing") and self.rotates:
            raise Unsupported("Symbolic footprints require a zero-rotation domain and no rotation steps.")
        applies = []
        for i, b in enumerate(self.templates):
            if c.scope.category:
                applies.append(self.category(self.initial[i], c.scope.category))
            else:
                applies.append(z3.BoolVal(not c.scope.ids or b.id in c.scope.ids, self.ctx))
        if c.kind in PAIR_KINDS:
            self.scopes.append(z3.Or(self.false,*applies) if len(states)>1 else self.false)
            values = [{k:v.term for k,v in state.items()} for state in states]
            for i,j in combinations(range(len(states)),2):
                self.goals.append(z3.And(z3.Or(applies[i],applies[j]), self.pair(c,values[i],values[j])))
        else:
            self.scopes.append(z3.Or(self.false, *applies))
            for a,b,scope in zip(self.initial, states, applies, strict=True):
                self.goals.append(z3.And(scope,self.single(c,a,b,scope)))

    def remaining_ms(self):
        remaining = int(1000*(self.deadline-perf_counter()))
        if remaining < 1:
            raise TimeoutError("Z3 timeout before completing the query.")
        return remaining

    def check(self, predicate):
        self.solver.set(timeout=self.remaining_ms())
        result = self.solver.check(predicate)
        if result == z3.unknown:
            reason = self.solver.reason_unknown()
            # Z3 can describe an expired solver timeout on an assumption
            # query as "canceled". No external interrupts use this context.
            if reason in ("canceled", "timeout"):
                raise TimeoutError("Z3 solver timeout.")
            raise TimeoutError("Z3 returned unknown: " + reason)
        self.remaining_ms()
        return result

    def witness(self):
        model = self.solver.model()
        buildings = []
        for base, state in zip(self.templates, self.initial, strict=True):
            values = {k:model.eval(state[k].term).as_long() for k in LIMITS}
            category = self.domain.categories[model.eval(state["category"].term).as_long()]
            buildings.append(Building.model_validate({**base.model_dump(), **values,
                             "category":category, "material":MATERIALS[category]}))
        return buildings

    def run(self, programs, rules):
        states = self.initial
        checks = []
        for i, step in enumerate(programs or [None]):
            if step:
                states = [self.execute(step.root,b,self.true,checks) for b in states]
            for c in rules:
                if c.enabled and (c.timing=="each" or i+1>=len(programs)):
                    self.require(c, states)
        self.solver.add(*checks)
        if self.check(z3.Or(self.false, *self.goals)) == z3.sat:
            return Solution("sat", "Z3 produced an integer witness for independent replay.", self.witness())
        # An unsatisfiable violation query alone might only mean that no input
        # executes successfully, or a rule never applies under the selected scope.
        if not self.scopes:
            return Solution("empty","No enabled requirement applies.")
        for scope in set(self.scopes):
            if self.check(scope) == z3.unsat:
                return Solution("empty","An enabled requirement has no applicable valid execution in this domain.")
        if self.invalid and self.check(z3.Or(*self.invalid)) == z3.sat:
            return Solution("unsupported","A required expression may exceed the interpreter's numeric limits.")
        return Solution("unsat","Z3 excluded violations on the declared integer domain for valid executions only.")


def solve(programs: list[Program], rules: list[Constraint], domain: Domain,
          templates: list[Building], timeout_ms: int) -> Solution:
    if not 1 <= len(templates) <= 2 or len({b.id for b in templates}) != len(templates):
        return Solution("unsupported","Symbolic search supports one or two distinct buildings.")
    if timeout_ms < 1:
        return Solution("unknown","Z3 timeout. No solver budget remains.")
    try:
        return Query(domain, templates, timeout_ms).run(programs, rules)
    except Unsupported as error:
        return Solution("unsupported",str(error))
    except (TimeoutError,z3.Z3Exception) as error:
        return Solution("unknown",str(error))

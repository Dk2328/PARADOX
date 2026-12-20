"""Exact, local repair objectives over finite grids. The caller replays every proposal."""
from dataclasses import dataclass
from math import ceil, floor
from time import perf_counter

import z3

from ..dsl import Program
from ..dsl.ast import Constant
from ..dsl.grammar import MAX_NUMBER
from ..intelligence.enumeration import READ, binary, constant
from ..paradox.constraints import reads
from ..paradox.domain import Domain, LIMITS
from ..paradox.symbolic import Number, Query, Unsupported
from .models import Context, Operation, Option, Param


GRID = 64
POSITION = {"x", "z"}
DIMENSIONS = {"height", "width", "depth"}


@dataclass
class Problem:
    strategy: str
    label: str
    operations: list[Operation]
    slots: list[Param]


def _node(root, path):
    node = root
    for key in path.split("."):
        node = node[int(key)] if key.isdigit() else getattr(node, key)
    return node


def _change(operation, slot, value):
    tree = operation.program.model_dump()
    literal = tree
    for key in slot.path.split("."):
        literal = literal[int(key)] if key.isdigit() else literal[key]
    literal["value"] = value
    return operation.model_copy(update={"program": Program.model_validate(tree)})


def _correction(field, ids):
    if field in POSITION:
        node = {"op":"MOVE", "x":constant(0), "z":constant(0)}
        path = field
    else:
        node = {"op":"SET_" + field.upper(), "value":binary("ADD", READ[field], constant(0))}
        path = "value.right"
    return Operation(name="Adjust " + field, program=Program.model_validate(node), ids=ids), path


def _problems(ctx):
    p = ctx.policy
    if p.parameters:
        for slot in ctx.params:
            if slot.index in p.locked or (p.protectLearned and slot.index in ctx.learned):
                continue
            yield Problem("parameter", f"{slot.index}.{slot.name}", ctx.operations, [slot])
    if not p.insert:
        return
    observation = ctx.report.trace.outcomes[ctx.index]
    rule = next(c for c in ctx.report.rules if c.id == observation.ruleId)
    fields = set(reads(rule))
    ids = observation.check.ids
    for field in ("x", "z", "width", "depth", "height"):
        if field not in fields or field in p.protect:
            continue
        moving = field in POSITION
        if (moving and not p.move) or (not moving and not p.resize):
            continue
        allowed = [i for i in ids if not moving or p.movable is None or i in p.movable]
        if not allowed:
            continue
        groups = [[i] for i in allowed] if moving or not p.symmetric else [allowed]
        if len(ctx.operations) + len(groups) > 64:
            continue
        operations = list(ctx.operations)
        slots = []
        for group in groups:
            op, path = _correction(field, group)
            slots.append(Param(index=len(operations), name=field, path=path,
                               min=-460, max=460, value=0))
            operations.append(op)
        yield Problem("move" if moving else "resize", field, operations, slots)


class RepairQuery(Query):
    """Fix the observed inputs. Only editable DSL literals receive free variables."""

    def __init__(self, ctx, deadline):
        super().__init__(Domain(), ctx.report.trace.original, max(0, int((deadline-perf_counter())*1000)))
        self.deadline = deadline
        self.rotates = any(b.rotation != 0 for b in self.templates)
        self.marker = None
        self.ticks = []

    def variables(self, index, building):
        state = {k:self.value(getattr(building,k)) for k in LIMITS}
        state["category"] = self.value(self.domain.categories.index(building.category))
        state["color"] = self.color(building.color)
        return state

    def expr(self, node, state, guard, checks):
        if node is self.marker:
            return self.replacement
        if node.op == "DIVIDE" and node.right is self.marker:
            # Phase 7 folds a literal divisor into its reciprocal.
            raise Unsupported("An adjustable divisor needs numerical search.")
        return super().expr(node, state, guard, checks)

    def bind(self, operation, slot):
        try:
            self.marker = _node(operation.program.root, slot.path)
        except (AttributeError, IndexError, ValueError):
            raise Unsupported("Unknown parameter path.") from None
        if not isinstance(self.marker, Constant) or self.marker.value != slot.value:
            raise Unsupported("Parameter metadata does not match the DSL literal.")
        if not -MAX_NUMBER <= slot.min <= slot.max <= MAX_NUMBER:
            raise Unsupported("Parameter limits are outside the DSL range.")
        self.value(slot.value)
        delta = z3.Int(f"change_{slot.index}", self.ctx)
        value = int(slot.value * GRID) + delta
        self.solver.add(value >= ceil(max(slot.min,-MAX_NUMBER)*GRID),
                        value <= floor(min(slot.max,MAX_NUMBER)*GRID))
        self.replacement = Number(z3.ToReal(value)/GRID, 6)
        self.ticks.append(delta)

    def encode(self, ctx, problem):
        rules = [c for c in ctx.report.rules + ctx.extra if c.enabled]
        slots = {s.index:s for s in problem.slots}
        states = self.initial
        checks = []
        for i, op in enumerate(problem.operations):
            if i in slots:
                self.bind(op, slots[i])
            ids = op.ids if op.ids is not None else ctx.report.targets
            states = [self.execute(op.program.root, state, self.true, checks)
                      if ids is None or b.id in ids else state
                      for b, state in zip(self.templates, states, strict=True)]
            self.marker = None
            for c in rules:
                if c.timing == "each" or i == len(problem.operations)-1:
                    self.require(c, states)
            if self.goals or self.invalid:
                failure = z3.Or(*self.goals, *self.invalid)
                # Zero-delta corrections are omitted from the proposed program.
                # Never create an extra intermediate check at an omitted step.
                if len(ctx.operations) <= i < len(problem.operations)-1:
                    failure = z3.And(self.ticks[-1] != 0, failure)
                self.solver.add(z3.Not(failure))
                self.goals.clear()
                self.invalid.clear()

        # Preserve the original proposal's protected results, even when
        # the input looked different.
        self.solver.add(*checks)
        p = ctx.policy
        trace = ctx.report.trace
        baseline = trace.frames[-1].after if trace.frames else trace.original
        for b, state in zip(baseline, states, strict=True):
            locked = set(p.protect)
            if not p.move or (p.movable is not None and b.id not in p.movable):
                locked.update(POSITION)
            if not p.resize:
                locked.update(DIMENSIONS)
            for key in sorted(locked):
                if key in LIMITS:
                    self.solver.add(state[key].term == self.value(getattr(b,key)).term)
                elif key == "color":
                    self.solver.add(state[key].term == self.color(b.color).term)
                # The DSL cannot modify name, category or derived material.
        if not self.ticks:
            raise Unsupported("No editable literal was found.")
        self.solver.add(z3.Or(*(v != 0 for v in self.ticks)))

    def minimize(self, objective):
        # Integer bisection closes both bounds. A timeout or unknown result
        # never turns a partial model into an optimality claim.
        low, high = 0, self.solver.model().eval(objective).as_long()
        while low < high:
            mid = (low + high) // 2
            if self.check(objective <= mid) == z3.sat:
                high = self.solver.model().eval(objective).as_long()
            else:
                low = mid + 1
        self.solver.add(objective == low)

    def optimum(self):
        if self.check(self.true) == z3.unsat:
            return None
        self.minimize(z3.Sum([z3.Abs(v) for v in self.ticks]))
        # At most two independent deltas. Prefer leaving the first building
        # fixed on ties, then choose the positive sign where feasible.
        if len(self.ticks) == 2:
            self.check(self.true)
            self.minimize(z3.Abs(self.ticks[0]))
        for v in self.ticks:
            self.solver.add(v >= 0 if self.check(v >= 0) == z3.sat else v < 0)
        if self.check(self.true) != z3.sat:
            raise Unsupported("The optimal assignment could not be recovered.")
        model = self.solver.model()
        return [model.eval(v).as_long() / GRID for v in self.ticks]


def _option(ctx, problem, deltas):
    operations = list(ctx.operations)
    edits, parameters = [], {}
    for slot, amount in zip(problem.slots, deltas, strict=True):
        if not amount:
            continue
        value = slot.value + amount
        edited = _change(problem.operations[slot.index], slot, value)
        if problem.strategy == "parameter":
            parameters[problem.label] = value
            operations[slot.index] = edited
            edits.append(f"{edited.name} · {slot.name} {slot.value:g} → {value:g}")
        else:
            operations.append(edited)
            edits.append(f"{', '.join(edited.ids)} · {slot.name} {amount:+g} m")
    limits = [f"Minimum total absolute change for {problem.label} alone on a 1/{GRID} grid "
              "for this input, before evidence validation and ranking."]
    if problem.strategy != "parameter":
        limits.append("These corrections target specific building IDs.")
    return Option(strategy=problem.strategy, operations=operations, edits=edits,
                  parameters=parameters, method="z3", limitations=limits)


def optimize(ctx: Context, timeout_ms: int) -> tuple[list[Option],list[str]]:
    if not ctx.policy.solver:
        return [], []
    deadline = perf_counter() + timeout_ms/1000
    trace = ctx.report.trace
    if (not trace or not 0 <= ctx.index < len(trace.outcomes)
            or trace.outcomes[ctx.index].check.status != "violated"
            or not any(c.id == trace.outcomes[ctx.index].ruleId for c in ctx.report.rules)):
        return [], ["Z3 needs a recorded violation."]
    if len(trace.original) > 8:
        return [], ["Z3 repair supports up to eight inputs. Use bounded numerical search."]
    options, notes = [], []
    for problem in _problems(ctx):
        try:
            if perf_counter() >= deadline:
                raise TimeoutError("Z3 repair timeout.")
            query = RepairQuery(ctx, deadline)
            query.encode(ctx, problem)
            changes = query.optimum()
            if changes is not None:
                options.append(_option(ctx, problem, changes))
        except Unsupported as error:
            notes.append(f"Z3 unsupported for {problem.label}. {error}")
        except (TimeoutError, z3.Z3Exception) as error:
            notes.append(f"Z3 incomplete for {problem.label}. {error}")
            break
    return options, notes

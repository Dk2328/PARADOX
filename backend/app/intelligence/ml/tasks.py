"""Offline synthetic evidence and behavioural labels. Never imported by the ranker."""

from dataclasses import dataclass
from random import Random

from ...dsl import ExecutionError, Program, interpret
from ...generator import PALETTE
from ...models import Action, Building, changes
from ..enumeration import READ, binary, constant
from ..questions import AXES, BOUNDS, equivalent

FAMILIES = ("increase", "decrease", "multiply", "divide", "constant",
            "move", "percentage", "cross", "combination")
DIMENSIONS = ("height", "width", "depth")


@dataclass(frozen=True)
class Task:
    index: int
    split: str
    family: str
    actions: list[Action]
    intended: Program
    probes: list[Building]
    expected: list[Building]


def _oracle(rng: Random, family: str) -> Program:
    """Sample an intended tree before drawing any demonstrations."""
    field = rng.choice(DIMENSIONS)
    source = READ[field]
    others = [READ[key] for key in DIMENSIONS if key != field]

    if family == "move":
        x, z = constant(0), constant(0)
        axis = rng.choice(("x", "z", "xz"))
        if "x" in axis:
            x = source
        if "z" in axis:
            z = rng.choice(others) if axis == "xz" else source
        return Program.model_validate({"op": "MOVE", "x": x, "z": z})

    if family in ("increase", "decrease"):
        delta = rng.choice((1, 2.5, 4, 5, 7.5, 10, 12, 15, 20))
        if rng.randrange(4) == 0:
            angle = delta if family == "increase" else -delta
            return Program.model_validate({"op": "ROTATE", "value": constant(angle)})
        expr = binary("ADD" if family == "increase" else "SUBTRACT", source, constant(delta))
    elif family == "multiply":
        expr = binary("MULTIPLY", source, constant(rng.choice((2, 3, 4))))
    elif family == "divide":
        expr = binary("DIVIDE", source, constant(rng.choice((2, 3, 4))))
    elif family == "percentage":
        expr = binary("MULTIPLY", source, constant(rng.choice((.75, .8, .9, 1.05, 1.1, 1.2, 1.25, 1.5))))
    elif family == "constant":
        expr = constant(rng.randint(*BOUNDS[field]))
    elif family == "cross":
        expr = rng.choice(others)
    elif family == "combination":
        expr = binary(rng.choice(("ADD", "SUBTRACT")), *others)
    elif family == "affine":
        # This two-operation structure is never an intended training target.
        scaled = binary("MULTIPLY", source, constant(rng.choice((.5, .75, 1.25, 1.5, 2))))
        expr = binary(rng.choice(("ADD", "SUBTRACT")), scaled, constant(rng.choice((1.5, 3, 5, 8))))
    else:
        raise ValueError("Unknown synthetic family")
    return Program.model_validate({"op": "SET_" + field.upper(), "value": expr})


def _building(rng: Random) -> Building:
    category = rng.choice(tuple(PALETTE))
    numbers = {}
    for key in AXES:
        low, high = BOUNDS[key]
        unit = rng.choice((1, 10))
        numbers[key] = rng.randint(low * unit, high * unit) / unit
    return Building(id=f"b-{rng.getrandbits(96):024x}", name="Sample building",
                    category=category, color=rng.choice(PALETTE[category]), **numbers)


def make_task(index: int, seed: int = 4050) -> Task:
    """Index-stable generation supports independent workers, subsets and restarts."""
    if type(index) is not int or index < 0 or type(seed) is not int:
        raise ValueError("Use a nonnegative task index and an integer seed")
    slot = index % 100
    split = ("train" if slot < 70 else "validation" if slot < 80
             else "test" if slot < 90 else "structure")
    family = "affine" if split == "structure" else FAMILIES[(index + seed) % len(FAMILIES)]
    count = 1 + (index + index // len(FAMILIES) + seed) % 3
    key = f"PARADOX/{seed}/{index}"
    intended = _oracle(Random(key + "/oracle"), family)
    used = set()

    def sample(rng: Random, demonstration: bool):
        # Sample only the oracle's valid domain. The search candidate pool
        # never participates in this decision. Probes may include no-ops.
        for _ in range(512):
            before = _building(rng)
            values = tuple(getattr(before, k) for k in AXES)
            if values in used:
                continue
            try:
                after = interpret(intended, before).after
            except ExecutionError:
                continue
            if demonstration and before == after:
                continue
            used.add(values)
            return before, after
        raise RuntimeError(f"Could not sample a valid building for task {index}")

    demo_rng = Random(key + "/edits")
    actions = []
    for j in range(count):
        before, after = sample(demo_rng, True)
        actions.append(Action(
            id=f"a-{demo_rng.getrandbits(96):024x}", type="update", buildingId=before.id,
            timestamp=f"2000-01-01T00:00:0{j}Z", before=before, after=after,
            changedProperties=changes(before, after),
        ))
    probe_rng = Random(key + "/probes")
    pairs = [sample(probe_rng, False) for _ in range(4)]
    return Task(index, split, family, actions, intended, [a for a, _ in pairs], [b for _, b in pairs])


def label(task: Task, program: Program) -> str:
    """Observed agreement only. Failures on any demonstration take precedence."""
    matches = True
    for action in task.actions:
        try:
            predicted = interpret(program, action.before).after
        except ExecutionError:
            return "invalid"
        # Match the symbolic verifier's strict preservation of untouched fields.
        if (not equivalent(predicted, action.after)
                or any(k not in action.changedProperties for k in changes(action.before, predicted))):
            matches = False
    if not matches:
        return "incorrect"
    for before, expected in zip(task.probes, task.expected, strict=True):
        try:
            if not equivalent(interpret(program, before).after, expected):
                return "spurious"
        except ExecutionError:
            return "spurious"
    return "agreement"

"""Pure evaluation of a single building, independent of storage and rendering."""

from pydantic import ValidationError

from ..models import Building
from .ast import Branch, Color, Coordinates, Instruction, Program, Scalar, Sequence
from .evaluator import ExecutionError, evaluate, test_condition
from .trace import Result, Step, describe_change, expression, operands


def transformation(node: Scalar | Coordinates | Color, state: Building) -> dict[str, float | str]:
    if isinstance(node, Color):
        return {"color": node.color}
    if isinstance(node, Coordinates):
        # Both operands read the same pre-operation snapshot, allowing X/Z swaps.
        x, z = evaluate(node.x, state), evaluate(node.z, state)
        if node.op == "MOVE":
            return {"x": state.x + x, "z": state.z + z}
        return {"x": x, "z": z}

    value = evaluate(node.value, state)
    if node.op == "ROTATE":
        return {"rotation": state.rotation + value}
    if node.op == "SCALE":
        return {"width": state.width * value, "height": state.height * value, "depth": state.depth * value}
    field = {"SET_HEIGHT": "height", "SET_WIDTH": "width", "SET_DEPTH": "depth"}[node.op]
    return {field: value}


def assign(current: Building, patch: dict[str, float | str]) -> Building:
    # Validate unrounded results against the same bounds as manual edits.
    try:
        # Preserve the validated input schema in standalone numerical experiments.
        # All editor and HTTP inputs use the Harbor District Building bounds.
        candidate = type(current).model_validate({**current.model_dump(), **patch})
    except ValidationError as error:
        details = [
            f"{issue['loc'][0]} = {issue['input']} ({issue['msg']})"
            if issue["loc"] else issue["msg"]
            for issue in error.errors()
        ]
        raise ExecutionError(", ".join(details)) from error
    return candidate.model_copy(update={
        key: round(value, 6) for key, value in patch.items() if isinstance(value, float)
    })


def interpret(program: Program, building: Building) -> Result:
    """Return detached snapshots. Failed execution exposes no partial result."""
    steps: list[Step] = []

    def run(node: Instruction, state: Building) -> Building:
        if isinstance(node, Sequence):
            for instruction in node.steps:
                state = run(instruction, state)
            return state

        if isinstance(node, Branch):
            passed = test_condition(node.condition, state)
            steps.append(Step(
                op=node.op, expression=expression(node.condition),
                result="TRUE" if passed else "FALSE",
            ))
            branch = node.then if passed else node.otherwise
            return run(branch, state) if branch is not None else state

        patch = transformation(node, state)
        after = assign(state, patch)
        steps.append(Step(
            op=node.op, expression=operands(node),
            result=describe_change(state, after, list(patch)),
        ))
        return after

    try:
        after = run(program.root, building.model_copy(deep=True))
    except ExecutionError as error:
        raise ExecutionError(f"{building.id}, step {len(steps) + 1}: {error}") from error
    return Result(before=building.model_copy(deep=True), after=after, steps=steps)

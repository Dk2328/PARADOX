"""Exercise the same JSON boundary used by the Rule Laboratory."""

import json
import math

import pytest
from pydantic import ValidationError

from app.dsl import ExecutionError, Program, interpret, pseudocode
from app.dsl.grammar import MAX_DEPTH, MAX_INSTRUCTIONS, MAX_NUMBER
from app.generator import default_scene


def constant(value):
    return {"op": "CONSTANT", "value": value}


def binary(op, left, right):
    return {"op": op, "left": left, "right": right}


def assign(op, value):
    return {"op": op, "value": value}


def sequence(*steps):
    return {"op": "SEQUENCE", "steps": list(steps)}


HEIGHT = {"op": "BUILDING_HEIGHT"}
WIDTH = {"op": "BUILDING_WIDTH"}
IS_TOWER = {"op": "BUILDING_TYPE_IS", "category": "Skyscraper"}
BLUE = {"op": "SET_COLOR", "color": "#00c8f0"}
DOUBLE = {
    "op": "IF",
    "condition": binary("LESS_THAN", HEIGHT, constant(30)),
    "then": assign("SET_HEIGHT", binary("MULTIPLY", HEIGHT, constant(2))),
}


@pytest.fixture
def tower():
    return default_scene().buildings[0].model_copy(update={
        "height": 24.0, "width": 20.0, "depth": 16.0, "x": 6.0, "z": -13.0, "rotation": 30.0,
    })


def test_json_round_trip_pseudocode_and_trace(tower):
    program = Program.model_validate_json(json.dumps(DOUBLE))
    assert Program.model_validate_json(program.model_dump_json()) == program
    assert pseudocode(program) == "IF height < 30:\n    SET_HEIGHT(height × 2)"
    result = interpret(program, tower)
    assert result.before == tower
    assert result.after.height == 48
    assert [step.model_dump() for step in result.steps] == [
        {"op": "IF", "expression": "height < 30", "result": "TRUE"},
        {"op": "SET_HEIGHT", "expression": "height × 2", "result": "height 24 m → 48 m"},
    ]
    skipped = interpret(program, result.after)
    assert skipped.before == skipped.after
    assert [step.result for step in skipped.steps] == ["FALSE"]


def test_determinism_and_snapshot_ownership(tower):
    program = Program.model_validate(sequence(DOUBLE, BLUE))
    original = tower.model_dump()
    first = interpret(program, tower)
    second = interpret(program, tower)
    assert first.model_dump_json() == second.model_dump_json()
    assert first.after.color == BLUE["color"]
    assert first.after.model_dump(exclude={"height", "color"}) == tower.model_dump(exclude={"height", "color"})
    first.before.height = 99
    first.after.width = 42
    assert tower.model_dump() == original
    assert second.before == tower
    assert second.after.width == tower.width


def test_sequences_read_current_state_and_evaluate_coordinates_simultaneously(tower):
    program = Program.model_validate(sequence(
        assign("SET_WIDTH", binary("MULTIPLY", WIDTH, constant(1.25))),
        {"op": "MOVE", "x": WIDTH, "z": constant(0)},
        sequence(
            {"op": "SET_POSITION", "x": {"op": "POSITION_Z"}, "z": {"op": "POSITION_X"}},
            assign("SET_DEPTH", binary("ADD", {"op": "BUILDING_DEPTH"}, constant(2))),
        ),
        assign("ROTATE", constant(45)),
        assign("SCALE", constant(1.5)),
    ))
    result = interpret(program, tower)
    assert (result.after.x, result.after.z) == (-13, 31)
    assert (result.after.width, result.after.height, result.after.depth) == (37.5, 36, 27)
    assert result.after.rotation == 75
    assert result.steps[4].result == "rotation 30° → 75°"
    assert len(result.steps) == 6
    assert "MOVE(width, 0)" in pseudocode(program)


def test_nested_expressions_and_rounding_per_assignment(tower):
    value = binary("DIVIDE", binary("SUBTRACT", HEIGHT, constant(1)), constant(3))
    program = Program.model_validate(sequence(
        assign("SET_HEIGHT", value),
        assign("SET_WIDTH", binary("MULTIPLY", HEIGHT, constant(3))),
    ))
    result = interpret(program, tower)
    assert result.after.height == 7.666667
    assert result.after.width == 23.000001
    assert result.steps[0].expression == "(height − 1) ÷ 3"


def test_compound_conditions_and_alternative(tower):
    category = {"op": "NOT", "condition": IS_TOWER}
    tall = binary("GREATER_THAN", HEIGHT, WIDTH)
    equal = binary("EQUAL_TO", HEIGHT, constant(18))
    condition = binary("AND", category, binary("OR", tall, equal))
    program = Program.model_validate({
        "op": "IF", "condition": condition, "then": BLUE, "otherwise": DOUBLE,
    })
    assert "ELSE:\n    IF height < 30:" in pseudocode(program)
    assert interpret(program, tower).after.height == 48
    for height in (24.0, 18.0):
        shop = tower.model_copy(update={"category": "Commercial", "material": "Composite", "height": height})
        assert interpret(program, shop).after.color == BLUE["color"]


@pytest.mark.parametrize("op,left,expected", [
    ("OR", IS_TOWER, "TRUE"),
    ("AND", {"op": "NOT", "condition": IS_TOWER}, "FALSE"),
])
def test_short_circuit_avoids_unexecuted_division(tower, op, left, expected):
    bad_math = binary("DIVIDE", HEIGHT, constant(0))
    bad_check = binary("GREATER_THAN", bad_math, constant(1))
    safe, unsafe = BLUE, assign("SET_HEIGHT", bad_math)
    program = Program.model_validate({
        "op": "IF", "condition": binary(op, left, bad_check),
        "then": safe if expected == "TRUE" else unsafe,
        "otherwise": unsafe if expected == "TRUE" else safe,
    })
    result = interpret(program, tower)
    assert result.steps[0].result == expected
    assert result.after.color == BLUE["color"]


@pytest.mark.parametrize("step,reason", [
    (assign("SET_HEIGHT", binary("DIVIDE", HEIGHT, binary("SUBTRACT", WIDTH, WIDTH))), "Division by zero"),
    (assign("SET_WIDTH", constant(5.9999999)), "width"),
    (assign("SET_DEPTH", constant(61)), "depth"),
    (assign("SET_HEIGHT", constant(180.0000001)), "height"),
    (assign("SCALE", constant(-1)), "width"),
    (assign("SCALE", constant(0)), "height"),
    (assign("ROTATE", constant(340)), "rotation"),
    ({"op": "MOVE", "x": constant(225), "z": constant(0)}, "x"),
    ({"op": "SET_POSITION", "x": constant(0), "z": constant(-231)}, "z"),
    (assign("SET_WIDTH", binary("MULTIPLY", WIDTH, constant(MAX_NUMBER))), "Numeric result"),
    (assign("SET_HEIGHT", binary("DIVIDE", HEIGHT, constant(1e-320))), "Numeric result"),
])
def test_runtime_errors_do_not_leak_partial_mutations(tower, step, reason):
    original = tower.model_dump()
    with pytest.raises(ExecutionError, match=f"{tower.id}, step 2: .*{reason}"):
        interpret(Program.model_validate(sequence(BLUE, step)), tower)
    assert tower.model_dump() == original


@pytest.mark.parametrize("raw", [
    None, [], {}, {"op": "RUN_CODE"}, {"op": ["IF"]}, HEIGHT, IS_TOWER, constant(1),
    sequence(), {"op": "SEQUENCE", "steps": "repeated"}, {"op": "ROTATE"},
    {"op": "SET_COLOR", "color": "#abc"}, {**BLUE, "unknown": 1},
    {"op": "MOVE", "x": 1, "z": constant(0)}, assign("SET_WIDTH", IS_TOWER),
    {"op": "IF", "condition": HEIGHT, "then": BLUE},
    {**DOUBLE, "otherwise": {"op": "EXEC"}}, {**DOUBLE, "then": HEIGHT},
    {**DOUBLE, "condition": {**IS_TOWER, "category": "Hospital"}},
    assign("ROTATE", constant(True)), assign("ROTATE", constant("45")),
    assign("SCALE", constant(math.nan)), assign("SCALE", constant(math.inf)),
    assign("SCALE", constant(-math.inf)), assign("ROTATE", constant(MAX_NUMBER + 1)),
])
def test_reject_invalid_nodes_and_unreachable_code(raw):
    with pytest.raises(ValidationError):
        Program.model_validate(raw)


def test_work_limits_cover_branches_expressions_and_malformed_operands():
    rotation = assign("ROTATE", constant(0))
    Program.model_validate(sequence(*[rotation] * (MAX_INSTRUCTIONS - 1)))
    excessive = sequence(*[rotation] * MAX_INSTRUCTIONS)
    with pytest.raises(ValidationError, match="instruction count"):
        Program.model_validate(excessive)
    with pytest.raises(ValidationError, match="instruction count"):
        Program.model_validate({**DOUBLE, "otherwise": excessive})
    with pytest.raises(ValidationError, match="AST nodes"):
        move = {"op": "MOVE", "x": binary("ADD", HEIGHT, WIDTH), "z": WIDTH}
        Program.model_validate(sequence(*[move] * 60))

    expr = HEIGHT
    for _ in range(MAX_DEPTH - 2):
        expr = binary("ADD", expr, constant(0))
    Program.model_validate(assign("SET_HEIGHT", expr))
    for _ in range(2000):
        expr = binary("ADD", expr, constant(0))
    with pytest.raises(ValidationError, match="depth"):
        Program.model_validate(assign("SET_HEIGHT", expr))
    with pytest.raises(ValidationError):
        Program.model_validate_json("[" * 5000 + "]" * 5000)
    with pytest.raises(ValidationError):
        Program.model_validate(sequence(*[BLUE] * 10_000))

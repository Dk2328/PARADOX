"""The ranker gets syntax and observable evidence, never execution outcomes."""
from math import isfinite

import pytest

from app.demonstrations import make_action
from app.dsl import Program, interpret
from app.generator import default_scene
from app.intelligence.enumeration import READ, binary, constant, programs
from app.intelligence.ml.features import NAMES, SCHEMA, matrix
from app.models import Action, Building


BASE = default_scene().buildings[0]


def edited(**values):
    return Building.model_validate({**BASE.model_dump(), **values})


def height_edit(after, **values):
    return make_action("update", edited(**values), edited(**{**values, "height": after}))


def height_rule(value):
    return Program.model_validate({"op": "SET_HEIGHT", "value": value})


def named(actions, program):
    return dict(zip(NAMES, matrix(actions, [program])[0], strict=True))


def test_wire_and_training_trees_have_identical_finite_rows_in_candidate_order():
    actions = [height_edit(40, height=20), height_edit(60, height=30), height_edit(90, height=45)]
    batch = list(programs(actions, 384))
    edits = [a.model_dump_json() for a in actions]
    trees = [p.model_dump_json() for p in batch]
    train = matrix(actions, batch)
    online = matrix([Action.model_validate_json(s) for s in edits],
                    [Program.model_validate_json(s) for s in reversed(trees)])
    assert SCHEMA == "paradox.features.v1"
    assert len(NAMES) == len(set(NAMES)) == 61
    assert len(train) == len(batch) > 100 and train == online[::-1]
    assert all(len(row) == len(NAMES) and all(type(v) is float and isfinite(v) for v in row)
               for row in train)
    assert edits == [a.model_dump_json() for a in actions]
    assert trees == [p.model_dump_json() for p in batch]
    assert matrix(actions, []) == []


def test_operator_and_literal_signals_share_statistics_without_matching_labels():
    actions = [height_edit(40, height=20), height_edit(60, height=30)]
    mul = named(actions, height_rule(binary("MULTIPLY", READ["height"], constant(2))))
    assert [mul[k] for k in ("nodes", "depth", "operations", "multiply", "constants",
                              "read_height", "examples", "changed_height")] == [4, 3, 2, 1, 1, 1, 2, 1]
    assert (mul["span_height"], mul["delta_mean"], mul["delta_span"]) == (10, 25, 10)
    assert (mul["fixed_ratio"], mul["ratio_mean"], mul["literal_factor"]) == (1, 2, 1)
    assert mul["output_correlation"] == pytest.approx(1)
    div = named(actions, height_rule(binary("DIVIDE", READ["height"], constant(.5))))
    assert div["literal_factor"] == div["divide"] == 1
    add = named(actions, height_rule(binary("ADD", READ["height"], constant(25))))
    assert add["literal_offset"] == 1 and add["fixed_offset"] == 0
    shift = [height_edit(15, height=20), height_edit(25, height=30)]
    sub = named(shift, height_rule(binary("SUBTRACT", READ["height"], constant(5))))
    assert sub["literal_offset"] == sub["fixed_delta"] == 1
    assert sub["fixed_ratio"] == 0


def test_dimension_reads_and_displacements_use_distinct_responses():
    source = [edited(x=10, width=20, depth=15), edited(x=50, width=35, depth=12)]
    actions = [make_action("update", b, b.model_copy(update={"x": b.x + b.width})) for b in source]
    movement = Program.model_validate({"op": "MOVE", "x": READ["width"], "z": constant(0)})
    m = named(actions, movement)
    assert m["move"] == m["read_width"] == m["changed_x"] == m["equals_delta"] == 1
    assert m["equals_output"] == m["same_field"] == m["changed_z"] == 0
    assert m["equals_response"] == 1 and m["delta_correlation"] == pytest.approx(1)
    pair = [make_action("update", b, b.model_copy(update={"x": b.x + b.width, "z": b.z + b.depth}))
            for b in source]
    partial = Program.model_validate({"op": "MOVE", "x": READ["width"], "z": READ["width"]})
    assert named(pair, partial)["equals_response"] == .5
    direct = [height_edit(b.width, width=b.width) for b in source]
    d = named(direct, height_rule(READ["width"]))
    assert d["equals_output"] == d["direct_read"] == 1 and d["equals_delta"] == 0


def test_aggregate_moments_can_agree_even_when_an_expression_fails():
    # The residuals have depth's mean and span in the opposite example order.
    actions = [height_edit(25, width=10, depth=6), height_edit(27, width=15, depth=12),
               height_edit(23, width=17, depth=15)]
    p = height_rule(binary("ADD", READ["width"], READ["depth"]))
    row = named(actions, p)
    assert row["read_pair"] == row["pair_mean"] == row["pair_span"] == 1
    assert interpret(p, actions[0].before).after != actions[0].after


def test_zero_and_subnormal_inputs_are_finite_even_for_unsafe_candidates():
    actions = [make_action("update", edited(x=x), edited(x=15)) for x in (0., 1e-320)]
    p = Program.model_validate({"op": "SET_POSITION",
                                "x": binary("DIVIDE", READ["width"], READ["x"]), "z": READ["z"]})
    row = named(actions, p)
    assert all(isfinite(v) for v in row.values())
    assert row["ratio_coverage"] == row["fixed_ratio"] == 0
    assert row["fixed_output"] == 1
    with pytest.raises(ValueError, match="complete"):
        matrix([], [p])
    with pytest.raises(ValueError, match="complete"):
        matrix([make_action("delete", BASE, None)], [p])


def test_rotation_encodings_and_nested_structure():
    actions = [make_action("update", edited(rotation=r), edited(rotation=50)) for r in (0, 20)]
    rotation = {"op": "ROTATE", "value": binary("SUBTRACT", constant(50), READ["rotation"])}
    absolute = named(actions, Program.model_validate(rotation))
    assert absolute["literal_level"] == absolute["direct_literal"] == absolute["rotate"] == 1
    assert absolute["fixed_output"] == 1 and absolute["fixed_delta"] == 0
    branch = Program.model_validate({"op": "IF", "condition": binary("GREATER_THAN", READ["x"], constant(0)),
                                     "then": rotation})
    row = named(actions, branch)
    assert (row["branches"], row["depth"], row["nodes"], row["operations"]) == (1, 4, 8, 4)
    assert row["read_x"] == row["read_rotation"] == 1

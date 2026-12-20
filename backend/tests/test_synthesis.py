"""Evidence is always a recorded transition. Assertions use the executable DSL."""
import pytest
from pydantic import Field, ValidationError

from app.demonstrations import make_action
from app.dsl import ExecutionError, Program, interpret
from app.generator import default_scene
from app.intelligence.engine import TOLERANCE, discover, evaluate, unsupported_reason
from app.models import Building

BASE = default_scene().buildings[0]


def edit(before, **patch):
    return make_action("update", before, before.model_copy(update=patch))


def examples(pairs, key="height", base=BASE):
    model = type(base)
    return [make_action("update", model.model_validate({**base.model_dump(), key: old}),
                        model.model_validate({**base.model_dump(), key: new})) for old, new in pairs]


def matching(report):
    return {c.pseudocode: c for c in report.consistent}


DOUBLE = "SET_HEIGHT(height × 2)"
TRAINING = [(20., 40.), (30., 60.), (45., 90.)]


@pytest.mark.parametrize("key,pairs,rule", [
    ("height", TRAINING, DOUBLE),
    ("height", [(20., 30.), (40., 50.), (60., 70.)], "SET_HEIGHT(height + 10)"),
    ("height", [(40., 30.), (60., 50.), (80., 70.)], "SET_HEIGHT(height − 10)"),
    ("height", [(20., 50.), (30., 50.), (80., 50.)], "SET_HEIGHT(50)"),
    ("depth", [(36., 12.), (45., 15.)], "SET_DEPTH(depth ÷ 3)"),
    ("rotation", [(15., 25.), (30., 40.)], "ROTATE(10)"),
    ("rotation", [(15., 25.), (30., 25.)], "ROTATE(25 − rotation)"),
    ("height", [(20., 37.), (30., 52.), (45., 74.5)], "SET_HEIGHT((height × 1.5) + 7)"),
])
def test_learn_executable_rules(key, pairs, rule):
    actions = examples(pairs, key)
    search = discover(actions)
    candidate = matching(search)[rule]
    assert candidate.matched == candidate.preserved == len(pairs)
    assert all(check.matched for check in candidate.checks)
    assert all(interpret(candidate.program, a.before).after == a.after for a in actions)
    assert all(c.matched < len(actions) for c in search.rejected)
    assert search.consistent == sorted(search.consistent, key=lambda c: c.rank())


def test_percentage_discovery_and_district_limit():
    # The requested numerical benchmark includes a lot wider than Harbor permits.
    class WideLot(Building):
        width: float = Field(strict=True, ge=6, le=180)

    pairs = [(20., 25.), (40., 50.), (60., 75.)]
    wide = WideLot.model_validate(BASE.model_dump())
    actions = examples(pairs, "width", wide)
    rule = "SET_WIDTH(width × 1.25)"
    candidate = matching(discover(actions))[rule]
    assert candidate.matched == 3
    assert [interpret(candidate.program, a.before).after.width for a in actions] == [25, 50, 75]
    district = examples([*pairs[:2], (48., 60.)], "width")
    assert matching(discover(district))[rule].program == candidate.program
    with pytest.raises(ValidationError):
        examples(pairs, "width")
    with pytest.raises(ExecutionError, match="width"):
        interpret(candidate.program, district[-1].after)


def test_ambiguity_and_actual_rejections():
    first = discover(examples(TRAINING[:1]))
    assert "Ambiguous" in first.message
    alternatives = {DOUBLE, "SET_HEIGHT(40)", "SET_HEIGHT(height + 20)"}
    assert alternatives <= matching(first).keys()
    two = discover(examples(TRAINING[:2]))
    assert DOUBLE in matching(two)
    rejected = {c.pseudocode: c for c in two.rejected}
    for key in alternatives - {DOUBLE}:
        assert rejected[key].matched == 1
        assert not rejected[key].checks[1].matched
    assert rejected["SET_HEIGHT(40)"].checks[1].predicted == {"height": 40}
    assert rejected["SET_HEIGHT(height + 20)"].checks[1].predicted == {"height": 50}


def test_movement_and_cross_property_assignment():
    a = BASE.model_copy(update={"width": 20., "x": 10.})
    b = BASE.model_copy(update={"width": 35., "x": 50.})
    assert "MOVE(width, 0)" in matching(discover([edit(a,x=30.), edit(b,x=85.)]))
    assert "SET_HEIGHT(width)" in matching(discover([edit(a,height=20.), edit(b,height=35.)]))
    pair = discover([edit(a,x=30.,z=a.z+a.depth), edit(b,x=85.,z=b.z+b.depth)])
    assert "MOVE(width, depth)" in matching(pair)
    assert pair.exhausted and pair.evaluated <= 384


def test_generalization_preservation_and_immutability():
    actions = examples(TRAINING)
    snapshots = [a.model_dump_json() for a in actions]
    rule = matching(discover(actions))[DOUBLE].program
    for n in [15., 35., 50.]:
        before = BASE.model_copy(update={"height": n, "rotation": 17., "width": 8.})
        expected = before.model_copy(update={"height": 2*n})
        assert interpret(rule, before).after == expected
        assert before.height == n
    assert [a.model_dump_json() for a in actions] == snapshots


def test_contradiction_and_input_cache():
    report = discover(examples([(20., 40.), (20., 42.)]))
    assert not report.consistent and "No consistent" in report.message
    assert report.checks == report.evaluated * 2 == report.executions * 2
    assert report.rejected and all(c.matched <= 1 for c in report.rejected)


def test_validation_filters_and_budgets():
    with pytest.raises(ValueError, match="Select at least"):
        discover([])
    actions = examples(TRAINING)
    for kind in ("program", "undo", "redo", "delete", "create", "duplicate"):
        assert unsupported_reason(actions[0].model_copy(update={"type": kind}))
    assert unsupported_reason(edit(BASE, color="#878787"))
    with pytest.raises(ValueError, match="same property"):
        discover([actions[0], edit(BASE, width=30.)])
    for limit, count in [(2,0), (4,1), (8,2)]:
        report = discover(actions, max_checks=limit)
        assert report.exhausted and report.evaluated == count
        assert report.checks <= limit and "budget" in report.message
    assert discover(actions, max_candidates=4).evaluated == 4
    with pytest.raises(ValueError):
        discover(actions * 10)


def test_strict_preservation_tolerance_and_invalid_predictions():
    actions = examples(TRAINING)
    wrong = Program.model_validate({"op":"SET_WIDTH","value":{"op":"CONSTANT","value":42}})
    result = evaluate(wrong, actions)
    assert not result.consistent and result.preserved == 0
    assert result.checks[0].unexpected == ["width"]
    for height, ok in [(40 + TOLERANCE * .4, True), (40 + 3*TOLERANCE, False), (258, False)]:
        rule = Program.model_validate({"op":"SET_HEIGHT","value":{"op":"CONSTANT","value":height}})
        candidate = evaluate(rule, actions[:1])
        assert candidate.consistent is ok
        assert candidate.invalid == int(height > 180)
    with pytest.raises(ValueError, match="numeric assignment"):
        evaluate(Program.model_validate({"op":"SET_COLOR","color":"#ababab"}), actions)
    expr = {"op":"BUILDING_HEIGHT"}
    for _ in range(5):
        expr = {"op":"ADD","left":expr,"right":{"op":"CONSTANT","value":1}}
    with pytest.raises(ValueError, match="depth"):
        evaluate(Program.model_validate({"op":"SET_HEIGHT","value":expr}), actions)


def test_determinism_and_zero_input():
    actions = examples([(0., 10.), (20., 30.)], "x")
    search = discover(actions)
    assert matching(search)["MOVE(10, 0)"].matched == 2
    assert search == discover(actions)
    assert len({c.program.root for c in search.consistent + search.rejected}) == search.evaluated
    assert any("Division by zero" in (c.checks[0].error or "") for c in search.rejected)


def test_zero_first_component_does_not_hide_a_movement_factor():
    actions = [edit(BASE.model_copy(update={"x":x,"z":z}), x=x*3, z=z+5)
               for x,z in [(0.,10.), (10.,23.), (20.,50.)]]
    for order in [actions, list(reversed(actions))]:
        result = matching(discover(order))["MOVE(x × 2, 5)"]
        assert result.matched == 3

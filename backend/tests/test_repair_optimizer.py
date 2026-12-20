"""Validate symbolic proposals using only concrete DSL and geometry for replay."""
import pytest

from app.dsl import Program, interpret
from app.paradox.constraints import Constraint, evaluate
from app.paradox.engine import Report, Source, compile_plan, concrete, demo_rule, initial_inputs
from app.repair.context import base_context
from app.repair.models import Param, Policy
from app.repair.optimize import optimize
from app.repair.validation import replay as validated_replay


def case(demo="spacing", policy=None, inputs=None, **kwargs):
    source = Source(demo=demo, **kwargs)
    rules = [demo_rule(source)]
    plan = compile_plan(source, rules, None, None)
    report = Report(mode="example", plan=plan, rules=rules)
    concrete(report, inputs or initial_inputs(source, rules))
    return base_context(report, policy or Policy())


def rule(kind, **kwargs):
    return Constraint(id="extra", name="Additional requirement", version=1,
                      createdAt="2026-12-18T00:00:00Z", kind=kind, **kwargs)


def replay(ctx, option):
    before = ctx.report.trace.original
    state = before
    for i, op in enumerate(option.operations):
        ids = op.ids if op.ids is not None else ctx.report.targets
        state = [interpret(op.program,b).after if ids is None or b.id in ids else b for b in state]
        for c in ctx.report.rules + ctx.extra:
            if c.enabled and (c.timing == "each" or i == len(option.operations)-1):
                assert all(r.status in ("satisfied","not_applicable") for r in evaluate(c,before,state))
    return state


def test_factor_is_optimal_on_grid_and_replayed_without_mutation():
    ctx = case(policy=Policy(move=False, insert=False))
    frozen = ctx.model_dump()
    options, notes = optimize(ctx, 2000)
    assert not notes and len(options) == 1
    opt, = options
    assert opt.parameters == {"0.factor":1.25}
    assert opt.method == "z3" and "1/64" in opt.limitations[0]
    assert [(b.width,b.x) for b in replay(ctx,opt)] == [(25,0),(25,30)]
    assert ctx.model_dump() == frozen
    # An independent, edited example needs a different multiplier.
    buildings = list(ctx.report.trace.original)
    buildings[1] = buildings[1].model_copy(update={"x":29})
    edited = case(policy=ctx.policy,inputs=buildings)
    options, notes = optimize(edited,2000)
    assert not notes and options[0].parameters["0.factor"] == 76/64
    replay(edited,options[0])


def test_protected_expansion_and_single_movable_building():
    ctx = case(policy=Policy(protect=["width","depth","height","z"], movable=["A"]))
    options, notes = optimize(ctx,2000)
    assert not notes and len(options)==1
    opt, = options
    assert opt.strategy == "move" and opt.operations[-1].ids == ["A"]
    assert [(b.width,b.x) for b in replay(ctx,opt)] == [(30,-5),(30,30)]


def test_two_buildings_move_under_additional_district_limits():
    ctx = case(policy=Policy(resize=False, protect=["z"]))
    ctx.extra = [rule("district",box=dict(minX=-17,maxX=48,minZ=-10,maxZ=10))]
    options, notes = optimize(ctx,2000)
    assert not notes and len(options) == 1
    assert [b.x for b in replay(ctx,options[0])] == [-2,33]
    ctx.extra[0].box.maxX = 47
    assert optimize(ctx,2000) == ([],[])


def test_current_state_omits_zero_moves_before_intermediate_checks():
    source = Source()
    spacing = rule("spacing",limit=5,timing="each")
    district = rule("district",box=dict(minX=-10,maxX=35,minZ=-10,maxZ=10))
    district.id = "district"
    rules = [spacing,district]
    report = Report(mode="example",plan=compile_plan(source,rules,None,None),rules=rules)
    rows = initial_inputs(source,rules)
    rows[1].x = 20
    concrete(report,rows)
    ctx = base_context(report,Policy(resize=False,protect=["z"]))
    options, notes = optimize(ctx,2000)
    assert not notes and len(options)==1
    opt, = options
    assert len(opt.operations)==1 and opt.operations[0].ids==["B"]
    trace = validated_replay(ctx,opt)
    assert [b.x for b in trace.frames[-1].after] == [0,25]


def test_resize_symmetry_and_independent_resize():
    ctx = case(policy=Policy(parameters=False, move=False))
    options, notes = optimize(ctx,2000)
    assert not notes and len(options)==1
    assert [b.width for b in replay(ctx,options[0])] == [25,25]
    ctx.policy.symmetric = False
    options, notes = optimize(ctx,2000)
    assert not notes and len(options)==1
    assert [b.width for b in replay(ctx,options[0])] == [30,20]


@pytest.mark.parametrize("policy", [Policy(move=False,resize=False),
    Policy(movable=[],protect=["width","depth"]), Policy(parameters=False,insert=False),
    Policy(locked=[0],insert=False)])
def test_protections_never_released(policy):
    assert optimize(case(policy=policy),2000) == ([],[])


def test_bound_learned_lock_and_intermediate_violation():
    ctx = case(policy=Policy(insert=False))
    ctx.params[0].min = 1.251
    assert optimize(ctx,2000) == ([],[])
    ctx.params[0].min = 1.25
    ctx.learned = [0]
    assert optimize(ctx,2000) == ([],[])
    ctx.policy.protectLearned = False
    assert optimize(ctx,2000)[0][0].parameters["0.factor"] == 1.25

    ctx = case(policy=Policy(parameters=False))
    ctx.report.rules[0].timing = "each"
    assert optimize(ctx,2000) == ([],[])


def test_computational_relationship_and_extras():
    ctx = case("movement",policy=Policy(resize=False))
    options, notes = optimize(ctx,2000)
    assert not notes and len(options)==1
    b, = replay(ctx,options[0])
    assert (b.x,b.width)==(50,40)
    ctx.extra = [rule("max", field="x", limit=40)]
    options, notes = optimize(ctx,2000)
    assert not notes and len(options)==1
    assert replay(ctx,options[0])[0].x == -30  # displacement is absolute


def test_unsupported_geometry_and_deadline_are_explicit():
    ctx = case()
    ctx.report.trace.original[0].rotation = 12
    options, notes = optimize(ctx,2000)
    assert options==[] and any("zero-rotation" in s for s in notes)
    options, notes = optimize(case(),0)
    assert options==[] and any("timeout" in s for s in notes)
    assert optimize(case(policy=Policy(solver=False)),2000) == ([],[])


def test_adjustable_divisor_is_not_folded_into_a_constant():
    ctx = case(policy=Policy(insert=False))
    ctx.operations[0].program = Program.model_validate({"op":"SET_WIDTH", "value":{
        "op":"DIVIDE","left":{"op":"BUILDING_WIDTH"},"right":{"op":"CONSTANT","value":0.5}}})
    ctx.params = [Param(index=0,name="divisor",path="value.right",min=0.25,max=1,value=0.5)]
    options, notes = optimize(ctx,2000)
    assert not options and any("divisor" in s for s in notes)

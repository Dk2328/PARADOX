"""Replay enumeration with the production interpreter, independent of ranking."""
from datetime import datetime, timezone
from math import cos, radians, sin

import pytest

from app.dsl import Program, interpret
from app.paradox.constraints import Constraint, evaluate
from app.paradox.engine import Report, Source, compile_plan, concrete, demo_rule, initial_inputs, template
from app.repair.context import base_context
from app.repair.generate import generate
from app.repair.models import Policy


def demo(kind="movement", *, factor=None, clearance=5, inputs=None, **settings):
    source = Source(demo=kind, factor=factor, clearance=clearance)
    rules = [demo_rule(source)]
    report = Report(mode="example",plan=compile_plan(source,rules,None,None),rules=rules)
    concrete(report,inputs or initial_inputs(source,rules))
    return base_context(report,Policy(solver=False,**settings))


def custom(kind, buildings, program=None, policy=None, **values):
    rule = Constraint(name="Test",id="cap",version=1,createdAt=datetime.now(timezone.utc),kind=kind,**values)
    plan = compile_plan(Source(),[rule],None,None)
    if program:
        from app.dna import analyze
        from app.paradox.engine import Block
        info = analyze(Program.model_validate(program))
        plan.blocks = [Block(**dict(info),name="Original function",constraints=[rule.id])]
    report = Report(mode="example",plan=plan,rules=[rule])
    concrete(report,buildings)
    return base_context(report,policy or Policy(solver=False))


def replay(ctx,option,inputs=None):
    rows = inputs or ctx.report.trace.original
    current = list(rows)
    for op in option.operations:
        targets = op.ids or ctx.report.targets
        current = [interpret(op.program,b).after if not targets or b.id in targets else b for b in current]
    for rule in ctx.report.rules:
        assert all(check.status=="satisfied" for check in evaluate(rule,rows,current))
    return current


def test_reorder_preserves_learned_bodies_generalizes_and_leaves_input_unchanged():
    ctx = demo()
    ctx.learned = [0,1]
    snapshot = ctx.model_dump_json()
    options = list(generate(ctx))
    assert options[0].strategy=="reorder" and options[0].operations==ctx.operations[::-1]
    assert not {"expression","parameter","constant"}.intersection(o.strategy for o in options)
    for x,width in [(10,20),(-17,9),(4.3,17.5),(105,29)]:
        b = template("A",x).model_copy(update={"width":width})
        repaired, = replay(ctx,options[0],[b])
        assert (repaired.x,repaired.width)==(x+2*width,2*width)
    assert options==list(generate(ctx))
    assert ctx.model_dump_json()==snapshot


def test_locked_order_and_declared_multiplier_are_never_bypassed():
    ctx = demo(lockOrder=True,parameters=False,insert=False)
    options = list(generate(ctx))
    assert options and all(o.strategy=="expression" and o.operations[1]==ctx.operations[1] for o in options)
    for x,width in [(2,11),(-20,28)]:
        repaired, = replay(ctx,options[0],[template("A",x).model_copy(update={"width":width})])
        assert repaired.x==x+width*2
    assert not list(generate(demo(locked=[0],insert=False,parameters=False)))
    assert not list(generate(demo("spacing",parameters=False,insert=False)))
    ctx = demo("spacing",insert=False)
    ctx.params[0].min = 1.4
    candidates = list(generate(ctx))
    assert candidates and all(1.4<=option.parameters["0.factor"]<=3 for option in candidates)


@pytest.mark.parametrize("width,gap,required,factor",[(20,30,5,1.5),(16,27,4,1.75),(22,32,6,1.5)])
def test_parameter_inversion_uses_the_trace_and_declared_domain(width,gap,required,factor):
    inputs = [template(key,x).model_copy(update={"width":width}) for key,x in (("A",0),("B",gap))]
    ctx = demo("spacing",factor=factor,clearance=required,inputs=inputs,protect=["x","z"],insert=False)
    option = next(generate(ctx))
    assert option.strategy=="parameter"
    assert option.parameters["0.factor"]==pytest.approx((gap-required)/width)
    assert [b.width for b in replay(ctx,option)]==[gap-required]*2
    assert ctx.params[0].value==factor


def test_multiple_geometrically_distinct_spacing_repairs_and_protections():
    ctx = demo("spacing")
    proposals = list(generate(ctx))
    moves = [o for o in proposals if o.strategy=="move"]
    assert [[b.x for b in replay(ctx,o)] for o in moves[:3]]==[[-5,30],[0,35],[-2.5,32.5]]
    symmetric = next(o for o in proposals if o.strategy=="resize")
    assert [(b.x,b.width) for b in replay(ctx,symmetric)]==[(0,25),(30,25)]
    combined = next(o for o in proposals if o.strategy=="combined")
    assert [(b.x,b.width) for b in replay(ctx,combined)]==[(-2.5,27.5),(30,27.5)]
    assert len(combined.operations)==len(ctx.operations)+2
    only_b = demo("spacing",movable=["B"],protect=["width","depth","height"])
    choices = list(generate(only_b))
    assert choices and all(o.strategy=="move" and o.operations[-1].ids==["B"] for o in choices)
    assert [b.x for b in replay(only_b,choices[0])]==[0,35]
    assert not list(generate(demo("spacing",move=False,resize=False)))
    assert not list(generate(demo("spacing",protect=["x","z","width","depth","height"])))
    assert all(o.strategy!="combined" for o in generate(demo("spacing",combined=False)))


def test_oblique_repairs_use_world_axes_and_real_oriented_clearance():
    angle = radians(37)
    inputs = [template(key,s*cos(angle)).model_copy(update={"rotation":37,"z":-s*sin(angle)})
              for key,s in (("A",0),("B",31))]
    ctx = demo("spacing",inputs=inputs,resize=False)
    candidate = next(generate(ctx))
    repaired = replay(ctx,candidate)
    assert repaired[0].x==pytest.approx(-4*cos(angle),abs=3e-6)
    assert repaired[0].z==pytest.approx(4*sin(angle),abs=3e-6)
    assert repaired[1].width==30
    assert (repaired[1].x,repaired[1].z)==(inputs[1].x,inputs[1].z)


def test_limited_height_has_numeric_and_branch_repairs_without_suppressing_safe_execution():
    program = {"op":"SET_HEIGHT","value":{"op":"MULTIPLY","left":{"op":"BUILDING_HEIGHT"},
                                           "right":{"op":"CONSTANT","value":2}}}
    ctx = custom("max",[template("A")],program,policy=Policy(insert=False),field="height",limit=60)
    options = list(generate(ctx))
    number = next(o for o in options if o.strategy=="constant")
    assert replay(ctx,number)[0].height==60
    guarded = next(o for o in options if o.strategy=="condition")
    assert replay(ctx,guarded)[0].height==60
    safe = template("B").model_copy(update={"height":25})
    assert replay(ctx,guarded,[safe])[0].height==50
    assert guarded.operations[0].program.root.otherwise==ctx.operations[0].program.root


def test_empty_program_can_insert_a_scoped_clamp_inside_the_dsl():
    rows = [template("A"),template("B").model_copy(update={"height":45}),
            template("C").model_copy(update={"category":"Residential","material":"Masonry"})]
    ctx = custom("max",rows,field="height",limit=30,scope={"category":"Commercial"})
    option = next(generate(ctx))
    assert option.strategy=="condition"
    assert [b.height for b in replay(ctx,option)]==[30,30,40]
    assert [b.height for b in rows]==[40,45,40]


def test_inserted_clamp_is_not_combined_as_an_original_body_edit():
    program = {"op":"SET_HEIGHT","value":{"op":"MULTIPLY","left":{"op":"BUILDING_HEIGHT"},
                                           "right":{"op":"CONSTANT","value":2}}}
    ctx = custom("max",[template("A")],program,field="height",limit=60)
    options = list(generate(ctx))
    clamps = [o for o in options if o.strategy=="condition"]
    assert {len(o.operations) for o in clamps}=={1,2}
    assert all(replay(ctx,o)[0].height==60 for o in clamps)


def test_scene_specific_district_and_restricted_zone_insertions():
    limits = {"minX":-20,"maxX":20,"minZ":-30,"maxZ":30}
    ctx = custom("district",[template("A",16)],box=limits)
    action = next(o for o in generate(ctx) if o.strategy=="move")
    assert replay(ctx,action)[0].x==10
    ctx = custom("restricted",[template("A",23)],box=limits)
    action = next(o for o in generate(ctx) if o.strategy=="move")
    assert replay(ctx,action)[0].x==30

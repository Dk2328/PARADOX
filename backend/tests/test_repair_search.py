"""Integrated repair search through the interpreter, constraint and evidence gates."""
from datetime import datetime, timezone

import pytest

from app.paradox.constraints import Constraint
from app.paradox.engine import (Report, Source, compile_plan, concrete, demo_rule,
                                initial_inputs, template, verdict)
from app.repair.context import base_context
from app.repair.generate import generate
from app.repair.models import Evidence, Policy
from app.repair.search import search, signature, validate
from app.repair.validation import end, replay, run, validate_program


def case(kind="movement", *, factor=None, **settings):
    source = Source(demo=kind,factor=factor)
    rules = [demo_rule(source)]
    report = Report(mode="example",plan=compile_plan(source,rules,None,None),rules=rules)
    concrete(report,initial_inputs(source,rules))
    return base_context(report,Policy(solver=False,**settings))


def passing(result):
    return [c for c in result.candidates if c.status=="validated"]


def test_an_unrelated_passing_building_cannot_certify_a_remapped_role():
    from app.repair.validation import enforce
    ctx=case()
    winner=passing(search(ctx))[0]
    result=replay(ctx,winner)
    # A category restriction can leave only a neighbour in scope after binding.
    result.outcomes[0].check.ids=["neighbour"]
    assert verdict(result)=="satisfied"
    with pytest.raises(ValueError,match="selected building"):
        enforce(ctx,winner,ctx.report.trace,result)


def test_interrupt_does_not_count_a_discarded_partial_candidate():
    progress=[]
    result=search(case(),stop=lambda: bool(progress),progress=progress.append)
    assert result.status=="cancelled" and progress[-1]==len(result.candidates)==0


def test_guided_search_generalizes_and_replays_without_mutation():
    ctx = case()
    raw = ctx.model_dump_json()
    progress = []
    result = search(ctx,progress=progress.append)
    assert result.status=="validated" and not result.truncated
    assert progress==list(range(1,len(result.candidates)+1))
    winner = passing(result)[0]
    assert winner.strategy=="reorder"
    assert winner.operations==ctx.operations[::-1]
    assert winner.testsPassed==ctx.policy.tests and winner.replayed
    assert winner.reportId==ctx.report.id and winner.requirements[0].version==1
    assert end(validate(ctx,winner))[0].x==50
    for x,width in ((-91,7),(25,18),(125,26)):
        b = template("A",x).model_copy(update={"width":width})
        trace = run(ctx,winner,[b])
        after, = end(trace)
        assert (after.x,after.width,verdict(trace))==(x+2*width,2*width,"satisfied")
    assert ctx.model_dump_json()==raw


def test_counterexamples_reject_original_only_and_wrong_property_expressions():
    ctx = case(lockOrder=True)
    result = search(ctx)
    assert result.counterexamples>0
    kinds = set()
    for candidate in result.candidates:
        if not candidate.counterexample or candidate.strategy not in ("move","expression"):
            continue
        kinds.add(candidate.strategy)
        assert candidate.status=="rejected" and candidate.replayed and candidate.rank is None
        assert candidate.cost is None and candidate.reason.startswith("Additional input")
        assert verdict(replay(ctx,candidate))=="satisfied"
        assert verdict(run(ctx,candidate,candidate.counterexample))=="confirmed"
        with pytest.raises(ValueError):
            validate(ctx,candidate)
    assert kinds=={"move","expression"}
    assert any(c.strategy=="expression" for c in passing(result))


def test_spatial_alternatives_and_parameter_cost_are_numerically_grounded():
    ctx = case("spacing")
    result = search(ctx)
    viable = passing(result)
    assert {"move","resize","parameter","combined"}<={c.strategy for c in viable}
    parameter = next(c for c in viable if c.parameters=={"0.factor":1.25})
    after = end(validate(ctx,parameter))
    assert [(b.x,b.width) for b in after]==[(0,25),(30,25)]
    assert parameter.breakdown==pytest.approx({
        "program":1,"geometry":2*(5/30+5/30),"complexity":0,
        "parameter":0.25/(3-0.1),"preference":0,
    })
    split = next(c for c in viable if c.strategy=="move" and len(c.operations)==3)
    assert [(b.x,b.width) for b in end(validate(ctx,split))]==[(-2.5,30),(32.5,30)]
    assert all(o.check.actual>=5 for o in validate(ctx,split).outcomes)


def test_locked_positions_dimensions_and_mobility_are_mandatory():
    keep_positions = case("spacing",protect=["x","z"])
    fixed = passing(search(keep_positions))
    assert any(c.parameters=={"0.factor":1.25} for c in fixed)
    for candidate in fixed:
        assert [(b.x,b.z) for b in end(validate(keep_positions,candidate))]==[(0,0),(30,0)]
    keep_widths = case("spacing",resize=False,movable=["B"])
    moves = passing(search(keep_widths))
    assert moves
    for candidate in moves:
        a,b = end(validate(keep_widths,candidate))
        assert a==end(keep_widths.report.trace)[0] and b.width==30
    impossible = case("spacing",move=False,resize=False)
    result = search(impossible)
    assert result.status=="no_repair" and not passing(result)
    # Replaying a previously valid proposal under stricter policies is checked again.
    with pytest.raises(ValueError):
        replay(impossible,moves[0])
    with pytest.raises(ValueError,match="Protected width"):
        replay(keep_widths,next(c for c in fixed if c.parameters=={"0.factor":1.25}))


def test_district_blocks_a_spacing_fix_that_crosses_the_boundary():
    ctx = case("spacing",resize=False)
    district = Constraint(name="Waterfront boundary",id="shore",version=4,kind="district",
        box={"minX":-50,"maxX":48,"minZ":-15,"maxZ":15},createdAt=datetime.now(timezone.utc))
    ctx.extra = [district]
    result = search(ctx)
    assert result.status=="validated"
    rejected = next(c for c in result.candidates if c.operations[-1].ids==["B"]
                    and end(run(ctx,c,ctx.report.trace.original))[1].x==35)
    assert rejected.status=="rejected" and district.name in rejected.reason
    trace = run(ctx,rejected,ctx.report.trace.original)
    assert next(o.check for o in trace.outcomes if o.ruleId==district.id and o.check.ids==["B"]).magnitude==2
    assert next(o.check for o in trace.outcomes if o.ruleId==ctx.report.rules[0].id).actual==5
    for candidate in passing(result):
        assert any(r.id==district.id and r.version==4 for r in candidate.requirements)
        assert all(o.check.status=="satisfied" for o in validate(ctx,candidate).outcomes)


@pytest.mark.parametrize("kind",["manual","clarification"])
def test_protected_evidence_rejects_an_otherwise_valid_order_swap(kind):
    ctx = case(insert=False,parameters=False,expressions=False)
    before = template("Demo",3).model_copy(update={"width":12})
    after = before.model_copy(update={"x":15,"width":24})
    ctx.evidence = [Evidence(id="evidence",kind=kind,before=before,after=after)]
    result = search(ctx)
    assert result.evidenceCount==1 and result.status=="no_repair"
    rejected, = result.candidates
    assert rejected.strategy=="reorder" and rejected.status=="rejected"
    assert f"Protected {kind} evidence" in rejected.reason
    # Protect just the original MOVE operation, whose body remains unmodified.
    ctx.evidence = [Evidence(id="local",kind=kind,before=before,
                             after=before.model_copy(update={"x":15}),indices=[0])]
    selected, = passing(search(ctx))
    assert selected.strategy=="reorder" and selected.evidencePassed==1


def test_learned_and_locked_operations_rechecked_by_validation():
    ctx = case()
    proposals = list(generate(ctx))
    changed = next(o for o in proposals if o.strategy=="expression")
    ordered = next(o for o in proposals if o.strategy=="reorder")
    ctx.learned = [0]
    with pytest.raises(ValueError,match="Learned operation"):
        validate_program(ctx,changed)
    assert passing(search(ctx))[0].strategy=="reorder"
    ctx.policy.locked = [0]
    with pytest.raises(ValueError,match="locked"):
        validate_program(ctx,ordered)
    assert all(c.operations[0]==ctx.operations[0] for c in passing(search(ctx)))


def test_ranking_is_deterministic_minimal_and_respects_preferences():
    ctx = case()
    first = passing(search(ctx))
    again = passing(search(ctx))
    assert len(first)>1
    assert [c.rank for c in first]==list(range(1,len(first)+1))
    assert [c.cost for c in first]==sorted(c.cost for c in first)
    assert [(signature(c),c.cost) for c in first]==[(signature(c),c.cost) for c in again]
    assert first[0].cost==2 and first[0].strategy=="reorder"
    assert all(c.cost==round(sum(c.breakdown.values()),8) for c in first)
    ctx.policy.prefer = ["x"]
    ctx.policy.weights.preference = 50
    preferred = passing(search(ctx))
    assert preferred[0].strategy=="parameter"
    assert end(validate(ctx,preferred[0]))[0].x==30
    assert next(c for c in preferred if c.strategy=="reorder").breakdown["preference"]==50


def test_cancellation_and_exhaustion_do_not_promote_an_unvalidated_option(monkeypatch):
    ctx = case(lockOrder=True,candidates=1)
    partial = search(ctx)
    assert partial.status=="inconclusive" and partial.truncated
    assert not passing(partial)
    cancelled = search(ctx,stop=lambda:True)
    assert cancelled.status=="cancelled" and not cancelled.candidates
    times = iter((100,101,102))
    monkeypatch.setattr("app.repair.search.perf_counter",lambda:next(times))
    ctx.policy.timeoutMs = 1
    expired = search(ctx)
    assert expired.status=="inconclusive" and expired.truncated and not expired.candidates
    assert any("time budget" in note for note in expired.notes)

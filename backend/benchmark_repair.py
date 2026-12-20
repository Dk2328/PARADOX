"""Paired repair search benchmark. Run python benchmark_repair.py --details.

All contexts originate from replay-confirmed violations. Input creation and
the independent audit of returned programs are excluded from search timing.
"""
from argparse import ArgumentParser
from collections import Counter
import json
from random import Random
from statistics import mean, median

from app.dna import analyze
from app.dsl import ExecutionError, Program, interpret
from app.intelligence.enumeration import READ, offset
from app.paradox.constraints import Constraint
from app.paradox.engine import (
    Block, Report, Source, compile_plan, concrete, demo_rule, initial_inputs, template,
)
from app.repair.context import base_context
from app.repair.models import Evidence, Policy
from app.repair.search import search, validate
from app.repair.validation import equal


METHODS = ("random", "bounded", "guided")
SEED = 8047
BUDGET = dict(candidates=12, tests=6, timeoutMs=6000, solverMs=700)


def requirement(kind, **kwargs):
    return Constraint(name=kind, id=kind, version=1, createdAt="2026-12-19T00:00:00Z",
                      kind=kind, **kwargs)


def example(demo, *, factor=None, clearance=5, rows=None, **policy):
    source = Source(demo=demo, factor=factor, clearance=clearance)
    rules = [demo_rule(source)]
    report = Report(mode="example", plan=compile_plan(source,rules,None,None), rules=rules)
    concrete(report, rows or initial_inputs(source,rules))
    return base_context(report, Policy(**BUDGET, **policy))


def height_limit(start, rise, ceiling):
    rule = requirement("max",field="height",limit=ceiling)
    plan = compile_plan(Source(),[rule],None,None)
    info = analyze(Program.model_validate({"op":"SET_HEIGHT","value":offset(READ["height"],rise)}))
    plan.blocks = [Block(**dict(info), name="Increase height", constraints=[rule.id])]
    report = Report(mode="example", plan=plan, rules=[rule])
    concrete(report, [template("tower").model_copy(update={"height":start})])
    return base_context(report, Policy(**BUDGET))


def protect(ctx, factor, *, kind="manual", move=False):
    before = template("evidence", -12).model_copy(update={"width":16})
    after = before.model_copy(update={"width":16*factor, "x":-12 + (16*factor if move else 0)})
    ctx.evidence.append(Evidence(id="protected", before=before, after=after, kind=kind))
    return ctx


def manual():
    yield "Order with evidence", protect(example("movement"), 2, move=True)
    yield "Fixed order", example("movement", lockOrder=True, resize=False)
    factor_only = dict(move=False, insert=False, expressions=False, conditions=False)
    yield "Parameter with evidence", protect(example("spacing", **factor_only), 1.25)
    yield "Only B may move", example("spacing", resize=False, movable=["B"], protect=["z"])
    yield "Locked placement and size", example("spacing", move=False, resize=False)
    district = example("spacing", resize=False, protect=["z"])
    district.extra = [requirement("district", box=dict(minX=-18,maxX=49,minZ=-20,maxZ=20))]
    yield "District and clearance", district
    yield "Protected expansion", protect(example("spacing", **factor_only),1.5,kind="clarification")
    rotated = [template(key,x).model_copy(update={"rotation":37}) for key,x in (("A",0),("B",31))]
    yield "Rotated footprints", example("spacing",rows=rotated,resize=False)
    yield "Affine height cap", height_limit(60,20,70)
    widths = example("movement")
    widths.extra = [requirement("originalWidth")]
    yield "Original and final widths", widths


def generated(seed):
    rng = Random(seed)
    for i in range(4):
        w = rng.randrange(10,25)
        factor = rng.choice([1.25,1.5,1.75,2])
        b = template("A",rng.randint(-65,65)).model_copy(update={"width":w})
        ctx = example("movement",factor=factor,rows=[b],lockOrder=bool(i%2),resize=False)
        if i<2:
            protect(ctx,factor,kind="clarification",move=True)
        yield f"Order variant {i+1}", ctx
    for i in range(3):
        w = rng.randrange(14,25)
        factor = rng.choice([1.25,1.5,1.75])
        clearance = rng.randint(3,7)
        gap = int(factor*w) + rng.randrange(clearance)
        x = rng.randint(-65,65)
        rows = [template(key,pos).model_copy(update={"width":w}) for key,pos in (("A",x),("B",x+gap))]
        yield f"Spacing variant {i+1}", example("spacing", factor=factor, clearance=clearance,
                                               rows=rows, resize=i!=1, move=i!=2)
    for i in range(3):
        h, rise = rng.randint(30,70), rng.randint(10,32)
        yield f"Height variant {i+1}", height_limit(h,rise,h+rng.randint(1,rise-1))


def tasks(seed=SEED):
    index = 0
    for family, cases in (("manual",manual()), ("generated",generated(seed))):
        for name, ctx in cases:
            ctx.policy.seed = seed + index
            index += 1
            yield family, name, ctx


def preserved(candidate, item):
    """Audit every proposal, including proposals rejected before the evidence gate."""
    state = item.before
    try:
        for op in candidate.operations:
            if item.indices and op.origin not in item.indices:
                continue
            if op.ids is None or state.id in op.ids:
                state = interpret(op.program,state).after
    except ExecutionError:
        return False
    return all(equal(state,item.after,k) for k in type(state).model_fields)


def trial(name, ctx, mode):
    result = search(ctx.model_copy(deep=True), mode=mode)
    winner = next((c for c in result.candidates if c.rank==1),None)
    counts = Counter()
    for candidate in result.candidates:
        accepted = candidate.status=="validated"
        for item in ctx.evidence:
            kept = preserved(candidate,item)
            counts["attemptedEvidenceChecks"] += 1
            counts["attemptedEvidenceViolations"] += int(not kept)
            if accepted:
                counts[item.kind+"Checks"] += 1
                counts[item.kind+"Preserved"] += int(kept)
        if accepted:
            counts["validated"] += 1
            validate(ctx,candidate)
            if not candidate.replayed or candidate.testsPassed!=ctx.policy.tests:
                raise RuntimeError(f"Incomplete validation in {name}, {mode}.")
            counts["replayed"] += 1
    if (result.status=="validated") != bool(winner):
        raise RuntimeError(f"Missing or inconsistent winner in {name}, {mode}.")
    return dict(task=name, mode=mode, seed=ctx.policy.seed, status=result.status,
                candidates=len(result.candidates), firstMs=result.firstMs, elapsedMs=result.elapsedMs,
                cost=winner.cost if winner else None, strategy=winner.strategy if winner else None,
                method=winner.method if winner else None, counterexamples=result.counterexamples,
                solverTimeout=result.solverTimeout, truncated=result.truncated,
                solverNotes=[n for n in result.notes if n.startswith("Z3")], **counts)


def stats(values):
    return dict(mean=round(mean(values),5),median=round(median(values),5)) if values else None


def summary(rows, shared):
    wins = [r for r in rows if r["status"]=="validated"]
    totals = {k:sum(r.get(k,0) for r in rows) for k in (
        "candidates","validated","replayed","counterexamples","solverTimeout","truncated",
        "attemptedEvidenceChecks","attemptedEvidenceViolations","manualChecks","manualPreserved",
        "clarificationChecks","clarificationPreserved")}
    return dict(tasks=len(rows), successes=len(wins), successRate=len(wins)/len(rows),
                unresolved=[r["task"] for r in rows if r["status"]!="validated"],
                statuses=dict(Counter(r["status"] for r in rows)),
                timeToFirstMs=stats([r["firstMs"] for r in wins]),
                elapsedMs=stats([r["elapsedMs"] for r in rows]),
                totalMs=round(sum(r["elapsedMs"] for r in rows),5),
                meanCandidates=totals["candidates"]/len(rows),
                cost=stats([r["cost"] for r in wins]),
                sharedCost=stats([r["cost"] for r in rows if r["task"] in shared]),
                winsByFamily=dict(Counter(r["family"] for r in wins)),
                winningMethods=dict(Counter(r["method"] for r in wins)),
                solverTimeoutRate=totals["solverTimeout"]/len(rows) if rows[0]["mode"]=="guided" else None,
                **totals)


def run(details=False):
    rows = []
    families = Counter()
    for i,(family,name,ctx) in enumerate(tasks()):
        families[family] += 1
        # Rotate which method runs first. Each sees an isolated identical context.
        k = i % len(METHODS)
        for mode in METHODS[k:]+METHODS[:k]:
            rows.append(dict(family=family,**trial(name,ctx,mode)))
    successes = Counter(r["task"] for r in rows if r["status"]=="validated")
    shared = {task for task,n in successes.items() if n==len(METHODS)}
    out = dict(seed=SEED, budget=BUDGET, families=dict(families), sharedWins=len(shared),
               methods={m:summary([r for r in rows if r["mode"]==m],shared) for m in METHODS})
    if details:
        out["trials"] = rows
    return out


if __name__=="__main__":
    parser = ArgumentParser()
    parser.add_argument("--details",action="store_true")
    print(json.dumps(run(**vars(parser.parse_args())),indent=2))

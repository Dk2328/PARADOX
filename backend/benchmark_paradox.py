"""Paired Phase 7 benchmark. Run python benchmark_paradox.py --details.

The oracle uses direct interpreter execution outside timed searches. It stops
at the first witness or exhausts the small finite domain for safe controls.
No generated oracle input is handed to any search method.
"""
from argparse import ArgumentParser
from collections import Counter
from itertools import product
import json
from statistics import median
from time import perf_counter_ns

from app.dna import analyze
from app.dsl import ExecutionError, Program
from app.intelligence.enumeration import READ, binary, constant, offset
from app.models import Building, MATERIALS
from app.paradox.constraints import Constraint
from app.paradox.domain import Domain, LIMITS
from app.paradox.engine import (
    Block, Budget, Plan, Report, Source, compile_plan, execute, initial_inputs, verdict,
)
from app.paradox.search import search


METHODS = ("random", "boundary", "z3")
SEED = 4050
CANDIDATES = 24
UNSUPPORTED = {"rotated footprint", "decimal scale"}


def domain(**ranges):
    defaults = dict(x=(10,10), z=(0,0), width=(20,20), depth=(20,20), height=(40,40),
                    categories=["Commercial"])
    return Domain(**{**defaults, **ranges})


def task(name, d, kind, source=None, **options):
    rule = Constraint(id="rule", version=1, name=name, createdAt="2026-12-17T00:00:00Z",
                      kind=kind, **options)
    if isinstance(source, dict):
        info = analyze(Program.model_validate(source))
        block = Block(**dict(info), name=name, constraints=[rule.id])
        plan = Plan(name=name, source=Source(), blocks=[block], dependencies=[], versions=[])
    else:
        plan = compile_plan(source or Source(), [rule], None, None)
    return Report(mode="search", plan=plan, rules=[rule], domain=d,
                  templates=initial_inputs(plan.source, [rule]))


def tasks():
    movement = Source(demo="movement")
    reverse = Source(demo="movement", reverse=True)
    expand = Source(demo="spacing")
    widths = domain(width=(6,30), x=(-15,15))
    yield task("move then double", widths, "finalWidth", movement)
    yield task("double then move", widths, "finalWidth", reverse)
    yield task("original width", widths, "originalWidth", reverse)
    yield task("intermediate displacement", widths, "finalWidth", reverse, timing="each")
    yield task("exact ceiling", widths, "max", movement, field="width", limit=60)
    yield task("single width endpoint", widths, "max", movement, field="width", limit=59)
    yield task("invalid tail", domain(width=(27,60)), "max", movement, field="width", limit=59)
    yield task("spacing", domain(x=(-60,60)), "spacing", expand, limit=5)
    yield task("overlap", domain(x=(-50,50), z=(-40,40)), "noOverlap", expand)
    yield task("depth floor", domain(depth=(10,60)), "min",
               {"op":"SET_DEPTH","value":offset(READ["depth"], -3)}, field="depth", limit=8)
    taller = {"op":"SET_HEIGHT", "value":offset(READ["height"], 8)}
    rare = {"op":"IF", "condition":binary("EQUAL_TO", READ["height"], constant(47)), "then":taller}
    yield task("interior category", domain(height=(10,90), categories=["Commercial","Residential"]),
               "unchanged", rare, field="height", scope={"category":"Residential"})
    scale = {"op":"SCALE","value":constant(1.25)}
    yield task("height formula", domain(height=(10,90)), "heightFormula", scale,
               expr=binary("MULTIPLY", READ["height"], constant(1.25)))
    yield task("preserved category", domain(height=(10,90)), "preserveCategory", taller)
    box = dict(minX=-60,maxX=60,minZ=-60,maxZ=60)
    yield task("district edge", domain(x=(-50,50)), "district", scale, box=box)
    yield task("restricted interior", domain(x=(-160,160), width=(6,6)), "restricted",
               box=dict(minX=77, maxX=78, minZ=-5, maxZ=5))
    yield task("rotated footprint", domain(x=(-50,50), rotation=(0,45)), "district", box=box)
    yield task("decimal scale", domain(height=(10,90)), "max",
               {"op":"SCALE","value":constant(1.1)}, field="height", limit=98)
    yield task("position control", domain(x=(-60,60)), "position", taller, box=box)
    yield task("rotation bound", domain(rotation=(-90,90)), "max",
               {"op":"ROTATE","value":constant(10)},field="rotation", limit=99)
    trigger = binary("AND", binary("EQUAL_TO", READ["x"], constant(3)),
                     binary("EQUAL_TO", READ["z"], constant(-5)))
    yield task("interior conjunction", domain(x=(-15,15),z=(-15,15)), "unchanged",
               {"op":"IF","condition":trigger,"then":taller}, field="height")


def oracle(report):
    """Return a concrete failing input, or None only after complete enumeration."""
    d = report.domain
    ranges = [range(lo, hi + 1) for lo, hi in (getattr(d, k) for k in LIMITS)]
    inputs = list(product(*ranges, d.categories))
    valid = 0
    for group in product(inputs, repeat=len(report.templates)):
        buildings = []
        for base, (*values, category) in zip(report.templates, group, strict=True):
            buildings.append(Building.model_validate({
                **base.model_dump(), **dict(zip(LIMITS, values, strict=True)),
                "category":category, "material":MATERIALS[category]}))
        try:
            trace = execute(report.plan, report.rules, buildings, None, report.budget.maxPairs)
        except ExecutionError:
            continue
        status = verdict(trace)
        if status == "confirmed":
            return buildings
        if status == "satisfied":
            valid += 1
        elif status != "not_applicable":
            raise RuntimeError(f"Invalid oracle result: {status}")
    if not valid:
        raise RuntimeError("No applicable executable input for " + report.rules[0].name)
    return None


def trial(report, method, index, failing):
    job = report.model_copy(deep=True)
    job.requested = method
    job.budget = Budget(candidates=CANDIDATES, seed=SEED+index)
    start = perf_counter_ns()
    result = search(job)
    elapsed = (perf_counter_ns() - start) / 1_000_000
    name = report.rules[0].name
    confirmed = result.status == "confirmed"
    replay = False
    if confirmed:
        trace = execute(report.plan, report.rules, result.trace.original, None, job.budget.maxPairs)
        replay = result.replayed and trace == result.trace and verdict(trace) == "confirmed"
    if (confirmed and not failing) or (result.status == "verified" and failing):
        raise RuntimeError(f"{name}: {method} contradicted the concrete oracle")
    return dict(task=name, failing=failing, supported=name not in UNSUPPORTED,
                requested=method, method=result.method, status=result.status,
                tested=result.tested, valid=result.valid, timeout=result.solverTimeout,
                replay=replay, elapsedMs=round(elapsed,4), reason=result.reason)


def summarize(rows):
    failing = sum(r["failing"] for r in rows)
    confirmed = sum(r["status"] == "confirmed" for r in rows)
    verified = sum(r["status"] == "verified" for r in rows)
    times = [r["elapsedMs"] for r in rows]
    timeouts = sum(r["timeout"] for r in rows)
    return dict(tasks=len(rows), failing=failing, confirmed=confirmed, verified=verified,
                nativeConfirmed=sum(r["method"] == r["requested"] and r["status"] == "confirmed"
                                    for r in rows),
                discoveryRate=round(confirmed/failing,4) if failing else None,
                unresolved=len(rows)-confirmed-verified, statusCounts=dict(Counter(r["status"] for r in rows)),
                fallback=sum(r["method"] != r["requested"] for r in rows),
                replaysPassed=sum(r["replay"] for r in rows), solverTimeouts=timeouts,
                solverTimeoutRate=round(timeouts/len(rows),4) if rows[0]["requested"]=="z3" else None,
                tested=sum(r["tested"] for r in rows), valid=sum(r["valid"] for r in rows),
                medianMs=round(median(times),4), totalMs=round(sum(times),4))


def run(details=False):
    rows = []
    for index, report in enumerate(tasks()):
        failing = oracle(report) is not None
        for method in METHODS:
            rows.append(trial(report, method, index, failing))
    results = dict(seed=SEED, candidates=CANDIDATES, unsupported=sorted(UNSUPPORTED),
                   timeoutMs=Budget().timeoutMs, solverMs=Budget().solverMs,
                   allTasks={}, commonDomain={})
    for method in METHODS:
        trials = [r for r in rows if r["requested"] == method]
        results["allTasks"][method] = summarize(trials)
        results["commonDomain"][method] = summarize([r for r in trials if r["supported"]])
    if details:
        results["rows"] = rows
    return results


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--details", action="store_true")
    print(json.dumps(run(**vars(parser.parse_args())), indent=2))

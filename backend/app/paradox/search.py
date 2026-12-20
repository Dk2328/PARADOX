"""Bounded input campaigns. Only the interpreter can confirm a counterexample."""
from itertools import product
from math import floor, ceil
from random import Random
from time import perf_counter

from ..dsl import ExecutionError
from ..models import Building, MATERIALS
from .constraints import PairLimit
from .domain import LIMITS
from .engine import Report, execute, verdict
from .symbolic import solve


def candidates(report):
    if len(report.templates) not in (1,2):
        raise ValueError("Generate one or two hypothetical buildings at a time.")
    domain = report.domain
    random = Random(report.budget.seed)
    edges = {}
    for key in LIMITS:
        lo, hi = getattr(domain,key)
        values = [lo,hi,(lo+hi)//2,0,lo+1,hi-1]
        for rule in report.rules:
            if rule.field==key and rule.limit is not None:
                values += [floor(rule.limit)-1,floor(rule.limit),ceil(rule.limit),ceil(rule.limit)+1]
            if rule.box and key in ("x","z"):
                for end in ("min","max"):
                    v = getattr(rule.box,end+key.upper())
                    values += [floor(v)-1,floor(v),ceil(v),ceil(v)+1]
        edges[key] = list(dict.fromkeys(v for v in values if lo<=v<=hi))
    groups = list(product(domain.categories, repeat=len(report.templates)))
    gaps = [0, -1, 1]
    for c in report.rules:
        if c.kind=="spacing":
            gaps.extend((ceil(c.limit)-1, ceil(c.limit), ceil(c.limit)+1))
    for i in range(report.budget.candidates):
        guided = report.method=="boundary" and i%4!=3
        turn = i-i//4
        group = groups[turn%len(groups)] if guided else random.choice(groups)
        rows = []
        for j,base in enumerate(report.templates):
            values = base.model_dump()
            for key in LIMITS:
                opts = edges[key]
                if guided:
                    # Sweep each field separately after the diagonal endpoints.
                    index = turn if turn<3 else turn + (list(LIMITS).index(key)+j)*(turn//3)
                    values[key] = opts[index%len(opts)]
                else:
                    values[key] = random.randint(*getattr(domain,key))
            values.update(category=group[j],material=MATERIALS[group[j]])
            if guided and j and turn%5!=4:
                axis, other, size = ("x","z","width") if (turn//len(gaps))%2==0 else ("z","x","depth")
                lo, hi = getattr(domain,axis)
                span = (getattr(rows[0],size)+values[size])/2
                offset = round(span)+gaps[turn%len(gaps)]
                origin = getattr(rows[0],axis)
                values[axis] = max(lo,min(hi,origin+offset if origin+offset<=hi else origin-offset))
                values[other] = getattr(rows[0],other)
            rows.append(Building.model_validate(values))
        yield rows


def validate(report, proposed):
    if len(proposed)!=len(report.templates):
        raise ValueError("Unexpected witness size.")
    rows = []
    for template,b in zip(report.templates,proposed,strict=True):
        b = Building.model_validate(b.model_dump())
        if (b.id,b.name,b.color)!=(template.id,template.name,template.color) or b.category not in report.domain.categories:
            raise ValueError("Unexpected witness identity or category.")
        for key in LIMITS:
            lo,hi = getattr(report.domain,key)
            v = getattr(b,key)
            if not (v.is_integer() and lo<=v<=hi):
                raise ValueError("Witness outside the input lattice.")
        rows.append(b)
    return rows


def search(report:Report,stop=lambda:False,progress=lambda n:None) -> Report:
    start = perf_counter()
    deadline = start+report.budget.timeoutMs/1000
    report.method = report.requested
    prefix = ""

    def interrupted():
        return stop() or perf_counter()>=deadline

    def finish(status,message):
        report.status, report.reason = status, prefix+message
        report.elapsedMs = (perf_counter()-start)*1000
        return report

    def run(rows):
        return execute(report.plan,report.rules,validate(report,rows),None,report.budget.maxPairs,interrupted)

    try:
        if interrupted():
            raise InterruptedError
        if report.method=="z3":
            result = solve([b.program for b in report.plan.blocks],report.rules,report.domain,
                           report.templates,min(report.budget.solverMs, int((deadline-perf_counter())*1000)))
            report.solverTimeout = result.status=="unknown" and "timeout" in result.reason.lower()
            if interrupted():
                raise InterruptedError
            if result.status=="unsat":
                return finish("verified",result.reason)
            if result.status in ("unknown","empty"):
                return finish("inconclusive",result.reason)
            if result.status=="unsupported":
                prefix = f"Z3 unsupported. {result.reason} Used boundary-guided search. "
                report.method = "boundary"
                inputs = candidates(report)
            else:
                inputs = [result.buildings]
        else:
            inputs = candidates(report)
        applicable = set()
        invalid = False
        for rows in inputs:
            if interrupted():
                raise InterruptedError
            report.tested += 1
            progress(report.tested)
            try:
                trace = run(rows)
            except PairLimit:
                raise
            except (ExecutionError, ValueError):
                if report.method=="z3":
                    return finish("inconclusive","Z3 witness failed independent input or execution validation.")
                continue
            report.valid += 1
            status = verdict(trace)
            if status=="confirmed":
                replay = run(rows)
                if interrupted():
                    raise InterruptedError
                if replay!=trace:
                    return finish("inconclusive","Witness replay mismatch. No violation confirmed.")
                report.trace,report.replayed = replay,True
                return finish("confirmed","Independent interpreter replay reproduced the trace and violation.")
            if report.method=="z3":
                return finish("inconclusive","Z3 witness did not violate the requirement on interpreter replay.")
            if status=="unsupported":
                return finish(status,"A requirement cannot be evaluated on these inputs.")
            invalid |= status=="invalid"
            applicable.update(o.ruleId for o in trace.outcomes if o.check.status=="satisfied")
        if interrupted():
            raise InterruptedError
        if invalid or not all(c.id in applicable for c in report.rules):
            return finish("inconclusive","Budget reached without valid, applicable evaluations for all requirements.")
        return finish("not_found","Sample campaign completed without a violation. This does not prove correctness.")
    except InterruptedError:
        if stop():
            return finish("cancelled","Search cancelled.")
        return finish("inconclusive","Time budget exhausted.")
    except PairLimit as e:
        return finish("inconclusive",str(e))

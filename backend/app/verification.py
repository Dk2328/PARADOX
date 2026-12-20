"""Verification over explicit integer boxes. No invalid executions are filtered out."""
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from random import Random
from time import perf_counter
from typing import Literal

import z3
from pydantic import Field, StrictInt

from .dsl import ExecutionError
from .models import Building, Identifier, MATERIALS, Record
from .paradox.constraints import Constraint, PairLimit
from .paradox.domain import Domain, LIMITS
from .paradox.engine import (Plan, Source, Ref, Report, Trace, compile_plan, demo_rule,
                             execute, initial_inputs, verdict)
from .paradox.symbolic import Query, Unsupported
from .repair.context import dependencies, manuals
from .repair.models import Candidate, Context, Evidence, Operation, Policy, uid
from .repair.storage import current
from .repair.validation import end, equal, evidence, plan_for, validate_program
from .store import Conflict


class Request(Record):
    source: Source | None = None
    runId: Identifier | None = None
    candidateId: Identifier | None = None
    rules: list[Ref] = Field(default_factory=list,max_length=24)
    demonstrationIds: list[Identifier] = Field(default_factory=list,max_length=64)
    domains: list[Domain] = Field(default_factory=list,max_length=2)
    method: Literal["formal","bounded"] = "formal"
    timeoutMs: StrictInt = Field(default=3000,ge=1,le=5000)
    samples: StrictInt = Field(default=64,ge=1,le=256)
    seed: StrictInt = Field(default=4050,ge=0,le=2147483647)


class Certificate(Record):
    id: Identifier = Field(default_factory=uid)
    timestamp: datetime = Field(default_factory=lambda:datetime.now(timezone.utc))
    request: Request
    plan: Plan
    rules: list[Constraint]
    roles: list[Building]
    targets: list[str] | None
    operations: list[Operation]
    baseline: list[Operation]
    policy: Policy | None
    evidence: list[Evidence]
    evidencePassed: int = 0
    ruleHeads: dict[str,int]
    status: Literal["verified","passed","counterexample","violated","inconclusive","unsupported"]="inconclusive"
    solver: str = "not run"
    solverVersion: str = z3.get_version_string()
    reason: str = ""
    semantics: str = ("Inclusive integer input bounds per role. Fixed IDs, names and colors. "
        "Categories determine material. All executions must be defined. Each means after each expanded block. "
        "Exact symbolic intermediates use at most six binary fractional places. "
        "Formal footprints are axis aligned at zero rotation. Numerical checks use interpreter rounding "
        "and rotated footprints. Absolute tolerance 1e-6. Evidence is replayed separately.")
    supported: list[str] = []
    unsupported: list[str] = []
    tested: int = 0
    passed: int = 0
    trace: Trace | None = None
    counterexample: list[Building] | None = None
    replayed: bool = False
    elapsedMs: float = 0
    stale: bool = False

    def fingerprint(self):
        return sha256(self.request.model_dump_json(include={"source","runId","candidateId"}).encode()).hexdigest()


@dataclass
class Task:
    ctx: Context
    candidate: Candidate | None
    cert: Certificate

    def symmetric_pair(self):
        if self.candidate and self.ctx.policy.symmetric and any(o.origin is None for o in self.cert.operations):
            ids=self.ctx.report.trace.outcomes[self.ctx.index].check.ids
            if len(ids)==2:
                return [i for i,b in enumerate(self.cert.roles) if b.id in ids]
        return []

    def locks(self,i):
        if not self.candidate:
            return set()
        p=self.ctx.policy
        keys=set(p.protect)
        if not p.move or (p.movable is not None and self.cert.roles[i].id not in p.movable):
            keys.update(("x","z"))
        if not p.resize:
            keys.update(("height","depth","width"))
        return keys-{"name","material","category"}  # no DSL instruction writes these


def prepare(req,store,library,archive,repairs):
    cand=None
    if req.runId or req.candidateId:
        if req.source or not req.runId or not req.candidateId or req.rules or req.demonstrationIds:
            raise ValueError("A repair retains its run, candidate, mandatory requirements and evidence.")
        ctx,run=repairs.get(req.runId)
        cand=next((c for c in run.candidates if c.id==req.candidateId and c.status=="validated"),None)
        if not cand:
            raise ValueError("Choose a validated repair from this run.")
        with repairs.connection() as db:
            current(db,ctx)
        validate_program(ctx,cand)
        roles=ctx.report.trace.original
        plan=plan_for(ctx,cand,ctx.report.rules+ctx.extra)
        plan.dependencies=[]  # the source dependencies no longer describe the edited order
        plan.name+=" · repair #"+str(cand.rank)
        ops=cand.operations
    else:
        src=req.source
        if not src or not (src.calls or src.ruleId or src.programId or src.demo):
            raise ValueError("Choose a saved rule, function, composition or example.")
        rules=[archive.rule(r.id,r.version) for r in req.rules]
        if len({r.id for r in rules})!=len(rules) or any(not r.enabled for r in rules):
            raise ValueError("Choose distinct enabled requirements.")
        if src.demo:
            rules.insert(0,demo_rule(src))
        if not rules:
            raise ValueError("At least one mandatory requirement is required.")
        roles=initial_inputs(src,rules)
        plan=compile_plan(src,rules,library,store)
        report=Report(mode="example",plan=plan,rules=rules)
        ctx=dependencies(Context(report=report,policy=Policy(demonstrationIds=req.demonstrationIds)),
                         library,archive,store,all_enabled=False)
        ops=ctx.operations
    acts=manuals(store.load())
    for e in ctx.evidence:
        a=acts.get(e.id)
        if e.kind=="manual" and (not a or (a.before,a.after)!=(e.before,e.after)):
            raise Conflict("A protected demonstration is missing or has changed.")
    if len(roles)<=2:
        if not req.domains:
            req.domains=([Domain(width=(6,20),x=(x,x),z=(0,0)) for x in (0,30)]
                         if len(roles)==2 else [Domain()])
        if len(req.domains)!=len(roles):
            raise ValueError(f"Supply one domain per role ({len(roles)} required).")
    elif req.domains:
        raise ValueError("City-sized inputs support only the frozen snapshot.")
    cert=Certificate(request=req,plan=plan,rules=ctx.report.rules+ctx.extra,roles=roles,
        targets=ctx.report.targets,operations=ops,baseline=ctx.operations if cand else [],
        policy=ctx.policy if cand else None,evidence=ctx.evidence,ruleHeads=ctx.ruleHeads)
    return Task(ctx,cand,cert)


class TotalQuery(Query):
    def __init__(self,task):
        self.task=task
        cert=task.cert
        domains=cert.request.domains
        if len(cert.roles)>2:
            raise Unsupported("Symbolic verification supports one or two roles. Try a snapshot test.")
        merged=Domain(**{k:(min(getattr(d,k)[0] for d in domains),max(getattr(d,k)[1] for d in domains))
                         for k in LIMITS})
        super().__init__(merged,cert.roles,cert.request.timeoutMs)
        for d,s in zip(domains,self.initial,strict=True):
            for k in LIMITS:
                lo,hi=getattr(d,k)
                self.solver.add(s[k].term>=lo,s[k].term<=hi)
            self.solver.add(z3.Or(*(self.category(s,k) for k in d.categories)))

    def program(self,ops,checks,rules=()):
        states=self.initial
        cert=self.task.cert
        for i,op in enumerate(ops,1):
            ids=op.ids if op.ids is not None else cert.targets
            states=[self.execute(op.program.root,b,self.true,checks) if ids is None or role.id in ids else b
                    for role,b in zip(cert.roles,states,strict=True)]
            for c in rules:
                if c.timing=="each" or i==len(ops):
                    self.require(c,states)
        return states

    def decide(self):
        cert=self.task.cert
        checks=[]
        after=self.program(cert.operations,checks,cert.rules)
        pair=self.task.symmetric_pair()
        if pair or any(self.task.locks(i) for i in range(len(after))):
            base=self.program(cert.baseline,checks)
            for i,s in enumerate(after):
                self.goals.extend(s[k].term!=base[i][k].term for k in self.task.locks(i))
            if pair:
                for k in ("height","width","depth"):
                    a,b=[after[i][k].term-base[i][k].term for i in pair]
                    self.goals.append(a!=b)
        # Execution errors are themselves counterexamples, never assumptions.
        bad=z3.Or(self.false,*self.goals,*self.invalid,*(z3.Not(c) for c in checks))
        if self.check(bad)==z3.sat:
            cert.solver="sat"
            return self.witness()
        cert.solver="unsat"
        for s in set(self.scopes):
            if self.check(s)==z3.unsat:
                cert.reason="A mandatory requirement has empty scope. Choose matching roles or categories."
                return None
        cert.status="verified"
        cert.reason="Z3 excluded execution failures and requirement violations throughout the declared domain."
        return None


def concrete(task,rows):
    c=task.cert
    trace=None
    try:
        trace=execute(c.plan,c.rules,rows,c.targets,30000,scopes=[op.ids for op in c.operations])
        if verdict(trace) in ("confirmed","invalid"):
            return trace,trace.outcomes[0].check.detail
        pair=task.symmetric_pair()
        if pair or any(task.locks(i) for i in range(len(rows))):
            base=execute(task.ctx.report.plan,[],rows,c.targets,30000)
            if pair:
                for k in ("height","width","depth"):
                    a,b=[getattr(end(trace)[i],k)-getattr(end(base)[i],k) for i in pair]
                    if abs(a-b)>1e-6:
                        return trace,f"Unequal {k} corrections on protected pair."
            for i,(a,b) in enumerate(zip(end(base),end(trace),strict=True)):
                for k in sorted(task.locks(i)):
                    if not equal(a,b,k):
                        return trace,f"Protected {k} changed on {a.id} from {getattr(a,k)} to {getattr(b,k)}."
    except PairLimit as e:
        raise Unsupported(str(e)) from e
    except ExecutionError as e:
        return trace,"Execution failed. "+str(e)
    return trace,""


def samples(cert):
    if not cert.request.domains:
        yield cert.roles
        return
    rng=Random(cert.request.seed)
    for i in range(cert.request.samples):
        rows=[]
        for d,b in zip(cert.request.domains,cert.roles,strict=True):
            vals={k:getattr(d,k)[i] if i<2 else rng.randint(*getattr(d,k)) for k in LIMITS}
            cat=d.categories[i] if i<min(2,len(d.categories)) else rng.choice(d.categories)
            rows.append(Building.model_validate({**b.model_dump(),**vals,"category":cat,"material":MATERIALS[cat]}))
        yield rows


def verify(task,stop=lambda:False,progress=lambda n:None):
    start=perf_counter()
    c=task.cert
    formal=c.request.method=="formal"
    try:
        try:
            c.evidencePassed=evidence(task.ctx,task.candidate or task.ctx)
        except ValueError as error:
            c.status="violated"
            c.reason=str(error)
            return c
        if stop():
            raise InterruptedError
        if formal:
            rows=TotalQuery(task).decide()
            if rows is None:
                return c
            cases=[rows]
        else:
            cases=samples(c)
        covered=set()
        for rows in cases:
            if stop():
                raise InterruptedError
            if not formal and (perf_counter()-start)*1000>=c.request.timeoutMs:
                raise TimeoutError("Numerical test budget exhausted.")
            trace,problem=concrete(task,rows)
            c.tested+=1
            progress(c.tested)
            if problem:
                if (trace,problem)!=concrete(task,rows):
                    c.reason="Independent interpreter replay disagreed."
                    return c
                c.trace=trace
                c.reason=problem
                c.status="counterexample" if formal else "violated"
                c.counterexample=rows
                c.replayed=True
                return c
            if formal:
                c.reason="Symbolic witness did not reproduce. Check the translation."
                return c
            covered.update(o.ruleId for o in trace.outcomes if o.check.status=="satisfied")
            c.passed+=1
            c.trace=trace
        if covered!={r.id for r in c.rules}:
            c.reason="A mandatory requirement was never exercised."
        else:
            c.status="passed"
            c.reason="All declared samples passed. Unsampled inputs remain unchecked."
    except Unsupported as e:
        c.status="unsupported"
        c.unsupported=[str(e)]
        c.reason=str(e)
    except (TimeoutError,z3.Z3Exception,InterruptedError) as e:
        if formal:
            c.solver="timeout" if isinstance(e,TimeoutError) and "timeout" in str(e).lower() else "unknown"
        c.reason=str(e) or "Cancelled."
    finally:
        if c.status in ("verified","passed","counterexample","violated") and (c.tested or c.solver=="unsat"):
            def operators(obj):
                if isinstance(obj,dict):
                    if "op" in obj:
                        yield obj["op"]
                    for v in obj.values():
                        yield from operators(v)
                elif isinstance(obj,list):
                    for v in obj:
                        yield from operators(v)
            c.supported=sorted({o for op in c.operations for o in operators(op.program.model_dump())})
        c.elapsedMs=(perf_counter()-start)*1000
    return c

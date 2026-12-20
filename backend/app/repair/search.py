"""Bounded proposal search. Counterexamples are retained as early rejection tests."""
from random import Random
from time import perf_counter

from ..dsl import ExecutionError, pseudocode
from ..models import Building
from ..paradox.engine import Ref, execute
from ..paradox.domain import LIMITS, Domain
from ..paradox.constraints import PairLimit
from ..paradox.search import candidates
from .generate import generate
from .models import Candidate, Context, Result
from .optimize import optimize
from .validation import end, enforce, evidence, run, score, validate_program


def variants(ctx):
    """Vary one input property at a time, or jointly translate a spatial arrangement."""
    r=ctx.report
    initial=r.trace.original
    domain=r.domain or Domain()
    focus=r.trace.outcomes[ctx.index].check.ids
    if len(initial)>1 and len(focus)>1:
        # Preserve relative geometry. Vary placement against the same district and neighbours.
        for i in range(1,ctx.policy.tests*4+9):
            key="x" if (i-1)%4<2 else "z"
            amount=((i-1)//4+1)*(1 if i%2 else -1)
            try:
                yield [Building.model_validate({**b.model_dump(),key:getattr(b,key)+amount}) for b in initial]
            except ValueError:
                continue
        return
    b=next((b for b in initial if b.id in focus),initial[0])
    keys=list(dict.fromkeys(k for op in r.plan.blocks for k in op.reads if k in LIMITS))
    keys+= [k for k in ("width","x","height","depth","z","rotation") if k not in keys]
    sample=r.model_copy(update={"domain":domain,"templates":[b],"method":"boundary",
        "budget":r.budget.model_copy(update={"seed":ctx.policy.seed,"candidates":128})})
    seen=set()
    for rows in candidates(sample):
        for key in keys:
            v=getattr(rows[0],key)
            if (key,v) not in seen and v!=getattr(b,key):
                seen.add((key,v))
                yield [item.model_copy(update={key:v}) if item.id==b.id else item for item in initial]


def probes(ctx,stop):
    # Only successful original executions are in the comparison domain.
    report=ctx.report
    for sample in variants(ctx):
        if stop():
            raise InterruptedError
        try:
            yield execute(report.plan,[],list(sample),report.targets,report.budget.maxPairs,stop)
        except ExecutionError:
            continue


def signature(opt):
    return tuple((tuple(op.ids or ()),op.program.model_dump_json()) for op in opt.operations)


def ordered(ctx,mode,deadline,result):
    options=generate(ctx)
    if mode=="random":
        pool=list(options)
        Random(ctx.policy.seed).shuffle(pool)
        yield from pool
        return
    if mode=="bounded":
        yield from options
        return
    # Prefer moving a writer across a dependent reader, then exact local parameter optima.
    pool=list(options)
    def relevant(opt):
        if opt.strategy!="reorder":
            return False
        order=[op.origin for op in opt.operations]
        return any(e.properties and order.index(e.fromIndex)>order.index(e.toIndex)
                   for e in ctx.report.plan.dependencies)
    for opt in pool:
        if relevant(opt):
            yield opt
            break
    if ctx.policy.solver:
        alternatives,notes=optimize(ctx,min(ctx.policy.solverMs,max(0,int(1000*(deadline-perf_counter())))))
        result.notes.extend(dict.fromkeys(notes))
        result.solverTimeout=any("timeout" in n.lower() for n in notes)
        yield from alternatives
    yield from pool


def record(ctx,opt):
    r=ctx.report
    return Candidate(**dict(opt),reportId=r.id,versions=r.plan.versions,
        requirements=[Ref(id=c.id,version=c.version) for c in r.rules+ctx.extra],
        status="rejected",reason="Pending checks.",
        pseudocode=[pseudocode(o.program) for o in opt.operations])


def validate(ctx,option,stop=lambda:False):
    """Replay the declared independent probe suite before any preview or commit."""
    from .validation import replay
    trace=replay(ctx,option,stop)
    count=0
    for probe in probes(ctx,stop):
        enforce(ctx,option,probe,run(ctx,option,probe.original,stop))
        count+=1
        if count==ctx.policy.tests:
            return trace
    raise ValueError("The original probe set is incomplete.")


def search(ctx:Context,stop=lambda:False,progress=lambda n:None,mode="guided")->Result:
    start=perf_counter()
    r,p=ctx.report,ctx.policy
    deadline=start+p.timeoutMs/1000
    result=Result(reportId=r.id,index=ctx.index,policy=p,evidenceCount=len(ctx.evidence))
    seen=set()
    attempted=[]
    tested=set()
    tests=probes(ctx,lambda:stop() or perf_counter()>=deadline)
    suite=[]
    priority=[]
    candidate=None

    def interrupted():
        return stop() or perf_counter()>=deadline

    try:
        if interrupted():
            raise InterruptedError
        for opt in ordered(ctx,mode,deadline,result):
            if interrupted():
                raise InterruptedError
            key=signature(opt)
            if key in seen:
                continue
            if len(seen)>=p.candidates:
                result.truncated=True
                result.notes.append("Candidate limit reached. More edits may be possible.")
                break
            seen.add(key)
            candidate=record(ctx,opt)
            attempted.append(candidate)
            progress(len(attempted))
            try:
                validate_program(ctx,opt)
                trace=run(ctx,opt,r.trace.original,interrupted)
                enforce(ctx,opt,r.trace,trace)
                candidate.evidencePassed=evidence(ctx,opt)
                if trace!=run(ctx,opt,r.trace.original,interrupted):
                    raise ValueError("Counterexample replay mismatch.")
                candidate.replayed=True
                candidate.affected=[a.id for a,b in zip(end(r.trace),end(trace)) if a!=b]
                candidate.status="provisional"
                candidate.reason="Original violation resolved. Additional checks incomplete."
                while len(suite)<p.tests:
                    sample=next(tests,None)
                    if sample is None:
                        break
                    suite.append(sample)
                order=priority+[i for i in range(len(suite)) if i not in priority]
                for i in order:
                    sample=suite[i]
                    try:
                        new=run(ctx,opt,sample.original,interrupted)
                        enforce(ctx,opt,sample,new)
                        candidate.testsPassed+=1
                    except PairLimit:
                        raise
                    except ValueError as err:
                        candidate.counterexample=sample.original if len(sample.original)<=2 else [
                            b for b in sample.original if b.id in r.trace.outcomes[ctx.index].check.ids]
                        if i not in tested:
                            tested.add(i)
                            result.counterexamples+=1
                        if mode=="guided" and i not in priority:
                            priority.insert(0,i)
                        raise ValueError(f"Additional input {i+1} failed. {err}") from err
                if interrupted():
                    raise InterruptedError
                if candidate.testsPassed!=p.tests:
                    continue
                candidate.status="validated"
                candidate.reason="Original, independent replay, protected evidence and declared tests passed."
                candidate.breakdown=score(ctx,opt,trace)
                candidate.cost=round(sum(candidate.breakdown.values()),8)
                if result.firstMs is None:
                    result.firstMs=(perf_counter()-start)*1000
            except PairLimit as e:
                result.truncated=True
                candidate.status="provisional" if candidate.replayed else "rejected"
                candidate.reason=str(e)
            except ValueError as e:
                candidate.status="rejected"
                candidate.reason=str(e)[:500]
    except InterruptedError:
        result.truncated=True
        result.notes.append("Search cancelled." if stop() else "Search time budget reached.")
        if candidate and candidate.reason=="Pending checks.":
            attempted.pop()
            progress(len(attempted))
    # Prefer retaining original bodies on an exact cost tie.
    good=sorted((c for c in attempted if c.status=="validated"),
                key=lambda c:(c.cost,c.strategy!="reorder",len(c.operations),c.strategy,signature(c)))
    for rank,c in enumerate(good,1):
        c.rank=rank
    result.candidates=good+[c for c in attempted if c.status!="validated"]
    if stop():
        result.status="cancelled"
    elif good:
        result.status="validated"
    elif result.truncated or result.solverTimeout or any(c.status=="provisional" for c in attempted):
        result.status="inconclusive"
    else:
        result.status="no_repair"
        result.notes.append("No permitted repair passed this bounded search.")
    result.elapsedMs=(perf_counter()-start)*1000
    return result

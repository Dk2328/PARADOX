"""Independent safety gate shared by search, replay, preview and approval."""
from math import isclose

from ..dna import _literals, _nodes, analyze
from ..dsl import Program, interpret
from ..models import Building, NUMBER_KEYS
from ..paradox.engine import Block, Trace, execute, verdict
from ..paradox.constraints import reads
from .models import Context, Option

DIMENSIONS = ("height","width","depth")


def end(trace:Trace):
    return trace.frames[-1].after if trace.frames else trace.original


def equal(a,b,key):
    if key in NUMBER_KEYS:
        return isclose(getattr(a,key),getattr(b,key),abs_tol=1e-6,rel_tol=0)
    return getattr(a,key)==getattr(b,key)


def sequence(operations):
    if len(operations)==1:
        return operations[0].program
    return Program.model_validate({"op":"SEQUENCE","steps":[op.program.model_dump() for op in operations]})


def validate_program(ctx:Context,opt:Option):
    p = ctx.policy
    flag = {"constant":"constants","expression":"expressions","parameter":"parameters",
            "condition":"conditions"}.get(opt.strategy,opt.strategy)
    if not getattr(p,flag):
        raise ValueError("Strategy disabled by policy.")
    sequence(opt.operations)  # Validate the whole expanded tree against DSL budgets.
    expected = list(range(len(ctx.operations)))
    order = [op.origin for op in opt.operations if op.origin is not None]
    if sorted(order)!=expected:
        raise ValueError("An original operation is missing or duplicated.")
    if order!=expected and (not p.reorder or p.lockOrder):
        raise ValueError("Order is protected.")
    for i,op in enumerate(opt.operations):
        k = op.origin
        if k is None:
            if not p.insert:
                raise ValueError("Additional steps are disabled.")
            continue
        old = ctx.operations[k]
        if op.ids!=old.ids:
            raise ValueError("An existing operation cannot change its targets.")
        if k in p.locked and (op.program!=old.program or i!=k):
            raise ValueError(f"Step {k+1} is locked.")
        if p.protectLearned and k in ctx.learned and op.program!=old.program:
            raise ValueError("Learned operation is protected.")
        if old.program==op.program:
            continue
        if opt.strategy=="reorder":
            raise ValueError("Reordering cannot change function definitions.")
        constants = _literals(op.program.model_dump())
        for param in ctx.params:
            if param.index!=k:
                continue
            site = constants.get(param.path)
            if not site:
                # Replacing a subtree is a distinct, explicitly permitted edit.
                if not (p.expressions or p.conditions):
                    raise ValueError("A declared parameter site was removed.")
                continue
            value = site["value"]
            if value!=param.value and (not p.parameters or not param.min<=value<=param.max):
                raise ValueError(f"{param.name} is locked or out of bounds.")


def plan_for(ctx,opt,rules):
    blocks=[]
    for op in opt.operations:
        a=analyze(op.program)
        blocks.append(Block(**dict(a),name=op.name,constraints=[
            rule.id for rule in rules if set(reads(rule)).intersection(a.writes)]))
    return ctx.report.plan.model_copy(update={"blocks":blocks})


def run(ctx:Context,opt:Option,rows:list[Building],stop=lambda:False):
    rules = ctx.report.rules+ctx.extra
    return execute(plan_for(ctx,opt,rules),rules,rows,ctx.report.targets,ctx.report.budget.maxPairs,
                   stop,scopes=[op.ids for op in opt.operations])


def enforce(ctx:Context,opt:Option,original:Trace,trace:Trace):
    if verdict(trace)!="satisfied":
        o = trace.outcomes[0]
        c = next(c for c in ctx.report.rules+ctx.extra if c.id==o.ruleId)
        raise ValueError(f"{c.name} · {o.check.status.replace('_',' ')} at step {o.step}. {o.check.detail}")
    source = ctx.report.trace.outcomes[ctx.index]
    if not any(o.ruleId==source.ruleId and o.check.status=="satisfied"
               and set(o.check.ids)==set(source.check.ids) for o in trace.outcomes):
        raise ValueError("The original requirement must still apply to the selected building or pair.")
    p=ctx.policy
    protected = set(p.protect)
    if not p.move: protected.update(("x","z"))
    if not p.resize: protected.update(DIMENSIONS)
    for a,b in zip(end(original),end(trace),strict=True):
        for key in sorted(protected):
            if not equal(a,b,key):
                raise ValueError(f"Protected {key} changed on {a.id}.")
        if p.movable is not None and b.id not in p.movable and any(not equal(a,b,k) for k in ("x","z")):
            raise ValueError(f"Movement is locked for {a.id}.")
    if p.symmetric and len(source.check.ids)==2 and any(op.origin is None for op in opt.operations):
        ids=set(source.check.ids)
        pair=[(a,b) for a,b in zip(end(original),end(trace)) if a.id in ids]
        if len(pair)==2:
            for k in DIMENSIONS:
                da,db=[getattr(b,k)-getattr(a,k) for a,b in pair]
                if abs(da-db)>1e-6:
                    raise ValueError("This repair needs asymmetric resizing permission.")
    if opt.strategy=="condition":
        for i,op in enumerate(opt.operations):
            if op.origin is None or ctx.operations[op.origin].program==op.program:
                continue
            # A pure skip of a required operation on every affected input is not a correction.
            affected=set(source.check.ids)
            before=trace.frames[i-1].after if i else trace.original
            if all(a==b for a,b in zip(before,trace.frames[i].after) if a.id in affected):
                raise ValueError("Conditional bypass would suppress the affected operation.")


def evidence(ctx,opt):
    for item in ctx.evidence:
        b = item.before
        for op in opt.operations:
            if item.indices and op.origin not in item.indices:
                continue
            if op.ids is None or b.id in op.ids:
                b = interpret(op.program,b).after
        if any(not equal(b,item.after,k) for k in Building.model_fields):
            raise ValueError(f"Protected {item.kind} evidence {item.id} did not replay.")
    return len(ctx.evidence)


def replay(ctx,opt,stop=lambda:False):
    validate_program(ctx,opt)
    t = ctx.report.trace
    result = run(ctx,opt,t.original,stop)
    enforce(ctx,opt,t,result)
    evidence(ctx,opt)
    if result!=run(ctx,opt,t.original,stop):
        raise ValueError("Independent replay mismatch.")
    return result


def score(ctx,opt,trace):
    """Costs compare the failing output with the repaired output in dimensionless units."""
    p=ctx.policy
    before=ctx.operations
    ids=[o.origin for o in opt.operations if o.origin is not None]
    reorder=sum(a>b for i,a in enumerate(ids) for b in ids[i+1:])
    edits=sum(o.origin is None or o.program!=before[o.origin].program for o in opt.operations)
    def count(ops):
        return sum(1 for op in ops for _ in _nodes(op.program.model_dump()))
    growth=max(0,count(opt.operations)-count(before))
    parameter=0
    for op in opt.operations:
        if op.origin is None: continue
        old=_literals(before[op.origin].program.model_dump())
        new=_literals(op.program.model_dump())
        for key in old.keys() & new.keys():
            v=old[key]["value"]
            param=next((q for q in ctx.params if q.index==op.origin and q.path==key),None)
            scale=max(1e-6,param.max-param.min) if param else max(1,abs(v))
            parameter+=abs(v-new[key]["value"])/scale
    geometry=preference=0
    for a,b in zip(end(ctx.report.trace),end(trace)):
        geometry += ((b.x-a.x)**2+(b.z-a.z)**2)**0.5/max(a.width,a.depth)
        geometry += sum(abs(getattr(b,k)-getattr(a,k))/getattr(a,k) for k in DIMENSIONS)
        geometry += abs(a.rotation-b.rotation)/360
        preference += sum(not equal(a,b,k) for k in p.prefer)
    w=p.weights
    return {k:round(v,8) for k,v in dict(program=w.program*(edits+reorder),
        geometry=w.geometry*geometry,parameter=w.parameter*parameter,
        complexity=w.complexity*growth/10,preference=w.preference*preference).items()}

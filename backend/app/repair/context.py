"""Resolve a frozen report into trusted operations, parameter sites and evidence."""
from ..dna import _literals
from ..intelligence.routes import DiscoveredRule
from ..paradox.engine import Report, execute, verdict
from ..store import Conflict
from .models import Context, Evidence, Param, Policy


def confirmed(report:Report,index:int):
    t = report.trace
    if not t or report.status!="confirmed" or not report.replayed:
        raise ValueError("A replay-confirmed violation is required.")
    if index<0 or index>=len(t.outcomes) or t.outcomes[index].check.status!="violated":
        raise ValueError("Choose a violated observation.")
    replay = execute(report.plan,report.rules,t.original,report.targets,report.budget.maxPairs)
    if replay!=t or verdict(replay)!="confirmed":
        raise Conflict("The original counterexample could not be reproduced.")


def base_context(report:Report,policy:Policy,index:int=0) -> Context:
    confirmed(report,index)
    ctx = Context(report=report,policy=policy,index=index)
    if policy.movable and not set(policy.movable).issubset({b.id for b in report.trace.original}):
        raise ValueError("Movement permission names an unknown building.")
    if report.plan.source.demo:
        for i,op in enumerate(ctx.operations):
            if op.program.root.op=="SET_WIDTH":
                factor = op.program.model_dump()["value"]["right"]["value"]
                ctx.params.append(Param(index=i,name="factor",min=min(0.1,factor),
                                        max=max(3,factor),path="value.right",value=factor))
    return ctx


def manuals(scene):
    return {a.id:a for a in scene.demonstrations if a.type=="update" and a.before and a.after}


def leaves(tree,path=""):
    if tree["op"]!="SEQUENCE":
        yield path
    else:
        for i,child in enumerate(tree["steps"]):
            yield from leaves(child,path+f"steps.{i}.")


def resolve(report,index,policy,library,archive,store):
    ctx = base_context(report,policy,index)
    return dependencies(ctx,library,archive,store)


def dependencies(ctx,library,archive,store,*,all_enabled=True):
    """Resolve trusted provenance for a repair or a verification specification."""
    report,policy=ctx.report,ctx.policy
    heads = {r.id:r for r in archive.rules()}
    ctx.ruleHeads = {k:r.version for k,r in heads.items()}
    used = set()
    for r in report.rules:
        if r.id.startswith("example-"):
            continue
        if heads.get(r.id)!=r:
            raise Conflict("A requirement changed. Run a new analysis.")
        used.add(r.id)
    ctx.extra = [r for k,r in heads.items() if r.enabled and k not in used] if all_enabled else []
    if len(ctx.extra)+len(report.rules)>64:
        raise ValueError("Disable unused requirements. Repair checks support up to 64.")
    actions = manuals(store.load())

    def manual(key,indices):
        if key not in actions:
            raise ValueError("Protected demonstration is missing from the saved history.")
        a = actions[key]
        ctx.evidence.append(Evidence(id=key,kind="manual",before=a.before,after=a.after,indices=indices))

    def linked(source,indices):
        ctx.learned.extend(indices)
        if policy.protectDemos:
            for key in source.demonstrationIds:
                manual(key,indices)
        if policy.protectClarifications:
            for item in source.clarifications:
                d = item if isinstance(item,dict) else item.model_dump()
                ctx.evidence.append(Evidence(id=d["questionId"],before=d["before"],after=d["after"],
                                             kind="clarification",indices=indices))

    for key in policy.demonstrationIds:
        manual(key,[])
    cursor = 0

    def visit(call):
        nonlocal cursor
        fn = library.get(call.functionId,call.version)
        if fn.calls:
            for child in fn.calls:
                visit(child)
            return
        start = cursor
        for prefix in leaves(fn.program.model_dump()):
            literals = _literals(ctx.operations[cursor].program.model_dump())
            for p in fn.parameters:
                if p.path.startswith(prefix):
                    path = p.path[len(prefix):]
                    ctx.params.append(Param(index=cursor,path=path,name=p.name,min=p.min,max=p.max,
                                            value=literals[path]["value"]))
            cursor += 1
        if fn.provenance.source=="discovered":
            linked(fn.provenance,list(range(start,cursor)))

    for ref in report.plan.versions:
        ctx.heads[ref.id] = library.get(ref.id).version
        if ctx.heads[ref.id]!=ref.version:
            raise Conflict("A function has a newer version. Analyze the current version first.")
    src = report.plan.source
    for call in src.calls:
        visit(call)
    if src.ruleId:
        linked(DiscoveredRule.model_validate_json(store.discovered_rules(src.ruleId)[0]),
               list(range(len(ctx.operations))))
    if len(ctx.evidence)>512:
        raise ValueError("Protected evidence exceeds the replay budget.")
    return ctx

"""Bind hypothetical roles explicitly. Check neighbours and commit one grouped change."""
from hashlib import sha256
from pydantic import Field, StrictBool

from ..demonstrations import make_action, verify_save
from ..models import Building, Identifier, Record, Scene
from ..paradox.constraints import Scope
from ..paradox.engine import Trace, execute
from ..store import Conflict
from .context import manuals
from .models import Inspection, uid
from .search import validate
from .storage import current
from .validation import end, enforce, evidence, run


class Change(Record):
    before: Building
    after: Building


class Preview(Inspection):
    originalTrace: Trace
    changes: list[Change]
    revision: int
    id: Identifier


class Target(Record):
    scene: Scene
    targets: list[Identifier] | None = Field(default=None,min_length=1,max_length=2)


class Approval(Record):
    scene: Scene
    previewId: Identifier
    approved: StrictBool


def remap(ctx,candidate,scene,targets):
    report=ctx.report
    original=report.trace.original
    if report.mode=="city" or len(original)>2:
        if targets is not None:
            raise ValueError("A city analysis retains its original targets.")
        if original!=scene.buildings or report.sceneRevision not in (None,scene.revision):
            raise Conflict("City changed since the analysis. Analyze the current city again.")
        return ctx,candidate
    if not targets or len(targets)!=len(original) or len(set(targets))!=len(targets):
        raise ValueError("Select a distinct city building for every hypothetical input.")
    if not set(targets).issubset({b.id for b in scene.buildings}):
        raise ValueError("A selected target is absent from this city.")
    ids={b.id:k for b,k in zip(original,targets,strict=True)}

    def bind(keys):
        return None if keys is None else [ids[k] for k in keys]

    # Saved scopes always refer to actual city IDs. Only built-in requirements
    # follow hypothetical roles. A pair includes all neighbours of either role.
    rules=[]
    for c in report.rules:
        if c.id.startswith("example-"):
            c=c.model_copy(update={"scope":Scope(ids=targets)})
        elif c.scope.ids and any(k in c.scope.ids and k!=v for k,v in ids.items()):
            raise ValueError("Keep explicitly scoped building IDs when mapping this repair.")
        rules.append(c)
    mapped=report.model_copy(deep=True)
    mapped.targets=bind(report.targets) if report.targets else targets
    mapped.rules=rules
    check=mapped.trace.outcomes[ctx.index].check
    check.ids=bind(check.ids)
    policy=ctx.policy.model_copy(update={"movable":bind(ctx.policy.movable)})
    ops=[op.model_copy(update={"ids":bind(op.ids)}) for op in candidate.operations]
    return ctx.model_copy(update={"report":mapped,"policy":policy}),candidate.model_copy(update={"operations":ops})


def evaluate(ctx,candidate,scene,targets,key,store,repairs):
    saved=store.load()
    verify_save(saved,scene)
    with repairs.connection() as db:
        current(db,ctx)
    actions=manuals(saved)
    for e in ctx.evidence:
        if e.kind=="manual" and (e.id not in actions or (actions[e.id].before,actions[e.id].after)!=(e.before,e.after)):
            raise Conflict("Protected evidence changed. Repeat the repair search.")
    validate(ctx,candidate)
    bound,chosen=remap(ctx,candidate,scene,targets)
    evidence(bound,chosen)
    r=bound.report
    rules=r.rules+bound.extra
    original=execute(r.plan,rules,scene.buildings,r.targets,r.budget.maxPairs)
    result=run(bound,chosen,scene.buildings)
    enforce(bound,chosen,original,result)
    if run(bound,chosen,scene.buildings)!=result:
        raise Conflict("City repair replay mismatch.")
    changes=[Change(before=a,after=b) for a,b in zip(scene.buildings,end(result),strict=True) if a!=b]
    if not changes:
        raise ValueError("This repair makes no change to the selected city buildings.")
    preview=Preview(id=key,revision=scene.revision,candidate=chosen,trace=result,rules=rules,
                    originalTrace=original,changes=changes)
    digest=sha256(scene.model_dump_json().encode()+preview.model_dump_json().encode()).hexdigest()
    return preview,digest


def apply(run_id,ctx,candidate,body,store,repairs):
    if not body.approved:
        raise ValueError("Explicit approval of the preview is required.")
    targets,old=repairs.preview(body.previewId,run_id,candidate.id)
    preview,digest=evaluate(ctx,candidate,body.scene,targets,body.previewId,store,repairs)
    if old!=digest:
        raise Conflict("The preview is stale. Review a fresh preview before applying.")
    group=uid()
    actions=[make_action("program",c.before,c.after,group) for c in preview.changes]
    proposal=Scene(revision=preview.revision,buildings=end(preview.trace),
                   demonstrations=body.scene.demonstrations+actions)

    def guard(db):
        # This runs under the same SQLite write lock as the scene CAS.
        current(db,ctx)
        if not db.execute("DELETE FROM repair_previews WHERE id=? AND fingerprint=?",
                          (body.previewId,digest)).rowcount:
            raise Conflict("Preview expired. Request a new preview.")
        db.execute("INSERT INTO repair_applications VALUES(?,?,?,?,?)",
                   (group,run_id,candidate.id,preview.revision+1,body.previewId))

    saved=store.commit(proposal,preview.revision,heads=ctx.heads,on_commit=guard)
    return dict(scene=saved,changes=preview.changes)

"""Repair searches consume trusted report IDs, never a client-supplied executable."""
from fastapi import APIRouter
from pydantic import Field, StrictInt

from ..compositions import checked
from ..models import Identifier, Record
from ..paradox.routes import Workers
from .approval import Approval, Preview, Target, apply, evaluate
from .context import manuals, resolve
from .models import Candidate, Inspection, Policy, Result, uid
from .search import search, validate


class Request(Record):
    reportId: Identifier
    index: StrictInt = Field(default=0,ge=0,lt=40000)
    policy: Policy = Field(default_factory=Policy)


class Save(Record):
    name: str = Field(min_length=1,max_length=72,pattern=r"\S")


class Compare(Record):
    ids: list[Identifier] = Field(min_length=2,max_length=4)


def repair_routes(store,library,archive,repairs, *, pools=None):
    router=APIRouter(prefix="/api/repairs",tags=["Repair Multiverse"])
    workers=Workers(repairs)
    if pools is not None:
        pools.append(workers)
    item="/runs/{key}/candidates/{cid}"

    def prepare(data):
        return resolve(archive.load(data.reportId),data.index,data.policy,library,archive,store)

    def selected(key,cid,validated=True):
        ctx,result=repairs.get(key)
        for candidate in result.candidates:
            if candidate.id==cid:
                if validated and candidate.status!="validated":
                    raise ValueError("Only a validated repair may be replayed, saved or applied.")
                return ctx,candidate
        raise LookupError("Unknown candidate for this run.")

    def status(job):
        return dict(**job.model_dump(exclude={"reportId"}),resultId=job.reportId)

    @router.get("/policy/{key}")
    def policy(key:Identifier):
        with checked():
            ctx=prepare(Request(reportId=key))
            manual=[dict(id=a.id,label=f"{a.before.name} · {', '.join(a.changedProperties)} · {a.timestamp.isoformat()}")
                    for a in manuals(store.load()).values()]
            return dict(policy=ctx.policy,manual=manual,learned=ctx.learned,params=ctx.params,
                        linkedDemos=sum(e.kind=="manual" for e in ctx.evidence),
                        clarifications=sum(e.kind=="clarification" for e in ctx.evidence),extra=ctx.extra)

    @router.post("/policy")
    def configure(data:Request):
        with checked():
            return prepare(data).policy

    @router.post("/search",status_code=202)
    def start(data:Request):
        with checked():
            ctx=prepare(data)
            return status(workers.start(ctx,compute=search,record=lambda r:repairs.record_run(ctx,r)))

    @router.get("/jobs/{key}")
    def job(key:Identifier):
        return status(workers.get(key))

    @router.delete("/jobs/{key}")
    def cancel(key:Identifier):
        return status(workers.get(key,True))

    @router.get("/runs")
    def history():
        return repairs.history()

    @router.get("/runs/{key}")
    def load(key:Identifier)->Result:
        with checked():
            return repairs.get(key)[1]

    @router.get("/runs/{key}/original")
    def original(key:Identifier):
        with checked():
            return repairs.get(key)[0].report

    @router.get(item)
    def details(key:Identifier,cid:Identifier)->Candidate:
        with checked():
            return selected(key,cid,False)[1]

    @router.post(item+"/replay")
    def inspect(key:Identifier,cid:Identifier)->Inspection:
        with checked():
            ctx,c=selected(key,cid)
            return Inspection(candidate=c,rules=ctx.report.rules+ctx.extra,trace=validate(ctx,c))

    @router.post("/runs/{key}/compare")
    def compare(key:Identifier,data:Compare):
        with checked():
            if len(set(data.ids))!=len(data.ids):
                raise ValueError("Choose distinct repairs.")
            return [inspect(key,cid) for cid in data.ids]

    @router.post(item+"/preview")
    def preview(key:Identifier,cid:Identifier,data:Target)->Preview:
        with checked():
            ctx,c=selected(key,cid)
            view,digest=evaluate(ctx,c,data.scene,data.targets,uid(),store,repairs)
            repairs.remember(view.id,key,cid,data.targets,digest,ctx)
            return view

    @router.post(item+"/apply")
    def commit(key:Identifier,cid:Identifier,data:Approval):
        with checked():
            ctx,c=selected(key,cid)
            return apply(key,ctx,c,data,store,repairs)

    @router.post(item+"/save",status_code=201)
    def save(key:Identifier,cid:Identifier,data:Save):
        with checked():
            ctx,c=selected(key,cid)
            validate(ctx,c)
            return repairs.save_version(key,c,ctx,data.name)

    return router

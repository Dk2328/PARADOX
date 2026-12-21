"""Read-only analysis endpoints and a bounded, process-local search queue."""
import logging
from threading import Event, Lock, Thread
from time import perf_counter
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query
from pydantic import Field

from ..compositions import checked
from ..dna_store import Library
from ..models import Building, Identifier, Record
from ..programs import Targets, working_scene
from ..store import SceneStore
from .constraints import Constraint, Draft
from .domain import Domain
from .engine import (Budget, Evidence, Method, Ref, Report, Source, Trace, compile_plan,
                     concrete, demo_rule, evidence, initial_inputs)
from .search import search
from .storage import Archive


class Options(Record):
    source: Source = Field(default_factory=Source)
    rules: list[Ref] = Field(default_factory=list,max_length=24)
    budget: Budget = Field(default_factory=Budget)
    inputs: list[Building] | None = Field(default=None,min_length=1,max_length=2)


class Analysis(Options,Targets):
    targets: list[Identifier] | None = None


class Campaign(Options):
    method: Method = "boundary"
    domain: Domain = Field(default_factory=Domain)


class Replay(Record):
    inputs: list[Building] | None = Field(default=None,min_length=1,max_length=2)


class Save(Record):
    name: str = Field(min_length=1,max_length=100,pattern=r"\S")
    regression: bool = Field(default=False,strict=True)


class Job(Record):
    id: str
    state: Literal["running","cancelled","done","error"] = "running"
    tested: int = 0
    elapsedMs: float = 0
    reportId: str | None = None
    error: str = ""


class Workers:
    def __init__(self,archive):
        self.archive = archive
        self.lock = Lock()
        self.jobs = {}

    def running(self):
        with self.lock:
            return any(thread.is_alive() for _, _, _, thread in self.jobs.values())

    def start(self,report,*,compute=search,record=None):
        job = Job(id=str(uuid4()))
        stop = Event()
        started = perf_counter()

        def progress(n):
            with self.lock:
                job.tested = n

        def worker():
            try:
                result = compute(report,stop.is_set,progress)
                with self.lock:
                    if not stop.is_set():
                        (record or self.archive.record)(result)
                        job.reportId = result.id
                        job.state = "done"
            except Exception:
                logging.exception("Background search failed")
                with self.lock:
                    if not stop.is_set():
                        job.state = "error"
                        job.error = "Search failed. Check the local API log."
            finally:
                with self.lock:
                    job.elapsedMs = (perf_counter()-started)*1000

        with self.lock:
            if sum(thread.is_alive() for _,_,_,thread in self.jobs.values())>=2:
                raise HTTPException(429,"Two searches are still running. Retry shortly.")
            if len(self.jobs)>=48:
                key = next(k for k,(_,_,_,t) in self.jobs.items() if not t.is_alive())
                del self.jobs[key]
            thread = Thread(target=worker,daemon=True)
            self.jobs[job.id] = job,stop,started,thread
            thread.start()
            return job.model_copy()

    def get(self,key,cancel=False):
        with self.lock:
            if key not in self.jobs:
                raise HTTPException(404,"Unknown or expired job. Check analysis history.")
            job,stop,started,_ = self.jobs[key]
            if job.state=="running":
                job.elapsedMs = (perf_counter()-started)*1000
                if cancel:
                    stop.set()
                    job.state = "cancelled"
            return job.model_copy()


def paradox_routes(store:SceneStore,library:Library,archive:Archive, *, pools=None):
    router = APIRouter(prefix="/api")
    workers = Workers(archive)
    if pools is not None:
        pools.append(workers)

    @router.get("/constraints")
    def requirements() -> list[Constraint]:
        return archive.rules()

    @router.post("/constraints",status_code=201)
    def create(draft:Draft) -> Constraint:
        return archive.write(draft)

    @router.put("/constraints/{key}")
    def update(key:Identifier,draft:Draft,expected:int=Query(ge=1)) -> Constraint:
        with checked():
            return archive.write(draft,key,expected)

    @router.get("/constraints/{key}/versions")
    def versions(key:Identifier) -> list[Constraint]:
        with checked():
            rows = archive.rules(key)
            if not rows:
                raise LookupError("Unknown requirement.")
            return rows

    @router.get("/constraints/{key}")
    def requirement(key:Identifier,version:int|None=Query(None,ge=1)) -> Constraint:
        with checked():
            return versions(key)[0] if version is None else archive.rule(key,version)

    def prepare(data:Options,mode):
        if len({r.id for r in data.rules})!=len(data.rules):
            raise ValueError("Choose each requirement once.")
        if data.inputs and len({b.id for b in data.inputs})!=len(data.inputs):
            raise ValueError("Choose distinct inputs.")
        rules = [archive.rule(r.id,r.version) for r in data.rules]
        if data.source.demo:
            rules.insert(0,demo_rule(data.source))
        if not rules or not all(c.enabled for c in rules):
            raise ValueError("Select one or more enabled requirements.")
        plan = compile_plan(data.source,rules,library,store)
        return Report(mode=mode,plan=plan,rules=rules,budget=data.budget)

    @router.post("/paradox/analyze")
    def analyze(data:Analysis) -> Report:
        with checked():
            hypothetical = bool(data.source.demo or data.inputs)
            report = prepare(data,"example" if hypothetical else "city")
            if hypothetical:
                if data.scene is not None:
                    raise ValueError("Do not combine city data with hypothetical inputs.")
                buildings = data.inputs or initial_inputs(data.source,report.rules)
                if data.source.demo and len(buildings)!=(2 if data.source.demo=="spacing" else 1):
                    raise ValueError("Use the demonstration's original number of buildings.")
            else:
                scene = working_scene(store,data)
                report.sceneRevision = scene.revision
                buildings = scene.buildings
            report.targets = data.targets
            concrete(report,buildings)
            archive.record(report)
            return report

    @router.post("/paradox/search",status_code=202)
    def start(data:Campaign) -> Job:
        with checked():
            report = prepare(data,"search")
            report.templates = data.inputs or initial_inputs(data.source,report.rules)
            report.domain,report.requested = data.domain,data.method
            if len(report.templates)<2 and any(c.kind in ("spacing","noOverlap") for c in report.rules):
                raise ValueError("A spatial pair requires two search templates.")
            return workers.start(report)

    @router.get("/paradox/jobs/{key}")
    def job(key:Identifier) -> Job:
        return workers.get(key)

    @router.delete("/paradox/jobs/{key}")
    def cancel(key:Identifier) -> Job:
        return workers.get(key,True)

    @router.get("/paradox/reports")
    def history():
        return archive.history()

    @router.get("/paradox/reports/{key}")
    def load(key:Identifier) -> Report:
        with checked():
            return archive.load(key)

    @router.get("/paradox/reports/{key}/evidence")
    def explain(key:Identifier,index:int=Query(0,ge=0)) -> Evidence:
        with checked():
            return evidence(archive.load(key),index)

    @router.get("/paradox/reports/{key}/counterexample")
    def counterexample(key:Identifier) -> Trace:
        report = load(key)
        if report.status!="confirmed" or not report.replayed:
            raise HTTPException(404,"This report has no confirmed violation.")
        return report.trace

    @router.post("/paradox/reports/{key}/save")
    def save(key:Identifier,data:Save):
        with checked():
            if data.regression:
                counterexample(key)
            archive.save(key,data.name,data.regression)
            return {"id":key}

    @router.post("/paradox/reports/{key}/replay")
    def replay(key:Identifier,data:Replay) -> Report:
        with checked():
            prior = archive.load(key)
            if not prior.trace:
                raise ValueError("No concrete trace to replay.")
            original = prior.trace.original
            if data.inputs and [b.id for b in data.inputs]!=[b.id for b in original]:
                raise ValueError("Keep the original building identities and order.")
            report = Report(mode="replay",plan=prior.plan,rules=prior.rules,budget=prior.budget,
                            parentId=key,targets=prior.targets)
            concrete(report,data.inputs or original,prior.trace if not data.inputs else None)
            archive.record(report)
            return report

    return router

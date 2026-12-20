"""Paired formal and sampled checks on a fixed task list, without the live database."""
from collections import Counter
from pathlib import Path
from statistics import mean, median
from tempfile import TemporaryDirectory
import json

from app.dna_store import Library
from app.paradox.storage import Archive
from app.repair.search import search
from app.repair.storage import Repairs
from app.store import SceneStore
from app.verification import Request, prepare, verify
from benchmark_repair import example


def benchmark():
    with TemporaryDirectory() as tmp:
        db=Path(tmp)/"bench.sqlite3"
        deps=[cls(db) for cls in (SceneStore,Library,Archive,Repairs)]
        for d in deps:
            d.initialize()
        store,_,archive,repairs=deps
        original=store.load()
        r=archive.write(draft_cap())
        cases=[]
        movement=dict(source=dict(demo="movement"))
        reverse=dict(source=dict(demo="movement",reverse=True))
        cases.extend([
            ("original order",movement),
            ("reverse order",reverse),
            ("too wide",dict(reverse,domains=[dict(width=[6,31])])),
            ("outside district coordinate range",dict(reverse,domains=[dict(x=[210,228])])),
            ("decimal factor",dict(source=dict(demo="movement",factor=1.1,reverse=True))),
            ("empty category",dict(reverse,domains=[dict(categories=["Commercial"])],
                rules=[dict(id=r.id,version=1)])),
            ("clearance before repair",dict(source=dict(demo="spacing"))),
            ("rotated footprints",dict(source=dict(demo="spacing"),domains=[
                dict(x=[0,0],rotation=[1,30]),dict(x=[30,30])])),
        ])
        for name,ctx,kind in [
            ("discovered order",example("movement"),"reorder"),
            ("protected expansion",example("spacing",resize=False),"move"),
            ("fixed centres",example("spacing",move=False),"parameter"),
        ]:
            ctx.ruleHeads={r.id:r.version}
            ctx.extra=[r]
            result=search(ctx)
            repairs.record_run(ctx,result)
            chosen=next(c for c in result.candidates if c.rank and c.strategy==kind)
            data=dict(runId=result.id,candidateId=chosen.id)
            cases.append((name,data))
            if kind=="move":
                cases.append(("compressed separation",dict(data,domains=[
                    dict(width=[6,20],x=[0,0],z=[0,0]),dict(width=[6,20],x=[25,30],z=[0,0])])))
        trials=[]
        for name,data in cases:
            for method in ("formal","bounded"):
                c=verify(prepare(Request(method=method,**data),*deps))
                if c.counterexample:
                    assert c.replayed
                trials.append(dict(case=name,method=method,status=c.status,solver=c.solver,reason=c.reason,
                    elapsedMs=round(c.elapsedMs,4),tested=c.tested,passed=c.passed,replayed=c.replayed,
                    domains=[d.model_dump() for d in c.request.domains],
                    program=[o.model_dump() for o in c.operations],
                    counterexample=[b.model_dump() for b in c.counterexample or []]))
            assert not (trials[-2]["status"]=="verified" and trials[-1]["status"]=="violated")
        assert store.load()==original
        summary={}
        for method in ("formal","bounded"):
            subset=[t for t in trials if t["method"]==method]
            times=[t["elapsedMs"] for t in subset]
            summary[method]=dict(counts=dict(Counter(t["status"] for t in subset)),
                timeouts=sum(t["solver"]=="timeout" for t in subset),
                replayed=sum(t["replayed"] for t in subset),
                meanMs=round(mean(times),4),medianMs=round(median(times),4))
        return dict(seed=4050,samples=64,timeoutMs=3000,solverVersion=c.solverVersion,summary=summary,trials=trials)


def draft_cap():
    from app.paradox.constraints import Draft
    return Draft(name="Skyscraper height cap",kind="max",field="height",limit=120,scope={"category":"Skyscraper"})


if __name__=="__main__":
    result=benchmark()
    Path("../docs/verification-benchmark.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    print(json.dumps(result["summary"]))

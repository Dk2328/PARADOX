"""Exercise Phase 8 using a disposable city and the public endpoints."""
from threading import Event
from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.models import Building
from app.demonstrations import make_action
from app.paradox.engine import template
from app.store import Conflict


@pytest.fixture
def api(tmp_path):
    with TestClient(create_app(tmp_path/"eight.db")) as client:
        yield client


def read(r):
    assert r.is_success,r.text[:250]
    return r.json()


def scene(api):
    return read(api.get("/api/scene"))


def analyze(api,**payload):
    return read(api.post("/api/paradox/analyze",json=payload))


def demo(api,key="movement"):
    return analyze(api,source={"demo":key})


R="/api/repairs/"
RUN=R+"runs/"


def solve(api,report,**policy):
    data=dict(reportId=report["id"],policy=policy)
    assert read(api.post(R+"policy",json=data))["tests"]==policy.get("tests",8)
    job=read(api.post(R+"search",json=data))
    start=monotonic()
    while job["state"]=="running":
        assert monotonic()-start<10
        sleep(0.01)
        job=read(api.get(R+"jobs/"+job["id"]))
    assert job["state"]=="done",job
    run=read(api.get(RUN+job["resultId"]))
    assert len(run["candidates"])==job["tested"]
    return run


def url(run,c=None):
    return RUN+run["id"]+"/candidates/"+(c or run["candidates"][0])["id"]


def target(city):
    return next(b for b in city["buildings"] if b["width"]<=30 and b["x"]+2*b["width"]<=230)


def preview(api,run,city,c=None):
    return read(api.post(url(run,c)+"/preview",json=dict(scene=city,targets=[target(city)["id"]])))


def approve(api,run,city,view,approved=True):
    return api.post(url(run)+"/apply",json=dict(scene=city,previewId=view["id"],approved=approved))


def test_approval_is_explicit_atomic_and_undoable(api,tmp_path):
    original=scene(api)
    run=solve(api,demo(api))
    assert run["candidates"][0]["strategy"]=="reorder"
    view=preview(api,run,original)
    assert len(view["changes"])==1
    b=target(original)
    change=view["changes"][0]
    assert change["before"]==b
    assert change["after"]==dict(b,width=b["width"]*2,x=b["x"]+2*b["width"])
    assert approve(api,run,original,view,False).status_code==422
    assert approve(api,run,original,view,1).status_code==422
    assert scene(api)==original
    applied=read(approve(api,run,original,view))["scene"]
    assert applied["revision"]==original["revision"]+1
    assert approve(api,run,applied,view).status_code==409
    event=applied["demonstrations"][-1]
    assert event["type"]==event["category"]=="program"
    assert not read(api.get("/api/intelligence/demonstrations"))["eligible"]
    for kind,before,after in (("undo",change["after"],b),("redo",b,change["after"])):
        s=scene(api)
        action=make_action(kind,Building(**before),Building(**after),event["groupId"])
        s["demonstrations"].append(action.model_dump(mode="json"))
        s["buildings"]=[after if a["id"]==b["id"] else a for a in s["buildings"]]
        saved=read(api.put("/api/scene",json=s))
        assert saved["buildings"]==(original if kind=="undo" else applied)["buildings"]


def test_stale_scene_and_database_rollback(api,monkeypatch):
    original=scene(api)
    run=solve(api,demo(api))
    view=preview(api,run,original)
    calls=[]
    def fail(db,ctx):
        calls.append(db.in_transaction)
        if db.in_transaction:
            raise Conflict("Simulated concurrent update")
    import app.repair.approval as approval
    with monkeypatch.context() as patch:
        patch.setattr(approval,"current",fail)
        assert approve(api,run,original,view).status_code==409
        assert calls==[False,True]
        assert scene(api)==original
    saved=read(api.put("/api/scene",json=original))
    assert approve(api,run,original,view).status_code==409
    assert approve(api,run,saved,view).status_code==409
    assert scene(api)==saved


def test_saved_versions_and_immutable_provenance(api,tmp_path):
    original=scene(api)
    report=demo(api)
    run=solve(api,report)
    good=[c for c in run["candidates"] if c["rank"]]
    bad=next(c for c in run["candidates"] if c["status"]=="rejected")
    assert api.post(url(run,bad)+"/save",json={"name":"invalid"}).status_code==422
    compare=read(api.post(RUN+run["id"]+"/compare",json=dict(ids=[c["id"] for c in good[:2]])))
    for v,c in enumerate(good[:2],1):
        saved=read(api.post(url(run,c)+"/save",json={"name":"Repaired"}))
        assert saved["version"]==v
        fn=read(api.get("/api/functions/"+saved["functionId"]))
        assert fn["program"]["steps"]==[op["program"] for op in c["operations"]]
    with TestClient(create_app(tmp_path/"eight.db")) as client:
        assert read(client.get(RUN+run["id"]+"/original"))==report
        assert read(client.get(RUN+run["id"]))==run
        assert len(read(client.get(R+"runs"))[0]["saved"])==2
        assert read(client.post(url(run)+"/replay"))==compare[0]
        assert scene(client)==original


def test_scoped_corrections_and_multiple_constraints(api):
    before=scene(api)
    run=solve(api,demo(api,"spacing"),resize=False,movable=["B"])
    c=run["candidates"][0]
    assert c["rank"]==1 and c["operations"][-1]["ids"]==["B"]
    saved=read(api.post(url(run)+"/save",json={"name":"Scoped"}))
    assert saved["functionId"] is None
    replay=read(api.post(url(run)+"/replay"))
    assert replay["trace"]["outcomes"][0]["check"]["actual"]>=5
    assert replay["trace"]["frames"][-1]["after"][0]["x"]==0
    # A previously unrelated enabled district constraint is mandatory too.
    rule=dict(name="District",kind="district",box=dict(minX=-15,maxX=45,minZ=-10,maxZ=10))
    read(api.post("/api/constraints",json=rule))
    impossible=solve(api,demo(api,"spacing"),resize=False)
    assert impossible["status"]=="no_repair"
    assert all(not c["rank"] for c in impossible["candidates"])
    assert scene(api)==before


@pytest.mark.parametrize("stale",["function","constraint"])
def test_pinned_composition_and_stale_dependency(api,stale):
    original=scene(api)
    source=demo(api)
    calls=[]
    for b in source["plan"]["blocks"]:
        f=read(api.post("/api/functions",json={"name":b["name"],"program":b["program"]}))
        calls.append(dict(functionId=f["id"],version=1))
    fn=read(api.post("/api/compositions",json=dict(name="A",calls=calls)))
    functions=read(api.get("/api/functions"))
    draft=dict(name="Displacement",kind="finalWidth",scope={"ids":[target(original)["id"]]})
    c=read(api.post("/api/constraints",json=draft))
    report=analyze(api,source=dict(calls=[dict(functionId=fn["id"],version=1)]),
                   rules=[dict(id=c["id"],version=1)],targets=draft["scope"]["ids"])
    run=solve(api,report,solver=False,tests=2)
    assert run["candidates"][0]["strategy"]=="reorder"
    view=read(api.post(url(run)+"/preview",json=dict(scene=original,targets=None)))
    assert read(api.get("/api/functions"))==functions
    if stale=="function":
        read(api.put("/api/functions/"+f["id"]+"?expected=1",json=dict(name="Edited",program=f["program"])))
    else:
        read(api.put("/api/constraints/"+c["id"]+"?expected=1",json=dict(draft,name="Edited")))
    assert approve(api,run,original,view).status_code==409
    assert api.post(R+"search",json=dict(reportId=report["id"])).status_code==409
    assert scene(api)==original


def test_protected_manual_evidence_and_policy_validation(api):
    b=target(scene(api))
    new=dict(b,height=b["height"]+1 if b["height"]<180 else 125)
    saved=read(api.put("/api/buildings/"+b["id"],json=new))
    report=demo(api)
    config=read(api.get(R+"policy/"+report["id"]))
    assert len(config["manual"])==1
    run=solve(api,report,demonstrationIds=[config["manual"][0]["id"]])
    assert run["status"]=="no_repair"
    assert any("Protected manual" in c["reason"] for c in run["candidates"])
    for p in [dict(candidates=0),dict(reorder="yes"),dict(locked=[45]),dict(demonstrationIds=["unknown"])]:
        assert api.post(R+"search",json=dict(reportId=report["id"],policy=p)).status_code==422
    good=analyze(api,source=dict(demo="movement",reverse=True))
    assert api.post(R+"search",json=dict(reportId=good["id"])).status_code==422
    assert scene(api)==saved


def test_cancelled_job_never_publishes(api,monkeypatch):
    import app.repair.routes as routes
    gate=Event()
    def worker(ctx,stop,progress):
        gate.wait(2)
        assert stop()
        return None
    monkeypatch.setattr(routes,"search",worker)
    try:
        job=read(api.post(R+"search",json=dict(reportId=demo(api)["id"])))
        assert read(api.delete(R+"jobs/"+job["id"]))["state"]=="cancelled"
    finally:
        gate.set()
    assert read(api.get(R+"runs"))==[]


def test_single_probe_limit_and_city_wide_clamp(api):
    from app.paradox.engine import Report
    from app.paradox.search import candidates
    city=scene(api)
    cap=read(api.post("/api/constraints",json=dict(name="Limit",kind="max",field="height",limit=60)))
    report=analyze(api,rules=[{"id":cap["id"],"version":1}])
    assert report["mode"]=="city" and len(report["trace"]["original"])==76
    invalid=Report.model_validate(report)
    invalid.templates=invalid.trace.original
    with pytest.raises(ValueError,match="one or two"):
        next(candidates(invalid))
    run=solve(api,report,tests=3)
    assert run["status"]=="validated"
    view=read(api.post(url(run)+"/preview",json=dict(scene=city,targets=None)))
    assert len(view["changes"])==sum(b["height"]>60 for b in city["buildings"])>1
    assert all(c["after"]==dict(c["before"],height=60) for c in view["changes"])
    assert scene(api)==city
    saved=read(approve(api,run,city,view))["scene"]
    assert len({a["groupId"] for a in saved["demonstrations"]})==1
    assert all(b["height"]<=60 for b in saved["buildings"])


def test_binding_a_scoped_correction_rechecks_protected_demonstrations(api):
    for key,x in [("C1",-215),("C2",200)]:
        b=template(key,x).model_copy(update=dict(width=16,z=220))
        read(api.post("/api/buildings",json=b.model_dump()))
    city=read(api.put("/api/buildings/C2",json=dict(b.model_dump(),width=24)))
    protected=city["demonstrations"][-1]["id"]
    run=solve(api,demo(api,"spacing"),resize=False,movable=["B"],protect=["z"],demonstrationIds=[protected])
    assert run["status"]=="validated"
    view=api.post(url(run)+"/preview",json=dict(scene=city,targets=["C1","C2"]))
    assert view.status_code==422 and "Protected manual" in view.json()["detail"]
    assert scene(api)==city

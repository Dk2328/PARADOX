from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from test_repair_api import demo, solve, read, scene

V="/api/verification/"


@pytest.fixture
def api(tmp_path):
    with TestClient(create_app(tmp_path/"verification.db")) as c:
        yield c


def run(api,**data):
    state=read(api.post(V+"jobs",json=data))
    limit=monotonic()+10
    while state["state"]=="running":
        assert monotonic()<limit
        sleep(.01)
        state=read(api.get(V+"jobs/"+state["id"]))
    assert state["state"]=="done",state
    return read(api.get(V+"reports/"+state["reportId"]))


def test_movement_counterexample_and_verified_reordering(api,tmp_path):
    before=scene(api)
    bad=run(api,source={"demo":"movement"})
    assert bad["status"]=="counterexample" and bad["solver"]=="sat" and bad["replayed"]
    assert bad["trace"]["outcomes"][0]["check"]["magnitude"]==bad["counterexample"][0]["width"]
    result=solve(api,demo(api))
    winner=result["candidates"][0]
    assert winner["strategy"]=="reorder"
    spec=dict(runId=result["id"],candidateId=winner["id"])
    good=run(api,**spec)
    assert good["status"]=="verified" and good["solver"]=="unsat"
    assert good["request"]["domains"][0]["width"]==[6,30]
    assert good["tested"]==0 and not good["stale"]
    with TestClient(create_app(tmp_path/"verification.db")) as client:
        assert read(client.get(V+"reports/"+good["id"]))==good
    tested=run(api,**spec,method="bounded",samples=24)
    assert tested["status"]=="passed" and tested["passed"]==24 and tested["solver"]=="not run"
    overflow=run(api,**spec,domains=[{"width":[6,31]}])
    assert overflow["status"]=="counterexample" and overflow["counterexample"][0]["width"]==31
    assert "Execution failed" in overflow["reason"]
    assert read(api.get(V+"reports/"+good["id"]))["stale"]
    assert scene(api)==before


def test_spacing_scope_protections_and_rotation(api):
    result=solve(api,demo(api,"spacing"),protect=["width","depth","height"])
    winner=result["candidates"][0]
    spec=dict(runId=result["id"],candidateId=winner["id"])
    safe=run(api,**spec)
    assert safe["status"]=="verified",safe["reason"]
    d=safe["request"]["domains"]
    d[1]["x"]=[28,30]
    failure=run(api,**spec,domains=d)
    assert failure["status"]=="counterexample" and failure["trace"]["outcomes"][0]["check"]["actual"]<5
    d[1]["rotation"]=[0,1]
    unsupported=run(api,**spec,domains=d)
    assert unsupported["status"]=="unsupported" and "rotation" in unsupported["reason"]
    assert run(api,**spec,domains=d,method="bounded")["status"]=="violated"


def test_condition_and_each_frame_version_guard(api):
    def set_h(n):
        return dict(op="SET_HEIGHT",value=dict(op="CONSTANT",value=n))
    branch=dict(op="IF",condition=dict(op="GREATER_THAN",left=dict(op="BUILDING_HEIGHT"),
                    right=dict(op="CONSTANT",value=30)),then=set_h(100),otherwise=set_h(10))
    fn=read(api.post("/api/functions",json=dict(name="Conditional",program=dict(op="SEQUENCE",steps=[branch,set_h(30)]))))
    src={"calls":[dict(functionId=fn["id"],version=1)]}
    data=dict(name="Envelope",kind="max",field="height",limit=50)
    rule=read(api.post("/api/constraints",json=data))
    ref=dict(id=rule["id"],version=1)
    good=run(api,source=src,rules=[ref])
    assert good["status"]=="verified"
    read(api.put("/api/constraints/"+rule["id"]+"?expected=1",json=dict(data,timing="each")))
    assert read(api.get(V+"reports/"+good["id"]))["stale"]
    assert api.post(V+"jobs",json=dict(source=src,rules=[ref])).status_code==409
    ref["version"]=2
    bad=run(api,source=src,rules=[ref])
    assert bad["status"]=="counterexample" and bad["trace"]["outcomes"][0]["step"]==1
    read(api.put("/api/functions/"+fn["id"]+"?expected=1",json=dict(name="Change",program=set_h(25))))
    assert read(api.get(V+"reports/"+bad["id"]))["stale"]


def test_unsupported_invalid_empty_and_timeout(api,monkeypatch):
    import app.verification as verification
    src=dict(demo="movement",reverse=True)
    for invalid in [dict(source=src,domains=[dict(width=[2,30])]),dict(source=src,domains=[{},{}]),
                    {},dict(source=src,runId="bad"),dict(source=src,samples=999)]:
        assert api.post(V+"jobs",json=invalid).status_code==422
    c=run(api,source=dict(src,factor=1.1))
    assert c["status"]=="unsupported" and "dyadic" in c["reason"]
    def timeout(self):
        raise TimeoutError("Z3 timeout.")
    monkeypatch.setattr(verification.TotalQuery,"decide",timeout)
    assert run(api,source=src)["status"]=="inconclusive"


def test_evidence_conflict_and_nonvacuity(api):
    src=dict(demo="movement",reverse=True)
    b=scene(api)["buildings"][0]
    s=read(api.put("/api/buildings/"+b["id"],json=dict(b,height=40 if b["height"]!=40 else 41)))
    c=run(api,source=src,demonstrationIds=[s["demonstrations"][-1]["id"]])
    assert c["status"]=="violated" and c["evidencePassed"]==0 and c["solver"]=="not run"
    rule=read(api.post("/api/constraints",json=dict(name="Scoped",kind="max",field="height",limit=100,
                    scope=dict(category="Residential"))))
    c=run(api,source=src,rules=[dict(id=rule["id"],version=1)],domains=[dict(categories=["Commercial"])])
    assert c["status"]=="inconclusive" and "scope" in c["reason"]

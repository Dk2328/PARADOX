from time import sleep, monotonic
from threading import Event

from fastapi.testclient import TestClient
import pytest

from app.main import create_app
from app.paradox.engine import template
from app.paradox.symbolic import Solution


@pytest.fixture
def api(tmp_path):
    with TestClient(create_app(tmp_path/"city.db")) as api:
        yield api


P = "/api/paradox/"
R = P+"reports/"
C = "/api/constraints"
MOVE = {"demo":"movement"}
PAIR = {"demo":"spacing"}
CAP = dict(name="Height limit",kind="max",field="height",limit=60)


def ok(response):
    assert response.is_success,response.text[:250]
    return response.json()


def post(api,op,**data):
    return ok(api.post(P+op,json=data))


def search(api,**data):
    job = post(api,"search",**data)
    end = monotonic()+10
    while job["state"]=="running":
        assert monotonic()<end
        sleep(0.01)
        job = ok(api.get(P+"jobs/"+job["id"]))
    assert job["state"]=="done",job
    result = ok(api.get(R+job["reportId"]))
    assert job["tested"]==result["tested"]
    return result


def create(api,draft=CAP):
    rule = ok(api.post(C,json=draft))
    return {k:rule[k] for k in ("id","version")}


def test_versions_and_targets(api):
    before = ok(api.get("/api/scene"))
    assert len(before["buildings"])==76
    first = create(api)
    url = C+"/"+first["id"]
    change = dict(CAP,limit=180)
    assert ok(api.put(url+"?expected=1",json=change))["version"]==2
    assert api.put(url+"?expected=1",json=CAP).status_code==409
    assert ok(api.get(url+"?version=1"))["limit"]==60
    assert len(ok(api.get(url+"/versions")))==2
    assert ok(api.get(C))[0]["limit"]==180
    assert post(api,"analyze",scene=before,rules=[first])["status"]=="confirmed"
    assert post(api,"analyze",rules=[dict(first,version=2)])["status"]=="satisfied"
    for invalid in (dict(rules=[]),dict(rules=[first,first]),dict(rules=[first],targets=[]),
                    dict(rules=[first],targets=["bad"]),dict(source=MOVE,scene=before)):
        assert api.post(P+"analyze",json=invalid).status_code==422
    assert ok(api.get("/api/scene"))==before


def test_order_localization_and_spatial(api):
    wrong = post(api,"analyze",source=MOVE)
    assert wrong["status"]=="confirmed" and wrong["replayed"]
    assert wrong["plan"]["dependencies"][0]["properties"]==["width"]
    trace = wrong["trace"]
    assert [(f["after"][0]["x"],f["after"][0]["width"]) for f in trace["frames"]]==[(30,20),(30,40)]
    assert trace["outcomes"][0]["check"]["magnitude"]==20
    e = ok(api.get(R+wrong["id"]+"/evidence"))
    assert e["firstStep"]==2 and e["contributors"]==[1,2]
    assert e["samples"][1]["status"]=="satisfied"
    right = post(api,"analyze",source=dict(MOVE,reverse=True))
    assert right["status"]=="satisfied"
    assert right["trace"]["frames"][-1]["after"][0]["x"]==50
    assert api.get(R+right["id"]+"/counterexample").status_code==404
    spacing = post(api,"analyze",source=PAIR)
    proof = ok(api.get(R+spacing["id"]+"/evidence"))
    assert proof["samples"][0]["actual"]==10
    assert proof["samples"][1]["actual"]==0 and proof["samples"][1]["magnitude"]==5
    assert proof["samples"][1]["relation"]=="touching"


def test_saved_sequence_and_transient_violation(api):
    roof = create(api)
    each = create(api,dict(CAP,timing="each"))
    inputs = [template("probe").model_dump()]
    def setter(h):
        return {"op":"SET_HEIGHT","value":{"op":"CONSTANT","value":h}}
    programs = [setter(80),setter(40)]
    calls = []
    for n,program in enumerate(programs):
        fn = ok(api.post("/api/functions",json=dict(program=program,name=f"Set {n}")))
        calls.append(dict(functionId=fn["id"],version=1))
    composed = ok(api.post("/api/compositions",json=dict(name="Raise then restore",calls=calls)))
    source = {"calls":[dict(functionId=composed["id"],version=1)]}
    final = post(api,"analyze",source=source,rules=[roof],inputs=inputs)
    assert final["status"]=="satisfied" and len(final["plan"]["versions"])==3
    report = post(api,"analyze",source=source,rules=[each],inputs=inputs)
    assert report["status"]=="confirmed"
    assert report["trace"]["outcomes"][0]["step"]==1
    assert ok(api.get(R+report["id"]+"/evidence"))["firstStep"]==1
    for rule,expected in ((each,"confirmed"),(roof,"verified")):
        assert search(api,source=source,rules=[rule],method="z3")["status"]==expected
    program = ok(api.post("/api/programs",json=dict(name="Tall",program=programs[0])))
    scene = ok(api.get("/api/scene"))
    target = scene["buildings"][0]["id"]
    city = post(api,"analyze",source={"programId":program["id"]},rules=[roof],targets=[target])
    assert city["trace"]["frames"][0]["after"][0]["height"]==80
    assert city["trace"]["frames"][0]["after"][1:]==scene["buildings"][1:]
    assert ok(api.get("/api/scene"))==scene


@pytest.mark.parametrize("method",["random","boundary","z3"])
def test_witness_replay_and_storage(api,tmp_path,method):
    initial = ok(api.get("/api/scene"))
    result = search(api,source=MOVE,domain={"width":[7,15]},method=method)
    assert result["method"]==method and result["status"]=="confirmed" and result["replayed"]
    key = result["id"]
    witness = ok(api.get(R+key+"/counterexample"))
    w = witness["original"][0]["width"]
    assert 7<=w<=15 and witness["outcomes"][0]["check"]["magnitude"]==w
    if method!="z3":
        assert search(api,source=MOVE,domain={"width":[7,15]},method=method)["trace"]==witness
    ok(api.post(R+key+"/save",json={"name":"Regression 1","regression":True}))
    with TestClient(create_app(tmp_path/"city.db")) as restored:
        entry = next(i for i in ok(restored.get(P+"reports")) if i["id"]==key)
        assert entry["regression"] and entry["name"]=="Regression 1"
        replay = ok(restored.post(R+key+"/replay",json={}))
        assert replay["parentId"]==key and replay["trace"]==witness and replay["replayed"]
        edit = [dict(witness["original"][0],width=18)]
        modified = ok(restored.post(R+key+"/replay",json={"inputs":edit}))
        assert modified["trace"]["outcomes"][0]["check"]["magnitude"]==18
        assert ok(restored.get("/api/scene"))==initial
    spatial = search(api,source=PAIR,method=method,domain={"x":[-2,2]})
    assert spatial["status"]=="confirmed" and spatial["replayed"]


def test_honest_statuses_and_budgets(api):
    safe = dict(MOVE,reverse=True)
    for method in ("boundary","random","z3"):
        result = search(api,source=safe,method=method,budget={"candidates":8})
        assert result["status"]==("verified" if method=="z3" else "not_found")
        assert result["trace"] is None
    assert search(api,source=safe,domain={"width":[31,60]},method="z3")["status"]=="inconclusive"
    fallback = search(api,source=PAIR,domain={"rotation":[45,45]},method="z3")
    assert fallback["method"]=="boundary" and "unsupported" in fallback["reason"]
    assert fallback["status"]=="confirmed"
    spacing = create(api,dict(name="Space",kind="spacing",limit=4))
    limited = post(api,"analyze",rules=[spacing],budget={"maxPairs":1})
    assert limited["status"]=="inconclusive" and not limited["trace"]
    for data in (dict(budget={"solverMs":0}),dict(domain={"x":[2,-2]}),dict(method="bad"),
                 dict(budget={"candidates":2001}),dict(domain={"height":[1,20]})):
        assert api.post(P+"search",json=dict(source=MOVE,**data)).status_code==422


def test_mismatch_timeout_and_cancellation(api,monkeypatch):
    import app.paradox.search as engine
    for fake in [Solution("unknown","Z3 timeout"),Solution("sat","bad",[template("A")]),
                 Solution("sat","invalid",[template("A",201)])]:
        monkeypatch.setattr(engine,"solve",lambda *a:fake)
        result = search(api,source=dict(MOVE,reverse=True),method="z3")
        assert result["status"]=="inconclusive" and not result["trace"]
        assert result["solverTimeout"]==(fake.status=="unknown")
    gate = Event()
    monkeypatch.setattr(engine,"solve",lambda *a:gate.wait(3) and Solution("unsat","late"))
    try:
        jobs = [post(api,"search",source=MOVE,method="z3") for _ in range(2)]
        assert api.post(P+"search",json=dict(source=MOVE)).status_code==429
        for job in jobs:
            assert ok(api.delete(P+"jobs/"+job["id"]))["state"]=="cancelled"
    finally:
        gate.set()
    assert all(ok(api.get(P+"jobs/"+job["id"]))["state"]=="cancelled" for job in jobs)


def test_revisions_are_frozen_and_missing_versions_rejected(api):
    first = create(api)
    rule = C+"/"+first["id"]
    fn = lambda h: dict(name="Roof",program={"op":"SET_HEIGHT","value":{"op":"CONSTANT","value":h}})
    url = "/api/functions"
    key = ok(api.post(url,json=fn(85)))["id"]
    call = lambda v: dict(calls=[dict(functionId=key,version=v)])
    prior = post(api,"analyze",source=call(1),rules=[first])
    assert ok(api.put(url+"/"+key+"?expected=1",json=fn(35)))["version"]==2
    assert api.put(url+"/"+key+"?expected=1",json=fn(95)).status_code==409
    ok(api.put(rule+"?expected=1",json=dict(CAP,limit=100)))
    frozen = post(api,"analyze",source=call(1),rules=[first])
    assert frozen["trace"]==prior["trace"] and frozen["status"]=="confirmed"
    assert post(api,"analyze",source=call(2),rules=[first])["status"]=="satisfied"
    assert post(api,"analyze",source=call(1),rules=[dict(first,version=2)])["status"]=="satisfied"
    assert ok(api.post(R+prior["id"]+"/replay",json={}))["trace"]==prior["trace"]
    for version,ref in ((3,first),(1,dict(first,version=3))):
        assert api.post(P+"analyze",json=dict(source=call(version),rules=[ref])).status_code==404


def test_city_pairs_and_disabled_requirements(api):
    original = ok(api.get("/api/scene"))
    disabled = create(api,dict(CAP,enabled=False))
    assert api.post(P+"analyze",json=dict(rules=[disabled])).status_code==422
    rule = create(api,dict(name="Streets",kind="spacing",limit=6))
    report = post(api,"analyze",rules=[rule])
    checks = report["trace"]["outcomes"]
    assert len(checks)==76*75//2
    assert all(len(o["check"]["ids"])==2 for o in checks)
    assert ok(api.get(R+report["id"]+"/evidence"))["samples"]==[checks[0]["check"]]
    assert ok(api.get("/api/scene"))==original


def test_unsupported_factor_never_proves_and_timeout_is_inconclusive(api):
    report = search(api,source=dict(MOVE,factor=1.1,reverse=True),method="z3")
    assert report["status"]=="not_found" and report["method"]=="boundary"
    assert "unsupported" in report["reason"]
    report = search(api,source=dict(MOVE,reverse=True),method="z3",budget={"solverMs":1})
    assert report["status"]=="inconclusive" and report["solverTimeout"]

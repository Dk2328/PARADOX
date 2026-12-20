"""Run both execution orders, retrace the steps and exercise the transaction boundary."""
from fastapi.testclient import TestClient
import pytest

from app.demonstrations import make_action
from app.dsl import interpret, Program
from app.main import create_app
from app.models import Building, Scene
from app.store import SceneStore


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path/"six.sqlite3")) as api:
        yield api


def body(response, status=200):
    assert response.status_code == status, response.text[:400]
    return response.json()


def scene(client):
    return body(client.get("/api/scene"))


def number(value):
    return {"op": "CONSTANT", "value": value}


def operation(field, op, amount):
    return {"op": "SET_"+field, "value": {"op": op, "left": {"op": "BUILDING_"+field},
                                          "right": number(amount)}}


MOVE = {"op": "MOVE", "x": {"op": "BUILDING_WIDTH"}, "z": number(0)}
WIDE = operation("WIDTH", "MULTIPLY", 2)
GROW = operation("HEIGHT", "MULTIPLY", 2)
ADD = operation("HEIGHT", "ADD", 10)
PARAM = {"name":"factor", "min":0.1, "max":5, "path":"value.right", "default":2}


def create(client, program, parameters=None):
    saved = body(client.post("/api/functions", json={"name":program["op"], "program":program,
                 "parameters":parameters or []}), 201)
    assert body(client.get("/api/functions/"+saved["id"])) == saved
    return {"functionId":saved["id"], "version":saved["version"], "args":{}}


def draft(client, calls, **patch):
    s = Scene.model_validate(scene(client))
    if patch:
        b = s.buildings[0]
        s.buildings[0] = b.model_copy(update=patch)
        s.demonstrations.append(make_action("update", b, s.buildings[0]))
    return {"calls":calls, "targets":[s.buildings[0].id], "scene":s.model_dump(mode="json")}


def post(client, op, data, status=200):
    return body(client.post("/api/compositions/"+op, json=data), status)


@pytest.mark.parametrize("first,second,patch,key,expected", [
    (ADD,GROW,{"height":20},"height",([20,30,60],[20,40,50])),
    (WIDE,MOVE,{"width":20,"x":10},"x",([10,10,50],[10,30,30])),
])
def test_reverse_real_intermediate_states_and_compare(client, first, second, patch, key, expected):
    initial = scene(client)
    calls = [create(client, first),create(client, second)]
    data = draft(client, calls, **patch)
    deps = post(client, "dependencies", {"calls":calls})
    assert deps == post(client, "validate", {"calls":calls})
    assert deps["dependencies"][0]["properties"] == ["width" if key=="x" else "height"]
    pair = post(client, "compare", {**data,"alternate":calls[::-1]})
    assert pair["differences"] == [{"id":"BLD-001","properties":[key]}]
    for order,values in zip(("a","b"),expected):
        report = pair[order]
        row = report["results"][0]
        assert [row["before"][key],*(s["after"][key] for s in row["stages"])] == values
        assert row["stages"][0]["after"] == row["stages"][1]["before"]
        assert row["after"] == row["stages"][1]["after"]
        if key=="x":
            assert row["after"]["width"]==40
        result = interpret(Program.model_validate(report["program"]),Building.model_validate(row["before"]))
        assert result.after.model_dump()==row["after"]
        assert [s.model_dump() for s in result.steps]==[step for stage in row["stages"] for step in stage["steps"]]
        assert body(client.get("/api/compositions/traces/"+report["traceId"]))==report
    assert scene(client)==initial
    for order in (calls, [calls[0]]*2, [calls[1]]):
        post(client,"compare",{**data,"alternate":order},422)
    chosen = pair["b"]
    saved = post(client, "execute", {**data,"calls":calls[::-1],"previewId":chosen["traceId"]})
    assert saved["scene"]["buildings"][0][key]==expected[1][-1]
    assert saved["report"]["results"]==chosen["results"]
    assert [a["type"] for a in saved["scene"]["demonstrations"]]==["update","program"]


def test_parameter_reuse_and_errors_are_atomic(client):
    initial = scene(client)
    grow = create(client, GROW, [PARAM])
    data = draft(client, [dict(grow,args={"factor":1.5})], height=40)
    assert post(client, "preview", data)["results"][0]["after"]["height"]==60
    for args in ({}, {"factor":6}, {"factor":0}, {"factor":True}, {"factor":"2"}, {"other":2}):
        post(client,"preview",dict(data,calls=[dict(grow,args=args)]),422)
    bad = [dict(grow,args={"factor":1.5}),dict(grow,args={"factor":4})]
    failure = post(client,"preview",dict(data,calls=bad),422)
    assert "Block 2" in failure["detail"]
    post(client,"preview",dict(data,calls=[dict(grow,args={"factor":5})]),422)
    assert scene(client)==initial
    # First building succeeds, second fails. No trace can be applied.
    run = {"calls":[dict(grow,args={"factor":2})],"targets":["BLD-001","BLD-004"]}
    assert "BLD-004" in post(client,"preview",run,422)["detail"]
    assert scene(client)==initial


def test_latest_version_invalidates_preview_but_not_pinned_composition(client,tmp_path):
    wide,move = create(client,WIDE),create(client,MOVE)
    saved = body(client.post("/api/compositions",json={"name":"Move after widening","calls":[wide,move]}),201)
    item = {"functionId":saved["id"],"version":1,"args":{}}
    data = draft(client,[item])
    prior = post(client,"preview",data)
    path = "/api/functions/"+wide["functionId"]
    updated = {"name":"Widen less","program":operation("WIDTH","MULTIPLY",1.1)}
    assert body(client.put(path+"?expected=1",json=updated))["version"]==2
    assert len(body(client.get(path+"/versions")))==2
    body(client.put(path+"?expected=1",json=updated),409)
    body(client.delete(path+"?expected=2"),409)
    post(client,"execute",dict(data,previewId=prior["traceId"]),409)
    body(client.put(path+"?expected=2",json={"name":"Cycle","calls":[item]}),422)
    with TestClient(create_app(tmp_path/"six.sqlite3")) as other:
        assert body(other.get("/api/compositions/"+saved["id"]))==saved
        assert body(other.get("/api/compositions"))==[saved]
        assert len(body(other.get("/api/functions?history=true")))==4
        restored = post(other,"preview",data)
        assert restored["results"]==prior["results"]
        assert restored["results"][0]["after"]["x"]==66
        assert body(other.get(path+"?version=1"))["program"]==WIDE
        assert post(other,"execute",dict(data,previewId=restored["traceId"]))["scene"]["buildings"][0]["width"]==50
        body(other.delete("/api/functions/"+saved["id"]+"?expected=1"))
        body(other.delete(path+"?expected=2"))
        post(other,"validate",{"calls":[wide]},404)


def test_group_history_and_entire_district(client):
    initial = scene(client)
    move = create(client,MOVE)
    data = {"calls":[move],"targets":None}
    report = post(client,"preview",data)
    assert len(report["results"])==76
    assert scene(client)==initial
    data["targets"] = ["BLD-001","BLD-002"]
    report = post(client,"preview",data)
    saved = post(client,"execute",dict(data,previewId=report["traceId"]))
    rows = saved["scene"]["demonstrations"]
    assert len(rows)==2 and {a["type"] for a in rows}=={"program"}
    assert {a["groupId"] for a in rows}=={saved["report"]["traceId"]}
    assert body(client.get("/api/intelligence/demonstrations"))["eligible"]==[]
    assert body(client.get("/api/compositions/traces/"+saved["report"]["traceId"]))==saved["report"]
    s = Scene.model_validate(saved["scene"])
    group = list(s.demonstrations)
    for kind,records,expected in (("undo",group[::-1],initial),("redo",group,saved["scene"])):
        for a in records:
            b = a.before if kind=="undo" else a.after
            i = next(i for i,old in enumerate(s.buildings) if old.id==b.id)
            s.demonstrations.append(make_action(kind,s.buildings[i],b,a.groupId))
            s.buildings[i]=b
        s = Scene.model_validate(body(client.put("/api/scene",json=s.model_dump(mode="json"))))
        assert s.model_dump(mode="json")["buildings"]==expected["buildings"]


def test_stale_target_function_and_revision(client):
    move = create(client,MOVE)
    data = {"calls":[move],"targets":["BLD-001"]}
    preview = post(client,"preview",data)
    execute = dict(data,previewId=preview["traceId"])
    for patch in ({"targets":None},{"targets":["BLD-002"]},{"calls":[move,move]}):
        post(client,"execute",{**execute,**patch},409)
    for selection in ([],["unknown"],["BLD-001"]*2):
        post(client,"preview",dict(data,targets=selection),422)
    body(client.put("/api/scene",json=scene(client)))
    post(client,"execute",execute,409)
    assert scene(client)["demonstrations"]==[]
    execute["previewId"]=post(client,"preview",data)["traceId"]
    body(client.delete("/api/functions/"+move["functionId"]+"?expected=1"))
    post(client,"execute",execute,409)
    assert scene(client)["demonstrations"]==[]


def test_function_edit_between_verify_and_commit_rolls_back(client,monkeypatch):
    before = scene(client)
    move = create(client,MOVE)
    data = {"calls":[move],"targets":["BLD-001"]}
    preview = post(client,"preview",data)
    real = SceneStore.commit
    def race(store,*args,**kwargs):
        body(client.put("/api/functions/"+move["functionId"]+"?expected=1",
                        json={"name":"New movement","program":MOVE}))
        return real(store,*args,**kwargs)
    monkeypatch.setattr(SceneStore,"commit",race)
    post(client,"execute",dict(data,previewId=preview["traceId"]),409)
    assert scene(client)==before


def test_condition_and_no_change(client):
    rule = {"op":"IF","condition":{"op":"LESS_THAN","left":{"op":"BUILDING_HEIGHT"},"right":number(60)},
            "then":ADD}
    step = create(client,rule)
    run = draft(client,[step])
    first = post(client,"preview",run)
    assert first["results"][0]["stages"][0]["steps"][0]["result"]=="FALSE"
    post(client,"execute",dict(run,previewId=first["traceId"]),422)
    run["targets"]=["BLD-002"]
    assert post(client,"preview",run)["results"][0]["after"]["height"]==63
    body(client.post("/api/functions",json={"name":"Unknown","program":{"op":"EXEC"}}),422)
    post(client,"preview",dict(run,calls=[]),422)
    body(client.get("/api/traces/"+first["traceId"]),404)

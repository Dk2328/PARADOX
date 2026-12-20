from fastapi.testclient import TestClient
import pytest

from app.main import create_app
from app.generator import default_scene
from app.models import Action, Scene
from app.demonstrations import make_action
from app.store import SceneStore

WIDTH = {"op":"BUILDING_WIDTH"}
WIDEN = {"op":"SET_WIDTH", "value":{"op":"MULTIPLY","left":WIDTH,"right":{"op":"CONSTANT","value":1.25}}}
SHIFT = {"op":"MOVE","x":WIDTH,"z":{"op":"CONSTANT","value":0}}
SEQUENCE = {"op":"SEQUENCE","steps":[WIDEN,SHIFT]}


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "district.sqlite3")) as session:
        yield session


def check(response, status=200):
    assert response.status_code == status, response.text[:800]
    return response.json()


def test_validation_library_and_restart(client, tmp_path):
    body = {"program":SEQUENCE}
    code = check(client.post("/api/programs/validate",json=body))["pseudocode"]
    assert "SET_WIDTH" in code and "MOVE" in code
    saved = check(client.post("/api/programs",json={**body,"name":"Move after resizing"}),201)
    assert saved["program"] == SEQUENCE
    with TestClient(create_app(tmp_path / "district.sqlite3")) as restarted:
        assert check(restarted.get("/api/programs")) == [saved]
        assert check(restarted.get("/api/programs/"+saved["id"])) == saved
    check(client.get("/api/programs/unknown"),404)
    check(client.get("/api/traces/unknown"),404)
    check(client.post("/api/programs",json={**body,"name":" "}),422)


def test_preview_apply_trace_atomic_group_and_undo(client):
    original = check(client.get("/api/scene"))
    body = {"program":SEQUENCE, "targets":["BLD-001","BLD-002"], "scene":original}
    preview = check(client.post("/api/programs/preview",json=body))
    assert preview["preview"] and len(preview["results"])==2
    result = preview["results"][0]
    assert result["before"]==original["buildings"][0]
    assert result["after"]["width"]==31.25 and result["after"]["x"]==47.25
    assert [s["op"] for s in result["steps"]]==["SET_WIDTH","MOVE"]
    assert check(client.get("/api/traces/"+preview["traceId"])) == preview
    assert check(client.get("/api/scene"))==original
    assert check(client.get("/api/demonstrations"))==[]
    execute = {**body, "previewId":preview["traceId"]}
    check(client.post("/api/programs/execute",json={**execute,"targets":None}),409)
    check(client.post("/api/programs/execute",json={**execute,"program":WIDEN}),409)
    assert check(client.get("/api/scene"))==original
    saved = check(client.post("/api/programs/execute",json=execute))
    scene = saved["scene"]
    report = saved["report"]
    assert report["results"]==preview["results"] and not report["preview"]
    assert check(client.get("/api/traces/"+report["traceId"])) == report
    assert scene["revision"]==1 and scene["buildings"][2:]==original["buildings"][2:]
    log = check(client.get("/api/demonstrations"))
    assert len(log)==2 and {a["groupId"] for a in log}=={report["traceId"]}
    assert log[0]["differences"]=={"width":6.25,"x":31.25}
    assert log[0]["ratios"]["width"]==1.25 and log[0]["category"]=="program"
    check(client.post("/api/programs/execute",json=execute),409)
    # A partial group reversal cannot be persisted.
    for i,item in enumerate(reversed(log)):
        event = Action.model_validate(item)
        scene["demonstrations"].append(make_action("undo",event.after,event.before,event.groupId).model_dump(mode="json"))
        scene["buildings"][1-i] = item["before"]
        check(client.put("/api/scene",json=scene),409 if not i else 200)
    assert check(client.get("/api/scene"))["buildings"]==original["buildings"]


def test_unsaved_manual_changes_and_zero_denominator(client):
    scene = Scene.model_validate(check(client.get("/api/scene")))
    before = scene.buildings[0]
    after = before.model_copy(update={"rotation":15.0})
    action = make_action("update",before,after)
    assert action.differences == {"rotation":15} and action.ratios=={}
    scene.buildings[0]=after
    scene.demonstrations.append(action)
    body = {"program":WIDEN, "targets":None, "scene":scene.model_dump(mode="json")}
    report = check(client.post("/api/programs/preview",json=body))
    assert len(report["results"])==76 and report["results"][0]["before"]["rotation"]==15
    assert check(client.get("/api/demonstrations"))==[]
    saved = check(client.post("/api/programs/execute",json={**body,"previewId":report["traceId"]}))["scene"]
    assert len(saved["demonstrations"])==77
    assert saved["demonstrations"][0]["category"]=="transform"
    assert saved["demonstrations"][0]["ratios"]=={}


def test_reject_bad_metadata_and_upgrade_legacy_history(client):
    scene = default_scene()
    original = scene.buildings[0]
    change = make_action("update",original,original.model_copy(update={"height":40.0}))
    data = change.model_dump(mode="json")
    for key in ("ratios","differences"):
        check(client.post("/api/demonstrations",json={**data,key:{"height":99}}),422)
    assert check(client.get("/api/demonstrations"))==[]
    legacy = make_action("delete",original,None).model_dump(mode="json")
    for key in ("ratios","differences","category","groupId"):
        del legacy[key]
    del legacy["before"]["material"]
    legacy["changedProperties"].remove("material")
    restored = Action.model_validate(legacy)
    assert restored.before.material=="Glass" and "material" in restored.changedProperties
    assert restored.category=="lifecycle" and restored.ratios=={}


@pytest.mark.parametrize("targets", [[],["x"],["BLD-001","BLD-001"]])
def test_reject_invalid_scopes(client, targets):
    check(client.post("/api/programs/preview",json={"program":WIDEN,"targets":targets}),422)


def test_atomicity_later_failure_and_malformed_numbers(client):
    original = check(client.get("/api/scene"))
    # Meridian Tower is 80m, Meridian Heights is 106m. Only the latter overflows.
    double = {"op":"SET_HEIGHT","value":{"op":"ADD","left":{"op":"BUILDING_HEIGHT"},"right":{"op":"BUILDING_HEIGHT"}}}
    body = {"program":double,"targets":None}
    error = check(client.post("/api/programs/preview",json=body),422)
    assert "BLD-004" in error["detail"] and "height" in error["detail"]
    valid = check(client.post("/api/programs/preview",json={**body,"targets":["BLD-001"]}))
    check(client.post("/api/programs/execute",json={**body,"previewId":valid["traceId"]}),422)
    assert check(client.get("/api/scene"))==original
    check(client.post("/api/programs/validate",json={"program":{"op":"UNSUPPORTED"}}),422)
    for value in ("NaN","Infinity","1e999"):
        issue = check(client.post("/api/programs/validate",headers={"content-type":"application/json"},
            content='{"program":{"op":"SCALE","value":{"op":"CONSTANT","value":'+value+'}}}'),422)
        assert "finite" in issue["detail"]


def test_trace_storage_failure_rolls_back_scene(client,monkeypatch):
    original = check(client.get("/api/scene"))
    body = {"program":SHIFT,"targets":["BLD-001"]}
    preview = check(client.post("/api/programs/preview",json=body))
    def fail(*_):
        import sqlite3
        raise sqlite3.OperationalError("test failure")
    monkeypatch.setattr(SceneStore,"_insert_trace",fail)
    check(client.post("/api/programs/execute",json={**body,"previewId":preview["traceId"]}),503)
    assert check(client.get("/api/scene"))==original

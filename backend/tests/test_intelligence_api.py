"""Teaching uses explicit, replay-verified examples. Only Apply writes a scene."""

from fastapi.testclient import TestClient
import pytest

from app.demonstrations import make_action
from app.generator import default_scene
from app.main import create_app
from app.store import Conflict, SceneStore


BASE = "/api/intelligence"
DOUBLE = {
    "op": "SET_HEIGHT",
    "value": {"op": "MULTIPLY", "left": {"op": "BUILDING_HEIGHT"}, "right": {"op": "CONSTANT", "value": 2}},
}
FIXED = {"op": "SET_HEIGHT", "value": {"op": "CONSTANT", "value": 160}}


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "studio.sqlite3")) as session:
        yield session


def check(response, status=200):
    assert response.status_code == status, response.text[:600]
    return response.json()


def selection(client):
    scene = default_scene()
    for index in (0, 1):
        old = scene.buildings[index]
        new = old.model_copy(update={"height": old.height * 2})
        scene.buildings[index] = new
        scene.demonstrations.append(make_action("update", old, new))
    session = check(client.post(BASE + "/sessions", json={}), 201)
    return {
        "sessionId": session["id"],
        "demonstrationIds": [a.id for a in scene.demonstrations],
        "scene": scene.model_dump(mode="json"),
    }


def test_discover_pending_edits_and_preview_unseen_building(client):
    original = check(client.get("/api/scene"))
    body = selection(client)
    report = check(client.post(BASE + "/discover", json=body))
    survivor = next(c for c in report["consistent"] if c["program"] == DOUBLE)
    assert survivor["matched"] == 2 and survivor["consistent"]
    evaluation = check(client.post(BASE + "/evaluate", json={**body, "program": DOUBLE}))
    assert evaluation == survivor
    rejected = check(client.post(BASE + "/evaluate", json={**body, "program": FIXED}))
    assert rejected["matched"] == 1 and not rejected["consistent"]
    run = {"scene": body["scene"], "program": survivor["program"], "targets": ["BLD-003"]}
    preview = check(client.post("/api/programs/preview", json=run))
    result, = preview["results"]
    assert result["after"] == {**result["before"], "height": 122}
    assert check(client.get("/api/scene")) == original
    saved = check(client.post("/api/programs/execute", json={**run, "previewId": preview["traceId"]}))["scene"]
    assert [d["type"] for d in saved["demonstrations"]] == ["update", "update", "program"]
    assert check(client.get(BASE + "/demonstrations"))["eligible"] == saved["demonstrations"][:2]
    program_id = saved["demonstrations"][-1]["id"]
    check(client.post(BASE + "/discover", json={"sessionId": body["sessionId"], "demonstrationIds": [program_id]}), 422)


def test_previous_manual_examples_and_session_isolation(client):
    prepared = selection(client)
    scene = check(client.put("/api/scene", json=prepared["scene"]))
    session = check(client.post(BASE + "/sessions", json={"scene": scene}), 201)
    assert session["id"] != prepared["sessionId"]
    ids = prepared["demonstrationIds"]
    one = {"sessionId": session["id"], "demonstrationIds": ids[:1], "program": FIXED}
    assert check(client.post(BASE + "/evaluate", json=one))["consistent"]
    both = {**one, "sessionId": prepared["sessionId"], "demonstrationIds": ids}
    assert not check(client.post(BASE + "/evaluate", json=both))["consistent"]
    assert check(client.post(BASE + "/evaluate", json=one))["consistent"]
    assert check(client.get("/api/scene")) == scene


def test_manual_filter_excludes_history_and_explains_unsupported(client):
    old = default_scene().buildings[0]
    new = old.model_copy(update={"height": 100.0})
    painted = new.model_copy(update={"color": "#abcdef"})
    actions = [
        make_action("update", old, new), make_action("undo", new, old),
        make_action("redo", old, new), make_action("update", new, painted),
        make_action("delete", painted, None),
    ]
    for action in actions:
        check(client.post("/api/demonstrations", json=action.model_dump(mode="json")), 201)
    report = check(client.get(BASE + "/demonstrations"))
    assert [a["id"] for a in report["eligible"]] == [actions[0].id]
    assert [a["id"] for a in report["unsupported"]] == [a.id for a in actions[3:]]
    assert all(a["reason"] for a in report["unsupported"])
    session = check(client.post(BASE + "/sessions", json={}), 201)
    for action in actions[1:]:
        body = {"sessionId": session["id"], "demonstrationIds": [action.id]}
        check(client.post(BASE + "/discover", json=body), 422)


def test_empty_duplicate_missing_and_oversized_selections(client):
    body = selection(client)
    for ids in ([], ["missing"], [body["demonstrationIds"][0]] * 2, [str(i) for i in range(25)]):
        message = check(client.post(BASE + "/discover", json={**body, "demonstrationIds": ids}), 422)
        assert "demonstration" in message["detail"].lower()
    check(client.post(BASE + "/discover", json={**body, "sessionId": "unknown"}), 404)
    check(client.post(BASE + "/evaluate", json={**body, "program": {"op": "SCRIPT"}}), 422)
    check(client.post(BASE + "/discover", json={**body, "confidence": 99}), 422)


def test_discovery_rejects_mixed_targets_and_non_numeric_programs(client):
    body = selection(client)
    scene = body["scene"]
    old = default_scene().buildings[2]
    new = old.model_copy(update={"width": old.width + 2})
    width_edit = make_action("update", old, new)
    scene["buildings"][2] = new.model_dump()
    scene["demonstrations"].append(width_edit.model_dump(mode="json"))
    mixed = {**body, "demonstrationIds": [*body["demonstrationIds"], width_edit.id]}
    assert "same property" in check(client.post(BASE + "/discover", json=mixed), 422)["detail"]
    paint = {"op": "SET_COLOR", "color": "#123456"}
    check(client.post(BASE + "/evaluate", json={**body, "program": paint}), 422)
    assert check(client.get("/api/demonstrations")) == []


def test_forged_or_stale_snapshots_rejected(client):
    body = selection(client)
    scene = body["scene"]
    scene["buildings"][0]["width"] += 1
    check(client.post(BASE + "/sessions", json={"scene": scene}), 409)
    check(client.post(BASE + "/discover", json=body), 409)
    scene["buildings"][0]["width"] -= 1
    check(client.put("/api/scene", json=scene))
    check(client.post(BASE + "/discover", json=body), 409)
    check(client.post(BASE + "/rules", json={**body, "name": "Stale", "program": DOUBLE}), 409)
    assert check(client.get(BASE + "/rules")) == []


def test_discovered_library_checks_provenance_and_survives_restart(client, tmp_path):
    body = {**selection(client), "program": DOUBLE, "name": "  Double height  "}
    before = check(client.get("/api/scene"))
    check(client.post(BASE + "/rules", json={**body, "name": " "}), 422)
    check(client.post(BASE + "/rules", json={**body, "program": FIXED}), 422)
    # A hand-authored equivalent may work, but was never enumerated.
    sequence = {"op": "SEQUENCE", "steps": [DOUBLE]}
    check(client.post(BASE + "/rules", json={**body, "program": sequence}), 422)
    assert check(client.get(BASE + "/rules")) == []
    saved = check(client.post(BASE + "/rules", json=body), 201)
    assert saved["program"] == DOUBLE and saved["name"] == "Double height"
    assert saved["sessionId"] == body["sessionId"] and saved["demonstrationIds"] == body["demonstrationIds"]
    assert saved["pseudocode"] == "SET_HEIGHT(height × 2)"
    assert check(client.get("/api/scene")) == before
    with TestClient(create_app(tmp_path / "studio.sqlite3")) as restarted:
        assert check(restarted.get(BASE + "/rules")) == [saved]
        assert check(restarted.get(BASE + "/rules/" + saved["id"])) == saved
        assert check(restarted.get("/api/programs")) == []
        check(restarted.get(BASE + "/rules/unknown"), 404)


def test_concurrent_save_blocks_stale_discovery(tmp_path):
    store = SceneStore(tmp_path / "concurrent.sqlite3")
    store.initialize()
    snapshot = store.load()
    store.start_teaching("before", snapshot.revision)
    store.commit(snapshot, snapshot.revision)
    with pytest.raises(Conflict):
        store.start_teaching("stale", snapshot.revision)
    with pytest.raises(Conflict):
        store.add_discovered_rule("stale", "{}", snapshot.revision)
    assert store.has_session("before") and not store.has_session("stale")
    assert store.discovered_rules() == []

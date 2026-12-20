"""HTTP persistence, concurrency and isolation of hypothetical clarification evidence."""

import pytest
from fastapi.testclient import TestClient

from app.demonstrations import make_action
from app.dsl import Program, interpret
from app.generator import default_scene
from app.main import create_app
from app.models import Building, Scene
from app.store import Conflict, SceneStore

ROOT = "/api/intelligence"
ACTIVE = ROOT + "/active"


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "active.sqlite3")) as session:
        yield session


def check(response, status=200):
    assert response.status_code == status, response.text[:500]
    return response.json()


def edit(scene, height):
    before = scene.buildings[0]
    after = before.model_copy(update={"height": float(height)})
    scene.buildings[0] = after
    scene.demonstrations.append(make_action("update", before, after))


def selection(client):
    scene = default_scene()
    edit(scene, 20)  # unrelated setup, deliberately unselected
    edit(scene, 40)
    session = check(client.post(ROOT + "/sessions", json={}), 201)
    return {"sessionId": session["id"], "demonstrationIds": [scene.demonstrations[-1].id],
            "scene": scene.model_dump(mode="json")}


def start(client, body=None):
    return check(client.post(ACTIVE, json=body or selection(client)), 201)


def path(state):
    return ACTIVE + "/" + state["id"]


def question(state):
    return {"version": state["version"], "questionId": state["question"]["id"]}


def doubling(state):
    return next(c for c in state["survivors"] if c["pseudocode"] == "SET_HEIGHT(height × 2)")


def choose_double(client, state):
    candidate = doubling(state)
    outcome = next(o for o in state["question"]["outcomes"] if candidate["id"] in o["candidateIds"])
    vote = {**question(state), "outcomeId": outcome["id"]}
    return check(client.post(path(state) + "/answer", json=vote))


def test_resume_confirm_save_and_preview_without_city_changes(client, tmp_path):
    initial = check(client.get("/api/scene"))
    evidence = selection(client)
    state = start(client, evidence)
    route = path(state)
    assert state["status"] == "question"
    assert state["demonstrations"] == evidence["scene"]["demonstrations"][1:]
    assert check(client.get(route)) == state
    result = choose_double(client, state)
    assert result["version"] == state["version"] + 1
    assert result["status"] == "resolved" and len(result["survivors"]) == 1
    assert doubling(result)["id"] == doubling(state)["id"]
    assert len(result["eliminated"]) == len(state["survivors"]) - 1
    assert len(result["answers"]) == 1 and result["history"]
    with TestClient(create_app(tmp_path / "active.sqlite3")) as reopened:
        assert check(reopened.get(route)) == result
        assert check(reopened.get(route + "/history")) == result["history"]
        assert check(reopened.get(ACTIVE)) == [{
            "id": state["id"], "sessionId": state["sessionId"], "version": result["version"],
            "status": "resolved", "surviving": 1, "answers": 1,
        }]
        save = {"version": result["version"], "candidateId": doubling(result)["id"], "name": " Double "}
        check(reopened.post(route + "/save", json={**save, "version": state["version"]}), 409)
        check(reopened.post(route + "/save", json={**save, "candidateId": result["eliminated"][0]["id"]}), 422)
        check(reopened.post(route + "/save", json={**save, "name": " "}), 422)
        assert check(reopened.get(ROOT + "/rules")) == []
        rule = check(reopened.post(route + "/save", json=save), 201)
        assert rule["program"] == doubling(result)["program"] and rule["name"] == "Double"
        assert rule["sessionId"] == evidence["sessionId"]
        assert rule["demonstrationIds"] == evidence["demonstrationIds"]
        assert check(reopened.get(ROOT + "/rules")) == [rule]
        assert check(reopened.get(route)) == result
        # The standard preview sees a different building value and must stay read-only.
        unseen = default_scene()
        edit(unseen, 45)
        run = {"program": rule["program"], "targets": ["BLD-001"], "scene": unseen.model_dump(mode="json")}
        preview = check(reopened.post("/api/programs/preview", json=run))
        assert preview["results"][0]["after"]["height"] == 90
    assert check(client.get("/api/scene")) == initial
    assert check(client.get("/api/demonstrations")) == []


def test_saved_and_pending_evidence_replay(client):
    body = selection(client)
    saved = check(client.put("/api/scene", json=body.pop("scene")))
    previous = start(client, body)
    assert previous["demonstrations"] == saved["demonstrations"][1:]
    pending = Scene.model_validate(saved)
    edit(pending, 80)
    body["scene"] = pending.model_dump(mode="json")
    body["demonstrationIds"].append(pending.demonstrations[-1].id)
    state = start(client, body)
    assert state["demonstrations"] == body["scene"]["demonstrations"][1:]
    assert state["status"] == "resolved" and state["question"] is None
    assert [c["id"] for c in state["survivors"]] == [doubling(previous)["id"]]
    body["scene"]["buildings"][0]["width"] += 1
    check(client.post(ACTIVE, json=body), 409)
    check(client.post(ACTIVE, json={**body, "sessionId": "unknown"}), 404)
    check(client.post(ACTIVE, json={**body, "demonstrationIds": []}), 422)
    check(client.get(ACTIVE + "/missing"), 404)
    assert len(check(client.get(ACTIVE))) == 2
    assert check(client.get("/api/scene")) == saved


def test_skip_next_stale_submissions_and_resume_order(client):
    state = start(client)
    second = start(client)
    assert [s["id"] for s in check(client.get(ACTIVE))] == [second["id"], state["id"]]
    route = path(state)
    skipped = check(client.post(route + "/skip", json=question(state)))
    assert skipped["survivors"] == state["survivors"] and not skipped["answers"]
    assert skipped["question"]["original"] != state["question"]["original"]
    assert [s["id"] for s in check(client.get(ACTIVE))] == [state["id"], second["id"]]
    next_state = check(client.post(route + "/next", json=question(skipped)))
    assert next_state["survivors"] == state["survivors"] and not next_state["answers"]
    assert next_state["question"]["id"] != skipped["question"]["id"]
    check(client.post(route + "/skip", json=question(skipped)), 409)
    stale_id = {**question(next_state), "questionId": state["question"]["id"]}
    check(client.post(route + "/skip", json=stale_id), 409)
    check(client.post(route + "/answer", json={**stale_id, "outcomeId": state["question"]["outcomes"][0]["id"]}), 409)
    assert check(client.get(route)) == next_state
    assert check(client.get(path(second))) == second


def test_undo_after_completion_restores_competition(client):
    state = start(client)
    route = path(state)
    result = choose_double(client, state)
    closed = check(client.post(route + "/complete", json={"version": result["version"]}))
    assert closed["status"] == "completed" and closed["question"] is None
    undone = check(client.post(route + "/undo", json={"version": closed["version"]}))
    assert undone["survivors"] == state["survivors"]
    assert not undone["answers"] and not undone["eliminated"] and undone["question"]
    assert check(client.get(route + "/history")) == undone["history"]
    assert check(client.get("/api/demonstrations")) == []


def test_corrected_outcome_is_separate_from_history(client):
    state = start(client)
    route = path(state)
    # Pick an unrepresented target on a line through the first demonstration.
    original = Building.model_validate(state["question"]["original"])
    options = [o["building"]["height"] for o in state["question"]["outcomes"]]
    target = next(y for slope in (-1, 0.25, 1.5, -0.125)
                  if 4 <= (y := 40 + slope * (original.height - 20)) <= 180 and y not in options)
    corrected = check(client.post(route + "/correct", json={**question(state), "correction": {"height": target}}))
    assert corrected["demonstrations"] == state["demonstrations"]
    assert len(corrected["answers"]) == 1
    assert corrected["survivors"]
    answer = corrected["answers"][0]
    assert answer["after"]["height"] == target and answer["outcomeId"] is None and answer["resynthesized"]
    for candidate in corrected["survivors"]:
        program = Program.model_validate(candidate["program"])
        assert interpret(program, original).after.height == pytest.approx(target, abs=1e-6)
    assert check(client.get(route)) == corrected
    assert check(client.get("/api/demonstrations")) == []


def test_invalid_answers_preserve_session(client):
    state = start(client)
    route = path(state)
    q = question(state)
    for patch in ({}, {"width": 10}, {"height": 181}, {"height": True}, {"height": "50"}, {"script": 1}):
        check(client.post(route + "/correct", json={**q, "correction": patch}), 422)
    check(client.post(route + "/answer", json={**q, "outcomeId": "unknown"}), 422)
    check(client.post(route + "/answer", json=q), 422)
    check(client.post(route + "/undo", json={"version": state["version"]}), 422)
    check(client.post(route + "/skip", json={**q, "version": True}), 422)
    check(client.post(route + "/skip", json={**q, "survivors": []}), 422)
    check(client.post(route + "/complete", json={}), 422)
    assert check(client.get(route)) == state
    assert check(client.get("/api/demonstrations")) == []


def test_sqlite_rejects_lost_updates_and_discarded_evidence(client, tmp_path):
    state = start(client)
    store = SceneStore(tmp_path / "active.sqlite3")
    key, version = state["id"], state["version"]
    old = store.active_snapshot(key)
    summary, = store.active_summaries()
    changed = check(client.post(path(state) + "/skip", json=question(state)))
    with pytest.raises(Conflict):
        store.advance_active(key, version + 1, old, summary, version)
    with pytest.raises(Conflict):
        store.add_confirmed_rule("superseded", "{}", key, version)
    with pytest.raises(Conflict):
        store.create_active("stale", version, old, summary, 99)
    assert check(client.get(path(state))) == changed
    assert len(check(client.get(ACTIVE))) == 1
    assert check(client.get(ROOT + "/rules")) == []

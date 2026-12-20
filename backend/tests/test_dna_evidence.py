"""Function DNA imports evidence exclusively from verified library records."""
from fastapi.testclient import TestClient
import pytest

from app.demonstrations import make_action
from app.generator import default_scene
from app.main import create_app

INTEL = "/api/intelligence"
DNA = "/api/functions"
COMPOSE = "/api/compositions"
DOUBLE = {
    "op": "SET_HEIGHT",
    "value": {"op": "MULTIPLY", "left": {"op": "BUILDING_HEIGHT"},
              "right": {"op": "CONSTANT", "value": 2}},
}


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "evidence.sqlite3")) as session:
        yield session


def check(response, expected=200):
    assert response.status_code == expected, response.text[:500]
    return response.json()


def teach(client):
    scene = default_scene()
    # Only the second edit is intentionally part of this lesson.
    for height in (20., 40.):
        before = scene.buildings[0]
        after = before.model_copy(update={"height": height})
        scene.buildings[0] = after
        scene.demonstrations.append(make_action("update", before, after))
    session = check(client.post(INTEL + "/sessions", json={}), 201)
    return dict(sessionId=session["id"], demonstrationIds=[scene.demonstrations[-1].id],
                scene=scene.model_dump(mode="json"))


def import_verified(client, rule):
    return check(client.post(DNA + "/discovered", json={"name": "Grow", "ruleId": rule["id"]}), 201)


def test_manual_variants_and_compositions_preserve_the_verified_original(client):
    original = check(client.get("/api/scene"))
    lesson = teach(client)
    rule = check(client.post(INTEL + "/rules", json={**lesson, "name": "Twice", "program": DOUBLE}), 201)
    learned = import_verified(client, rule)
    origin = learned["provenance"]
    assert learned["program"] == rule["program"] == DOUBLE
    assert origin["source"] == "discovered" and origin["ruleId"] == rule["id"]
    assert origin["sessionId"] == lesson["sessionId"]
    assert origin["demonstrationIds"] == lesson["demonstrationIds"]
    assert origin["activeId"] is None and origin["clarifications"] == []
    key = DNA + "/" + learned["id"]
    update = {"name": "Editable", "program": DOUBLE, "parameters": [
        {"name": "factor", "path": "value.right", "default": 2, "min": 0.25, "max": 3},
    ]}
    check(client.put(key + "?expected=1", json=update), 409)
    source = {"functionId": learned["id"], "version": 1, "args": {}}
    variant = check(client.post(DNA, json={**update, "derivedFrom": source}), 201)
    assert variant["provenance"]["source"] == "manual"
    assert variant["provenance"]["derivedFrom"] == source
    check(client.delete(key + "?expected=1"), 409)
    calls = [source, {"functionId": variant["id"], "version": 1, "args": {"factor": 1.5}}]
    combined = check(client.post(COMPOSE, json={"name": "Stack", "calls": calls}), 201)
    assert combined["provenance"]["source"] == "manual"
    assert combined["provenance"]["demonstrationIds"] == [] and combined["calls"] == calls
    preview = check(client.post(COMPOSE + "/preview", json={"calls": calls, "targets": ["BLD-002"]}))
    stage1, stage2 = preview["results"][0]["stages"]
    assert stage1["after"]["height"] == 106 and stage2["after"]["height"] == 159
    assert check(client.get(key)) == learned
    assert check(client.get(INTEL + "/rules/" + rule["id"])) == rule
    assert check(client.get("/api/scene")) == original


@pytest.mark.parametrize("method", ["answer", "correct"])
def test_active_import_retains_exact_evidence_after_undo_and_restart(client, tmp_path, method):
    lesson = teach(client)
    state = check(client.post(INTEL + "/active", json=lesson), 201)
    route = INTEL + "/active/" + state["id"]
    question = state["question"]
    candidate = next(c for c in state["survivors"] if c["program"] == DOUBLE)
    outcome = next(o for o in question["outcomes"] if candidate["id"] in o["candidateIds"])
    choice = ({"outcomeId": outcome["id"]} if method == "answer"
              else {"correction": {"height": question["original"]["height"] * 2}})
    answered = check(client.post(route + "/" + method, json={
        **choice, "questionId": question["id"], "version": state["version"],
    }))
    save = {"name": "Confirmed", "candidateId": candidate["id"]}
    check(client.post(route + "/save", json={**save, "version": state["version"]}), 409)
    rule = check(client.post(route + "/save", json={**save, "version": answered["version"]}), 201)
    assert rule["activeId"] == state["id"] and rule["activeVersion"] == answered["version"]
    assert rule["clarifications"] == answered["answers"]
    reverted = check(client.post(route + "/undo", json={"version": answered["version"]}))
    assert reverted["answers"] == []
    learned = import_verified(client, rule)
    provenance = learned["provenance"]
    assert provenance["activeId"] == state["id"] and provenance["activeVersion"] == answered["version"]
    assert provenance["demonstrationIds"] == lesson["demonstrationIds"]
    clarification, = provenance["clarifications"]
    assert clarification["questionId"] == question["id"]
    assert clarification["outcomeId"] == choice.get("outcomeId")
    assert clarification["before"] == question["original"]
    assert clarification["after"] == answered["answers"][0]["after"]
    assert clarification["after"]["height"] == clarification["before"]["height"] * 2
    with TestClient(create_app(tmp_path / "evidence.sqlite3")) as restarted:
        assert check(restarted.get(DNA + "/" + learned["id"])) == learned
        assert check(restarted.get(INTEL + "/rules/" + rule["id"])) == rule
        assert check(restarted.get("/api/demonstrations")) == []


def test_forged_ai_provenance_rejected_even_for_identical_manual_code(client):
    body = {"name": "Manual", "program": DOUBLE}
    for extra in ({"provenance": {"source": "discovered"}}, {"ruleId": "bogus"},
                  {"source": "discovered"}, {"demonstrationIds": ["x"]}, {"clarifications": []}):
        check(client.post(DNA, json={**body, **extra}), 422)
    check(client.post(DNA + "/discovered", json={"name": "Missing", "ruleId": "bogus"}), 404)
    check(client.post(DNA + "/discovered", json={**body, "ruleId": "bogus"}), 422)
    check(client.post(DNA, json={**body, "derivedFrom": {"functionId": "bogus", "version": 1}}), 404)
    assert check(client.get(DNA)) == []
    manual = check(client.post(DNA, json=body), 201)
    assert manual["provenance"]["source"] == "manual" and not manual["provenance"]["demonstrationIds"]

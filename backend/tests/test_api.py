from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.generator import PARKING, PARKS, default_scene
from app.main import create_app
from app.store import Conflict, SceneStore


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "test.sqlite3")) as session:
        yield session


def edit(building, **patch):
    return {
        "id": "evt-1", "type": "update", "buildingId": building["id"],
        "timestamp": "2026-12-15T04:00:00.123Z",
        "before": building, "after": {**building, **patch},
        "changedProperties": list(patch),
    }


def test_generator():
    initial = default_scene()
    assert initial == default_scene()
    assert len(initial.buildings) == 76
    assert {b.category for b in initial.buildings} == {"Skyscraper", "Commercial", "Residential"}
    assert len({(b.x, b.z) for b in initial.buildings}) == 76
    for building in initial.buildings:
        block = (round(building.x / 82) * 82, round(building.z / 82) * 82)
        assert block not in PARKING | PARKS
        assert abs(building.x - block[0]) + building.width / 2 < 32
        assert abs(building.z - block[1]) + building.depth / 2 < 32


def test_save_restart_undo_redo_reset(client, tmp_path):
    assert client.get("/api/health").json() == {"status": "ok"}
    initial = client.get("/api/scene").json()
    change = edit(initial["buildings"][0], height=40, color="#225588")
    undo = {**change, "id": "evt-2", "type": "undo",
            "before": change["after"], "after": change["before"]}
    redo = {**change, "id": "evt-3", "type": "redo"}
    payload = {
        **initial, "demonstrations": [change, undo, redo],
        "buildings": [change["after"], *initial["buildings"][1:]],
    }
    saved = client.put("/api/scene", json=payload)
    assert saved.status_code == 200
    assert saved.json()["revision"] == 1
    with TestClient(create_app(tmp_path / "test.sqlite3")) as restarted:
        assert restarted.get("/api/scene").json() == saved.json()
        assert restarted.get("/api/demonstrations").json() == saved.json()["demonstrations"]
        assert restarted.put("/api/scene", json=payload).status_code == 409
        assert restarted.post("/api/reset", json={"revision": 0}).status_code == 409
        reset = restarted.post("/api/reset", json={"revision": 1})
        assert reset.json() == {**initial, "revision": 2}
    assert client.get("/api/scene").json() == reset.json()


def test_building_routes_generate_history(client):
    building = {**client.get("/api/buildings/BLD-001").json(), "id": "new"}
    route = "/api/buildings/new"
    assert client.post("/api/buildings", json=building).status_code == 201
    assert client.post("/api/buildings", json=building).status_code == 409
    assert client.put(route, json=building).status_code == 409
    updated = {**building, "rotation": -45}
    assert client.put(route, json=updated).status_code == 200
    assert client.get(route).json() == updated
    assert client.delete(route).status_code == 200
    assert client.get(route).status_code == 404
    history = client.get("/api/demonstrations").json()
    assert [a["type"] for a in history] == ["create", "update", "delete"]
    assert len({a["id"] for a in history}) == 3
    assert history[0]["before"] is None
    assert history[1]["before"] == building
    assert history[1]["after"] == history[2]["before"] == updated
    assert history[1]["changedProperties"] == ["rotation"]
    assert history[2]["after"] is None
    assert all(datetime.fromisoformat(a["timestamp"]).tzinfo for a in history)


def test_demos_apply_and_preserve_history(client):
    original = client.get("/api/scene").json()
    action = edit(original["buildings"][0], height=70)
    saved = client.post("/api/demonstrations", json=action)
    assert saved.status_code == 201
    assert saved.json()["buildings"][0] == action["after"]
    assert client.post("/api/demonstrations", json=action).status_code == 409
    assert client.post("/api/demonstrations", json={**action, "id": "evt-2"}).status_code == 409
    assert client.put("/api/scene", json={**original, "revision": 1}).status_code == 409
    assert client.get("/api/scene").json() == saved.json()


@pytest.mark.parametrize("field,value", [
    ("width", 61), ("height", "40"), ("rotation", -361), ("x", 230.1),
    ("depth", True), ("name", "  "), ("category", "Unknown"), ("color", "#bad"),
    ("unknown", 0), ("id", "invalid/id"),
])
def test_reject_invalid_building(client, field, value):
    building = client.get("/api/buildings/BLD-001").json()
    response = client.post("/api/buildings", json={**building, field: value})
    assert response.status_code == 422


@pytest.mark.parametrize("patch", [
    {"changedProperties": ["height", "height"]}, {"timestamp": "2026-12-15T12:00:00"},
    {"buildingId": "other"}, {"type": "delete"}, {"type": "create"}, {"after": None},
])
def test_reject_invalid_demo(client, patch):
    building = client.get("/api/buildings/BLD-001").json()
    action = {**edit(building, height=40), **patch}
    assert client.post("/api/demonstrations", json=action).status_code == 422


def test_no_silent_geometry_changes_or_fabricated_undo(client):
    initial = client.get("/api/scene").json()
    missing = {**initial, "buildings": initial["buildings"][1:]}
    assert client.put("/api/scene", json=missing).status_code == 409
    action = {**edit(initial["buildings"][0], height=40), "type": "undo"}
    assert client.post("/api/demonstrations", json=action).status_code == 409
    assert client.get("/api/scene").json() == initial


def test_sqlite_rejects_concurrent_overwrite(tmp_path):
    store = SceneStore(tmp_path / "snapshot.sqlite3")
    store.initialize()
    stale = store.load()
    store.commit(stale, expected_revision=0)
    with pytest.raises(Conflict):
        store.commit(stale, expected_revision=0)

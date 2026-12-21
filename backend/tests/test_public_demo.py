"""The public entry point must never inherit the operator's project."""
from hashlib import sha256
from time import monotonic, sleep

from fastapi.testclient import TestClient
import pytest

from app.public_demo import BODY_LIMIT, COOKIE, IDLE_SECONDS, VIEW_SECONDS, PublicDemo


ORIGIN = "https://demo.example"
HEADERS = {"origin": ORIGIN}


@pytest.fixture
def demo(tmp_path, monkeypatch):
    private = tmp_path / "private.sqlite3"
    private.write_bytes(b"untouched private project")
    monkeypatch.setenv("PARADOX_DB", str(private))
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html>Demo</html>")
    app = PublicDemo(dist=dist, capacity=2)
    yield app
    assert private.read_bytes() == b"untouched private project"


def client(app):
    return TestClient(app, base_url=ORIGIN, headers=HEADERS)


def test_launch_check_is_stateless_and_only_assets_are_immutable(demo):
    assets = demo.dist / "assets"
    assets.mkdir()
    (assets / "index-12345678.js").write_text("export {}")
    with client(demo) as api:
        remote = {"Origin": "https://dk2328.github.io", "Sec-Fetch-Site": "cross-site"}
        health = api.get("/api/health", headers=remote)
        assert health.headers["access-control-allow-origin"] == "*"
        assert "access-control-allow-credentials" not in health.headers
        assert "set-cookie" not in health.headers
        assert api.get("/").headers["cache-control"] == "no-cache"
        assert "immutable" in api.get("/assets/index-12345678.js").headers["cache-control"]
        assert "immutable" not in api.get("/assets/missing.js").headers.get("cache-control", "")
        blocked = api.get("/api/scene", headers=remote)
        assert blocked.status_code == 403 and "access-control-allow-origin" not in blocked.headers
        assert not demo.visitors
        scene = api.get("/api/scene")
        assert scene.status_code == 200 and "access-control-allow-origin" not in scene.headers


def test_isolated_visitor_sessions_and_storage_cleanup(demo):
    with client(demo) as api:
        assert api.get("/").text == "<html>Demo</html>"
        assert api.get("/api/health").json()["mode"] == "temporary-demo"
        assert api.get("/openapi.json").status_code == 404
        assert api.get("/api/functions").status_code == 401
        assert not demo.visitors
        first = api.get("/api/scene")
        assert first.headers["cache-control"] == "private, no-store"
        cookie = first.headers["set-cookie"].lower()
        assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie
        scene = first.json()
        assert len(scene["buildings"]) == 76 and not scene["demonstrations"]
        assert api.get("/api/intelligence/model").json()["available"]
        key = api.cookies[COOKIE]
        db = demo.visitors[key].db
        before = scene["buildings"][0]
        update = dict(before, height=41)
        response = api.put("/api/buildings/" + before["id"], json=update)
        assert response.status_code == 200 and response.json()["buildings"][0] == update
        api.cookies.clear()
        assert api.get("/api/scene").json() == scene
        assert api.cookies[COOKIE] != key
        api.cookies.clear()
        assert api.get("/api/scene").status_code == 503
        demo.visitors[key].touched -= IDLE_SECONDS + 1
        assert api.get("/api/scene").json() == scene
        assert not db.exists() and key not in demo.visitors
        remaining = [visitor.db for visitor in demo.visitors.values()]
    assert not any(path.exists() for path in remaining)


def test_public_limits_and_errors(demo):
    with client(demo) as api:
        api.get("/api/scene")
        endpoint = "/api/paradox/search"
        assert api.post(endpoint, headers={"origin": "https://other.example"}, json={}).status_code == 403
        assert api.post("/api/reset", content=b"payload").status_code == 415
        headers = {"content-type": "application/json"}
        assert api.put("/api/scene", content=b"x" * (BODY_LIMIT+1), headers=headers).status_code == 413
        assert api.put("/api/scene", content=b"[", headers=headers).status_code == 400
        assert api.post(endpoint, json={"budget": {"candidates":129}}).status_code == 422
        assert api.post("/api/repairs/search", json={"policy":{"timeoutMs":6001}}).status_code == 422
        assert api.post("/api/verification/jobs", json={"samples":65}).status_code == 422
        assert api.put("/api/scene", json={"buildings":[{}]*101}).status_code == 422
        for _ in range(3):
            assert api.post(endpoint, json={"budget": {"timeoutMs":4000}}).status_code == 422
        limited = api.post(endpoint, json={})
        assert limited.status_code == 429 and limited.headers["retry-after"] == "60"
        assert api.get("/api/health").status_code == 200


def test_public_repair_and_certificate_isolation(demo):
    def result(path):
        job = api.post(path[0], json=path[1]).json()
        until = monotonic() + 10
        while job["state"] == "running":
            assert monotonic() < until
            sleep(.01)
            job = api.get(path[2] + job["id"]).json()
        assert job["state"]=="done"
        return job

    with client(demo) as api:
        before = sha256(api.get("/api/scene").content).digest()
        fail = api.post("/api/paradox/analyze", json={"source":{"demo":"movement"}}).json()
        assert fail["status"] == "confirmed"
        job = result(("/api/repairs/search", {"reportId":fail["id"]}, "/api/repairs/jobs/"))
        run = api.get("/api/repairs/runs/" + job["resultId"]).json()
        c = run["candidates"][0]
        assert c["strategy"] == "reorder"
        job = result(("/api/verification/jobs", dict(runId=run["id"],candidateId=c["id"]),
                      "/api/verification/jobs/"))
        url = "/api/verification/reports/" + job["reportId"]
        proof = api.get(url).json()
        assert proof["solver"] == "unsat" and proof["status"] == "verified"
        assert sha256(api.get("/api/scene").content).digest() == before
        api.cookies.clear()
        api.get("/api/scene")
        assert api.get(url).status_code == 404
        assert api.get("/api/repairs/runs").json() == []


def test_temporary_notice_and_intelligence_limits(demo):
    (demo.dist / "index.html").write_text('<body><div id="root"></div></body>')
    with client(demo) as api:
        assert "Temporary demo" in api.get("/").text
        assert "Temporary demo" in api.get("/index.html").text
        assert not demo.visitors
        api.get("/api/scene")
        for _ in range(18):
            assert api.post("/api/intelligence/sessions", json={}).status_code == 201
        assert api.post("/api/intelligence/discover", json={}).status_code == 429
        assert api.get("/api/intelligence/model").status_code == 200
        assert api.post("/api/reset", headers={"sec-fetch-site":"cross-site"}, json={}).status_code == 403


def test_capacity_validation_and_local_headers(demo):
    with pytest.raises(ValueError):
        PublicDemo(dist=demo.dist, capacity=9)
    with TestClient(demo, base_url="http://127.0.0.1:8020") as api:
        assert "Secure" not in api.get("/api/scene").headers["set-cookie"]
        assert api.post("/api/scene", json={}).status_code == 403
        assert api.post("/api/paradox/analyze", json={"source":{"demo":"movement"}},
                        headers={"origin":"http://127.0.0.1:8020"}).json()["status"] == "confirmed"


def test_rejoin_when_full_and_end_only_current_generation(demo):
    with client(demo) as api:
        first = api.get("/api/scene")
        key = api.cookies[COOKIE]
        db = demo.visitors[key].db
        headers = {"X-Demo-Generation": first.headers["x-demo-generation"]}
        api.cookies.clear()
        second = api.get("/api/scene")
        other = api.cookies[COOKIE]
        assert second.headers["x-demo-generation"] != first.headers["x-demo-generation"]
        status = api.get("/api/availability", headers={"Sec-Fetch-Site": "cross-site"})
        assert status.json() == {"capacity": 2, "available": 0}
        assert status.headers["access-control-allow-origin"] == "*"
        assert "set-cookie" not in status.headers and "no-store" in status.headers["cache-control"]
        assert api.delete("/api/session", headers=headers).status_code == 401
        assert api.post("/api/reset", headers=headers, json={"revision": 0}).status_code == 401
        api.cookies.clear()
        full = api.get("/api/scene")
        assert full.status_code == 503 and full.headers["retry-after"] == "30"
        assert "set-cookie" not in full.headers
        api.cookies.set(COOKIE, key, domain="demo.example", path="/api")
        assert api.get("/api/scene").headers["x-demo-generation"] == headers["X-Demo-Generation"]
        assert api.get("/api/session", headers=headers).status_code == 200
        assert api.delete("/api/session", headers={**headers, "origin":"https://other.example"}).status_code == 403
        assert api.delete("/api/session").status_code == 401
        assert api.delete("/api/session", headers=headers).json() == {"ended": True}
        assert COOKIE not in api.cookies and not db.exists() and demo.visitors[other].db.exists()
        assert api.get("/api/availability").json()["available"] == 1
        assert api.get("/api/scene").status_code == 200 and api.cookies[COOKIE] not in (key, other)


def test_sweeper_reclaims_idle_without_traffic_and_spares_work(demo, monkeypatch):
    monkeypatch.setattr("app.public_demo.SWEEP_SECONDS", .01)
    with client(demo) as api:
        original = api.get("/api/scene")
        first = demo.visitors[api.cookies[COOKIE]]
        api.cookies.clear()
        scene = api.get("/api/scene")
        token = api.cookies[COOKIE]
        second = demo.visitors[token]
        assert api.post("/api/intelligence/sessions", json={}).status_code == 201
        assert second.edited
        first.touched -= VIEW_SECONDS + 1
        second.touched -= VIEW_SECONDS + 1
        deadline = monotonic() + 2
        while first.db.exists() and monotonic() < deadline:
            sleep(.02)
        assert not first.db.exists() and second.db.exists()
        assert len(second.app.state.worker_pools) == 3
        pool = second.app.state.worker_pools[-1]
        monkeypatch.setattr(pool, "running", lambda: True)
        second.touched -= IDLE_SECONDS
        headers = {"X-Demo-Generation": scene.headers["x-demo-generation"]}
        assert api.delete("/api/session", headers=headers).status_code == 409
        second.active = 1
        monkeypatch.setattr(pool, "running", lambda: False)
        assert api.delete("/api/session", headers=headers).status_code == 409
        second.active = 0
        assert api.get("/api/session", headers=headers).status_code == 401
        assert not second.db.exists()
        assert api.get("/api/scene").json() == original.json() and api.cookies[COOKIE] != token

"""A single evidence chain from manual updates through verified, approved repair."""
from fastapi.testclient import TestClient

from app.main import create_app
from test_paradox import create, search
from test_repair_api import approve, preview, read, scene, solve, target
from test_verification import run

INTEL = "/api/intelligence/"


def teach(api, name, buildings, edit, intended, *, clarify=False):
    session = read(api.post(INTEL+"sessions", json={}))
    ids = []
    for before in buildings:
        changed = read(api.put("/api/buildings/"+before["id"], json=edit(before)))
        event = changed["demonstrations"][-1]
        assert event["type"] == "update" and event["before"] == before
        ids.append(event["id"])
    lesson = dict(sessionId=session["id"], demonstrationIds=ids)
    result = read(api.post(INTEL+"discover", json=dict(lesson, mode="ml")))
    assert result["ranking"]["mode"] == "ml"
    choice = next(c for c in result["consistent"] if c["program"] == intended)
    assert choice["matched"] == len(ids)
    if clarify:
        state = read(api.post(INTEL+"active", json=lesson))
        path = INTEL+"active/"+state["id"]
        question = state["question"]
        answer = next(o for o in question["outcomes"] if choice["id"] in o["candidateIds"])
        assert answer["building"]["width"] == 2*question["original"]["width"]
        resolved = read(api.post(path+"/answer", json=dict(
            questionId=question["id"], outcomeId=answer["id"], version=state["version"])))
        assert len(resolved["survivors"]) < len(state["survivors"])
        rule = read(api.post(path+"/save", json=dict(
            name=name, candidateId=choice["id"], version=resolved["version"])))
        assert rule["clarifications"] == resolved["answers"]
    else:
        rule = read(api.post(INTEL+"rules", json=dict(lesson, name=name, program=choice["program"])))
    fn = read(api.post("/api/functions/discovered", json=dict(name=name, ruleId=rule["id"])))
    assert fn["program"] == intended and fn["provenance"]["demonstrationIds"] == ids
    return dict(functionId=fn["id"], version=fn["version"])


def test_learn_compose_break_repair_verify_and_apply(tmp_path):
    db = tmp_path/"flagship.sqlite3"
    with TestClient(create_app(db)) as api:
        buildings = scene(api)["buildings"]
        assert len(buildings) == 76
        width = {"op":"BUILDING_WIDTH"}
        move = teach(api, "MOVE_BY_WIDTH", buildings[2:4], lambda b: dict(b, x=b["x"]+b["width"]),
                     dict(op="MOVE", x=width, z=dict(op="CONSTANT", value=0)))
        expand = teach(api, "DOUBLE_WIDTH", buildings[4:5], lambda b: dict(b, width=2*b["width"]),
                       dict(op="SET_WIDTH", value=dict(op="MULTIPLY", left=width,
                            right=dict(op="CONSTANT", value=2))), clarify=True)
        city = scene(api)
        selected = target(city)
        assert selected["id"] not in {e["buildingId"] for e in city["demonstrations"]}
        fn = read(api.post("/api/compositions", json=dict(name="Move then expand", calls=[move,expand])))
        source = dict(calls=[dict(functionId=fn["id"], version=fn["version"])])
        requirement = create(api, dict(name="Move by final width", kind="finalWidth",
                                        scope={"ids":[selected["id"]]}))
        failure = search(api, source=source, rules=[requirement], method="z3")
        assert failure["status"] == "confirmed" and failure["replayed"]
        witness = failure["trace"]["original"][0]
        check = failure["trace"]["outcomes"][0]["check"]
        assert check["actual"] == check["magnitude"] == witness["width"]
        assert check["required"] == 2*witness["width"]
        assert solve(api, failure, move=False, resize=False)["status"] == "no_repair"
        repairs = solve(api, failure, resize=False)
        winner = repairs["candidates"][0]
        assert winner["strategy"] == "reorder" and winner["status"] == "validated"
        assert [op["origin"] for op in winner["operations"]] == [1,0]
        verified = run(api, runId=repairs["id"], candidateId=winner["id"])
        assert verified["status"] == "verified" and verified["solver"] == "unsat"
        assert verified["evidencePassed"] == len(verified["evidence"]) == 4
        assert {e["kind"] for e in verified["evidence"]} == {"manual","clarification"}
        assert verified["ruleHeads"][requirement["id"]] == requirement["version"]
        view = preview(api, repairs, city)
        assert scene(api) == city
        assert approve(api, repairs, city, view, approved=False).status_code == 422
        assert scene(api) == city
        applied = read(approve(api, repairs, city, view))["scene"]
        expected = dict(selected, width=2*selected["width"], x=selected["x"]+2*selected["width"])
        assert applied["buildings"] == [expected if b == selected else b for b in city["buildings"]]
        assert applied["demonstrations"][:-1] == city["demonstrations"]
        assert applied["demonstrations"][-1]["type"] == "program"
    with TestClient(create_app(db)) as restarted:
        assert scene(restarted) == applied
        assert read(restarted.get("/api/verification/reports/"+verified["id"])) == verified

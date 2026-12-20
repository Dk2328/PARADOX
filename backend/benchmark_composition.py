"""Local HTTP-layer checks with TestClient and a fresh project, including trace writes."""
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
import json

from fastapi.testclient import TestClient
from app.main import create_app


def check(client):
    initial = client.get("/api/scene").json()
    assert len(initial["buildings"]) == 76

    def save(name, program):
        res = client.post("/api/functions", json={"name":name, "program":program})
        res.raise_for_status()
        return {"functionId":res.json()["id"], "version":1, "args":{}}

    expand = save("Expand", {"op":"SET_WIDTH", "value":{"op":"MULTIPLY",
        "left":{"op":"BUILDING_WIDTH"}, "right":{"op":"CONSTANT","value":1.1}}})
    move = save("Move", {"op":"MOVE", "x":{"op":"BUILDING_WIDTH"}, "z":{"op":"CONSTANT","value":0}})
    results = {}
    for targets, count in ((["BLD-001"],1),(None,76)):
        for compare in (False,True):
            route = "compare" if compare else "preview"
            data = {"scene":initial, "targets":targets, "calls":[expand,move]}
            if compare:
                data["alternate"] = [move,expand]
            samples = []
            for i in range(12):
                start = perf_counter()
                response = client.post("/api/compositions/"+route, json=data)
                elapsed = 1000*(perf_counter()-start)
                response.raise_for_status()
                parsed = response.json()
                journeys = (parsed["a"] if compare else parsed)["results"]
                assert len(journeys)==count and all(len(r["stages"])==2 for r in journeys)
                if compare:
                    assert len(parsed["b"]["results"])==count
                    assert all(row["properties"]==["x"] for row in parsed["differences"])
                if i>=2:
                    samples.append(elapsed)
            results[f"{route}_{count}"] = {"samples":len(samples), "medianMs":round(median(samples),3),
                                          "maxMs":round(max(samples),3), "bytes":len(response.content)}
    assert client.get("/api/scene").json() == initial
    return results


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        with TestClient(create_app(Path(folder)/"benchmark.sqlite3")) as client:
            print(json.dumps(check(client),indent=2))

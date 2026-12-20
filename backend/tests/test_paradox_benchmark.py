"""The three methods must receive independent copies of the same tasks."""
from collections import defaultdict

import benchmark_paradox as benchmark


def test_benchmark_pairing_and_independent_truth(monkeypatch):
    inputs = defaultdict(dict)
    actual_search = benchmark.search

    def record(report):
        key = report.rules[0].name
        inputs[key][report.requested] = report.model_dump(exclude={"id","createdAt","requested"})
        return actual_search(report)

    monkeypatch.setattr(benchmark, "search", record)
    result = benchmark.run(details=True)

    assert len(inputs) == 20
    for arms in inputs.values():
        assert set(arms) == set(benchmark.METHODS)
        assert arms["random"] == arms["boundary"] == arms["z3"]

    safe = {"double then move", "exact ceiling", "height formula", "preserved category", "position control"}
    rows = result["rows"]
    assert len(rows) == len(inputs) * 3
    assert {r["task"] for r in rows if not r["failing"]} == safe
    fallback = {r["task"] for r in rows if r["requested"] != r["method"]}
    assert fallback == {"rotated footprint", "decimal scale"}
    for row in rows:
        assert row["failing"] == (row["task"] not in safe)
        assert row["valid"] <= row["tested"] <= benchmark.CANDIDATES
        assert row["replay"] == (row["status"] == "confirmed")
        if row["requested"] != row["method"]:
            assert (row["requested"], row["method"]) == ("z3", "boundary")
        elif row["requested"] == "z3":
            assert row["status"] == ("confirmed" if row["failing"] else "verified")
        else:
            assert row["status"] != "verified"

    for summary in result["commonDomain"].values():
        assert (summary["tasks"], summary["failing"], summary["fallback"]) == (18,13,0)
        assert summary["confirmed"] == summary["replaysPassed"]
        assert summary["discoveryRate"] == round(summary["confirmed"] / 13, 4)
    symbolic = result["allTasks"]["z3"]
    assert (symbolic["nativeConfirmed"], symbolic["verified"], symbolic["fallback"]) == (13,5,2)


def test_oracle_and_trials_keep_user_inputs_detached():
    report = next(benchmark.tasks())
    before = report.model_dump()
    witness = benchmark.oracle(report)
    assert witness and witness != report.templates
    for method in benchmark.METHODS:
        result = benchmark.trial(report, method, 0, True)
        assert result["status"] == "confirmed" and result["replay"]
    assert report.model_dump() == before

"""Check the benchmark's paired inputs, denominators and replay audit."""
from collections import Counter, defaultdict

import benchmark_repair as bench


def test_task_family_seed_and_counterexample_preconditions():
    tasks = list(bench.tasks())
    assert Counter(t[0] for t in tasks) == {"manual":10,"generated":10}
    assert len({name for _,name,_ in tasks}) == len(tasks)
    for i, (_,_,ctx) in enumerate(tasks):
        assert ctx.report.status == "confirmed" and ctx.report.replayed
        assert ctx.report.trace.outcomes[ctx.index].check.status == "violated"
        assert ctx.policy.seed == bench.SEED+i
        for k,v in bench.BUDGET.items():
            assert getattr(ctx.policy,k) == v

    def inputs(seed):
        return [(name,ctx.report.trace,ctx.operations) for name,ctx in bench.generated(seed)]

    assert inputs(bench.SEED) == inputs(bench.SEED)
    assert inputs(bench.SEED) != inputs(bench.SEED+1)


def test_benchmark_uses_identical_contexts_and_revalidates_successes(monkeypatch):
    # Use representative cases here. The standalone command times all 60 trials.
    cases = [t for t in bench.tasks() if t[1] in {
        "Order with evidence","Parameter with evidence","Protected expansion",
        "Locked placement and size","Height variant 1"}]
    before = [ctx.model_dump() for _,_,ctx in cases]
    seen = defaultdict(dict)
    real_search = bench.search

    def capture(ctx, mode):
        seen[ctx.report.id][mode] = ctx.model_dump()
        return real_search(ctx,mode=mode)

    monkeypatch.setattr(bench, "tasks", lambda: iter(cases))
    monkeypatch.setattr(bench, "search", capture)
    results = bench.run(details=True)
    assert len(seen) == len(cases)
    for arms in seen.values():
        assert arms["random"] == arms["bounded"] == arms["guided"]
    assert [ctx.model_dump() for _,_,ctx in cases] == before

    for mode, summary in results["methods"].items():
        rows = [r for r in results["trials"] if r["mode"]==mode]
        wins = [r for r in rows if r["status"]=="validated"]
        assert len(rows) == len(cases)
        assert wins and summary["successRate"] == len(wins)/len(rows)
        assert {"Protected expansion","Locked placement and size"} <= set(summary["unresolved"])
        assert summary["candidates"] == sum(r["candidates"] for r in rows)
        assert all(r["candidates"]<=bench.BUDGET["candidates"] for r in rows)
        assert all(0 <= r["firstMs"] <= r["elapsedMs"] and r["cost"] is not None for r in wins)
        assert all(r["firstMs"] is None and r["cost"] is None for r in rows if r not in wins)
        assert summary["validated"] == summary["replayed"] > 0
        assert summary["manualChecks"] == summary["manualPreserved"] > 0
        assert summary["clarificationChecks"] == summary["clarificationPreserved"]
        assert summary["attemptedEvidenceChecks"] >= summary["attemptedEvidenceViolations"] > 0
        assert summary["counterexamples"] == sum(r["counterexamples"] for r in rows)
        assert (summary["solverTimeoutRate"] is None) == (mode != "guided")

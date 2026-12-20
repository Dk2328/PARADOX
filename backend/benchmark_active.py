"""Paired simulation on local DSL programs. Run python benchmark_active.py --details."""

from argparse import ArgumentParser
from collections import Counter
import json
from random import Random
from statistics import mean, median
from time import perf_counter_ns

from app.demonstrations import make_action
from app.dsl import Program, interpret, pseudocode
from app.generator import default_scene
from app.intelligence.engine import MAX_CANDIDATES, MAX_CHECKS, Candidate, discover
from app.intelligence.enumeration import READ, binary, constant, offset
from app.intelligence.questions import equivalent, propose
from app.models import Building


STATE_BUDGET = 40
QUESTION_BUDGET = 8
METHODS = ("random", "information_gain")


def intended_program(field: str, family: str, rng: Random) -> Program:
    # The oracle is fixed before synthesis and never exposed to the selector.
    other = {"height": "width", "width": "depth", "depth": "height",
             "x": "width", "z": "depth", "rotation": "height"}
    relative = family in ("shift", "cross")
    if family == "shift":
        delta = rng.choice((-7, -5, 5, 7))
        expr = offset(READ[field], delta) if field in ("height", "width", "depth") else constant(delta)
    elif family == "cross":
        expr = READ[other[field]]
    elif family == "fixed":
        # Outside the starting ranges, so the recorded operation changes the state.
        expr = constant(rng.randint(31, 45) if field in ("height", "width", "depth") else rng.randint(80, 110))
    else:
        expr = binary(family, READ[field], constant(2))

    if field in ("x", "z"):
        axis = "z" if field == "x" else "x"
        raw = {"op": "MOVE" if relative else "SET_POSITION",
               field: expr, axis: constant(0) if relative else READ[axis]}
    elif field == "rotation":
        raw = {"op": "ROTATE", "value": expr if relative else binary("SUBTRACT", expr, READ[field])}
    else:
        raw = {"op": "SET_" + field.upper(), "value": expr}
    return Program.model_validate(raw)


def tasks(seed: int):
    rng = Random(seed)
    buildings = default_scene().buildings
    for field in ("height", "width", "depth", "x", "z", "rotation"):
        for family in ("fixed", "shift", "MULTIPLY", "DIVIDE", "cross"):
            height, width, depth = rng.sample(range(14, 31, 2), 3)
            x, z, angle = rng.sample([v for v in range(-60, 61, 5) if v], 3)
            original = Building.model_validate({
                **rng.choice(buildings).model_dump(), "height": height, "width": width, "depth": depth,
                "x": x, "z": z, "rotation": angle,
            })
            rule = intended_program(field, family, rng)
            edit = make_action("update", original, interpret(rule, original).after)
            pool = discover([edit]).consistent
            if not any(c.program == rule for c in pool):
                raise RuntimeError(f"Training search omitted the oracle {pseudocode(rule)}")
            yield original, rule, pool


def trial(original: Building, rule: Program, pool: list[Candidate], rng: Random | None) -> dict:
    live = list(pool)
    used, latency = [], []
    target = next(c.id for c in pool if c.program == rule)
    while len(live) > 1 and len(used) < QUESTION_BUDGET:
        start = perf_counter_ns()
        question = propose(live, original, used, budget=STATE_BUDGET, rng=rng)
        latency.append((perf_counter_ns() - start) / 1_000_000)
        if question is None:
            break
        # Answer via the executable oracle, including the UI's tolerance grouping.
        expected = interpret(rule, question.original).after
        choice = next(o for o in question.outcomes if target in o.candidateIds)
        if not equivalent(choice.building, expected):
            raise RuntimeError("The oracle's displayed alternative disagrees with its execution")
        remaining = [c for c in live if c.id in choice.candidateIds]
        if not 0 < len(remaining) < len(live):
            raise RuntimeError("A question did not partition the hypotheses")
        live = remaining
        used.append(question.original)
    if len(live) == 1 and live[0].program == rule:
        status = "exact"
    elif len(used) == QUESTION_BUDGET:
        status = "question_limit"
    else:
        status = "no_useful_question"
    return {"status": status, "answers": len(used), "eliminated": len(pool) - len(live), "latency_ms": latency}


def distribution(values: list) -> dict:
    return {"n": len(values), "mean": round(mean(values), 4) if values else None,
            "median": round(median(values), 4) if values else None}


def summarize(rows: list[dict]) -> dict:
    counts = Counter(r["status"] for r in rows)
    answers = [r["answers"] for r in rows]
    eliminated = sum(r["eliminated"] for r in rows)
    return {
        "questions_all_sessions": distribution(answers),
        "questions_exact_sessions": distribution([r["answers"] for r in rows if r["status"] == "exact"]),
        "answered": sum(answers), "eliminated": eliminated,
        "eliminated_per_answer": round(eliminated / sum(answers), 4) if sum(answers) else None,
        "exact_recoveries": counts["exact"], "unresolved": len(rows) - counts["exact"],
        "no_useful_question": counts["no_useful_question"], "question_limit": counts["question_limit"],
        "generation_ms": distribution([t for r in rows for t in r["latency_ms"][:r["answers"]]]),
        "all_proposal_calls_ms": distribution([t for r in rows for t in r["latency_ms"]]),
    }


def benchmark(seed: int, details: bool = False) -> dict:
    rows = []
    for i, (original, rule, pool) in enumerate(tasks(seed)):
        row = {"rule": pseudocode(rule), "initial": len(pool)}
        # Alternate method order. Each random trial has its own independent stream.
        for method in METHODS if i % 2 == 0 else reversed(METHODS):
            rng = Random(f"{seed}:question:{i}") if method == "random" else None
            row[method] = trial(original, rule, pool, rng)
        rows.append(row)
    report = {
        "seed": seed, "tasks": len(rows), "initial_hypotheses": distribution([r["initial"] for r in rows]),
        "limits": {"candidates": MAX_CANDIDATES, "checks": MAX_CHECKS,
                   "states_per_call": STATE_BUDGET, "questions": QUESTION_BUDGET},
        **{method: summarize([row[method] for row in rows]) for method in METHODS},
    }
    if details:
        report["trials"] = rows
    return report


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=4050)
    parser.add_argument("--details", action="store_true", help="Include paired outcomes and times for each task")
    args = parser.parse_args()
    print(json.dumps(benchmark(args.seed, args.details), indent=2))

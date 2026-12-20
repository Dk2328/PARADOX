"""Generation, task-level isolation and observed behavioural labels."""

from collections import Counter
from dataclasses import replace

from app.demonstrations import make_action
from app.dsl import Program, interpret
from app.generator import default_scene
from app.intelligence.engine import MAX_CANDIDATES, MAX_CHECKS, evaluate, validate
from app.intelligence.enumeration import READ, binary, constant, programs
from app.intelligence.ml.tasks import FAMILIES, Task, label, make_task
from app.intelligence.questions import AXES
from app.models import Action, Building


def numeric(building):
    return tuple(getattr(building, key) for key in AXES)


def shape(node):
    # Ignore parameter values, retaining only operation structure.
    return (node["op"], *(shape(child) for child in node.values() if isinstance(child, dict)))


def test_reproducible_executable_evidence_and_independent_probes():
    city = default_scene()
    snapshot = city.model_dump_json()
    categories, counts = set(), set()
    for i in range(100):
        task = make_task(i)
        assert task == make_task(i, seed=4050)
        assert task.actions != make_task(i, seed=4051).actions
        assert task.index == i and len(task.probes) == len(task.expected) >= 4
        validate(task.actions)
        counts.add(len(task.actions))
        assert Program.model_validate_json(task.intended.model_dump_json()) == task.intended
        for edit in task.actions:
            categories.add(edit.before.category)
            assert Action.model_validate_json(edit.model_dump_json()) == edit
            assert interpret(task.intended, edit.before).after == edit.after
        inputs = [a.before for a in task.actions] + task.probes
        assert len({b.id for b in inputs}) == len({numeric(b) for b in inputs}) == len(inputs)
        for before, expected in zip(task.probes, task.expected, strict=True):
            assert Building.model_validate_json(before.model_dump_json()) == before
            assert interpret(task.intended, before).after == expected
        assert label(task, task.intended) == "agreement"
    assert categories == {"Residential", "Commercial", "Skyscraper"}
    assert counts == {1, 2, 3}
    assert city.model_dump_json() == default_scene().model_dump_json() == snapshot


def test_split_boundaries_unique_examples_and_held_out_structure():
    seen, regular, stricter = set(), set(), set()
    for start in (0, 100, 7300):
        batch = [make_task(start + j, seed=7) for j in range(100)]
        assert Counter(t.split for t in batch) == {"train": 70, "validation": 10, "test": 10, "structure": 10}
        for split in ("train", "validation", "test"):
            assert {t.family for t in batch if t.split == split} == set(FAMILIES)
        for task in batch:
            # Compare actual numbers, independently of action and task IDs.
            signature = tuple((numeric(a.before), numeric(a.after)) for a in task.actions)
            assert signature not in seen
            seen.add(signature)
            assert (task.family == "affine") == (task.split == "structure")
            target = stricter if task.split == "structure" else regular
            target.add(shape(task.intended.model_dump()))
    assert stricter and stricter.isdisjoint(regular)


def height(value):
    return Program.model_validate({"op": "SET_HEIGHT", "value": value})


def test_labels_follow_behaviour_including_probe_failures_and_late_errors():
    base = default_scene().buildings[0]
    ref = READ["height"]
    double = height(binary("MULTIPLY", ref, constant(2)))

    def example(value):
        before = base.model_copy(update={"height": float(value)})
        return make_action("update", before, interpret(double, before).after)

    probes = [base.model_copy(update={"height": float(v)}) for v in (15, 35, 45, 50)]
    outputs = [interpret(double, b).after for b in probes]
    task = Task(0, "train", "multiply", [example(20)], double, probes, outputs)
    # Distinct syntax, same predictions. The oracle AST itself is never compared.
    halve_denominator = height(binary("DIVIDE", ref, constant(.5)))
    assert halve_denominator != double
    assert label(task, halve_denominator) == "agreement"
    assert label(task, height(constant(40))) == "spurious"
    unsafe = height(binary("SUBTRACT", binary("MULTIPLY", ref, constant(10)), constant(160)))
    assert label(task, unsafe) == "spurious"  # 20 → 40 succeeds, 15 → -10 is invalid
    assert label(task, height(constant(45))) == "incorrect"
    assert label(task, height(constant(181))) == "invalid"
    two = replace(task, actions=[*task.actions, example(30)])
    assert label(two, height(constant(40))) == "incorrect"
    assert label(two, height(binary("MULTIPLY", ref, constant(7)))) == "invalid"
    changes_width = Program.model_validate({"op": "SEQUENCE", "steps": [
        double.model_dump(), {"op": "SET_WIDTH", "value": constant(base.width + 1)},
    ]})
    assert label(task, changes_width) == "incorrect"


def test_real_candidate_pool_matches_symbolic_checks_and_keeps_missing_oracles():
    tasks = [make_task(i) for i in range(100)]
    missing = next(t for t in tasks if t.split == "structure" and len(t.actions) == 1)
    statuses = set()
    for task in [*tasks[:9], missing]:
        pool = list(programs(task.actions, min(MAX_CANDIDATES, MAX_CHECKS // len(task.actions))))
        if task is missing:
            assert task.intended not in pool
        for candidate in pool:
            status = label(task, candidate)
            statuses.add(status)
            result = evaluate(candidate, task.actions)
            assert result.consistent == (status in ("agreement", "spurious"))
            assert bool(result.invalid) == (status == "invalid")
    assert statuses == {"agreement", "spurious", "incorrect", "invalid"}

"""Verify the persistent function graph and its compiled DSL without a scene server."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import sqlite3

import pytest

from app.dna import Call, Definition, MAX_NESTING, Parameter, Provenance
from app.dna_store import Library, assert_current
from app.dsl import interpret
from app.generator import default_scene
from app.store import Conflict


def literal(value):
    return {"op": "CONSTANT", "value": value}


def adjust(field, op, value):
    return {"op": "SET_" + field, "value": {
        "op": op, "left": {"op": "BUILDING_" + field}, "right": literal(value),
    }}


GROW = adjust("HEIGHT", "MULTIPLY", 2)
ADD = adjust("HEIGHT", "ADD", 10)
WIDEN = adjust("WIDTH", "MULTIPLY", 2)
MOVE = {"op": "MOVE", "x": {"op": "BUILDING_WIDTH"}, "z": literal(0)}
FACTOR = Parameter(name="factor", path="value.right", default=2, min=0.25, max=3)


def call(item, **args):
    return Call(functionId=item.id, version=item.version, args=args)


@pytest.fixture
def library(tmp_path):
    lib = Library(tmp_path / "dna.sqlite3")
    lib.initialize()
    return lib


@pytest.fixture
def building():
    return default_scene().buildings[0].model_copy(update={"width": 20., "height": 20., "x": 10.})


def test_save_reopen_and_execute(library, building):
    item = library.save(Definition(name=" GROW ", description="Double height", program=GROW))
    assert item.name == "GROW" and item.valid and item.version == 1
    assert item.provenance == Provenance() and item.createdAt.tzinfo is not None
    assert item.reads == item.writes == ["height"]
    assert item.pseudocode == "SET_HEIGHT(height × 2)"
    restarted = Library(library.path)
    restarted.initialize()
    assert restarted.get(item.id) == restarted.get(item.id, 1) == item
    assert restarted.list() == [item]
    assert interpret(item.program, building).after.height == 40


def test_order_and_reuse(library, building):
    grow = library.save(Definition(name="Grow", program=GROW))
    add = library.save(Definition(name="Increase", program=ADD))
    forward, _ = library.compile([call(add), call(grow)])
    reverse, _ = library.compile([call(grow), call(add)])
    repeated, _ = library.compile([call(add), call(add), call(grow)])
    assert interpret(forward.program, building).after.height == 60
    assert interpret(reverse.program, building).after.height == 50
    assert interpret(repeated.program, building).after.height == 80
    assert building.height == 20


def test_dynamic_width_dependency_and_movement(library, building):
    widen = library.save(Definition(name="Double width", program=WIDEN))
    move = library.save(Definition(name="Move by width", program=MOVE))
    assert move.reads == ["width", "x", "z"] and move.writes == ["x", "z"]
    for order, x in (([widen, move], 50), ([move, widen], 30)):
        compiled, _ = library.compile([call(f) for f in order])
        dep, = compiled.dependencies
        assert dep.properties == dep.shared == ["width"]
        assert (dep.fromIndex, dep.toIndex) == (0, 1)
        assert interpret(compiled.program, building).after == building.model_copy(
            update={"width": 40., "x": float(x)})


def test_nonadjacent_read_read_and_write_write(library):
    def save(program):
        return call(library.save(Definition(name="Step", program=program)))
    a = save({"op": "SET_HEIGHT", "value": {"op": "BUILDING_WIDTH"}})
    b = save({"op": "SET_DEPTH", "value": {"op": "BUILDING_WIDTH"}})
    c = save({"op": "SET_HEIGHT", "value": literal(20)})
    plan, _ = library.compile([a, b, c])
    assert [d.model_dump() for d in plan.dependencies] == [
        dict(fromIndex=0, toIndex=1, properties=[], shared=["width"]),
        dict(fromIndex=0, toIndex=2, properties=["height"], shared=["height"]),
    ]


def test_branches_and_implicit_accesses_are_conservative(library, building):
    program = {
        "op": "IF", "condition": {"op": "BUILDING_TYPE_IS", "category": building.category},
        "then": {"op": "SCALE", "value": literal(1.25)},
        "otherwise": {"op": "SEQUENCE", "steps": [
            {"op": "ROTATE", "value": {"op": "POSITION_X"}},
            {"op": "SET_COLOR", "color": "#ff00aa"},
        ]},
    }
    f = library.save(Definition(name="Conditional", program=program))
    inner = library.save(Definition(name="Inner", calls=[call(f)]))
    assert f.reads == inner.reads == ["category", "depth", "height", "rotation", "width", "x"]
    assert f.writes == inner.writes == ["color", "depth", "height", "rotation", "width"]
    plan, _ = library.compile([call(inner)])
    result = interpret(plan.program, building)
    assert result.after.width == result.after.height == 25
    assert [s.op for s in result.steps] == ["IF", "SCALE"]


def test_parameters_bind_each_invocation_on_detached_trees(library, building):
    draft = Definition(name="Variable", program={"op": "SEQUENCE", "steps": [GROW]},
                       parameters=[FACTOR.model_copy(update={"path": "steps.0.value.right"})])
    grow = library.save(draft)
    before = building.model_copy(update={"height": 40.})
    plan, _ = library.compile([call(grow, factor=1.5)])
    assert interpret(plan.program, before).after.height == 60
    pair, _ = library.compile([call(grow, factor=1.5), call(grow, factor=0.5)])
    assert interpret(pair.program, before).after.height == 30
    assert library.get(grow.id) == grow and grow.program == draft.program
    for args in ({}, {"wrong": 2}, {"factor": 1, "extra": 2}, {"factor": 0}, {"factor": 3.1}):
        with pytest.raises(ValueError):
            library.compile([call(grow, **args)])
    for value in (True, "1.5", None, float("nan"), float("inf"), 1_000_001):
        with pytest.raises(ValueError):
            call(grow, factor=value)


def test_parameter_declarations_require_unique_exact_literal_paths():
    for patch in ({"name": "1invalid"}, {"min": 3}, {"default": 2.1}, {"path": "value.left"},
                  {"path": "value.right.value"}, {"path": "__class__"}, {"min": -1_000_001}):
        with pytest.raises(ValueError):
            Definition(name="Bad", program=GROW, parameters=[{**FACTOR.model_dump(), **patch}])
    for second in (FACTOR, FACTOR.model_copy(update={"name": "duplicatePath"})):
        with pytest.raises(ValueError):
            Definition(name="Bad", program=GROW, parameters=[FACTOR, second])
    link = Call(functionId="a", version=1)
    for fields in ({}, {"program": GROW, "calls": [link]}, {"calls": []},
                   {"calls": [link], "parameters": [FACTOR]}, {"program": {"op": "CUSTOM"}}):
        with pytest.raises(ValueError):
            Definition(name="Bad", **fields)


def test_nested_calls_reopen_and_respect_depth_bound(library, building):
    item = library.save(Definition(name="A", program=ADD))
    for i in range(MAX_NESTING):
        item = library.save(Definition(name=f"Level {i+1}", calls=[call(item)]))
    reopened = Library(library.path)
    plan, heads = reopened.compile([call(item)])
    assert len(heads) == MAX_NESTING + 1
    assert interpret(plan.program, building).after.height == 30
    with pytest.raises(ValueError, match="depth"):
        reopened.save(Definition(name="Too deep", calls=[call(item)]))
    assert len(reopened.list()) == MAX_NESTING + 1


def test_expansion_budget_covers_nested_and_unreachable_code(library):
    step = library.save(Definition(name="Simple", program=ADD))
    library.compile([call(step)] * 63)
    half = library.save(Definition(name="Many", calls=[call(step)] * 31))
    with pytest.raises(ValueError, match="instruction"):
        library.compile([call(half), call(half)])
    with pytest.raises(ValueError):
        library.compile([call(step)] * 64)
    nested = GROW
    for _ in range(13):
        nested = {"op": "IF", "condition": {"op": "BUILDING_TYPE_IS", "category": "Commercial"},
                  "then": ADD, "otherwise": nested}
    f = library.save(Definition(name="Deep IF", program=nested))
    with pytest.raises(ValueError, match="depth"):
        library.compile([call(f)])


def test_pinning_cycles_references_and_protected_history(library, building):
    original = library.save(Definition(name="A", program=GROW))
    parent = library.save(Definition(name="B", calls=[call(original)]))
    for target in (original, parent):
        with pytest.raises(ValueError, match="Circular"):
            library.save(Definition(name="A", calls=[call(target)]), original.id, 1)
    for bad in (Call(functionId="absent", version=1), Call(functionId=parent.id, version=2)):
        with pytest.raises(LookupError):
            library.save(Definition(name="Broken", calls=[bad]))
    edited = library.save(Definition(name="Revised", program=ADD), original.id, 1)
    assert edited.version == 2 and library.versions(original.id) == [edited, original]
    assert library.list() == [edited, parent]
    assert library.list(history=True) == [edited, parent, original]
    assert interpret(edited.program, building).after.height == 30
    nested, heads = library.compile([call(parent)])
    assert interpret(nested.program, building).after.height == 40
    assert heads == {original.id: 2, parent.id: 1}
    # A dependency from an older saved version must remain reproducible.
    library.save(Definition(name="B", program=ADD), parent.id, 1)
    with pytest.raises(Conflict, match="references"):
        library.delete(original.id, 2)
    library.delete(parent.id, 2)
    library.delete(original.id, 2)
    assert not library.list(history=True)


def test_frozen_discovery_and_derived_copy(library):
    origin = Provenance(source="discovered", sessionId="s", ruleId="r", demonstrationIds=["e1"])
    rule = library.save(Definition(name="Learned", program=GROW), provenance=origin)
    variant = Definition(name="My variant", program=GROW, parameters=[FACTOR])
    with pytest.raises(Conflict, match="immutable"):
        library.save(variant, rule.id, 1)
    with pytest.raises(ValueError):
        library.save(variant, provenance=origin)
    derived = library.save(variant, provenance=Provenance(derivedFrom=call(rule)))
    with pytest.raises(ValueError, match="arguments"):
        library.save(variant, provenance=Provenance(derivedFrom=call(derived)))
    with pytest.raises(ValueError, match="factor"):
        library.save(variant, provenance=Provenance(derivedFrom=call(derived, factor=9)))
    changed = library.save(Definition(name="Updated", program=ADD), derived.id, 1)
    assert changed.provenance.source == "manual" and changed.provenance.derivedFrom == call(rule)
    assert library.get(rule.id).provenance == origin
    with pytest.raises(Conflict):
        library.delete(rule.id, 1)
    library.delete(derived.id, 2)
    library.delete(rule.id, 1)


def test_historical_references_cannot_create_a_deletion_cycle(library):
    a = library.save(Definition(name="A", program=ADD))
    b = library.save(Definition(name="B", program=GROW))
    library.save(Definition(name="A", calls=[call(b)]), a.id, 1)
    with pytest.raises(ValueError, match="Circular"):
        library.save(Definition(name="B", calls=[call(a)]), b.id, 1)
    library.delete(a.id, 2)
    library.delete(b.id, 1)


def test_transitive_heads_stale_after_edit_or_removal(library):
    a = library.save(Definition(name="A", program=GROW))
    b = library.save(Definition(name="B", calls=[call(a)]))
    _, heads = library.compile([call(b)])
    library.save(Definition(name="Unrelated", program=ADD))
    with closing(sqlite3.connect(library.path)) as db:
        assert_current(db, heads)
        library.save(Definition(name="A", program=ADD), a.id, 1)
        with pytest.raises(Conflict):
            assert_current(db, heads)
        _, current = library.compile([call(b)])
        assert_current(db, current)
        library.delete(b.id, 1)
        with pytest.raises(Conflict):
            assert_current(db, current)


def test_concurrent_edits_have_one_winner(library):
    draft = Definition(name="A", program=GROW)
    item = library.save(draft)

    def edit(_):
        try:
            library.save(draft, item.id, 1)
        except Conflict:
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(edit, [1, 2])) == [False, True]
    with pytest.raises(Conflict):
        library.delete(item.id, 1)
    assert library.get(item.id).version == 2

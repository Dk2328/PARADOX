"""Z3 witnesses are deliberately checked outside the symbolic implementation."""
from concurrent.futures import ThreadPoolExecutor

from app.dsl import Program, interpret
from app.paradox.constraints import Constraint, evaluate
from app.paradox.domain import Domain
from app.paradox.engine import template
from app.paradox.symbolic import Query, solve


def rule(kind, **kwargs):
    return Constraint(id="r", name="Target", version=1, createdAt="2026-12-17T00:00:00Z",
                      kind=kind, **kwargs)


def literal(n):
    return {"op": "CONSTANT", "value": n}


WIDTH = {"op": "BUILDING_WIDTH"}
MOVE = {"op": "MOVE", "x": WIDTH, "z": literal(0)}
DOUBLE = {"op": "SET_WIDTH", "value": {"op": "MULTIPLY", "left": WIDTH, "right": literal(2)}}
INPUTS = [template("A"), template("B", 30)]


def query(steps, target, domain=Domain(), count=1, timeout=2000):
    programs = [Program.model_validate(s) for s in steps]
    result = solve(programs, [target], domain, INPUTS[:count], timeout)
    if result.status == "sat":
        before = result.buildings
        after = before
        checks = []
        for program in programs:
            after = [interpret(program, b).after for b in after]
            if target.timing == "each":
                checks.extend(evaluate(target, before, after))
        checks.extend(evaluate(target, before, after))
        assert any(c.status == "violated" for c in checks)
    else:
        assert not result.buildings
    return result


def test_width_order_discovers_multiple_inputs_and_replays():
    forward = [MOVE, DOUBLE]
    target = rule("finalWidth")
    witness = query(forward, target, Domain(width=(20,20), x=(10,10)))
    assert witness.status == "sat"
    b = witness.buildings[0]
    after = interpret(Program.model_validate({"op":"SEQUENCE", "steps":forward}), b).after
    assert (after.width, after.x - b.x) == (40, 20)
    assert evaluate(target, [b], [after])[0].magnitude == 20
    assert query(forward, target, Domain(width=(21,30))).status == "sat"
    assert query(forward, rule("originalWidth")).status == "unsat"
    assert query([DOUBLE, MOVE], target).status == "unsat"


def test_steps_and_invalid_intermediate_results():
    reset = {"op":"SET_WIDTH", "value":literal(20)}
    d = Domain(width=(20,20))
    assert query([DOUBLE, reset], rule("preserveDimensions"), d).status == "unsat"
    assert query([DOUBLE, reset], rule("preserveDimensions", timing="each"), d).status == "sat"
    # A program cannot recover from an illegal intermediate width.
    assert query([DOUBLE, reset], rule("preserveDimensions"), Domain(width=(31,60))).status == "empty"


def test_guarded_validity_scope_and_short_circuit():
    overflow = {"op":"MULTIPLY", "left":WIDTH, "right":literal(1_000_000)}
    decision = {"op":"OR", "left":{"op":"BUILDING_TYPE_IS", "category":"Commercial"},
                "right":{"op":"LESS_THAN", "left":overflow, "right":literal(0)}}
    step = {"op":"IF", "condition":decision, "then":MOVE,
            "otherwise":{"op":"SET_HEIGHT", "value":literal(0)}}
    q = query([step], rule("preservePosition", scope={"category":"Commercial"}))
    assert q.status == "sat"
    assert (q.buildings[0].category, q.buildings[0].material) == ("Commercial", "Composite")
    assert query([step], rule("preserveCategory", scope={"category":"Residential"})).status == "empty"


def test_scaled_width_spacing_and_overlap():
    step = {"op":"SET_WIDTH", "value":{"op":"MULTIPLY", "left":WIDTH, "right":literal(1.5)}}
    for target in [rule("spacing", limit=5), rule("noOverlap", scope={"ids":["B"]})]:
        assert query([step], target, count=2).status == "sat"
        assert query([step], target).status == "empty"


def test_spacing_uses_both_axes_including_exact_limit():
    # Pin independent solver variables to a 3-4-5 gap so that it cannot
    # instead find the easier counterexample with two coincident inputs.
    for limit, status in [(5, "unsat"), (5.5, "sat")]:
        q = Query(Domain(width=(10,10),depth=(10,10)), INPUTS, 2000)
        for b, x, z in zip(q.initial, [0,13], [0,14], strict=True):
            q.solver.add(b["x"].term == x, b["z"].term == z)
        target = rule("spacing", limit=limit)
        result = q.run([], [target])
        assert result.status == status
        if result.status == "sat":
            check = evaluate(target, result.buildings, result.buildings)[0]
            assert (check.actual, check.magnitude) == (5, 0.5)


def test_bounds_touching_and_restricted_area():
    d = Domain(width=(20,20),depth=(20,20),x=(0,0),z=(0,0))
    box = dict(minX=-10,maxX=10,minZ=-10,maxZ=10)
    assert query([],rule("district",box=box),d).status == "unsat"
    assert query([MOVE],rule("district",box=box),d).status == "sat"
    assert query([MOVE],rule("restricted",box=box),d).status == "unsat"
    assert query([],rule("restricted",box=box),d).status == "sat"
    assert query([MOVE],rule("position",box=box),d).status == "sat"


def test_formula_and_scale_use_original_state_and_exact_fractions():
    expr = {"op":"DIVIDE", "left":{"op":"BUILDING_HEIGHT"}, "right":literal(2)}
    step = {"op":"SCALE", "value":literal(0.5)}
    assert query([step],rule("heightFormula",expr=expr)).status == "unsat"
    assert query([step],rule("min",field="height",limit=10)).status == "sat"
    invalid = {"op":"MULTIPLY","left":WIDTH,"right":literal(1_000_000)}
    assert query([],rule("heightFormula",expr=invalid)).status == "unsupported"


def test_static_text_and_color_identity():
    changes_color = {"op":"SET_COLOR", "color":"#7296AE"}
    assert query([changes_color],rule("unchanged",field="color")).status == "sat"
    assert query([changes_color],rule("unchanged",field="material")).status == "unsat"


def test_unrepresentable_unapplicable_and_timeout_never_prove():
    rotated = Domain(rotation=(0,45))
    assert query([],rule("noOverlap"),rotated,2).status == "unsupported"
    assert query([{"op":"SCALE","value":literal(1.1)}],rule("preserveCategory")).status == "unsupported"
    assert query([],rule("preserveCategory",scope={"ids":["missing"]})).status == "empty"
    assert query([],rule("preserveCategory",enabled=False)).status == "empty"
    assert query([],rule("preserveCategory"),timeout=0).status == "unknown"


def test_parallel_contexts_do_not_share_state_or_mutate_templates():
    snapshots = [b.model_dump() for b in INPUTS]
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda steps: query(steps,rule("finalWidth")).status,
                                [[MOVE, DOUBLE], [DOUBLE, MOVE]] * 3))
    assert results == ["sat", "unsat"] * 3
    assert [b.model_dump() for b in INPUTS] == snapshots

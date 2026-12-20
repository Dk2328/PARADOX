from math import log2

import pytest

from app.demonstrations import make_action
from app.dsl import Program, interpret
from app.generator import default_scene
from app.intelligence.engine import discover, evaluate
from app.intelligence.questions import entropy, equivalent, information, partition, propose, variations
from app.models import Building


BASE = default_scene().buildings[0].model_copy(update={"height":20., "width":20.})


def examples():
    return [make_action("update", BASE, BASE.model_copy(update={"height":40.}))]


def trio():
    programs = {c.pseudocode:c for c in discover(examples()).consistent}
    return [programs[code] for code in ("SET_HEIGHT(height × 2)", "SET_HEIGHT(height + 20)", "SET_HEIGHT(40)")]


def test_three_way_split_and_deterministic_tie_breaking():
    candidates = trio()
    q = propose(candidates, BASE, [])
    assert q.gain == pytest.approx(log2(3))
    assert q.expectedEntropy == 0
    assert len(q.outcomes) == 3
    assert q.original == propose(trio(), BASE, []).original
    assert q.original.height != 20
    for c, outcome in zip(candidates, q.outcomes):
        assert outcome.building == interpret(c.program,q.original).after
        assert outcome.candidateIds == [c.id]
        assert c.status == "consistent" and c.matched == 1
    assert len({c.id for c in candidates}) == 3
    assert tuple(-v for v in candidates[0].score) == candidates[0].rank()


def test_information_gain_and_expected_entropy():
    assert entropy([1,1,1]) == pytest.approx(log2(3))
    assert entropy([1,0]) == 0
    _, remaining, gain = information([2,1])
    assert remaining == pytest.approx(2/3)
    assert information([1,1,1])[2] > gain > 0
    assert gain == pytest.approx(entropy([2,1]))
    assert information([3])[2] == 0


def test_cross_property_movement_and_grouping():
    action = make_action("update", BASE, BASE.model_copy(update={"x":BASE.x+20}))
    candidates = [c for c in discover([action]).consistent if c.pseudocode in ("MOVE(width, 0)", "MOVE(height, 0)")]
    assert len(candidates) == 2
    assert len(partition(candidates, BASE)) == 1
    q = propose(candidates, BASE, [])
    assert q.original.height != q.original.width
    assert len(q.outcomes) == 2


def test_equivalent_programs_are_grouped_but_retained():
    first, _, last = trio()
    other = evaluate(Program.model_validate({"op":"SET_HEIGHT","value":{"op":"ADD",
        "left":{"op":"BUILDING_HEIGHT"}, "right":{"op":"BUILDING_HEIGHT"}}}), examples())
    assert first.id != other.id
    assert propose([first,other],BASE,[]) is None
    q = propose([first,other,last],BASE,[])
    assert len(q.outcomes) == 2 and q.outcomes[0].candidateIds == [first.id,other.id]
    assert q.gain == pytest.approx(information([2,1])[2])
    assert equivalent(BASE,BASE.model_copy(update={"width":20.0000005}))
    assert not equivalent(BASE,BASE.model_copy(update={"width":20.000003}))


def test_no_unsafe_or_useless_questions_and_limited_search():
    candidates = trio()
    assert len(partition(candidates,BASE)) == 1
    assert partition(candidates,BASE.model_copy(update={"height":110.})) is None
    assert propose(candidates,BASE,[],budget=0) is None
    assert propose(candidates,BASE,list(variations(BASE))) is None
    assert propose(candidates[:1],BASE,[]) is None
    assert len(candidates) == 3
    with pytest.raises(ValueError):
        propose(candidates,BASE,[],budget=1000)


def test_extreme_valid_inputs_never_generate_bad_buildings():
    for edge in [dict(height=180,width=60,depth=60,x=230,z=-230,rotation=-360),
                 dict(height=4,width=6,depth=6,x=-230,z=230,rotation=360)]:
        original = Building.model_validate({**BASE.model_dump(),**edge})
        probes = list(variations(original))
        assert len(probes)==40
        for field in [*edge,"category"]:
            assert any(getattr(p,field)!=getattr(original,field) for p in probes)
        for probe in probes:
            assert Building.model_validate(probe.model_dump()) == probe

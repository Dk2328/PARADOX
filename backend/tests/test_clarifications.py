"""Focused state transitions in addition to the complete HTTP workflows."""
from math import log2

import pytest

from app.demonstrations import make_action
from app.dsl import interpret
from app.generator import default_scene
from app.intelligence import active
from app.intelligence.active import advance, begin, confirmed
from app.intelligence.questions import Question, partition


def initial():
    b = default_scene().buildings[0].model_copy(update={"height":20., "width":20.})
    return begin("lesson",[make_action("update",b,b.model_copy(update={"height":40.}))])


def test_named_three_way_hypotheses_on_exact_thirty_metre_probe():
    session = initial()
    by_code = {c.pseudocode:c for c in session.survivors}
    session.survivors = [by_code[k] for k in ("SET_HEIGHT(height × 2)", "SET_HEIGHT(height + 20)", "SET_HEIGHT(40)")]
    before = session.demonstrations[0].before.model_copy(update={"height":30.})
    groups = partition(session.survivors, before)
    assert [g.building.height for g in groups] == [60,50,40]
    session.question = Question(id="probe",original=before,outcomes=groups,entropy=log2(3),
                                expectedEntropy=0, gain=log2(3))
    result = advance(session,"answer",question_id="probe",outcome_id=groups[0].id)
    assert result.status == "resolved" and result.message == active.RESOLVED
    assert len(result.survivors) == 1
    assert [c.id for c in result.eliminated] == [c.id for c in session.survivors[1:]]
    assert all(c.status == "eliminated" for c in result.eliminated)
    with pytest.raises(ValueError):
        confirmed(result, result.eliminated[0].id)
    program = confirmed(result, result.survivors[0].id).program
    assert interpret(program,before.model_copy(update={"height":45.})).after.height == 90


def test_correction_outside_language_and_nested_undo():
    state = initial()
    new = advance(state,"correct",question_id=state.question.id,correction={"height":73})
    assert new.answers[-1].resynthesized and new.question
    assert confirmed(new,new.survivors[0].id).consistent
    failed = advance(new,"correct",question_id=new.question.id,correction={"height":99})
    assert failed.status=="unsupported" and not failed.survivors and failed.question is None
    assert "outside" in failed.message
    assert failed.answers[-1].resynthesized
    first = advance(failed,"undo")
    assert first.survivors==new.survivors and first.eliminated==new.eliminated
    second = advance(first,"undo")
    assert second.survivors==state.survivors and not second.eliminated and not second.answers


def test_budget_exhaustion_never_claims_resolution(monkeypatch):
    monkeypatch.setattr(active,"MAX_QUESTIONS",1)
    start = initial()
    result = advance(start,"skip",question_id=start.question.id)
    assert result.status=="ambiguous" and "budget" in result.message
    assert result.question is None and not result.answers
    assert result.survivors==start.survivors and len(result.survivors)>1

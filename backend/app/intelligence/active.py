"""Versioned, replayable clarification state, independent of the city and renderer."""
from typing import Literal
from uuid import uuid4

from ..dsl import ExecutionError, interpret
from ..models import Action, Building, Record
from .engine import MAX_CANDIDATES, MAX_CHECKS, Candidate, discover, evaluate
from .enumeration import programs
from .questions import AXES, Question, equivalent, propose

RESOLVED = "One consistent rule remains within the supported search space."
MAX_ANSWERS = 24
MAX_QUESTIONS = 80


class Stale(ValueError):
    pass


class Clarification(Record):
    questionId: str
    outcomeId: str | None
    before: Building
    after: Building
    changedProperties: list[str]
    previous: list[str]
    previouslyEliminated: list[str]
    resynthesized: bool = False


class Event(Record):
    operation: str
    version: int
    question: Question | None = None
    answer: Clarification | None = None
    remaining: int
    eliminated: int
    message: str


class Active(Record):
    id: str
    sessionId: str
    version: int = 0
    status: Literal["question", "resolved", "ambiguous", "unsupported", "completed"] = "ambiguous"
    message: str = ""
    demonstrations: list[Action]
    fields: list[str]
    survivors: list[Candidate]
    eliminated: list[Candidate] = []
    question: Question | None = None
    answers: list[Clarification] = []
    history: list[Event] = []


def _event(state: Active, operation: str, answer: Clarification | None = None):
    state.history.append(Event(operation=operation, version=state.version, question=state.question,
                               answer=answer, remaining=len(state.survivors),
                               eliminated=len(state.eliminated), message=state.message))


def _ask(state: Active):
    state.question = None
    if not state.survivors:
        state.status = "unsupported"
        state.message = ("No consistent program was found. The intended behavior may be outside "
                         "the supported language or search budget.")
        return
    if len(state.survivors) == 1:
        state.status, state.message = "resolved", RESOLVED
        return
    state.status = "ambiguous"
    state.message = ("The remaining rules could not be distinguished within the search budget. "
                     "Inspect them or return to teaching for another example.")
    if len(state.answers) >= MAX_ANSWERS or len(state.history) >= MAX_QUESTIONS:
        return
    used = [event.question.original for event in state.history if event.question]
    used.extend(a.before for a in state.demonstrations)
    state.question = propose(state.survivors, state.demonstrations[0].before, used)
    if state.question:
        state.status = "question"
        state.message = "Which result matches your intended change?"


def begin(session_id: str, actions: list[Action]) -> Active:
    initial = discover(actions)
    fields = [k for k in AXES if any(k in a.changedProperties for a in actions)]
    state = Active(id=str(uuid4()), sessionId=session_id, demonstrations=actions,
                   fields=fields, survivors=initial.consistent)
    _ask(state)
    _event(state, "start")
    return state


def _matches(c: Candidate, answer: Clarification) -> bool:
    try:
        return equivalent(interpret(c.program, answer.before).after, answer.after)
    except ExecutionError:
        return False


def _refine(state: Active, answer: Clarification):
    # Re-execute instead of trusting an option's membership or any client counts.
    live = []
    for c in state.survivors:
        if _matches(c, answer):
            live.append(c)
        else:
            state.eliminated.append(c.model_copy(update={"status":"eliminated", "consistent":False}))
    state.answers.append(answer)
    if not live and answer.outcomeId is None:
        # A corrected label can seed an affine expression that was impossible to
        # infer from just one original observation. Keep no-change labels too.
        answer.resynthesized = True
        evidence = [*state.demonstrations, *state.answers]
        cap = min(MAX_CANDIDATES, MAX_CHECKS // len(evidence))
        for program in programs(evidence, cap):
            candidate = evaluate(program, state.demonstrations)
            if candidate.consistent and all(_matches(candidate, a) for a in state.answers):
                live.append(candidate)
        live.sort(key=Candidate.rank)
    state.survivors = live
    _ask(state)


def _undo(state: Active):
    if not state.answers:
        raise ValueError("There is no clarification to undo.")
    last = state.answers.pop()
    # Restore the exact prior set, even after a correction introduced new trees.
    pool = {c.id:c for c in [*state.survivors, *state.eliminated]}
    state.survivors = [pool[key].model_copy(update={"status":"consistent", "consistent":True})
                       for key in last.previous]
    state.eliminated = [pool[key] for key in last.previouslyEliminated]
    old = next(e.question for e in state.history if e.question and e.question.id == last.questionId)
    state.question = old.model_copy(update={"id":str(uuid4())})
    state.status, state.message = "question", "Which result matches your intended change?"


def advance(state: Active, operation: str, *, question_id: str | None = None,
            outcome_id: str | None = None, correction: dict[str,float] | None = None) -> Active:
    q = state.question
    if operation in ("answer","correct","next","skip") and (not q or q.id != question_id):
        raise Stale("This question is no longer current. Reload the active session.")
    if state.status == "completed" and operation != "undo":
        raise Stale("The active session has been completed.")
    state = state.model_copy(deep=True)
    state.version += 1
    answer = None
    if operation in ("answer","correct"):
        if operation == "answer":
            option = next((item for item in q.outcomes if item.id == outcome_id), None)
            if not option or correction is not None:
                raise ValueError("Choose a listed outcome or supply a correction.")
            expected = option.building
        else:
            if (not correction or set(correction) != set(state.fields) or outcome_id is not None
                    or any(type(v) not in (float, int) for v in correction.values())):
                raise ValueError("Supply a numeric value for each target property only.")
            expected = Building.model_validate({**q.original.model_dump(), **correction})
        answer = Clarification(questionId=q.id, outcomeId=outcome_id, before=q.original,
                               after=expected, changedProperties=state.fields,
                               previous=[c.id for c in state.survivors],
                               previouslyEliminated=[c.id for c in state.eliminated])
        _refine(state, answer)
    elif operation in ("skip","next"):
        _ask(state)
    elif operation == "undo":
        _undo(state)
    elif operation == "complete":
        if not state.survivors:
            raise ValueError("There is no consistent rule to complete.")
        state.question = None
        state.status = "completed"
        state.message = RESOLVED if len(state.survivors)==1 else "Session closed with unresolved alternatives."
    else:
        raise ValueError("Unknown active learning operation.")
    _event(state, operation, answer)
    return state


def confirmed(state: Active, candidate_id: str) -> Candidate:
    candidate = next((c for c in state.survivors if c.id == candidate_id), None)
    if candidate and evaluate(candidate.program,state.demonstrations).consistent:
        if all(_matches(candidate,a) for a in state.answers):
            return candidate
    raise ValueError("Only a current consistent rule can be saved.")

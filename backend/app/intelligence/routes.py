"""Bind explicit manual evidence to the symbolic engine and saved rule library."""

from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import Field, field_validator

from ..demonstrations import verify_save
from ..models import Action, Identifier, Record, Scene
from ..programs import Definition, NamedProgram
from ..store import SceneStore
from .engine import MAX_EXAMPLES, Candidate, Search, discover, evaluate, unsupported_reason, search_with_stats
from .ml.ranker import Ranking, RequestMode, info
from .active import Active, Clarification, Event, Stale, advance, begin, confirmed


class TeachingSession(Record):
    id: Identifier


class WorkingCopy(Record):
    scene: Scene | None = None


class Unsupported(Record):
    id: Identifier
    reason: str


class Demonstrations(Record):
    eligible: list[Action]
    unsupported: list[Unsupported]


class Evidence(Record):
    sessionId: Identifier
    demonstrationIds: list[Identifier] = Field(max_length=MAX_EXAMPLES)

    @field_validator("demonstrationIds")
    @classmethod
    def distinct_examples(cls, ids):
        if not ids or len(ids) != len(set(ids)):
            raise ValueError(f"Choose 1 to {MAX_EXAMPLES} distinct manual demonstrations")
        return ids


class Selection(Evidence, WorkingCopy):
    pass


class DiscoveryRequest(Selection):
    mode: RequestMode = "default"


class DiscoveryReport(Search):
    ranking: Ranking


class CandidateRequest(Selection, Definition):
    pass


class SaveRequest(Selection, NamedProgram):
    pass


class DiscoveredRule(Evidence, NamedProgram):
    id: Identifier
    pseudocode: str
    activeId: Identifier | None = None
    activeVersion: int | None = None
    clarifications: list[Clarification] = []


class ActiveSummary(Record):
    id: Identifier
    sessionId: Identifier
    status: str
    version: int
    surviving: int
    answers: int


class Version(Record):
    version: int = Field(ge=0, strict=True)


class Current(Version):
    questionId: Identifier


class Choice(Current):
    outcomeId: Identifier


class Correction(Current):
    correction: dict[str, Annotated[float, Field(strict=True)]] = Field(min_length=1, max_length=2)


class SaveActive(Version):
    candidateId: Identifier
    name: str = Field(min_length=1, max_length=72, pattern=r"\S")


def summary(item: Active) -> str:
    return ActiveSummary(id=item.id, sessionId=item.sessionId, status=item.status, version=item.version,
                         surviving=len(item.survivors), answers=len(item.answers)).model_dump_json()


def intelligence_routes(store: SceneStore) -> APIRouter:
    router = APIRouter(prefix="/api/intelligence", tags=["Intelligence Studio"])

    def snapshot(working: Scene | None) -> Scene:
        saved = store.load()
        if working is None:
            return saved
        # Check the committed log prefix and replay pending manual changes,
        # just as the Rule Laboratory does. Never persist a teaching snapshot.
        verify_save(saved, working)
        return working

    def examples(body: Selection) -> tuple[list[Action], int]:
        if not store.has_session(body.sessionId):
            raise HTTPException(404, "Unknown teaching session. Start a new session.")
        scene = snapshot(body.scene)
        by_id = {a.id: a for a in scene.demonstrations}
        selected = []
        for key in body.demonstrationIds:
            if key not in by_id:
                raise HTTPException(422, f"Demonstration {key} is absent from this scene")
            action = by_id[key]
            reason = unsupported_reason(action)
            if reason:
                raise HTTPException(422, f"Demonstration {key} — {reason}")
            selected.append(action)
        return selected, scene.revision

    def search(actions: list[Action]) -> Search:
        try:
            return discover(actions)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    @router.post("/sessions", status_code=201)
    def start(body: WorkingCopy | None = None) -> TeachingSession:
        scene = snapshot(body.scene if body else None)
        session = TeachingSession(id=str(uuid4()))
        store.start_teaching(session.id, scene.revision)
        return session

    @router.get("/demonstrations")
    def demonstrations() -> Demonstrations:
        result = Demonstrations(eligible=[], unsupported=[])
        for action in store.load().demonstrations:
            if action.type in ("program", "undo", "redo"):
                continue
            reason = unsupported_reason(action)
            if reason:
                result.unsupported.append(Unsupported(id=action.id, reason=reason))
            else:
                result.eligible.append(action)
        return result

    @router.get("/model")
    def inspection() -> dict:
        return info()

    @router.post("/discover")
    def discover_rules(body: DiscoveryRequest) -> DiscoveryReport:
        actions, _ = examples(body)
        try:
            result, ranking = search_with_stats(actions,mode=body.mode)
            return DiscoveryReport(**dict(result),ranking=ranking)
        except ValueError as error:
            raise HTTPException(422,str(error)) from error

    @router.post("/evaluate")
    def evaluate_rule(body: CandidateRequest) -> Candidate:
        actions, _ = examples(body)
        try:
            return evaluate(body.program, actions)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    @router.post("/rules", status_code=201)
    def save_rule(body: SaveRequest) -> DiscoveredRule:
        actions, revision = examples(body)
        # Only a survivor from this exact search may bear the discovery label.
        # Never trust client-supplied match counts, code or an arbitrary AST.
        survivor = next((c for c in search(actions).consistent if c.program == body.program), None)
        if survivor is None:
            raise HTTPException(422, "Select a consistent hypothesis from this search")
        item = DiscoveredRule(
            id=str(uuid4()), name=body.name.strip(), program=survivor.program,
            pseudocode=survivor.pseudocode, sessionId=body.sessionId,
            demonstrationIds=body.demonstrationIds,
        )
        store.add_discovered_rule(item.id, item.model_dump_json(), revision)
        return item

    @router.get("/rules")
    def list_rules() -> list[DiscoveredRule]:
        return [DiscoveredRule.model_validate_json(data) for data in store.discovered_rules()]

    @router.get("/rules/{rule_id}")
    def get_rule(rule_id: Identifier) -> DiscoveredRule:
        rows = store.discovered_rules(rule_id)
        if not rows:
            raise HTTPException(404, "Discovered rule not found")
        return DiscoveredRule.model_validate_json(rows[0])

    @router.post("/active", status_code=201)
    def start_active(body: Selection) -> Active:
        actions, revision = examples(body)
        try:
            item = begin(body.sessionId, actions)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        store.create_active(item.id, item.version, item.model_dump_json(), summary(item), revision)
        return item

    @router.get("/active")
    def list_active() -> list[ActiveSummary]:
        return [ActiveSummary.model_validate_json(row) for row in store.active_summaries()]

    @router.get("/active/{key}")
    def get_active(key: Identifier) -> Active:
        row = store.active_snapshot(key)
        if row is None:
            raise HTTPException(404, "Active learning session not found")
        return Active.model_validate_json(row)

    @router.get("/active/{key}/history")
    def history(key: Identifier) -> list[Event]:
        return get_active(key).history

    def current(key: str, version: int) -> Active:
        item = get_active(key)
        if item.version != version:
            raise HTTPException(409, "Another answer changed this session. Reload the session.")
        return item

    def update(key: str, body: Version, op: str) -> Active:
        item = current(key, body.version)
        try:
            changed = advance(item, op, question_id=body.questionId if isinstance(body, Current) else None,
                              outcome_id=body.outcomeId if isinstance(body, Choice) else None,
                              correction=body.correction if isinstance(body, Correction) else None)
        except Stale as error:
            raise HTTPException(409, str(error)) from error
        except ValueError as error:
            raise HTTPException(422, str(error)[:320]) from error
        store.advance_active(key, changed.version, changed.model_dump_json(), summary(changed), item.version)
        return changed

    @router.post("/active/{key}/next")
    def next_question(key: Identifier, body: Current) -> Active:
        return update(key, body, "next")

    @router.post("/active/{key}/skip")
    def skip(key: Identifier, body: Current) -> Active:
        return update(key, body, "skip")

    @router.post("/active/{key}/answer")
    def answer(key: Identifier, body: Choice) -> Active:
        return update(key, body, "answer")

    @router.post("/active/{key}/correct")
    def correct(key: Identifier, body: Correction) -> Active:
        return update(key, body, "correct")

    @router.post("/active/{key}/undo")
    def undo_answer(key: Identifier, body: Version) -> Active:
        return update(key, body, "undo")

    @router.post("/active/{key}/complete")
    def complete(key: Identifier, body: Version) -> Active:
        return update(key, body, "complete")

    @router.post("/active/{key}/save", status_code=201)
    def save_confirmed(key: Identifier, body: SaveActive) -> DiscoveredRule:
        item = current(key, body.version)
        try:
            candidate = confirmed(item, body.candidateId)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        saved = DiscoveredRule(id=str(uuid4()), sessionId=item.sessionId, program=candidate.program,
                               name=body.name.strip(), pseudocode=candidate.pseudocode,
                               demonstrationIds=[a.id for a in item.demonstrations],
                               activeId=key, activeVersion=item.version, clarifications=item.answers)
        store.add_confirmed_rule(saved.id, saved.model_dump_json(), key, body.version)
        return saved

    return router

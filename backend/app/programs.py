"""The execution boundary. Only commit a complete, rechecked preview."""
from hashlib import sha256
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import Field, ValidationError, field_validator

from .demonstrations import make_action, verify_save
from .dsl import ExecutionError, Program, Result, interpret, pseudocode
from .models import Building, Identifier, Record, Scene
from .store import Conflict, SceneStore


class Definition(Record):
    program: Program


class NamedProgram(Definition):
    name: str = Field(min_length=1, max_length=72, pattern=r"\S")


class SavedProgram(NamedProgram):
    id: Identifier


class Targets(Record):
    # An explicit null targets the entire scene. An empty selection never does.
    targets: list[Identifier] | None
    scene: Scene | None = None

    @field_validator("targets")
    @classmethod
    def validate_selection(cls, ids):
        if ids is not None and (not ids or len(ids) != len(set(ids))):
            raise ValueError("Choose one or more distinct buildings or target the entire scene")
        return ids


class Run(Targets, Definition):
    pass


class Apply(Run):
    previewId: Identifier


class Report(Definition):
    traceId: Identifier
    preview: bool
    revision: int
    fingerprint: str
    pseudocode: str
    results: list[Result]


class Applied(Record):
    report: Report
    scene: Scene


def working_scene(store: SceneStore, run: Targets) -> Scene:
    saved = store.load()
    if run.scene is None:
        return saved
    verify_save(saved, run.scene)
    return run.scene


def subjects_for(run: Targets, scene: Scene) -> list[Building]:
    selected = None if run.targets is None else set(run.targets)
    subjects = [b for b in scene.buildings if selected is None or b.id in selected]
    if selected and len(subjects) != len(selected):
        raise HTTPException(422, "Selection contains a building absent from this scene")
    if not subjects:
        raise HTTPException(422, "The scene has no buildings to evaluate")
    if len(subjects) > 512:
        raise HTTPException(422, "Select at most 512 buildings per run")
    return subjects


def commit_results(store: SceneStore, scene: Scene, report, *, heads: dict[str,int] | None = None) -> Scene:
    changed = {r.before.id: r for r in report.results if r.before != r.after}
    if not changed:
        raise HTTPException(422, "No building changes to apply")
    actions = [make_action("program", r.before, r.after, report.traceId) for r in changed.values()]
    proposal = Scene(
        revision=scene.revision,
        buildings=[changed[b.id].after if b.id in changed else b for b in scene.buildings],
        demonstrations=[*scene.demonstrations,*actions],
    )
    return store.commit(proposal, scene.revision, (report.traceId, report.model_dump_json()), heads=heads)


def evaluate(run: Run, scene: Scene) -> Report:
    subjects = subjects_for(run, scene)
    try:
        results = [interpret(run.program, b) for b in subjects]
    except ExecutionError as error:
        raise HTTPException(422, str(error)) from error

    return Report(
        program=run.program, traceId=str(uuid4()), preview=not isinstance(run,Apply),
        fingerprint=sha256(scene.model_dump_json().encode()).hexdigest(),
        revision=scene.revision, pseudocode=pseudocode(run.program), results=results,
    )


def program_routes(store: SceneStore) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["Rule Laboratory"])

    @router.post("/programs/validate")
    def validate(body: Definition) -> dict[str, str]:
        return {"pseudocode": pseudocode(body.program)}

    @router.post("/programs", status_code=201)
    def save_program(body: NamedProgram) -> SavedProgram:
        item = SavedProgram(id=str(uuid4()), name=body.name.strip(), program=body.program)
        store.add_program(item.id, item.model_dump_json())
        return item

    @router.get("/programs")
    def saved_programs() -> list[SavedProgram]:
        return [SavedProgram.model_validate_json(data) for data in store.programs()]

    @router.get("/programs/{program_id}")
    def get_program(program_id: Identifier) -> SavedProgram:
        rows = store.programs(program_id)
        if not rows:
            raise HTTPException(404, "Program not found")
        return SavedProgram.model_validate_json(rows[0])

    @router.get("/traces/{trace_id}")
    def get_trace(trace_id: Identifier) -> Report:
        data = store.trace(trace_id)
        if not data:
            raise HTTPException(404, "Trace expired or unknown. Preview again.")
        try:
            return Report.model_validate_json(data)
        except ValidationError as error:
            raise HTTPException(404, "Use the composition trace endpoint for composition runs.") from error

    @router.post("/programs/preview")
    def preview(body: Run) -> Report:
        report = evaluate(body, working_scene(store, body))
        store.add_trace(report.traceId, report.model_dump_json())
        return report

    @router.post("/programs/execute")
    def execute(body: Apply) -> Applied:
        previous = get_trace(body.previewId)
        scene = working_scene(store, body)
        if not previous.preview or previous.revision != scene.revision:
            raise Conflict("This preview is stale. Reload the scene and preview again.")
        report = evaluate(body, scene)
        if (report.fingerprint != previous.fingerprint or report.program != previous.program
                or report.results != previous.results):
            raise Conflict("Scene, targets or rule changed. Preview again.")
        saved = commit_results(store, scene, report)
        return Applied(report=report, scene=saved)

    return router

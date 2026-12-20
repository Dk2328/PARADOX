"""Compile pinned function calls and retain interpreter-produced stage snapshots."""
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query
from pydantic import Field, ValidationError, model_validator

from .dna import Call, Calls, Compiled, Definition, Function, Provenance
from .dna_store import Library
from .dsl import ExecutionError, Program, Result, interpret
from .intelligence.routes import DiscoveredRule
from .models import Building, Identifier, Record, Scene, changes
from .programs import Targets, commit_results, subjects_for, working_scene
from .store import Conflict, SceneStore


class Manual(Definition):
    derivedFrom: Call | None = None


class ImportRule(Record):
    name: str = Field(min_length=1, max_length=72, pattern=r"\S")
    description: str = Field(default="", max_length=500)
    ruleId: Identifier


class Sequence(Record):
    calls: Calls


class Run(Sequence, Targets):
    pass


class Execute(Run):
    previewId: Identifier


def signature(call: Call):
    return call.functionId, call.version, tuple(sorted(call.args.items()))


class Compare(Run):
    alternate: Calls

    @model_validator(mode="after")
    def same_invocations(self):
        if self.calls == self.alternate or Counter(map(signature, self.calls)) != Counter(map(signature, self.alternate)):
            raise ValueError("Choose another order of the same function versions and arguments.")
        return self


class Journey(Record):
    before: Building
    after: Building
    stages: list[Result]


class Trace(Record):
    traceId: Identifier
    preview: bool
    revision: int
    fingerprint: str
    targets: list[Identifier] | None
    calls: Calls
    heads: dict[str, int]
    program: Program
    pseudocode: str
    results: list[Journey]


class Applied(Record):
    scene: Scene
    report: Trace


class Difference(Record):
    id: Identifier
    properties: list[str]


class Comparison(Record):
    a: Trace
    b: Trace
    differences: list[Difference]


@contextmanager
def checked():
    try:
        yield
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except ValidationError as error:
        raise HTTPException(422, error.errors()[0]["msg"].removeprefix("Value error, ")) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


def evaluate(run: Run, scene: Scene, plan: Compiled, heads: dict[str,int]) -> Trace:
    # The outer SEQUENCE was validated as one tree. Its direct children are
    # the call boundaries. Leave all expressions, IFs and nested sequences to
    # the existing interpreter, and capture each return value for playback.
    programs = [Program.model_validate(step.model_dump()) for step in plan.program.root.steps]
    paths = []
    for original in subjects_for(run, scene):
        state, stages = original, []
        for number, program in enumerate(programs, 1):
            try:
                result = interpret(program, state)
            except ExecutionError as error:
                raise HTTPException(422, f"Block {number} · {error}") from error
            stages.append(result)
            state = result.after
        paths.append(Journey(before=original, after=state, stages=stages))
    return Trace(
        traceId=str(uuid4()), preview=not isinstance(run, Execute),
        revision=scene.revision, fingerprint=sha256(scene.model_dump_json().encode()).hexdigest(),
        targets=run.targets, calls=run.calls, heads=heads, program=plan.program,
        pseudocode=plan.pseudocode, results=paths,
    )


Revision = Annotated[int, Query(ge=1, le=2**31-1)]


def composition_routes(store: SceneStore, library: Library) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["Composition Studio"])

    @router.get("/functions")
    def functions(history: bool = False) -> list[Function]:
        return library.list(history=history)

    @router.post("/functions", status_code=201)
    def create(body: Manual) -> Function:
        with checked():
            return library.save(body, provenance=Provenance(derivedFrom=body.derivedFrom))

    @router.post("/functions/discovered", status_code=201)
    def import_rule(body: ImportRule) -> Function:
        rows = store.discovered_rules(body.ruleId)
        if not rows:
            raise HTTPException(404, "Save a verified discovery before importing it.")
        # Only a server-verified saved rule supplies learned code and evidence.
        rule = DiscoveredRule.model_validate_json(rows[0])
        provenance = Provenance(
            source="discovered", ruleId=rule.id, sessionId=rule.sessionId,
            demonstrationIds=rule.demonstrationIds, activeId=rule.activeId,
            activeVersion=rule.activeVersion,
            clarifications=[a.model_dump(mode="json", exclude={"previous", "previouslyEliminated"})
                            for a in rule.clarifications],
        )
        with checked():
            return library.save(Definition(name=body.name, description=body.description, program=rule.program),
                                provenance=provenance)

    @router.get("/functions/{key}")
    def function(key: Identifier, version: Revision = None) -> Function:
        with checked():
            return library.get(key, version)

    @router.get("/functions/{key}/versions")
    def versions(key: Identifier) -> list[Function]:
        with checked():
            return library.versions(key)

    @router.put("/functions/{key}")
    def update(key: Identifier, expected: Revision, body: Definition) -> Function:
        with checked():
            return library.save(body, key, expected)

    @router.delete("/functions/{key}")
    def delete(key: Identifier, expected: Revision) -> dict[str,str]:
        with checked():
            library.delete(key, expected)
        return {"deleted": key}

    @router.post("/compositions", status_code=201)
    def save(body: Definition) -> Function:
        if not body.calls:
            raise HTTPException(422, "A composition requires function calls.")
        with checked():
            return library.save(body)

    @router.get("/compositions")
    def compositions() -> list[Function]:
        return [f for f in library.list() if f.calls]

    @router.get("/compositions/{key}")
    def get_composition(key: Identifier, version: Revision = None) -> Function:
        item = function(key, version)
        if not item.calls:
            raise HTTPException(404, "No saved composition with this ID and version.")
        return item

    @router.post("/compositions/validate")
    @router.post("/compositions/dependencies")
    def validate(body: Sequence) -> Compiled:
        with checked():
            return library.compile(body.calls)[0]

    @router.get("/compositions/traces/{key}")
    def trace(key: Identifier) -> Trace:
        raw = store.trace(key)
        if raw:
            try:
                return Trace.model_validate_json(raw)
            except ValidationError:
                pass
        raise HTTPException(404, "Unknown or expired composition trace. Preview again.")

    @router.post("/compositions/preview")
    def preview(body: Run) -> Trace:
        with checked():
            report = evaluate(body, working_scene(store, body), *library.compile(body.calls))
        store.add_trace(report.traceId, report.model_dump_json())
        return report

    @router.post("/compositions/compare")
    def compare(body: Compare) -> Comparison:
        scene = working_scene(store, body)
        with checked():
            a = evaluate(body, scene, *library.compile(body.calls))
            b = evaluate(body.model_copy(update={"calls": body.alternate}), scene, *library.compile(body.alternate))
        if a.heads != b.heads:
            raise Conflict("Function versions changed during comparison. Preview again.")
        differences = [Difference(id=x.before.id, properties=changes(x.after, y.after))
                       for x, y in zip(a.results, b.results, strict=True)]
        for item in (a, b):
            store.add_trace(item.traceId, item.model_dump_json())
        return Comparison(a=a, b=b, differences=differences)

    @router.post("/compositions/execute")
    def execute(body: Execute) -> Applied:
        previous = trace(body.previewId)
        scene = working_scene(store, body)
        if (not previous.preview or previous.revision != scene.revision or previous.calls != body.calls
                or previous.targets != body.targets
                or previous.fingerprint != sha256(scene.model_dump_json().encode()).hexdigest()):
            raise Conflict("Scene, targets or composition changed. Preview again.")
        try:
            plan, heads = library.compile(body.calls)
        except (LookupError, ValueError) as error:
            raise Conflict("A function is missing or invalid. Preview again.") from error
        if heads != previous.heads or plan.program != previous.program:
            raise Conflict("A referenced function changed. Preview again.")
        report = evaluate(body, scene, plan, heads)
        if previous.results != report.results:
            raise Conflict("Execution differs from the preview. Preview again.")
        saved = commit_results(store, scene, report, heads=heads)
        return Applied(scene=saved, report=report)

    return router

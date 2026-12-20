"""Read-only probes. Only the existing DSL interpreter computes building changes."""
from datetime import datetime, timezone
from itertools import combinations
from typing import Literal
from uuid import uuid4

from pydantic import Field, model_validator

from ..dna import Analysis, Call, Dependency, Version, analyze
from ..dsl import ExecutionError, Program, Step, interpret
from ..models import Building, Identifier, Record, changes
from .constraints import Constraint, Check, PairLimit, evaluate, reads
from .domain import Domain


class Ref(Record):
    id: Identifier
    version: Version


class Source(Record):
    calls: list[Call] = Field(default_factory=list, max_length=63)
    programId: Identifier | None = None
    ruleId: Identifier | None = None
    demo: Literal["movement", "spacing"] | None = None
    reverse: bool = Field(default=False, strict=True)
    factor: float | None = Field(default=None, strict=True, gt=0, le=10)
    clearance: float = Field(default=5, strict=True, ge=0, le=500)

    @model_validator(mode="after")
    def single(self):
        if sum(map(bool, (self.calls, self.programId, self.ruleId, self.demo)))>1:
            raise ValueError("Choose one program source.")
        if self.reverse and self.demo!="movement":
            raise ValueError("Reverse applies to the movement demonstration.")
        if not self.demo and self.factor is not None:
            raise ValueError("Use declared arguments on saved functions.")
        return self


class Block(Analysis):
    name: str
    constraints: list[str]


class Plan(Record):
    name: str
    source: Source
    blocks: list[Block]
    dependencies: list[Dependency]
    versions: list[Ref]


class Budget(Record):
    candidates: int = Field(default=128, strict=True, ge=1, le=2000)
    timeoutMs: int = Field(default=3000, strict=True, ge=1, le=15000)
    solverMs: int = Field(default=1000, strict=True, ge=1, le=5000)
    maxPairs: int = Field(default=12000, strict=True, ge=1, le=30000)
    seed: int = Field(default=4050, strict=True, ge=0, le=2147483647)


class Frame(Record):
    after: list[Building]
    steps: dict[str, list[Step]]


class Observation(Record):
    ruleId: str
    step: int
    check: Check


class Trace(Record):
    original: list[Building]
    frames: list[Frame]
    outcomes: list[Observation]


Status = Literal["confirmed","verified","not_found","inconclusive","unsupported","invalid",
                 "satisfied","not_applicable","cancelled"]
Method = Literal["boundary","random","z3"]


class Report(Record):
    id: str = Field(default_factory=lambda:str(uuid4()))
    createdAt: datetime = Field(default_factory=lambda:datetime.now(timezone.utc))
    mode: Literal["city","example","search","replay"]
    plan: Plan
    rules: list[Constraint]
    targets: list[str] | None = None
    sceneRevision: int | None = None
    parentId: str | None = None
    domain: Domain | None = None
    templates: list[Building] = []
    budget: Budget = Field(default_factory=Budget)
    requested: str = "concrete"
    method: str = "concrete"
    status: Status = "inconclusive"
    reason: str = ""
    trace: Trace | None = None
    tested: int = 0
    valid: int = 0
    replayed: bool = False
    solverTimeout: bool = False
    elapsedMs: float = 0


def compile_plan(source, rules, library, store):
    """Freeze names, version pins, substituted DSL and read/write links."""
    blocks, versions = [], []

    def block(name, tree, calls=None):
        if tree["op"] == "SEQUENCE":
            for i, child in enumerate(tree["steps"]):
                label, nested = name, None
                if calls:
                    call = calls[i]
                    ref = Ref(id=call.functionId,version=call.version)
                    if ref not in versions:
                        versions.append(ref)
                    fn = library.get(ref.id,ref.version)
                    label, nested = fn.name, fn.calls
                block(label, child, nested)
            return
        info = analyze(Program.model_validate(tree))
        links = [c.id for c in rules if set(reads(c)).intersection(info.writes)]
        blocks.append(Block(**dict(info),name=name,constraints=links))

    if source.demo:
        movement = source.demo=="movement"
        name = "Move and resize" if movement else "Neighbour clearance"
        width = {"op":"BUILDING_WIDTH"}
        factor = source.factor if source.factor is not None else (2 if movement else 1.5)
        resize = {"op":"SET_WIDTH","value":{"op":"MULTIPLY","left":width,
                                             "right":{"op":"CONSTANT","value":factor}}}
        if movement:
            block("MOVE_BY_WIDTH",{"op":"MOVE","x":width,"z":{"op":"CONSTANT","value":0}})
        block("DOUBLE_WIDTH" if factor==2 else "EXPAND_WIDTH",resize)
        if source.reverse:
            blocks.reverse()
    elif source.calls:
        plan,_ = library.compile(source.calls)
        block("",plan.program.model_dump(),source.calls)
        name = "Function sequence"
        if len(source.calls)==1:
            call = source.calls[0]
            name = library.get(call.functionId,call.version).name+" · v"+str(call.version)
    elif source.programId or source.ruleId:
        from ..programs import SavedProgram
        if source.programId:
            rows = store.programs(source.programId)
            cls = SavedProgram
        else:
            from ..intelligence.routes import DiscoveredRule
            rows = store.discovered_rules(source.ruleId)
            cls = DiscoveredRule
        if not rows:
            raise LookupError("Unknown saved program.")
        item = cls.model_validate_json(rows[0])
        name = item.name
        block(name,item.program.model_dump())
    else:
        name = "Current state"

    edges = []
    for i,j in combinations(range(len(blocks)),2):
        a,b = blocks[i],blocks[j]
        shared = set(a.reads+a.writes).intersection(b.reads+b.writes)
        if shared:
            edges.append(Dependency(fromIndex=i,toIndex=j,shared=sorted(shared),
                properties=sorted(shared.intersection(a.writes+b.writes))))
    return Plan(name=name,source=source,blocks=blocks,dependencies=edges,versions=versions)


def demo_rule(source: Source):
    spacing = source.demo=="spacing"
    return Constraint(id="example-"+source.demo, version=1,createdAt=datetime.now(timezone.utc),
        name="Minimum clearance" if spacing else "X displacement equals final width",
        kind="spacing" if spacing else "finalWidth",limit=source.clearance if spacing else None)


def template(key: str, x: float = 10) -> Building:
    return Building(id=key,name="Probe "+key,category="Commercial",color="#7296ae",
                    x=x,z=0,height=40,width=20,depth=20,rotation=0)


def initial_inputs(source:Source, rules:list[Constraint]):
    if source.demo=="spacing":
        return [template("A",0),template("B",30)]
    ids = list(dict.fromkeys(i for c in rules for i in c.scope.ids))
    first = ids[0] if ids else "A"
    if any(c.kind in ("spacing","noOverlap") for c in rules):
        second = ids[1] if len(ids)>1 else ("B" if first!="B" else "A")
        return [template(first,0),template(second,30)]
    return [template(first)]


def execute(plan:Plan, rules:list[Constraint], original:list[Building], targets:list[str]|None,
            max_pairs:int, stop=lambda:False, *, scopes:list[list[str]|None]|None=None) -> Trace:
    if not original or len(original)>512 or len({b.id for b in original})!=len(original):
        raise ValueError("Choose 1 to 512 distinct buildings.")
    chosen = set(targets) if targets is not None else {b.id for b in original}
    if not chosen or not chosen.issubset({b.id for b in original}):
        raise ValueError("Choose targets present in the input.")
    if scopes is not None and len(scopes)!=len(plan.blocks):
        raise ValueError("Each operation must have one execution scope.")
    state = original
    frames, outcomes = [], []
    remaining = max_pairs
    for i in range(len(plan.blocks)+1):
        if stop():
            raise InterruptedError("Analysis interrupted.")
        if i:
            block = plan.blocks[i-1]
            scope = scopes[i-1] if scopes else None
            active = set(scope) if scope is not None else chosen
            if not active or not active.issubset({b.id for b in state}):
                raise ValueError("Correction target absent from this scene.")
            steps, after = {}, []
            for b in state:
                if b.id not in active:
                    after.append(b)
                    continue
                try:
                    result = interpret(block.program,b)
                except ExecutionError as error:
                    raise ExecutionError(f"{block.name} · {error}") from error
                after.append(result.after)
                steps[b.id] = result.steps
            state = after
            frames.append(Frame(after=state,steps=steps))
        for c in rules:
            if i!=len(plan.blocks) and (not i or c.timing!="each"):
                continue
            if stop():
                raise InterruptedError("Analysis interrupted.")
            pair = c.kind in ("spacing","noOverlap")
            if pair:
                n = len(state)
                excluded = sum(not c.scope.matches(b) for b in state)
                size = (n*(n-1)-excluded*(excluded-1))//2
                if size>remaining:
                    raise PairLimit("Pair budget reached. Narrow the scope or increase the limit.")
                remaining -= size
            checks = evaluate(c,original,state,max_pairs=max_pairs)
            if len(outcomes)+len(checks)>40000:
                raise PairLimit("Evaluation limit reached. Narrow the scope.")
            outcomes.extend(Observation(ruleId=c.id, step=i, check=v) for v in checks)
    outcomes.sort(key=lambda v: {"violated":0,"invalid":1,"unsupported":2,"satisfied":3,
                                 "not_applicable":4}[v.check.status])
    return Trace(original=original,frames=frames,outcomes=outcomes)


def verdict(trace:Trace) -> Status:
    for row in trace.outcomes:
        if row.check.status!="not_applicable":
            return "confirmed" if row.check.status=="violated" else row.check.status
    return "not_applicable"


class Evidence(Record):
    samples: list[Check]
    firstStep: int | None
    contributors: list[int]
    explanation: str


def evidence(report:Report, index:int) -> Evidence:
    trace = report.trace
    if not trace or not 0<=index<len(trace.outcomes):
        raise LookupError("No such observation.")
    row = trace.outcomes[index]
    c = next(c for c in report.rules if c.id==row.ruleId)
    if not row.check.ids:
        return Evidence(samples=[],firstStep=None,contributors=[],explanation=row.check.detail)
    ids = set(row.check.ids)
    states = [[b for b in group if b.id in ids] for group in
              [trace.original,*(f.after for f in trace.frames)]]
    samples = [evaluate(c,states[0],s)[0] for s in states]
    first, contributors = None, []
    if row.check.status=="violated":
        # For final-only requirements a transient earlier failure may have
        # resolved. Localize the uninterrupted run ending at the tested state.
        first = row.step
        while first and samples[first-1].status=="violated":
            first -= 1
    for i in range(1,row.step+1):
        if any(set(changes(a,b)).intersection(reads(c)) for a,b in zip(states[i-1],states[i])):
            contributors.append(i)
    message = row.check.detail.rstrip(".") + "."
    if first==0:
        message += " This requirement was already unmet in the input."
    elif first:
        message += f" The change first appears at step {first} ({report.plan.blocks[first-1].name})."
    if c.timing=="final" and row.step:
        message += " Only the final state is required."
    return Evidence(samples=samples, firstStep=first, contributors=contributors, explanation=message)


def concrete(report:Report, buildings:list[Building], expected:Trace|None=None):
    from time import perf_counter
    start = perf_counter()
    report.tested = 1
    try:
        trace = execute(report.plan,report.rules,buildings,report.targets,report.budget.maxPairs)
        report.valid = 1
        status = verdict(trace)
        if expected is not None and trace!=expected:
            report.reason = "Replay mismatch. The recorded trace could not be reproduced."
            report.status = "inconclusive"
        elif status=="confirmed" and trace!=execute(report.plan,report.rules,buildings,report.targets,report.budget.maxPairs):
            report.reason = "Replay mismatch. The proposed violation could not be confirmed."
            report.status = "inconclusive"
        else:
            report.trace, report.status = trace, status
            report.replayed = expected is not None or status=="confirmed"
    except PairLimit as e:
        report.status,report.reason = "inconclusive",str(e)
    except ExecutionError as e:
        report.status,report.reason = "invalid",str(e)
    report.elapsedMs = (perf_counter()-start)*1000
    return report

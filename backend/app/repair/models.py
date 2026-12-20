from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import Field, StrictBool, StrictInt, model_validator

from ..dsl import Program
from ..models import Building, Identifier, Record
from ..paradox.constraints import Constraint, PropertyName
from ..paradox.engine import Report, Trace, Ref


def uid():
    return str(uuid4())


Weight = Annotated[float, Field(strict=True,ge=0,le=100)]
Index = Annotated[StrictInt, Field(ge=0,lt=64)]
Strategy = Literal["reorder","constant","parameter","expression","condition","insert","move","resize","combined"]


class Weights(Record):
    program: Weight = 1
    geometry: Weight = 2
    parameter: Weight = 1
    complexity: Weight = 0.5
    preference: Weight = 1


class Policy(Record):
    reorder: StrictBool = True
    constants: StrictBool = True
    parameters: StrictBool = True
    expressions: StrictBool = True
    conditions: StrictBool = True
    insert: StrictBool = True
    move: StrictBool = True
    resize: StrictBool = True
    combined: StrictBool = True
    symmetric: StrictBool = True
    protectLearned: StrictBool = True
    protectDemos: StrictBool = True
    protectClarifications: StrictBool = True
    lockOrder: StrictBool = False
    locked: list[Index] = Field(default_factory=list,max_length=64)
    protect: list[PropertyName] = Field(default_factory=list,max_length=10)
    prefer: list[PropertyName] = Field(default_factory=list,max_length=10)
    movable: list[Identifier] | None = Field(default=None,max_length=512)
    demonstrationIds: list[Identifier] = Field(default_factory=list,max_length=64)
    weights: Weights = Field(default_factory=Weights)
    candidates: StrictInt = Field(default=48,ge=1,le=256)
    tests: StrictInt = Field(default=8,ge=1,le=32)
    timeoutMs: StrictInt = Field(default=6000,ge=1,le=20000)
    solverMs: StrictInt = Field(default=700,ge=1,le=4000)
    seed: StrictInt = Field(default=4050,ge=0,le=2147483647)
    solver: StrictBool = True

    @model_validator(mode="after")
    def distinct(self):
        for seq in (self.protect,self.prefer,self.locked,self.movable or [],self.demonstrationIds):
            if len(seq)!=len(set(seq)):
                raise ValueError("Choose distinct protections and targets.")
        return self


class Param(Record):
    index: Index
    path: str
    name: str
    min: float
    max: float
    value: float


class Operation(Record):
    program: Program
    name: str
    origin: Index | None = None
    ids: list[Identifier] | None = Field(default=None,min_length=1,max_length=512)


class Option(Record):
    strategy: Strategy
    operations: list[Operation] = Field(min_length=1,max_length=64)
    edits: list[str] = Field(min_length=1)
    parameters: dict[str,float] = {}
    method: str = "enumeration"
    limitations: list[str] = []


class Evidence(Record):
    id: str
    before: Building
    after: Building
    kind: Literal["manual","clarification"]
    indices: list[int] = []


class Context(Record):
    report: Report
    index: int = 0
    policy: Policy = Field(default_factory=Policy)
    params: list[Param] = []
    operations: list[Operation] = []
    learned: list[int] = []
    evidence: list[Evidence] = []
    extra: list[Constraint] = []
    heads: dict[str,int] = {}
    ruleHeads: dict[str,int] = {}

    @model_validator(mode="after")
    def fill(self):
        if not self.operations:
            self.operations = [Operation(program=b.program,origin=i,name=b.name)
                               for i,b in enumerate(self.report.plan.blocks)]
        if any(i>=len(self.operations) for i in self.policy.locked):
            raise ValueError("Unknown protected operation.")
        return self


class Candidate(Option):
    id: Identifier = Field(default_factory=uid)
    reportId: Identifier
    versions: list[Ref]
    requirements: list[Ref]
    status: Literal["validated","provisional","rejected"]
    reason: str
    affected: list[Identifier] = []
    pseudocode: list[str]
    replayed: bool = False
    testsPassed: int = 0
    evidencePassed: int = 0
    counterexample: list[Building] = []
    cost: float | None = None
    breakdown: dict[str,float] = {}
    rank: int | None = None


class Result(Record):
    id: Identifier = Field(default_factory=uid)
    createdAt: datetime = Field(default_factory=lambda:datetime.now(timezone.utc))
    reportId: Identifier
    index: int
    policy: Policy
    status: Literal["validated","no_repair","inconclusive","unsupported","cancelled"] = "inconclusive"
    candidates: list[Candidate] = []
    notes: list[str] = []
    elapsedMs: float = 0
    firstMs: float | None = None
    evidenceCount: int = 0
    counterexamples: int = 0
    solverTimeout: bool = False
    truncated: bool = False


class Inspection(Record):
    candidate: Candidate
    trace: Trace
    rules: list[Constraint]

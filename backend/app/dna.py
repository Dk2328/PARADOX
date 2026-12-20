"""Function DNA compiles pinned calls to the existing validated DSL."""
from collections.abc import Callable, Iterator
from itertools import combinations
from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, field_validator, model_validator

from .dsl import Program, pseudocode
from .dsl.grammar import MAX_INSTRUCTIONS, MAX_NODES, MAX_NUMBER, PROPERTIES
from .models import Identifier, Record

MAX_CALLS = MAX_INSTRUCTIONS - 1  # SEQUENCE consumes the first instruction.
MAX_NESTING = 6
Version = Annotated[int, Field(strict=True, ge=1, le=2**31 - 1)]
Number = Annotated[float, Field(strict=True, ge=-MAX_NUMBER, le=MAX_NUMBER)]
ParameterName = Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,31}$")]


class Parameter(Record):
    name: ParameterName
    path: str = Field(min_length=1, max_length=256)
    min: Number
    max: Number
    default: Number

    @model_validator(mode="after")
    def check_range(self):
        if not self.min <= self.default <= self.max:
            raise ValueError(f"Default for {self.name} must be within its declared range")
        return self


class Call(Record):
    functionId: Identifier
    version: Version
    args: dict[ParameterName, Number] = Field(default_factory=dict, max_length=MAX_NODES)


Calls = Annotated[list[Call], Field(min_length=1, max_length=MAX_CALLS)]


def _nodes(node: dict, path: str = "") -> Iterator[tuple[str, dict]]:
    """Traverse the validated AST only. No user-supplied path is dereferenced."""
    yield path, node
    for key, child in node.items():
        field = f"{path}.{key}" if path else key
        if isinstance(child, dict):
            yield from _nodes(child, field)
        elif key == "steps":
            for i, step in enumerate(child):
                yield from _nodes(step, f"{field}.{i}")


def _literals(tree: dict) -> dict[str, dict]:
    return {path: node for path, node in _nodes(tree) if node["op"] == "CONSTANT"}


class Definition(Record):
    name: str = Field(min_length=1, max_length=72, pattern=r"\S")
    description: str = Field(default="", max_length=500)
    program: Program | None = None
    calls: Calls | None = None
    parameters: list[Parameter] = Field(default_factory=list, max_length=MAX_NODES)

    @field_validator("name")
    @classmethod
    def trim_name(cls, name: str) -> str:
        return name.strip()

    @model_validator(mode="after")
    def check_definition(self):
        if (self.program is None) == (self.calls is None):
            raise ValueError("Provide a DSL program or a sequence of function calls")
        if self.parameters:
            if self.program is None:
                raise ValueError("Parameters must bind literals on individual functions")
            if len({p.name for p in self.parameters}) != len(self.parameters):
                raise ValueError("Parameter names must be unique")
            if len({p.path for p in self.parameters}) != len(self.parameters):
                raise ValueError("Each literal may have only one parameter")
            literals = _literals(self.program.model_dump())
            for p in self.parameters:
                if p.path not in literals or literals[p.path]["value"] != p.default:
                    raise ValueError(f"{p.name} must target a constant with the specified default")
        return self


class Provenance(Record):
    source: Literal["manual", "discovered"] = "manual"
    ruleId: Identifier | None = None
    sessionId: Identifier | None = None
    demonstrationIds: list[Identifier] = Field(default_factory=list)
    activeId: Identifier | None = None
    activeVersion: int | None = None
    clarifications: list[dict] = Field(default_factory=list)
    derivedFrom: Call | None = None


class Analysis(Record):
    program: Program
    pseudocode: str
    reads: list[str]
    writes: list[str]


class Function(Analysis):
    id: Identifier
    version: Version
    createdAt: AwareDatetime
    name: str
    description: str
    parameters: list[Parameter]
    calls: Calls | None
    provenance: Provenance
    valid: bool


class Dependency(Record):
    fromIndex: int
    toIndex: int
    properties: list[str]
    shared: list[str]


class Compiled(Analysis):
    dependencies: list[Dependency]


# Relative transformations implicitly read the fields they modify. A conditional
# can read or write properties in either branch, even on an unvisited path.
_WRITES = {
    "SET_HEIGHT": {"height"}, "SET_WIDTH": {"width"}, "SET_DEPTH": {"depth"},
    "SET_COLOR": {"color"}, "SET_POSITION": {"x", "z"}, "MOVE": {"x", "z"},
    "ROTATE": {"rotation"}, "SCALE": {"height", "width", "depth"},
}


def analyze(program: Program) -> Analysis:
    reads, writes = set(), set()
    for _, node in _nodes(program.model_dump()):
        op = node["op"]
        if op in PROPERTIES:
            reads.add(PROPERTIES[op])
        elif op == "BUILDING_TYPE_IS":
            reads.add("category")
        elif op in _WRITES:
            writes.update(_WRITES[op])
            if op in ("MOVE", "ROTATE", "SCALE"):
                reads.update(_WRITES[op])
    return Analysis(program=program, pseudocode=pseudocode(program),
                    reads=sorted(reads), writes=sorted(writes))


def validate_arguments(function: Function, call: Call) -> None:
    if set(call.args) != {p.name for p in function.parameters}:
        raise ValueError(f"Supply exactly the declared arguments for {function.name}")
    for p in function.parameters:
        if not p.min <= call.args[p.name] <= p.max:
            raise ValueError(f"{p.name} must be in [{p.min:g}, {p.max:g}]")


def _bind(function: Function, call: Call) -> dict:
    validate_arguments(function, call)
    # model_dump returns a detached tree. The saved program and all other
    # invocations retain their original constants.
    tree = function.program.model_dump()
    if function.parameters:
        literals = _literals(tree)
        for p in function.parameters:
            literals[p.path]["value"] = call.args[p.name]
    return tree


def compile_calls(calls: list[Call], resolve: Callable[[str, int], Function]) -> Compiled:
    if not 1 <= len(calls) <= MAX_CALLS:
        raise ValueError(f"Choose between 1 and {MAX_CALLS} function blocks")
    functions = [resolve(c.functionId, c.version) for c in calls]
    # Keep a boundary per call for the interpreter's step-by-step playback.
    steps = [_bind(f, c) for f, c in zip(functions, calls, strict=True)]
    program = Program.model_validate({"op": "SEQUENCE", "steps": steps})
    access = [(set(f.reads) | set(f.writes), set(f.writes)) for f in functions]
    dependencies = []
    for i, j in combinations(range(len(access)), 2):
        shared = access[i][0] & access[j][0]
        if shared:
            affected = shared & (access[i][1] | access[j][1])
            dependencies.append(Dependency(fromIndex=i, toIndex=j,
                                           properties=sorted(affected), shared=sorted(shared)))
    return Compiled(**dict(analyze(program)), dependencies=dependencies)

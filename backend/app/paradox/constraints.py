"""Pure, per-snapshot requirement checks for both scenes and hypothetical inputs."""
from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, StrictBool, field_validator, model_validator

from ..dsl.ast import Arithmetic, Expr, Property
from ..dsl.evaluator import ExecutionError, evaluate as expression_value
from ..dsl.grammar import MAX_NUMBER, PROPERTIES
from ..dsl.trace import expression
from ..dsl.validator import check_budget
from ..models import Building, Category, Identifier, NUMBER_KEYS, Record
from .geometry import Bounds, Point, TOLERANCE, aligned, excess, footprint, measure

Number = Annotated[float, Field(strict=True, ge=-MAX_NUMBER, le=MAX_NUMBER)]
Kind = Literal[
    "min", "max", "position", "preservePosition", "preserveDimensions", "preserveCategory",
    "unchanged", "spacing", "noOverlap", "district", "restricted",
    "originalWidth", "finalWidth", "heightFormula",
]
PropertyName = Literal["x","z","width","depth","height","rotation","name","color","category","material"]
Status = Literal["satisfied", "violated", "invalid", "unsupported", "not_applicable"]
PAIR_KINDS = {"spacing", "noOverlap"}


class Scope(Record):
    ids: list[Identifier] = Field(default_factory=list, max_length=512)
    category: Category | None = None

    @model_validator(mode="after")
    def validate_scope(self):
        if self.category and self.ids:
            raise ValueError("Choose either a category or specific buildings.")
        if len(self.ids) != len(set(self.ids)):
            raise ValueError("Select distinct buildings.")
        return self

    def matches(self, b: Building) -> bool:
        return (not self.ids or b.id in self.ids) and (self.category is None or self.category == b.category)


class Box(Record):
    minX: Number
    maxX: Number
    minZ: Number
    maxZ: Number

    @model_validator(mode="after")
    def validate_box(self):
        if self.minX >= self.maxX or self.minZ >= self.maxZ:
            raise ValueError("Each rectangle maximum must exceed its minimum.")
        return self


class Draft(Record):
    name: str = Field(min_length=1, max_length=72, pattern=r"\S")
    description: str = Field(default="", max_length=500)
    kind: Kind
    scope: Scope = Field(default_factory=Scope)
    timing: Literal["final","each"] = "final"
    enabled: StrictBool = True
    field: PropertyName | None = None
    limit: Number | None = None
    box: Box | None = None
    expr: Expr | None = None

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        return value.strip()

    @field_validator("expr", mode="before")
    @classmethod
    def bound_expression(cls, value):
        # Same depth and node limits as assigning the expression to height.
        if value is not None:
            check_budget({"op":"SET_HEIGHT", "value":value.model_dump() if hasattr(value,"model_dump") else value})
        return value

    @model_validator(mode="after")
    def validate_operands(self):
        expected = {
            "field": self.kind in ("min","max","unchanged"),
            "limit": self.kind in ("min","max","spacing"),
            "box": self.kind in ("position","district","restricted"),
            "expr": self.kind == "heightFormula",
        }
        for key, needed in expected.items():
            if (getattr(self, key) is not None) != needed:
                raise ValueError(f"{self.kind} {'requires' if needed else 'does not accept'} {key}.")
        if self.kind in ("min","max") and self.field not in NUMBER_KEYS:
            raise ValueError("A bound requires a numerical property.")
        if self.kind == "spacing" and self.limit < 0:
            raise ValueError("Minimum clearance cannot be negative.")
        return self


class Constraint(Draft):
    id: Identifier
    version: int = Field(ge=1, le=2**31-1, strict=True)
    createdAt: AwareDatetime


class Check(Record):
    ids: list[Identifier] = Field(default_factory=list)
    status: Status
    actual: float | str | None = None
    required: float | str | None = None
    magnitude: float | None = Field(default=None, ge=0)
    unit: str = ""
    detail: str = ""
    line: list[Point] = Field(default_factory=list)
    polygon: list[Point] = Field(default_factory=list)
    relation: str = ""


class PairLimit(ValueError):
    """The request exceeds the caller's budget for complete pair evaluation."""


def reads(c: Constraint) -> list[str]:
    keys = {"category"} if c.scope.category else set()
    if c.field:
        keys.add(c.field)
    elif c.kind in PAIR_KINDS or c.kind in ("district","restricted"):
        keys.update(("x","z","width","depth","rotation"))
    elif c.kind in ("position","preservePosition"):
        keys.update(("x","z"))
    elif c.kind == "preserveDimensions":
        keys.update(("width","depth","height"))
    elif c.kind == "preserveCategory":
        keys.add("category")
    elif c.kind in ("originalWidth","finalWidth"):
        keys.update(("x","width"))
    elif c.kind == "heightFormula":
        keys.add("height")
        pending = [c.expr]
        while pending:
            node = pending.pop()
            if isinstance(node, Property):
                keys.add(PROPERTIES[node.op])
            elif isinstance(node, Arithmetic):
                pending.extend([node.left, node.right])
    return sorted(keys)


def _result(ids, actual, required, error, detail, unit="m", **geometry) -> Check:
    violated = error > TOLERANCE
    return Check(ids=ids, actual=actual, required=required, magnitude=error if violated else 0,
                 unit=unit, detail=detail, status="violated" if violated else "satisfied", **geometry)


def _spatial(c: Constraint, ids, a, b) -> Check:
    metrics = measure(a, b)
    if c.kind == "spacing":
        actual, required = metrics.distance, c.limit
        error = required - actual
        detail = "Minimum edge-to-edge clearance"
    else:
        actual, required = metrics.penetration, 0
        error = actual
        detail = "Restricted region penetration" if c.kind == "restricted" else "Footprint penetration"
    return _result(ids, actual, required, error, detail, relation=metrics.relation,
                   line=metrics.line, polygon=metrics.polygon)


def _single(c: Constraint, a: Building, b: Building) -> Check:
    ids = [b.id]
    if c.kind in ("min","max"):
        observed = getattr(b, c.field)
        delta = c.limit - observed if c.kind=="min" else observed - c.limit
        label = "Minimum" if c.kind=="min" else "Maximum"
        return _result(ids, observed, c.limit, delta, f"{label} {c.field}",
                       "°" if c.field=="rotation" else "m")

    if c.kind in ("unchanged","preserveCategory","preserveDimensions","preservePosition"):
        fields = {"preserveCategory":("category",), "preserveDimensions":("width","height","depth"),
                  "preservePosition":("x","z")}.get(c.kind, (c.field,))
        # When several fields must be preserved, report the largest change.
        key = max(fields, key=lambda k: abs(getattr(a,k)-getattr(b,k)) if k in NUMBER_KEYS else 0)
        original, observed = getattr(a,key), getattr(b,key)
        numeric = key in NUMBER_KEYS
        delta = abs(observed-original) if numeric else float(observed != original)
        unit = ("°" if key=="rotation" else "m") if numeric else ""
        return _result(ids, observed, original, delta, f"Preserve original {key}", unit)

    if c.kind in ("originalWidth","finalWidth"):
        source = "original" if c.kind=="originalWidth" else "final"
        width = a.width if c.kind=="originalWidth" else b.width
        displacement = abs(b.x-a.x)
        return _result(ids, displacement, width, abs(displacement-width),
                       f"Absolute X displacement must equal {source} width",
                       line=[(a.x,a.z),(b.x,a.z)])

    if c.kind == "heightFormula":
        try:
            target = expression_value(c.expr, a)
        except ExecutionError as error:
            return Check(ids=ids, status="invalid", detail=f"Height formula failed. {error}")
        return _result(ids, b.height, target, abs(b.height-target),
                       "Height target from original values · " + expression(c.expr))

    if c.kind == "position":
        box = c.box
        x = min(box.maxX,max(box.minX,b.x))
        z = min(box.maxZ,max(box.minZ,b.z))
        excursion = max(abs(b.x-x),abs(b.z-z))
        return _result(ids, excursion, 0, excursion, "Maximum centre excursion outside position range",
                       line=[(x,z),(b.x,b.z)] if excursion > TOLERANCE else [])

    if c.kind in ("district","restricted"):
        rect = footprint(b)
        bounds = Bounds(**c.box.model_dump())
        if c.kind == "restricted":
            return _spatial(c, ids, rect, aligned(bounds))
        excursion, line, polygon = excess(rect, bounds)
        return _result(ids, excursion, 0, excursion, "Maximum footprint excursion outside district",
                       line=line, polygon=polygon)
    return Check(ids=ids, status="unsupported", detail="Unsupported requirement.")


def evaluate(constraint: Constraint, before: list[Building], after: list[Building],
             max_pairs: int = 3000) -> list[Check]:
    """Scope uses original IDs and categories. Evaluate every relevant unordered pair once."""
    c = constraint
    if not c.enabled:
        return [Check(status="not_applicable", detail="Requirement disabled.")]
    lookup = {b.id:b for b in after}
    old_ids = {b.id for b in before}
    if len(lookup)!=len(after) or len(old_ids)!=len(before) or old_ids!=lookup.keys():
        return [Check(status="invalid", detail="Input and output must contain the same distinct building IDs.")]
    selected = [i for i,b in enumerate(before) if c.scope.matches(b)]
    if not selected:
        return [Check(status="not_applicable", detail="No buildings in scope.")]
    if c.kind not in PAIR_KINDS:
        return [_single(c, before[i], lookup[before[i].id]) for i in selected]

    n, k = len(before), len(selected)
    count = k*(n-k) + k*(k-1)//2
    if not count:
        return [Check(status="not_applicable", detail="At least two buildings are required.")]
    if count > max_pairs:
        raise PairLimit(f"Checking {count} building pairs exceeds the budget of {max_pairs}.")
    rects = [footprint(lookup[b.id]) for b in before]
    included = set(selected)
    results = []
    for i, a in enumerate(before):
        neighbours = range(i+1,n) if i in included else (index for index in selected if index>i)
        for j in neighbours:
            results.append(_spatial(c, [a.id,before[j].id], rects[i], rects[j]))
    return results

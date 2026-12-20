"""The wire format is also the persistent format and future training input."""

from math import isfinite
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator


Identifier = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_.:-]{1,96}$")]
Category = Literal["Residential", "Commercial", "Skyscraper"]
Material = Literal["Glass", "Masonry", "Composite"]
MATERIALS: dict[Category, Material] = {"Skyscraper": "Glass", "Residential": "Masonry", "Commercial": "Composite"}
ActionType = Literal["create", "duplicate", "delete", "update", "undo", "redo", "program"]
ActionCategory = Literal["lifecycle", "appearance", "transform", "mixed", "program", "history"]
NUMBER_KEYS = {"height", "width", "depth", "x", "z", "rotation"}
Metrics = dict[str, Annotated[float, Field(strict=True)]]
Position = Annotated[float, Field(strict=True, ge=-230, le=230)]
Dimension = Annotated[float, Field(strict=True, ge=6, le=60)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Building(Record):
    id: Identifier
    name: str = Field(min_length=1, max_length=120, pattern=r"\S")
    category: Category
    material: Material = Field(default_factory=lambda fields: MATERIALS[fields["category"]])
    x: Position
    z: Position
    width: Dimension
    depth: Dimension
    height: float = Field(strict=True, ge=4, le=180)
    rotation: float = Field(strict=True, ge=-360, le=360)
    color: str = Field(pattern=r"^#[a-fA-F0-9]{6}$")

    @model_validator(mode="after")
    def check_material(self) -> Self:
        if self.material != MATERIALS[self.category]:
            raise ValueError("Material must match the architectural category")
        return self


def changes(before: Building | None, after: Building | None) -> list[str]:
    """Creation and deletion change every editable field."""
    return [
        key for key in Building.model_fields
        if key != "id" and getattr(before, key, None) != getattr(after, key, None)
    ]


class Action(Record):
    id: Identifier
    buildingId: Identifier
    type: ActionType
    before: Building | None
    after: Building | None
    timestamp: AwareDatetime
    changedProperties: list[str]
    groupId: Identifier | None = None
    category: ActionCategory = "transform"
    differences: Metrics = Field(default_factory=dict)
    ratios: Metrics = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def upgrade_snapshot(cls, value):
        # Phase 1 payloads did not include the derived facade material.
        if not isinstance(value, dict) or not isinstance(value.get("changedProperties"), list):
            return value
        states = [s for s in (value.get("before"), value.get("after")) if s is not None]
        if states and all(isinstance(s, dict) and "material" not in s for s in states):
            if (len(states)==1 or states[0].get("category") != states[1].get("category")) and "material" not in value["changedProperties"]:
                return {**value, "changedProperties": [*value["changedProperties"], "material"]}
        return value

    @field_validator("timestamp", mode="before")
    @classmethod
    def require_iso_timestamp(cls, value):
        if isinstance(value, str) and "T" in value:
            return value
        raise ValueError("Use a timezone-aware ISO 8601 timestamp")

    @model_validator(mode="after")
    def check_transition(self) -> Self:
        if self.before == self.after:
            raise ValueError("An action must change the scene")
        for state in [self.before, self.after]:
            if state and state.id != self.buildingId:
                raise ValueError("Building ID must match both snapshots")
        if self.type in ("create", "duplicate") and self.before is not None:
            raise ValueError("A new building has no previous state")
        if self.type == "delete" and self.after is not None:
            raise ValueError("A deleted building has no new state")
        if self.type in ("update","program") and (self.before is None or self.after is None):
            raise ValueError("An update requires both snapshots")
        if self.type == "program" and not self.groupId:
            raise ValueError("A program edit needs an execution ID")
        if self.groupId and self.type not in ("program", "undo", "redo"):
            raise ValueError("Only program operations may be grouped")
        if sorted(self.changedProperties) != sorted(changes(self.before, self.after)):
            raise ValueError("changedProperties must list exactly the fields that changed")
        numbers = NUMBER_KEYS.intersection(self.changedProperties)
        differences, ratios = {}, {}
        if self.before and self.after:
            for key in sorted(numbers):
                old, new = getattr(self.before,key), getattr(self.after,key)
                differences[key] = new - old
                if old != 0 and isfinite(new / old):
                    ratios[key] = new / old
        if self.type in ("undo", "redo"):
            category = "history"
        elif self.type == "program":
            category = "program"
        elif not self.before or not self.after:
            category = "lifecycle"
        elif not numbers:
            category = "appearance"
        else:
            category = "transform" if len(numbers)==len(self.changedProperties) else "mixed"
        for field, expected in (("category",category), ("differences",differences), ("ratios",ratios)):
            if field in self.model_fields_set and getattr(self,field) != expected:
                raise ValueError(f"Incorrect action {field}")
            setattr(self, field, expected)
        return self


class Revision(Record):
    revision: int = Field(ge=0, strict=True)


class Scene(Revision):
    buildings: list[Building]
    demonstrations: list[Action]

    @model_validator(mode="after")
    def check_ids(self) -> Self:
        if len({b.id for b in self.buildings}) != len(self.buildings):
            raise ValueError("Building IDs must be unique")
        if len({a.id for a in self.demonstrations}) != len(self.demonstrations):
            raise ValueError("Action IDs must be unique")
        return self

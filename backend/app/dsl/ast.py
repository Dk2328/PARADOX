"""Pydantic's discriminated unions give each operand a precise, recursive type."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel, model_validator

from ..models import Category
from .grammar import (
    MAX_INSTRUCTIONS, MAX_NUMBER, ArithmeticOp, ComparisonOp, CoordinateOp,
    LogicalOp, PropertyOp, ScalarOp,
)
from .validator import check_budget


class Node(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)


class Constant(Node):
    op: Literal["CONSTANT"]
    value: float = Field(ge=-MAX_NUMBER, le=MAX_NUMBER)


class Property(Node):
    op: PropertyOp


class Arithmetic(Node):
    op: ArithmeticOp
    left: Expr
    right: Expr


Expr = Annotated[Constant | Property | Arithmetic, Field(discriminator="op")]


class Comparison(Node):
    op: ComparisonOp
    left: Expr
    right: Expr


class TypeCheck(Node):
    op: Literal["BUILDING_TYPE_IS"]
    category: Category


class Logical(Node):
    op: LogicalOp
    left: Predicate
    right: Predicate


class Negation(Node):
    op: Literal["NOT"]
    condition: Predicate


Predicate = Annotated[Comparison | TypeCheck | Logical | Negation, Field(discriminator="op")]


class Scalar(Node):
    op: ScalarOp
    value: Expr


class Coordinates(Node):
    op: CoordinateOp
    x: Expr
    z: Expr


class Color(Node):
    op: Literal["SET_COLOR"]
    color: str = Field(pattern=r"^#[a-fA-F0-9]{6}$")


class Branch(Node):
    op: Literal["IF"]
    condition: Predicate
    then: Instruction
    otherwise: Instruction | None = None


class Sequence(Node):
    op: Literal["SEQUENCE"]
    # JSON arrays become immutable tuples. Later edits cannot bypass validation.
    steps: tuple[Instruction, ...] = Field(strict=False, min_length=1, max_length=MAX_INSTRUCTIONS)


Instruction = Annotated[Scalar | Coordinates | Color | Branch | Sequence, Field(discriminator="op")]


class Program(RootModel[Instruction]):
    model_config = ConfigDict(frozen=True)

    @model_validator(mode="before")
    @classmethod
    def validate_raw_program(cls, value: object) -> object:
        check_budget(value)
        return value

"""Readable representations share one formatter for previews and execution."""

from pydantic import BaseModel

from ..models import Building
from .ast import (
    Arithmetic, Branch, Color, Comparison, Constant, Coordinates, Expr, Instruction,
    Logical, Negation, Predicate, Program, Property, Scalar, Sequence,
)
from .grammar import PROPERTIES

SYMBOLS = {
    "ADD": "+", "SUBTRACT": "−", "MULTIPLY": "×", "DIVIDE": "÷",
    "GREATER_THAN": ">", "LESS_THAN": "<", "EQUAL_TO": "=",
}


class Step(BaseModel):
    op: str
    expression: str
    result: str


class Result(BaseModel):
    before: Building
    after: Building
    steps: list[Step]


def number(value: float) -> str:
    # Keep all significant digits, but omit .0 on whole metres.
    return str(int(value)) if float(value).is_integer() else str(value)


def expression(node: Expr | Predicate, nested: bool = False) -> str:
    if isinstance(node, Constant):
        return number(node.value)
    if isinstance(node, Property):
        return PROPERTIES[node.op]
    if isinstance(node, Negation):
        return f"NOT ({expression(node.condition)})"
    if isinstance(node, (Arithmetic, Comparison, Logical)):
        left = expression(node.left, True)
        right = expression(node.right, True)
        text = f"{left} {SYMBOLS.get(node.op, node.op)} {right}"
    else:
        text = f"type = {node.category}"
    return f"({text})" if nested else text


def operands(node: Color | Coordinates | Scalar) -> str:
    if isinstance(node, Color):
        return node.color
    if isinstance(node, Coordinates):
        return f"{expression(node.x)}, {expression(node.z)}"
    return expression(node.value)


def pseudocode(program: Program) -> str:
    lines: list[str] = []

    def render(node: Instruction, indent: str) -> None:
        if isinstance(node, Sequence):
            for step in node.steps:
                render(step, indent)
        elif isinstance(node, Branch):
            lines.append(f"{indent}IF {expression(node.condition)}:")
            render(node.then, indent + "    ")
            if node.otherwise is not None:
                lines.append(f"{indent}ELSE:")
                render(node.otherwise, indent + "    ")
        else:
            lines.append(f"{indent}{node.op}({operands(node)})")

    render(program.root, "")
    return "\n".join(lines)


def describe_change(before: Building, after: Building, fields: list[str]) -> str:
    def show(field: str, building: Building) -> str:
        value = getattr(building, field)
        if field == "color":
            return value
        return number(value) + ("°" if field == "rotation" else " m")

    return ", ".join(
        f"{key} {show(key, before)} → {show(key, after)}" for key in fields
    )

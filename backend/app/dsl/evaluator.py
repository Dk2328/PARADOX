"""Evaluate only typed DSL nodes. Reads always use the current building."""

from ..models import Building
from .ast import Comparison, Constant, Expr, Logical, Negation, Predicate, Property, TypeCheck
from .grammar import MAX_NUMBER, PROPERTIES


class ExecutionError(ValueError):
    """A valid program encountered an invalid operation on this input."""


def bounded(value: float) -> float:
    if not -MAX_NUMBER <= value <= MAX_NUMBER:
        raise ExecutionError(f"Numeric result must be finite and within ±{MAX_NUMBER}")
    return value


def evaluate(expr: Expr, building: Building) -> float:
    if isinstance(expr, Constant):
        return expr.value
    if isinstance(expr, Property):
        return getattr(building, PROPERTIES[expr.op])

    left = evaluate(expr.left, building)
    right = evaluate(expr.right, building)
    if expr.op == "ADD":
        return bounded(left + right)
    if expr.op == "SUBTRACT":
        return bounded(left - right)
    if expr.op == "MULTIPLY":
        return bounded(left * right)
    if right == 0:
        raise ExecutionError("Division by zero")
    return bounded(left / right)


def test_condition(predicate: Predicate, building: Building) -> bool:
    if isinstance(predicate, TypeCheck):
        return building.category == predicate.category
    if isinstance(predicate, Negation):
        return not test_condition(predicate.condition, building)
    if isinstance(predicate, Logical):
        left = test_condition(predicate.left, building)
        if predicate.op == "AND":
            return left and test_condition(predicate.right, building)
        return left or test_condition(predicate.right, building)
    if isinstance(predicate, Comparison):
        left = evaluate(predicate.left, building)
        right = evaluate(predicate.right, building)
        if predicate.op == "GREATER_THAN":
            return left > right
        if predicate.op == "LESS_THAN":
            return left < right
        return left == right
    raise ExecutionError("Unsupported condition")

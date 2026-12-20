"""Closed vocabulary of the PARADOX JSON language and its resource limits."""

from typing import Literal, get_args

MAX_INSTRUCTIONS = 64
MAX_NODES = 256
MAX_DEPTH = 16
MAX_NUMBER = 1_000_000

PropertyOp = Literal["BUILDING_HEIGHT", "BUILDING_WIDTH", "BUILDING_DEPTH", "POSITION_X", "POSITION_Z", "BUILDING_ROTATION"]
ArithmeticOp = Literal["ADD", "SUBTRACT", "MULTIPLY", "DIVIDE"]
ComparisonOp = Literal["GREATER_THAN", "LESS_THAN", "EQUAL_TO"]
LogicalOp = Literal["AND", "OR"]
ScalarOp = Literal["ROTATE", "SCALE", "SET_HEIGHT", "SET_WIDTH", "SET_DEPTH"]
CoordinateOp = Literal["MOVE", "SET_POSITION"]

INSTRUCTIONS = {
    "IF", "SEQUENCE", "SET_COLOR", *get_args(ScalarOp), *get_args(CoordinateOp),
}
OPERATIONS = {
    *INSTRUCTIONS, "CONSTANT", "NOT", "BUILDING_TYPE_IS", *get_args(PropertyOp),
    *get_args(ArithmeticOp), *get_args(ComparisonOp), *get_args(LogicalOp),
}
PROPERTIES = {
    "BUILDING_HEIGHT": "height", "BUILDING_WIDTH": "width", "BUILDING_DEPTH": "depth",
    "POSITION_X": "x", "POSITION_Z": "z", "BUILDING_ROTATION": "rotation",
}

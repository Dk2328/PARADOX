"""Bound work before Pydantic recursively builds any AST nodes."""

from .grammar import INSTRUCTIONS, MAX_DEPTH, MAX_INSTRUCTIONS, MAX_NODES, MAX_NUMBER, OPERATIONS


def check_budget(root: object) -> None:
    """Visit even unreachable branches. An array adds no extra instruction depth."""
    pending = [(root, 1)]
    nodes = instructions = 0
    while pending:
        node, depth = pending.pop()
        if depth > MAX_DEPTH:
            raise ValueError(f"Maximum program depth is {MAX_DEPTH} nodes including the root")
        if not isinstance(node, dict) or len(node) > 4:
            raise ValueError("Each DSL node must be an object with op and its operands")
        op = node.get("op")
        if not isinstance(op, str) or len(op) > 32 or op not in OPERATIONS:
            raise ValueError("Unsupported or missing DSL operation")
        nodes += 1
        instructions += int(op in INSTRUCTIONS)
        if instructions > MAX_INSTRUCTIONS:
            raise ValueError(f"Maximum instruction count is {MAX_INSTRUCTIONS}")
        if nodes > MAX_NODES:
            raise ValueError(f"Maximum program size is {MAX_NODES} AST nodes")

        for key, value in node.items():
            if not isinstance(key, str) or len(key) > 16:
                raise ValueError("Invalid DSL operand name")
            if key in ("op", "category", "color"):
                if not isinstance(value, str) or len(value) > 32:
                    raise ValueError(f"Invalid text value for {key}")
            elif key == "value" and op == "CONSTANT":
                if type(value) not in (int, float) or not -MAX_NUMBER <= value <= MAX_NUMBER:
                    raise ValueError(f"Constants must be finite numbers in ±{MAX_NUMBER}")
            elif key == "steps":
                if not isinstance(value, (list, tuple)) or not 1 <= len(value) <= MAX_INSTRUCTIONS:
                    raise ValueError(f"SEQUENCE requires 1 to {MAX_INSTRUCTIONS} steps")
                pending.extend((item, depth + 1) for item in value)
            elif key == "otherwise" and value is None:
                continue
            else:
                pending.append((value, depth + 1))

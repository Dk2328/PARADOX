"""Bounded, deterministic search over executable PARADOX programs."""
from functools import lru_cache
from hashlib import sha256
from typing import Literal
from random import Random
from time import perf_counter

from ..dsl import ExecutionError, Program, interpret, pseudocode
from ..models import Action, Building, NUMBER_KEYS, Record, changes
from .enumeration import programs
from .ml.ranker import Ranking, RequestMode, prioritize

TOLERANCE = 1e-6
MAX_EXAMPLES = 24
MAX_CANDIDATES = 384
MAX_CHECKS = 6144
MAX_NODES = 11
MAX_DEPTH = 5  # instruction and expression levels, including absolute angle conversion


class Check(Record):
    demonstrationId: str
    matched: bool
    predicted: dict[str, float]
    unexpected: list[str]
    error: str | None


class Candidate(Record):
    id: str
    status: Literal["consistent", "rejected", "eliminated"]
    score: tuple[int, int, int, int, int, int]
    program: Program
    pseudocode: str
    consistent: bool
    matched: int
    preserved: int
    invalid: int
    nodes: int
    depth: int
    constants: int
    checks: list[Check]

    def rank(self):
        return tuple(-v for v in self.score)


class Search(Record):
    consistent: list[Candidate]
    rejected: list[Candidate]
    evaluated: int
    checks: int
    executions: int
    exhausted: bool
    message: str
    tolerance: float = TOLERANCE


def unsupported_reason(action: Action) -> str | None:
    if action.type != "update":
        return "Use a manual edit to an existing building."
    fields = set(action.changedProperties)
    if not fields <= NUMBER_KEYS:
        return "Appearance and category edits cannot teach a numerical rule."
    if len(fields) > 1 and not fields <= {"x", "z"}:
        return "Change one dimension, rotation or the X/Z position per edit."
    return None


def validate(actions: list[Action]) -> None:
    if not actions:
        raise ValueError("Select at least one manual demonstration before discovering rules.")
    if len(actions) > MAX_EXAMPLES or len({a.id for a in actions}) != len(actions):
        raise ValueError(f"Select up to {MAX_EXAMPLES} distinct demonstrations.")
    for action in actions:
        reason = unsupported_reason(action)
        if reason:
            raise ValueError(reason)
    fields = set().union(*(a.changedProperties for a in actions))
    if len(fields) > 1 and not fields <= {"x", "z"}:
        raise ValueError("Select edits to the same property, or pair X and Z movements.")


def complexity(program: Program) -> tuple[int, int, int]:
    def measure(node):
        children = [measure(value) for value in node.values() if isinstance(value, dict)]
        return (1 + sum(n for n, _, _ in children),
                1 + max((d for _, d, _ in children), default=0),
                int(node["op"] == "CONSTANT") + sum(c for _, _, c in children))

    raw = program.model_dump()
    if raw["op"] not in {"SET_HEIGHT", "SET_WIDTH", "SET_DEPTH", "MOVE", "SET_POSITION", "ROTATE"}:
        raise ValueError("Only a single numeric assignment, movement or rotation is supported.")
    nodes, depth, constants = measure(raw)
    if nodes > MAX_NODES or depth > MAX_DEPTH:
        raise ValueError(f"Discovery supports at most {MAX_NODES} nodes and depth {MAX_DEPTH}.")
    return nodes, depth, constants


def _evaluate(program: Program, actions: list[Action]) -> tuple[Candidate, int]:
    nodes, depth, constants = complexity(program)

    # Scoped to this AST and this request. Repeated inputs can have different labels.
    inputs = {a.before.model_dump_json(): a.before for a in actions}

    @lru_cache(maxsize=MAX_EXAMPLES)
    def predict(key: str) -> tuple[Building | None, str | None]:
        try:
            return interpret(program, inputs[key]).after, None
        except ExecutionError as error:
            return None, str(error)

    checks = []
    for a in actions:
        after, error = predict(a.before.model_dump_json())
        predicted, unexpected, match = {}, [], False
        if after is not None:
            unexpected = sorted(set(changes(a.before, after)) - set(a.changedProperties))
            predicted = {k: getattr(after, k) for k in [*a.changedProperties, *unexpected]}
            # Tolerance applies only to edited numbers. Other fields must be identical.
            match = not unexpected and all(
                abs(predicted[k] - getattr(a.after, k)) <= TOLERANCE for k in a.changedProperties
            )
        checks.append(Check(demonstrationId=a.id, matched=match, predicted=predicted,
                            unexpected=unexpected, error=error))
    matched = sum(c.matched for c in checks)
    preserved = sum(not c.error and not c.unexpected for c in checks)
    invalid = sum(bool(c.error) for c in checks)
    return Candidate(
        id=sha256(program.model_dump_json().encode()).hexdigest(),
        status="consistent" if matched == len(actions) else "rejected",
        score=(matched, preserved, -invalid, -nodes, -depth, -constants),
        program=program, pseudocode=pseudocode(program), matched=matched,
        consistent=matched == len(actions), checks=checks,
        preserved=preserved, invalid=invalid,
        nodes=nodes, depth=depth, constants=constants,
    ), predict.cache_info().misses


def evaluate(program: Program, actions: list[Action]) -> Candidate:
    validate(actions)
    return _evaluate(program, actions)[0]


def discover(actions: list[Action], *, max_candidates: int = MAX_CANDIDATES,
             max_checks: int = MAX_CHECKS, mode: RequestMode = "default") -> Search:
    return search_with_stats(actions, max_candidates=max_candidates, max_checks=max_checks, mode=mode)[0]


def search_with_stats(actions: list[Action], *, max_candidates: int = MAX_CANDIDATES,
                      max_checks: int = MAX_CHECKS, mode: RequestMode = "default",
                      benchmark_rng: Random | None = None) -> tuple[Search, Ranking]:
    start = perf_counter()
    validate(actions)
    if not 1 <= max_candidates <= MAX_CANDIDATES or not 1 <= max_checks <= MAX_CHECKS:
        raise ValueError("Invalid search budget.")
    limit = min(max_candidates, max_checks // len(actions))
    # Freeze exactly the Phase 3 pool BEFORE ordering. Even the last program
    # must be checked, since it could change the next clarification question.
    pool = list(programs(actions,limit)) if limit else []
    order, trace = prioritize(actions, pool, mode)
    if benchmark_rng is not None:
        if mode != "symbolic":
            raise ValueError("Random baseline requires the unranked pool")
        start_rank = perf_counter()
        benchmark_rng.shuffle(order)
        trace.mode = "random"
        trace.model = "Random permutation"
        trace.rankMs += (perf_counter()-start_rank)*1000
    evaluated_by_index = {}
    executions = 0
    for i in order:
        candidate, calls = _evaluate(pool[i], actions)
        executions += calls
        evaluated_by_index[i] = candidate
        trace.order.append(candidate.id)
        trace.elapsedMs.append((perf_counter()-start)*1000)
        if candidate.consistent and trace.firstVerified is None:
            trace.firstVerified = len(trace.order)
    # Keep generation-order tie breaks in the symbolic results, even after
    # reordering executions. Active learning sees exactly the original set.
    consistent, rejected = [], []
    for i in range(len(pool)):
        candidate = evaluated_by_index[i]
        (consistent if candidate.consistent else rejected).append(candidate)
    evaluated = len(consistent) + len(rejected)
    exhausted = evaluated == limit
    if not consistent:
        message = "No consistent rule found in the programs tested."
    elif len(consistent) > 1:
        message = "Ambiguous. Several rules match every example. Compare their predictions."
    else:
        message = "One tested rule matches every example. Check it on an unseen building."
    if exhausted:
        message += " Search budget reached. Some expressions may be untested."
    result = Search(
        consistent=sorted(consistent, key=Candidate.rank),
        rejected=sorted(rejected, key=Candidate.rank),
        evaluated=evaluated, checks=evaluated * len(actions), executions=executions,
        exhausted=exhausted, message=message,
    )
    trace.totalMs = (perf_counter()-start)*1000
    return result, trace

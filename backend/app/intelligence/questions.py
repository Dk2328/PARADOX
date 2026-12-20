"""Finite query-by-committee search. No storage, rendering or scene mutation."""
from collections.abc import Iterable, Iterator
from itertools import combinations, islice
from math import dist, fsum, log2
from random import Random
from uuid import uuid4

from ..dsl import ExecutionError, interpret
from ..models import Building, MATERIALS, Record
from .engine import Candidate, MAX_CANDIDATES, TOLERANCE

AXES = ("height", "width", "depth", "x", "z", "rotation")
BOUNDS = {"height": (4, 180), "width": (6, 60), "depth": (6, 60),
          "x": (-230, 230), "z": (-230, 230), "rotation": (-360, 360)}
MAX_PROBES = 40


class Outcome(Record):
    id: str
    building: Building
    candidateIds: list[str]


class Question(Record):
    id: str
    original: Building
    outcomes: list[Outcome]
    entropy: float
    expectedEntropy: float
    gain: float
    tested: int = 0
    invalid: int = 0


def entropy(counts: Iterable[int]) -> float:
    weights = list(counts)
    if any(w < 0 for w in weights):
        raise ValueError("Negative probability weight")
    total = sum(weights)
    return -fsum((w / total) * log2(w / total) for w in weights if w)


def information(counts: list[int]) -> tuple[float, float, float]:
    """A uniform prior. An answer leaves a uniform posterior within its group."""
    n = sum(counts)
    if not counts or min(counts) < 1:
        raise ValueError("Outcome groups must be nonempty")
    current = log2(n)
    expected = fsum(size / n * log2(size) for size in counts)
    return current, expected, current - expected


def equivalent(left: Building, right: Building) -> bool:
    return (all(getattr(left, k) == getattr(right, k) for k in ("id", "name", "category", "color", "material"))
            and all(abs(getattr(left, k) - getattr(right, k)) <= TOLERANCE for k in AXES))


def variations(original: Building) -> Iterator[Building]:
    """Interleave easy one-axis probes with coupled perturbations at several scales."""
    seed = original.model_dump()
    categories = list(MATERIALS)
    for step in range(MAX_PROBES):
        cycle, index = divmod(step, 10)
        axes = (AXES[index],) if index < len(AXES) else AXES
        patch = {}
        for j, key in enumerate(axes):
            low, high = BOUNDS[key]
            current = seed[key]
            # Different increments break correlations such as height == width.
            stride = (high - low) * (.08, .19, .035, .29)[cycle]
            if len(axes) > 1:
                stride *= (.22 + ((index * 7 + j * 3) % 11) / 10)
            sign = (-1 if (cycle + (index >> (j % 3) if len(axes)>1 else 0)) % 2 else 1)
            delta = sign * max(1, round(stride))
            if not low <= current + delta <= high:
                delta = -delta
            patch[key] = round(current + delta, 6)
        if index == 9:
            category = categories[(categories.index(original.category) + cycle % 2 + 1) % 3]
            patch.update(category=category, material=MATERIALS[category])
        yield Building.model_validate({**seed, **patch})


def partition(candidates: list[Candidate], state: Building) -> list[Outcome] | None:
    """Reject an unsafe probe as a whole. Every hypothesis gets a turn."""
    results = []
    invalid = False
    for candidate in candidates:
        try:
            results.append((candidate.id, interpret(candidate.program, state).after))
        except ExecutionError:
            invalid = True
    if invalid:
        return None

    groups: list[Outcome] = []
    for key, after in results:
        match = next((g for g in groups if equivalent(g.building, after)), None)
        if match is None:
            groups.append(Outcome(id=f"out-{len(groups)+1}", building=after, candidateIds=[key]))
        else:
            match.candidateIds.append(key)
    return groups


def quality(q: Question):
    # Gain first. Prefer fewer choices, then clearly separated, readable values.
    vectors = [tuple(getattr(o.building, k) for k in AXES) for o in q.outcomes]
    gap = min(dist(a, b) for a, b in combinations(vectors, 2))
    decimals = sum(v != round(v, 1) for vector in vectors for v in vector)
    return (round(q.gain, 12), -len(vectors), round(gap, 6), -decimals)


def propose(candidates: list[Candidate], original: Building, used: list[Building], *,
            budget: int = MAX_PROBES, rng: Random | None = None) -> Question | None:
    if not 0 <= budget <= MAX_PROBES or len(candidates) > MAX_CANDIDATES:
        raise ValueError("Question search budget exceeded")
    if len(candidates) < 2:
        return None
    useful = []
    tested = invalid = 0
    # All candidates read numeric properties. Changing category alone would
    # repeat the same question, so deduplicate numeric inputs across skips.
    def key(b):
        return tuple(getattr(b, k) for k in AXES)

    seen = {key(b) for b in [original, *used]}
    for probe in islice(variations(original), budget):
        if key(probe) in seen:
            continue
        seen.add(key(probe))
        tested += 1
        outcomes = partition(candidates, probe)
        if outcomes is None:
            invalid += 1
            continue
        if len(outcomes) < 2:
            continue
        before, after, gain = information([len(o.candidateIds) for o in outcomes])
        useful.append(Question(id=str(uuid4()), original=probe, outcomes=outcomes,
                               entropy=before, expectedEntropy=after, gain=gain))
    if not useful:
        return None
    best = rng.choice(useful) if rng is not None else max(useful, key=quality)
    return best.model_copy(update={"tested": tested, "invalid": invalid})

# How PARADOX computes an answer

Follow a single dependency through the system. A building starts at X = 10 m with a width of 20 m. Moving by its width, then doubling that width, ends at X = 30 m with a width of 40 m. The requirement compares final width to **absolute displacement**, which is 20 m. The shortfall is 20 m. A rendering of the final building alone would hide the order that caused it.

## From edits to executable programs

[Discovery](backend/app/intelligence/enumeration.py) infers literals, offsets, factors, ratios and affine coefficients from selected before/after pairs. It combines them with six numeric property reads and a bounded arithmetic grammar. A width edit can yield a `SET_WIDTH` tree. Horizontal movement can use a relative `MOVE` or an absolute `SET_POSITION`. Each can agree on today's input and behave differently tomorrow.

The [DSL](backend/app/dsl/) validates typed trees, including untaken branches. The interpreter executes assignments against a copy, checks bounds before rounding and makes the result available to the next operation. A candidate must match each edited quantity within an absolute `1e-6` and preserve every unrelated field. An invalid execution rejects the candidate. Distinct programs that agree on the examples remain available.

| Limit | Discovery | General DSL |
| --- | --- | --- |
| Structure | One instruction, at most 11 nodes, depth 5 | At most 64 instructions, 256 nodes, depth 16 |
| Work | 24 examples, 384 programs, 6,144 example checks per request | Up to 512 targets per run |
| Supported outputs | One dimension, rotation or X/Z movement | Also includes conditions and sequences |

A saved rule executes its tree on the new input. It needs no lookup of a past output. For instance, the rule `height × 2` maps 35 to 70, even when training showed only 20 → 40.

## Two decisions with different objectives

**Which program to test next?** A [Random Forest](ML_MODEL_REPORT.md) scores syntax and evidence features from a fixed candidate pool. The offline training pipeline supplies a validated numeric model to the server. Scores determine a stable permutation. The interpreter still compares the complete bounded pool, and display ordering uses symbolic criteria including matches, preservation, invalid executions, size, depth and literals. A model error restores the original search order.

**Which question to ask next?** [Question generation](backend/app/intelligence/questions.py) tries up to 40 hypothetical inputs, executes every survivor and discards an input if any program fails. It groups equivalent output states and gives each surviving tree equal weight. For group sizes `nᵢ` summing to `N`, the gain in bits is

```text
log₂(N) − Σ (nᵢ / N) log₂(nᵢ)
```

For four candidates, a 2–2 split gives one bit. A 3–1 split gives about 0.811 bits. The first is preferable under this prior. Ties favour fewer choices, larger separation and simpler decimal displays. Equivalent trees can make a unique answer impossible. A correction outside the offered outputs can trigger bounded resynthesis. Skip adds no evidence. Undo restores the previous survivor set and issues a new question ID.

## Composition and failure discovery

A [composition](FUNCTION_COMPOSITION_SPEC.md) pins versions. Static reads and writes identify where a change can matter. Only execution establishes what changed. In the opening example, the mover reads width before the writer doubles it. The reverse order gives X = 50 m, width = 40 m and actual displacement = 40 m.

[Constraint analysis](PARADOX_ENGINE_SPEC.md) checks the final state or every expanded execution block. Preservation compares against the original input. Spatial checks use oriented rectangular footprints in X/Z. Touching gives zero clearance. Polygon overlap and closest edge measurements come from the evaluator. Scope can include neighbours outside a transformation target.

Random sampling tries seeded inputs. Boundary search probes limits and nearby values. Z3 asks whether an admissible input can exhibit a violation in the encoded subset. A proposed witness returns to the concrete interpreter for replay. The input, execution order, measurements and verdict need to agree before the witness is confirmed.

## Repair and verification

[Repair search](REPAIR_ENGINE_SPEC.md) starts from a replayed failure. It considers reordering, parameters and constants, expression substitutions, conditional edits, corrective steps and combinations. Dependency-aware ordering can try a writer before a reader. A local Z3 query can suggest a small numeric correction. Previously failed probes receive priority when checking later proposals. A candidate can resolve the first failure and still fail another input.

The validator checks applicable requirements and policy locks, replays protected demonstrations and clarifications, repeats execution and runs the declared probes. Ranking combines program edits, geometric differences, changes to literals, extra complexity and user preferences. A low cost expresses the selected policy. Two equally inexpensive edits may represent different design choices.

[Verification](VERIFICATION_ENGINE_SPEC.md) is a separate question about a particular program, requirement set and domain. For the reordered example, let starting width be `w` and X be `x`. At the end, width is `2w` and X is `x + 2w`. The equality follows for positive widths **provided execution stays valid**. For example, widths 6–30 and X from −60 to 60 keep both assignments in editor bounds. Width 31 would require 62 m and fail the 60 m ceiling. Changing the domain changes what can be claimed.

The [verification engine](backend/app/verification.py) starts by replaying the protected evidence. For one or two roles, the formal path constrains independent inclusive integer ranges and category choices. The violation query includes undefined execution, failed observations at the requested times and changed protected fields. In a repair, a protected field is compared to the failing program's output on the same input. The laboratory checks the execution bounds even when an assignment would have no legal result.

| Result | Interpretation |
| --- | --- |
| Formally verified | The violation query was unsatisfiable and each requirement can apply in the declared domain. |
| Confirmed counterexample | A solver witness failed and the interpreter reproduced the failure. |
| Requirement violated | A protected example or numerical test failed. |
| Passed declared tests | The finite run passed and exercised each requirement. It leaves unsampled inputs open. |
| Unsupported | The requested translation cannot represent this case. Try a concrete run. |
| Inconclusive | A deadline, empty scope, replay disagreement or another unresolved check prevents a conclusion. |

The exact encoding restricts arithmetic to at most six binary fractional places. Assigning a multiple of 1/64 preserves its value under the interpreter's six-decimal rounding. A decimal multiplier like 1.1, a variable divisor or rotated spatial geometry can fall outside the supported fragment. The bounded path uses the real interpreter, starting with domain corners and then seeded samples. Larger city inputs are limited to their stored snapshot. Inspect the [stored certificate](backend/app/verification_routes.py) for the precise request and result before reusing a conclusion.

## Evidence to inspect

- [Active learning](TEST_REPORT_PHASE_4.md) records question counts and unresolved ambiguity.
- [Model comparison](BENCHMARK_REPORT_PHASE_5.md) separates ranking quality from end-to-end time.
- [Counterexample benchmark](BENCHMARK_REPORT_PHASE_7.md) distinguishes native symbolic results from fallback searches.
- [Repair benchmark](BENCHMARK_REPORT_PHASE_8.md) compares search and evidence checks under shared budgets.
- [Release benchmarks](FINAL_BENCHMARK_REPORT.md) consolidate the measured outcomes and limits.

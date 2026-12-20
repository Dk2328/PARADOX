# Paradox Engine · Phase 7

The Constraint Laboratory defines versioned requirements. The Paradox Chamber checks a proposed program on a scene or searches for hypothetical inputs that violate a requirement. Analysis writes its own reports. It never commits building changes, adds demonstrations, trains a model or repairs a program.

## Execution and evidence

1. Resolve the selected saved program, discovered rule, up to 63 pinned Function DNA calls, built-in example or unmodified state. Save the substituted DSL, function versions, requirement versions and arguments in the report.
2. Expand sequences into ordered blocks. An `IF` is one block, including any sequence inside the chosen branch. Interpreter steps inside a branch remain visible in the trace.
3. Execute each block against the current building state with the Phase 2 interpreter. A concrete check can select transformation targets while leaving neighbours in the scene. A search transforms every input template. An illegal assignment invalidates the entire execution, including earlier intermediate results.
4. Evaluate `timing="final"` at the last block and `timing="each"` after every block. With no blocks, evaluate the original state once. Step 0 is the input. All preservation and relationship checks refer back to that input.
5. Replay a proposed violation and require matching inputs, step traces, output states, observed measurements and verdicts before reporting a counterexample.

A plan records reads, writes, shared properties and links to affected requirements. The evidence endpoint returns measurements at every step for one observation. `firstStep` starts the uninterrupted run of violations ending at that observation. A value of 0 means the input already failed. A final-only check can pass after an intermediate failure. Contributors are steps that actually changed properties the requirement reads. This identifies relevant changes without claiming that removing a step would fix the result.

## Requirements and geometry

A draft contains `name`, optional `description`, `kind`, operands, `scope`, `timing` and `enabled`. Saving adds `id`, `version` and `createdAt`. The API accepts up to 24 distinct enabled requirement references per analysis. Examples also include their built-in requirement.

Scope defaults to the entire input. Choose either `scope.ids` or `scope.category`, evaluated on the original state. A pair is included once when either member matches. Transformation targets and requirement scope are independent.

| Kind | Test |
| --- | --- |
| `min`, `max` | Compare a numeric `field` against the inclusive `limit`. |
| `preserveDimensions`, `preservePosition`, `preserveCategory` | Preserve width, depth and height, both coordinates, or the category respectively. |
| `unchanged` | Preserve one field, including name, colour, category or material. |
| `originalWidth`, `finalWidth` | Compare absolute X displacement with the specified width. |
| `heightFormula` | Compare resulting height with the validated DSL `expr` evaluated against original properties. |
| `position`, `district` | Keep the centre or the whole footprint inside `box`, respectively. |
| `restricted` | Forbid penetration of `box` by the footprint. |
| `spacing`, `noOverlap` | Require edge clearance of at least `limit` or forbid positive footprint penetration. |

Distances and dimensions use metres. Rotation uses degrees. Numeric checks flag errors greater than `1e-6` in the corresponding unit. Text comparisons are case-sensitive. Multi-axis checks report the largest deviation. Boxes have ordered `minX`, `maxX`, `minZ`, `maxZ` bounds.

The concrete evaluator uses oriented X/Z rectangles centred at each building, with half-extents width/2 and depth/2. Positive Y rotation follows Three.js, mapping local (x, z) to (x cos θ + z sin θ, −x sin θ + z cos θ). Cardinal rotations use exact interval arithmetic. Other angles use separating axes from both rectangles, convex clipping for the intersection and closest vertex-to-edge points for separated rectangles. Penetration is the shortest separating translation, including containment. Touching has zero clearance and passes `noOverlap`. The spacing deficit is the required clearance minus the measured edge distance, floored at zero and subject to tolerance.

Checks include affected IDs, observed and required values, magnitude, unit and relevant line or polygon coordinates. The renderer can display these measurements and the original and proposed trace states without recomputing the verdict. The model considers projected building footprints, excluding decorative façade details, roads and roof meshes.

## Search domain and budgets

One or two distinct building templates vary independently over the same inclusive integer intervals and selected categories. IDs, names and colours remain fixed as inputs. Material follows category. Initial states can already violate a requirement, including coincident building centres. The query concerns successful executions that end in or pass through a required violation. It imposes no initial compliance condition.

| Input | Default interval | Allowed interval |
| --- | --- | --- |
| height | 10…90 | 4…180 |
| width | 6…30 | 6…60 |
| depth | 8…34 | 6…60 |
| x | −60…60 | −230…230 |
| z | −50…50 | −230…230 |
| rotation | 0…0 | −360…360 |

The default category set is Residential, Commercial and Skyscraper. Concrete scene analysis accepts up to 512 distinct buildings and supports fractional values.

- `random` uses a local seeded generator over integer ranges and category combinations.
- `boundary` cycles through endpoints, midpoints, zero, nearby thresholds and category combinations. Pair proposals include axial placements near touching and spacing limits. Every fourth proposal uses the seeded random generator.
- `z3` asks for an input making at least one applicable check fail. The solver proposes input states only. The interpreter supplies all visible execution results.

Default budgets are 128 proposals, 3000 ms per search, 1000 ms for symbolic analysis, 12,000 pair checks per concrete execution and seed 4050. Maxima are 2,000 proposals, 15,000 ms, 5,000 ms and 30,000 pairs. Each concrete execution also caps observations at 40,000. Pair budgets accumulate across requirements and steps. `tested` counts concrete proposals, including invalid inputs, excluding replay and internal SMT operations. `valid` counts completed executions. A symbolic proof can have zero concrete proposals.

### Formal semantics and limitations

Each job uses a private Z3 context. Integer inputs and rational expressions model property reads, constants, addition, subtraction, multiplication, division by a nonzero literal, assignments, movement, rotation, scale, colour, sequences, comparisons, category tests, boolean logic and conditionals. Both coordinate operands read the same pre-operation state. Path guards model short-circuiting and branch-specific validity. Active arithmetic results must stay within ±1,000,000. Every active assignment must satisfy editor bounds before subsequent instructions run.

The supported arithmetic grid uses at most six binary fractional bits, so values are exact multiples of 1/64. Six-decimal assignment rounding leaves these values unchanged. Static bounds conservatively track precision through multiplication and branches. Division requires an exactly representable divisor and reciprocal. An expression such as multiplication by 1.5 is supported. A factor of 1.1 or a variable divisor triggers fallback, even in a branch the solver might never take.

Formal footprint checks require a zero-rotation input range and no rotation instruction. Doubled axial gaps are twice the absolute centre separation minus the sum of the corresponding dimensions. Both gaps must be negative for overlap. For clearance, clamp each gap to zero from below, halve it, then compare the squared distance to the squared tolerance-adjusted requirement. The squared distance multiplied by 128² is integral. The solver declines a threshold too close to a lattice distance for reliable floating-point replay.

A proof requires an unsatisfiable violation query and a feasible applicable execution for each enabled requirement. A potentially invalid height formula also blocks proof. Verification covers successful executions only, with the declared templates, domains, scopes, timing and supported semantics. It does not imply that every input executes successfully, or establish correctness over continuous inputs or the entire city.

| Report status | Meaning |
| --- | --- |
| `confirmed` | A concrete violation survived independent interpreter replay. |
| `verified` | Z3 excluded violations in the supported domain and passed the applicability checks. |
| `not_found` | A bounded numerical campaign completed without a violation. This gives no proof. |
| `inconclusive` | Timeout, unknown solver result, missing applicable executions, evaluation budget exhaustion or a replay mismatch. |
| `unsupported` | A requested check cannot be evaluated reliably. |
| `satisfied`, `not_applicable`, `invalid` | A concrete input passed the applicable checks, matched no scope or failed evaluation. |

Unsupported symbolic translation switches to boundary search with the reason preserved, `requested="z3"` and `method="boundary"`. The fallback cannot produce `verified`. A solver timeout or unknown result remains inconclusive. A replay mismatch never supplies a confirmed trace.

## HTTP interface and persistence

All routes below use the `/api` prefix. FastAPI exposes validated request and response schemas through `/docs`.

| Route | Use |
| --- | --- |
| `GET /constraints`, `POST /constraints` | List latest versions or create a requirement. |
| `GET /constraints/{id}?version=N`, `GET /constraints/{id}/versions` | Load one version, defaulting to the latest, or list all versions. |
| `PUT /constraints/{id}?expected=N` | Append a new version if N is still current. Disabling also creates a version. |
| `POST /paradox/analyze` | Analyze saved city data, a validated working scene, a demo or explicit inputs. Optional `targets` restrict transformations. |
| `POST /paradox/search` | Queue a campaign with `source`, `rules`, `domain`, `method`, `budget` and optional template `inputs`. Returns HTTP 202. |
| `GET /paradox/jobs/{id}`, `DELETE /paradox/jobs/{id}` | Poll status, elapsed time, tested count and report ID or cancel a running job. |
| `GET /paradox/reports`, `GET /paradox/reports/{id}` | Read history or a complete snapshot. |
| `GET /paradox/reports/{id}/evidence?index=0` | Explain a zero-based observation. |
| `GET /paradox/reports/{id}/counterexample` | Retrieve a confirmed replayed trace. |
| `POST /paradox/reports/{id}/save` | Name a report and optionally flag a confirmed counterexample as a regression case. |
| `POST /paradox/reports/{id}/replay` | Use `{}` to compare with the stored trace, or provide edited `inputs` with matching IDs and order to create a separate analysis. |

Choose one source from `calls`, `programId`, `ruleId` or `demo`. An empty source checks the current state. Ordinary requirements use `rules` entries with `id` and `version`. For example, submit the following to `POST /api/paradox/search` to search for a width-order failure beyond the built-in starting width.

```json
{
  "source": {"demo": "movement"},
  "method": "z3",
  "domain": {"width": [21, 30]}
}
```

For a concrete example, post `{"source":{"demo":"movement"}}` to `/api/paradox/analyze`. Starting at X = 10 with width 20, moving before doubling ends at X = 30 with width 40, falling short by 20 m. Add `"reverse":true` inside `source` to end at X = 50 with the same width and satisfy the check. The `spacing` demo expands both widths from 20 to 30 with centres 30 m apart. Clearance drops from 10 to 0 m, missing the 5 m requirement by 5 m.

Jobs are process-local, with two concurrent workers and at most 48 recent job entries. Cancellation is cooperative. An in-flight solver call can run until its remaining timeout, and a cancelled job does not publish a report. SQLite stores requirement versions and analysis snapshots separately from scene edits and teaching evidence. The archive retains named reports and the 24 most recent unnamed reports. Replays use the recorded plan and requirements and leave the original report unchanged.

## Reproducibility

From `backend`, run `python benchmark_paradox.py --details` to compare all methods on paired tasks. The interpreter establishes ground truth outside the timed searches by finding a witness or exhaustively checking the small control domains. The output separates the common supported subset from all requests, including explicit fallback cases. See `BENCHMARK_REPORT_PHASE_7.md` for measurements and `TEST_REPORT_PHASE_7.md` for regression coverage.

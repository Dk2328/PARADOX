# Phase 8 repair engine

The [repair service](backend/app/repair/) proposes changes to a [Phase 7 analysis](PARADOX_ENGINE_SPEC.md). Search, replay, comparison, saving and preview leave the scene untouched. Only explicit approval of a current preview can commit a change.

## Inputs and policy

Supply a stored report ID, the zero-based index of a violated observation (default 0) and a policy. The server requires a confirmed, replayed report and reproduces the complete original trace. It resolves the expanded operations, parameter sites, learned origins and evidence from trusted records. It checks referenced function versions, pins the complete requirement catalogue and adds every other enabled saved requirement to the report's checks. The limit is 64 requirements in total.

- Original operations must each occur once and retain their targets. `locked` fixes a zero-based step's body and position. `lockOrder` preserves relative order. Learned bodies are protected by default. Unlocked learned steps can still move.
- `protect` fixes fields relative to the **failing program's final output**. Use a Phase 7 preservation requirement to retain an input value. `prefer` adds a soft cost for changing a field. Disabling movement locks X and Z. Disabling resizing locks height, width and depth. `movable` can restrict displacement to listed IDs. With `symmetric` enabled, proposals with inserted steps must produce equal dimension deltas for the two buildings in a pair conflict.
- Each strategy can be disabled. Declared parameter changes must respect their ranges. Expression or condition substitution can replace a subtree containing a parameter. Lock the whole step to preserve its structure.

## Bounded search

[Generation](backend/app/repair/generate.py) derives edits from the selected violation's measurements, input and execution frame. It interleaves adjacent and longer step moves, inserted corrections, literal edits, expression substitutions and conditional clamps. Moves respect locked barriers. Arithmetic inversion suggests constants and parameter values, followed by nearby values and parameter bounds. Spatial proposals use footprint projections to try movement, resizing or shared corrections. Combined proposals can also join two edits to disjoint original bodies. Enumeration stops after 128 rounds or 256 unique proposals, with up to 12 combinations drawn from the first 12 eligible body edits.

[Guided search](backend/app/repair/search.py) first tries a reorder that reverses a property dependency when available, then optional Z3 proposals, then the enumerated alternatives. It deduplicates ordered programs by operation scopes and serialized DSL. Deterministic enumeration and seeded random order use the same enumeration pool without Z3. Guided search prioritizes previously failing probes for subsequent proposals. It records distinct failed probe indices and stores the relevant input buildings on rejected candidates.

| Policy field | Default | Allowed range |
| --- | ---: | ---: |
| `candidates` | 48 | 1–256 |
| `tests` | 8 | 1–32 |
| `timeoutMs` | 6,000 | 1–20,000 |
| `solverMs` | 700 | 1–4,000 |
| `seed` | 4,050 | 0–2,147,483,647 |

Deadlines and cancellation are cooperative. The solver receives at most the remaining search budget. Execution retains the report's pair budget and the Phase 7 limits of 512 buildings and 40,000 observations per trace.

### Local Z3 optimization

[The optimizer](backend/app/repair/optimize.py) fixes the observed inputs (up to eight). Each query varies one declared parameter or appends corrections along one axis or dimension, with up to two independent deltas. Corrections range from −460 to +460. Integer bisection minimizes total absolute change in 1/64 units. Ties favor less change to the first of two slots, then nonnegative deltas. Zero corrections are omitted.

The exact Phase 7 encoding requires representable dyadic arithmetic, fixed divisors with supported reciprocals and unrotated symbolic footprints. Unsupported encodings and incomplete solver attempts are reported in run notes. Numerical enumeration can continue while budget remains. A local minimum applies only to that query on the observed input, before evidence checks, probes and weighted ranking. Full-city repairs use numerical search when the input exceeds eight buildings.

## Validation and evidence

1. [Validate](backend/app/repair/validation.py) the complete expanded DSL, up to 64 operations, and enforce policy. Execute on the original inputs with the deterministic interpreter. An explicit operation scope overrides the report's targets.
2. Require a satisfied verdict and a satisfied observation for the original requirement. Check every applicable requirement at its declared timing, including intermediate frames for `each`. Enforce field and movement locks. Reject conditional rewrites that leave every affected building unchanged at the edited step.
3. Replay up to 512 protected evidence snapshots. Explicit `demonstrationIds` select up to 64 saved manual updates with before and after states. Replay the entire candidate on each, respecting explicit operation scopes. By default, linked manual demonstrations and clarification snapshots replay only their originating learned steps in candidate order. Compare every building field, using absolute tolerance 1e-6 for numbers and exact equality otherwise.
4. Require identical traces on a second independent execution. Test additional inputs on which the original program executed successfully. Unary probes vary one property of one building using the Phase 7 boundary sampler. Pair probes translate the arrangement together along X or Z in integer metres, preserving relative spacing. These probes do not explore every relative placement.
5. Only `validated` candidates pass every declared test and receive a rank. A `provisional` candidate passed the original replay but lacks complete checks. A `rejected` candidate includes its failure reason. Neither can be selected for application.

A run with a validated result can still be truncated. Without a winner, incomplete coverage, truncation or solver timeout yields `inconclusive`. A completed bounded miss yields `no_repair`. The schema reserves `unsupported` for unsupported searches. A cancelled job publishes no run. Finite validation establishes neither universal correctness nor global minimality.

## Ranking

Lower cost ranks first. Compare the failing final buildings with the repaired final buildings on the original input. Each weight ranges from 0 to 100.

| Term | Default weight | Unweighted cost |
| --- | ---: | --- |
| Program | 1 | Edited original bodies + inserted operations + inversions of original order |
| Geometry | 2 | Sum over buildings of horizontal displacement divided by max(width, depth), plus absolute relative change in each dimension and absolute rotation change divided by 360 |
| Parameter | 1 | Sum of absolute literal changes at matching paths in retained bodies, divided by max(1e-6, declared range) or max(1, absolute old literal) for undeclared constants |
| Complexity | 0.5 | Positive increase in total DSL nodes across operation bodies divided by 10 |
| Preference | 1 | Count of changed preferred fields across all buildings |

Use failing output dimensions as denominators. Round weighted terms to eight decimal places, sum them and round again to eight places. Ties favor reordering, fewer operations, strategy name, then the ordered scope and DSL signature.

## HTTP and persistence

Routes share `/api/repairs`. Candidate paths below use `C = /runs/{run}/candidates/{candidate}`.

| Request | Behavior |
| --- | --- |
| `GET /policy/{report}`, `POST /policy` | Load defaults and evidence options, or validate a search request |
| `POST /search`, `GET /jobs/{id}`, `DELETE /jobs/{id}` | Start a job (202), poll for `resultId`, or cancel |
| `GET /runs`, `GET /runs/{run}`, `GET /runs/{run}/original`, `GET C` | Fetch history, a result, its frozen report or one candidate |
| `POST C/replay`, `POST /runs/{run}/compare` | Revalidate against frozen inputs, individually or for 2–4 distinct candidate IDs |
| `POST C/save` | Save a named repair version (201) |
| `POST C/preview`, `POST C/apply` | Preview on a submitted scene and optional targets, then approve with the scene, `previewId` and `approved: true` |

SQLite stores the run, frozen context and all candidate decisions. Saving revalidates the candidate and current dependencies. Versions increment per trimmed name. A uniform program also creates a new Function DNA definition at version 1 with fixed literals. ID-specific repairs remain in repair history to preserve scope. Source definitions stay intact.

[Preview and approval](backend/app/repair/approval.py) both verify the submitted scene against saved history, dependency versions, manual evidence snapshots and the original validation suite. City reports and inputs larger than two buildings retain their original scene and targets. For a hypothetical witness, bind one distinct city ID per input in order. Built-in requirements follow those roles. Explicit saved scopes retain their IDs. **Replay protected evidence again after mapping** so an ID-specific correction cannot silently change a protected manual example.

Execute both programs on the full city, including applicable neighbor checks. Require a reproducible repaired trace and at least one actual scene change. Keep the latest 32 preview records with their bindings and a fingerprint of the scene and preview. Application must reproduce that fingerprint. Under one SQLite write lock, verify the scene revision, function heads and requirement catalogue, consume the preview, record the application and save one grouped set of program actions. A failed transaction rolls back. Undo and redo operate on the group. Program actions stay out of manual teaching evidence.

See the [Phase 8 test report](TEST_REPORT_PHASE_8.md) for verification and manual checks and the [benchmark report](BENCHMARK_REPORT_PHASE_8.md) for the measured comparison.

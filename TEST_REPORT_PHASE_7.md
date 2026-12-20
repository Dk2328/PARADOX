# Phase 7 · Verification report

18 December 2026 · Windows 11 · Python 3.14.3 · Z3 5.5.0 · Node 22.19.0 · Chrome 158.0.8127.109. The browser reported ANGLE on integrated Intel graphics with Direct3D 11. No RTX 4050 performance measurement was made.

## Final results

| Check | Passed | Failed | Skipped | Evidence |
| --- | ---: | ---: | ---: | --- |
| Backend pytest | 200 | 0 | 0 | Full suite, 40.84 s |
| Frontend Node tests | 19 | 0 | 0 | All test files, 950 ms |
| TypeScript | 1 | 0 | 0 | `tsc --noEmit` completed as the first build step |
| Production build | 1 | 0 | 0 | Vite 7.3.8 completed in 6.54 s |
| Chrome workflow groups | 31 | 0 | 0 | 25 previous groups plus six Phase 7 groups using the available trained model |
| Live localhost smoke check | 1 | 0 | 0 | API 7.0.0, four workspaces and the Random Forest view loaded with zero captured errors |

The earlier baseline passed 167 Python tests, 19 Node tests and 25 browser workflows. On resumption the existing Phase 7 suite passed 30/30 tests, including all eight tests in the recovered 183-line API test file. Three additional integration cases brought the Phase 7 total to 33. Counts above are from the final runs and exclude overlapping focused runs.

## Coverage

| Area | Executed checks |
| --- | --- |
| [Requirements](backend/tests/test_constraints.py) · 10 | Exact numerical bounds, preservation, expressions, scoped pairs, cardinal and rotated footprint clearance, penetration, clipped intersections, district and restricted regions, strict schema |
| [Symbolic execution](backend/tests/test_symbolic.py) · 10 | Ordered writes, short-circuit guards, invalid intermediate assignments, independent contexts, dyadic arithmetic, category and colour checks, exact spacing thresholds, unsupported and empty domains, timeout |
| [Analysis API](backend/tests/test_paradox.py) · 11 | All 76 buildings and 2,850 pairs, proposed actions, pinned and missing versions, stale updates, disabled rules, saved compositions, every-step versus final checks, cancellation and concurrency cap, replay mismatch, edited inputs, restart persistence and original scene equality |
| [Benchmark contract](backend/tests/test_paradox_benchmark.py) · 2 | Matched inputs, independent oracle, execution counts, verification scope, explicit fallback and complete interpreter replay |
| [Chrome](frontend/tests/paradox.mjs) · 6 groups | Measurement labels and WebGL context, playback and export, edited replay, reversed order and spacing, Z3 witness, report persistence, requirement edits and focus, saved sequence and learned-rule search, unchanged city and history |

The full browser runner also exercised building picking, transforms, camera presets, scene persistence, grouped undo and redo, Rule Laboratory, Intelligence Studio, Active Learning, Hypothesis Chamber, model ranking and Composition Studio. It expects the existing deliberate division-by-zero request to receive HTTP 422. The model was available, so the conditional unavailable-model browser path was not selected.

### Observed demonstrations

- [Movement screenshot](docs/paradox-movement.png). Starting at X = 10 m and width = 20 m, move then double produced X = 30 m and width = 40 m. Absolute displacement was 20 m. The requirement was satisfied after moving, then failed at step 2 by 20 m. Reversing the order produced X = 50 m and width = 40 m, satisfying the same input. Z3 also verified the reversed program for valid executions in the default integer domain.
- **Clearance** started at 10 m. A factor of 1.5 produced two touching 30 m footprints with zero clearance and a deficit of 5 m. A separate [edited factor of 1.75](docs/paradox-overlap.png) showed the actual clipped overlap and crimson edges. The viewer exposed 3D and overhead views, cyan proposed geometry and a projected measurement label.
- **City check** used an isolated database with 76 buildings. The maximum-height check found a violation and focused the city camera on the measured building. The database snapshot was unchanged after the scenario, hypothetical runs and visual inspection. Desktop views were exercised at 1440 × 900, 1440 × 980 and 1280 × 720.
- **Live launch** used a SQLite online backup before restart. All eight prior tables matched row-for-row afterward. Revision 13, 76 buildings and four history entries remained intact. The startup added empty `requirements` and `analyses` tables. No analysis fixtures were inserted in the working database.

### Corrections during verification

An initial Chrome run found a missing in-canvas distance label. The fix projects the measured 3D midpoint into the dialog DOM. The test now requires a visible label. Search selectors also received explicit accessible names after the exact-label check failed. A temporary isolated smoke run overlapped a production rebuild and timed out waiting for the scene. Subsequent runs used the completed build. The focused and full Chrome runs passed without relaxing the numerical or scene equality assertions.

## Reproduce

Install the dependencies as described in [README](README.md#verification). From the project root run the following commands.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q -ra
.\.venv\Scripts\python.exe benchmark_paradox.py --details
Set-Location ..\frontend
npm.cmd test
npm.cmd run build
npm.cmd run test:browser
```

See the [manual walkthrough](README.md#try-paradox-chamber), [engine boundaries](PARADOX_ENGINE_SPEC.md) and [timed benchmark](BENCHMARK_REPORT_PHASE_7.md). The paired benchmark produced 34 replayable findings across 60 requests. The solver used numerical fallback twice. A numerical miss provides no proof.

Formal search covers one or two integer-input templates, successful executions and the documented arithmetic subset. A conditional and its chosen branch constitute one analysis block. Jobs are local and cancellation is cooperative. This release provides no automatic correction, program application from the chamber or planning certification.

# Phase 6 verification report

**Complete · 16 December 2026**. All four checkpoints passed. [Try Composition Studio](README.md#try-composition-studio) · [Function and API specification](FUNCTION_COMPOSITION_SPEC.md)

## Baseline and recovery

The working folder had no Git metadata. Before implementation, all 137 files of the Phase 5 release matched the source archive byte for byte. The 100 dataset shards and manifest matched the saved dataset archive. The previous [Phase 5 verification](TEST_REPORT_PHASE_5.md) recorded 141 backend tests, 19 frontend tests and 19 browser workflows. The Phase 6 regression run includes those tests. The frozen production model, synthetic dataset, validation and benchmark artifacts were preserved. The existing ML tests still use small isolated training fixtures.

## Final results

| Suite | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Python and FastAPI | 167 | 0 | 0 |
| Frontend unit tests | 19 | 0 | 0 |
| Chrome workflow groups | 25 | 0 | 0 |
| **Tests and workflow groups** | **211** | **0** | **0** |

TypeScript `tsc --noEmit` passed. Vite 7.3.8 completed the final production build in 5.82 s. Python 3.14.3 completed pytest in 29.54 s. The Windows browser run used Chrome 158.0.8127.109, Playwright and ANGLE with Intel Graphics over D3D11. Browser scenarios ran on temporary local databases. The Rule Laboratory suite intentionally submits division by zero and asserts a 422 response. No unexpected browser errors remained.

### Requested cases

| Case | Observed result |
| --- | --- |
| 1. Function creation | Saved, retrieved and interpreted a validated definition. The library also accepted a direct Rule Laboratory program and a saved discovery. |
| 2–3. Height order | 20 → 30 → 60 for adding ten before doubling. 20 → 40 → 50 in reverse. |
| 4–5. Movement order | From width 20 and X 10, both orders finished at width 40. Doubling before MOVE yielded X 50. Moving first yielded X 30. |
| 6. Parameters | Height 40 with factor 1.5 yielded 60. Calls used detached trees. Missing and unknown arguments, booleans, strings, out-of-range values, duplicate names and invalid paths were rejected. |
| 7. Nesting | Reopened and ran nested calls, enforced six saved levels and applied DSL budgets to the expanded tree, including unreachable branches. |
| 8. Dependencies | Detected the width dependency of MOVE and accounted for implicit reads, shared reads, multiple writes, nonadjacent calls and both conditional branches. |
| 9. Circular dependencies | Rejected direct, transitive and historical cycles, unknown references and deletion of referenced definitions. |
| 10–11. Invalid dimensions and atomicity | A late invalid operation and a second failing target left the scene intact. A concurrent edit between verification and commit rolled back the write. |
| 12. Playback | Matched both execution orders and intermediate stage snapshots with direct interpreter execution. Chrome checked all seven displayed properties against API snapshots when stepping and scrubbing. |
| 13. Versioning | Updating the parent function invalidated the old preview. A fresh preview of the pinned composition reproduced the earlier result after restart. Competing edits produced only one winning version. |
| 14. Immutability | Preview, comparison, playback, cancellation and saving a definition left the saved city and its manual log untouched. The entire-scene route returned 76 journeys. |
| 15. History | Applied a nested function to two buildings and verified both grouped undo and redo after saving. The automation records shared one trace ID and were ineligible for teaching. |
| 16. Stale preview | Rejected changed targets, calls, scene revision, changed or removed dependencies and a write-time version race. |
| 17. Persistence | Reopened the SQLite database through a second app instance and executed the saved versions. Reloaded the browser, searched by name and reproduced the same trace states. |
| 18. Regression | Prior editor, DSL, rule preview, interpreter, discovery, clarification, fallback, model inspection and ranking tests passed. The original generator, architecture, facade shaders, streets, camera, lighting, ML model and prior benchmark outputs were preserved. |

The new backend coverage consists of [14 library cases](backend/tests/test_dna.py), [four discovery and evidence cases](backend/tests/test_dna_evidence.py) and [eight composition API cases](backend/tests/test_compositions.py). The [six additional browser workflows](frontend/tests/composition.mjs) check authorship, visual ordering, replay, comparison, persistence, evidence, nested execution and grouped history.

## Visual and live verification

- In the isolated manual walkthrough, the original Meridian Tower had width 25 m and X 16 m. The two executions ended at width 50 m and X 66 m or 41 m. The isolated comparison rendered the original and both outcomes at a common scale. Screenshots show the [editor](docs/composition-studio.png), [authoring form](docs/function-dna.png), [comparison](docs/composition-orders.png) and [two-building trace](docs/composition-trace.png).
- A separate browser run saved an actual discovered rule, created a manual parameterized variant, imported a Rule Laboratory program, dragged and reordered blocks, exercised full playback and applied two buildings with a prior pending manual change. Undo and redo preserved that edit. A visual pass corrected the slider track and target spacing. Screens were checked at 1440 × 980 and 1280 × 720, with the automated suite at 1440 × 900.
- The running server reported version 6.0.0. A clean Chrome page opened all three workspaces, validated a draft, read the installed Random Forest metadata and returned to Rule Laboratory without page or HTTP errors. The live project remained at revision 13, with 76 buildings and four actions. Its scene, programs, traces, teaching sessions, active sessions and discoveries matched the prelaunch backup. SQLite integrity returned `ok`. The new tables were created without resetting the project.

## Local performance check

[The benchmark](backend/benchmark_composition.py) uses FastAPI TestClient against a new SQLite database, including submission of the full working scene, request validation, compilation, interpreter execution, response serialization and trace storage. Each case has two warm-ups followed by ten timed requests. The sequence multiplies width by 1.1 and moves by the current width. Comparison also runs the reverse. The script verifies returned stage counts, order differences and scene immutability.

| Request | Targets | Median ms | Maximum ms | Response bytes |
| --- | ---: | ---: | ---: | ---: |
| Preview | 1 | 11.789 | 15.089 | 2,032 |
| Compare | 1 | 19.569 | 21.851 | 4,125 |
| Preview | 76 | 17.501 | 25.933 | 101,652 |
| Compare | 76 | 33.212 | 42.814 | 205,901 |

[Recorded measurements](docs/composition-performance.json) exclude a real network and browser drawing. The browser camera check observed ongoing WebGL rendering while orbiting. This measures neither sustained frame rate nor performance on the target RTX 4050 laptop. Longer histories and larger traces will cost more.

## Reproduce on Windows

From the project folder, run `.\setup.cmd` if using a fresh extraction. The full regression suite uses the optional ML requirements and an installed Chrome browser. No production dataset is needed.

```powershell
Set-Location backend
uv pip install --python .\.venv\Scripts\python.exe -r requirements-ml.txt
.\.venv\Scripts\python.exe -m pytest -q -ra
.\.venv\Scripts\python.exe benchmark_composition.py
Set-Location ..\frontend
npm test
npm run build
npm run test:browser
Set-Location ..
.\start.cmd
```

## Remaining limitations

- Only declared numeric literals are adjustable. Each saved composition pins its arguments. A nested function occupies one playback stage with its internal operation trace.
- Static dependencies include possible accesses across both conditional branches. A warning does not establish a contradiction. The system makes no automatic repair or choice of execution order.
- The project retains 32 diagnostic traces. Draft sequences live in the open workspace. Save them before switching away. Legacy discoveries retain only previously recorded evidence.
- Comparison miniatures compress long travel visually. The city ghost and numerical values use the interpreter output. Other GPUs, browsers and large real-world libraries remain unprofiled.

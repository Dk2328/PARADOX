# PARADOX Phase 4 verification

Windows · Python 3.14.3 · Node 22.19.0 · Chrome 158.0.8127.109

**All four checkpoints are complete.** Active Learning now compares executable hypotheses, presents hypothetical alternatives in the Hypothesis Chamber and stores answers independently of city edits. There is no automatic application. The selected rule still requires preview and explicit approval.

## Recovery and regression results

The workspace had no Git metadata. The Phase 3 ZIP provided the comparison baseline. The pre-change run passed 100 backend tests, 19 frontend tests, 11 browser scenarios, TypeScript and Vite. Work resumed from the existing question engine, session transitions, database methods, renderer and benchmark. The first checkpoint's 23 passing cases comprised six new question tests and 17 synthesis regressions.

| Final command | Working directory | Passed | Failed | Skipped |
| --- | --- | ---: | ---: | ---: |
| `.\.venv\Scripts\python.exe -m pytest -q --tb=short` | backend | 116 | 0 | 0 |
| `npm test` | frontend | 19 | 0 | 0 |
| `npm run test:browser` | frontend | 15 scenarios | 0 | 0 |
| **Total** | | **150** | **0** | **0** |

`npm run build` passed TypeScript checking with `tsc --noEmit` and the Vite production build. Pytest completed in 12.37 seconds. Vite reported 6.53 seconds. The original negative test for division by zero still verifies HTTP 422. The full browser run had no unexpected errors.

## Checkpoint evidence

| Requested behavior | Observed result |
| --- | --- |
| A · Three-way ambiguity and information gain | A generated probe separated doubling, fixed addition and a fixed value. The three-way split yielded log₂ 3 bits, exceeding the two-group split. Repeating the search selected the same input. |
| A · Cross-property movement | Equal height and width initially hid the distinction. A validated probe with unequal values separated the two movement rules. |
| A · Equivalent, invalid and uninformative predictions | Equivalent predictions shared an option while preserving their programs. Uniform outcomes produced no question. An invalid prediction excluded the entire probe. Budget exhaustion retained unresolved alternatives. |
| B · Elimination and generalization | The explicit 30 m probe produced 60, 50 and 40 m. Choosing 60 retained doubling, which returned 90 on an unseen 45 m building. |
| B · Corrections and undo | An unlisted height triggered bounded resynthesis. Further incompatible evidence yielded no program. Two undos restored the earlier sets exactly, including the previously eliminated candidates. |
| B · Isolation and persistence | Saved and pending examples were verified. Restart restored the session, its answers and history. Skip and next preserved hypotheses. Stale question IDs, outdated versions, invalid numbers, unrelated patches and invalid outcome IDs were rejected. |
| C · Visual workflow | Chrome checked displayed predictions against API results, multiple pages, direct value selection, skip, answer, restoration, saving, a 45 → 90 m preview, cancellation, correction and undo. The test city was unchanged throughout the clarification workflow. |
| D · Regression | WebGL picking, transform handles, camera presets, inspector, customization, manual recording, editor history, all six Laboratory examples, 53-building grouped execution, discovery and saved-rule reuse passed. |

The chamber uses a single demand-rendered canvas with the existing architectural meshes and facade shader. It compares one original with up to three visible outcomes using a shared orthographic angle and scale across pages. Violet marks alternatives, emerald marks the selection and a short elimination animation follows server verification. Long travel vectors are compressed to keep buildings visible. Exact predicted values and deltas appear below each model.

Screenshots show [height selection](docs/hypothesis-chamber.png), [movement](docs/chamber-motion.png), [rotation](docs/chamber-rotation.png) and [the resolved session](docs/active-result.png). The screenshot run used an isolated database at 1440 × 900 and 1280 × 720, retained all 76 original buildings and emitted no Chrome warnings or errors.

The live project was backed up with SQLite. The backup passed its integrity check. After restart, API version 4.0.0 served an identical scene at revision 10 with 76 buildings and zero demonstrations. Chrome opened Intelligence Studio, Active Learning and the Rule Laboratory on [the local application](http://127.0.0.1:8000/) without errors. All experiments used disposable data.

## Paired question selection benchmark

Run from `backend` after setup.

```powershell
.\.venv\Scripts\python.exe benchmark_active.py --seed 4050 --details
```

The [raw results](docs/phase4-benchmark.json) contain all 30 paired tasks and individual timing samples. Each of six target properties was paired with five executable rule families. These were fixed assignments, shifts, multiplication, division and cross-property rules. The seeded generator produced an initial building and one manual transition using the known program. Both methods started with the same full set of Phase 3 survivors, averaging 27.3 programs per task. The benchmark checked that the intended tree was present.

Both arms had 384 synthesis candidates, 6,144 example checks, up to 40 probe states per question and eight answers per task. Both evaluated all candidates and excluded invalid, repeated and uninformative probes. The random arm sampled uniformly among useful probes. The information-gain arm maximized the expected reduction in Shannon entropy under a uniform prior. The intended program supplied each answer through the interpreter. Trial order alternated. Exact recovery required the intended program to be the sole remaining tree.

| Metric | Random valid | Information gain |
| --- | ---: | ---: |
| Answers across 30 tasks | 74 | 49 |
| Mean questions per task | 2.4667 | 1.6333 |
| Median questions per task | 2 | 1 |
| Mean questions among exact recoveries | 2.7647 | 1.9412 |
| Median questions among exact recoveries | 2 | 2 |
| Total hypotheses eliminated | 768 | 768 |
| Eliminations per answer | 10.3784 | 15.6735 |
| Exact program recoveries | 17 | 17 |
| Unresolved sessions | 13 | 13 |
| Reached eight-answer limit | 0 | 0 |
| Mean generation latency per question | 24.17 ms | 22.81 ms |
| Median generation latency per question | 17.25 ms | 17.12 ms |
| Mean latency including unsuccessful searches | 20.96 ms | 18.61 ms |

Information gain used 25 fewer answers, a 33.8% reduction in this experiment. Exact recovery was unchanged. All unresolved sessions stopped because the remaining programs could not be distinguished by any available valid probe. Some different program trees may implement the same behavior. This experiment did not prove such equivalence. Timing covers the Python proposal call only. Browser rendering, network requests, initial synthesis and human response time are excluded. A single seeded simulation cannot predict human effort or general latency improvements.

## Manual verification and limits

1. In the inspector, set Meridian Tower to 20 m. Press **I**, start teaching, set it to 40 m, press Enter and stop teaching. Select only the 20 → 40 m edit.
2. Choose **Discover rules → Start active learning**. Check the hypothetical measurements, gain and alternatives. Skip a question and check that survivor counts remain unchanged.
3. Choose twice the hypothetical input height and confirm. Inspect remaining rules, undo and try **None of these** with a valid final height. Reload and resume from **Active Learning → Saved sessions**.
4. Save the chosen rule or preview it on another building. Cancel to leave the target unchanged. Use Apply only to commit changes. The [walkthrough](README.md#try-active-learning) includes an isolated workspace option.

Supported outputs are height, width, depth, rotation and X/Z position, including paired movement. Category may vary with its material in a hypothetical input. The current numerical search does not infer categorical conditions. Feedback is bounded to 24 confirmed answers, with an 80-event guard on new question generation. Structurally distinct programs can remain ambiguous. Full sessions are stored locally, including evidence snapshots even when the source city edit was unsaved.

The automated camera orbit counted 327 main-framebuffer clears over 3,391 ms on Intel Graphics via ANGLE Direct3D 11. This is renderer activity. Presented frame rate and RTX 4050 performance remain unverified. There is no learned ranking, function composition, automatic conflict detection or repair in this release.

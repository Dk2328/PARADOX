# Development plan

## Implemented scope

Phase 1 delivered the deterministic 76-building district, navigation, manual editing, demonstrations and local persistence. See the [original verification record](docs/VERIFICATION.md).

### Phase 2 complete · computational foundation

| Component | Delivered |
| --- | --- |
| Language | Bounded, validated JSON syntax trees, arithmetic and boolean expressions, branching, sequential transformations and readable pseudocode |
| Interpreter | Deterministic execution against the shared building model, immutable previews, per-step traces and explicit errors |
| Laboratory | Editable examples, program library, selection scopes, before/after comparison, cyan ghost geometry, movement arrows and animated application |
| Persistence | Revision-checked execution, one transaction per run, grouped undo/redo, numerical deltas and ratios, compatibility with Phase 1 records |
| Verification | [Phase 2 test report](TEST_REPORT_PHASE_2.md) and [manual walkthrough](README.md#test-the-rule-laboratory) |

### Phase 3 complete · symbolic discovery

Baseline verified before implementation. All 75 backend tests, 16 frontend tests, seven Chrome scenarios, type checking and the production build passed. Phase 2 remains available in the Rule Laboratory. Target-device profiling is still open.

- [x] A. Bounded symbolic search and interpreter tests. 17 synthesis cases and 44 DSL cases passed. The city retains its 60 m width ceiling. The separate 75 m benchmark uses a wider test schema with the same interpreter.
- [x] B. Validated session, evaluation and rule library APIs. Eight endpoint tests passed including revision checks, working copies, invalid requests and saved discovery provenance.
- [x] C. Intelligence Studio and viewport integration. The build and 11 browser scenarios passed, including teaching, choosing between competing hypotheses, previewing an unseen building, applying, undoing and retrieving a saved rule.
- [x] D. Regression testing, documentation and release. All 100 backend tests, 19 frontend tests and 11 browser scenarios passed. TypeScript and the production build passed. The live saved scene matched its pre-restart backup.

See the [manual teaching walkthrough](README.md#teach-a-rule-in-intelligence-studio), [synthesis algorithm](backend/app/intelligence/README.md) and [Phase 3 test report](TEST_REPORT_PHASE_3.md). This release stops at user-selected symbolic rules.

### Phase 4 complete · active learning

Verified the Phase 3 baseline before implementation. The 100 backend tests, 19 frontend tests, 11 browser scenarios, type check and production build passed.

- [x] A. Question generator, entropy and unit tests. All 6 question tests and 17 synthesis regressions passed. Queries compare the full surviving committee on up to 40 validated probes.
- [x] B. Clarifications, session persistence and API. Seven API tests passed covering recovery, verified saving, corrections, skip, undo, stale submissions and city immutability.
- [x] C. Active Learning workspace and Hypothesis Chamber. All 15 browser scenarios passed, including four new workflows for visual comparisons, clarification, restoration, unseen preview and correction. Inspected height, movement and rotation using an isolated WebGL canvas.
- [x] D. Regression testing, benchmark and documentation. 116 backend tests, 19 frontend tests and 15 Chrome scenarios passed. TypeScript and Vite passed. The live project matched its backup after restarting. The paired experiment used 49 questions with information gain and 74 with random selection. Both recovered exactly 17 of 30 rules.

See the [Phase 4 report](TEST_REPORT_PHASE_4.md), [benchmark results](docs/phase4-benchmark.json) and [manual walkthrough](README.md#try-active-learning). This release stops at explicit human clarification and verified preview.

### Phase 5 complete · ML-guided search

Phase 4 baseline verified before implementation. All 116 backend tests, 19 frontend tests, 15 browser scenarios, type checking and the production build passed.

- [x] A. 100-task pilot expanded to 10,000 distinct numeric demonstration groups at seed 4050. Stored 1,395,238 candidates with 61 pre-execution features across 7,000 training, 1,000 validation, 1,000 regular test and 1,000 held-out affine-intention tasks. Kept all four label classes and unavailable solutions.
- [x] B. Compared three fitted scikit-learn classifiers on 1,000 validation tasks. Selected Random Forest (MRR 0.96775, median prioritization 1.93 ms). Exported numeric JSON with schema and training metadata. The interpreter checks the whole permuted pool and preserves the original presentation order and active-learning hypotheses.
- [x] C. Integrated ML Laboratory into Teaching and Hypotheses. The mode selector, paired searches, timings, feature importance and actual evaluation replay passed four Chrome scenarios. All 15 existing browser scenarios also passed. The comparison preserves the symbolic verdicts and selected evidence.
- [x] D. Audited the frozen model and all 2,000 held-out records. The regular test set's median evaluations fell from 8 to 1, while median complete search time rose 20.12%. All 141 backend tests, 19 frontend tests and 19 browser workflows passed, along with type checking and the production build. Verified the running application, both modes, missing-model fallback, preview cancellation and saved-state preservation.

See the [ML Laboratory walkthrough](README.md#try-ml-laboratory), [model report](ML_MODEL_REPORT.md), [benchmark report](BENCHMARK_REPORT_PHASE_5.md) and [Phase 5 verification record](TEST_REPORT_PHASE_5.md). The model prioritizes verification. Symbolic consistency and uniform Active Learning weights still govern the results. Remaining limits include the bounded grammar, synthetic data, higher full verification time and unmeasured performance on the target graphics hardware.

### Phase 6 complete · intelligent function composition

Recovered all 137 archived Phase 5 files byte for byte and verified the 100 dataset shards and manifest. The Phase 5 verification record covers 141 Python tests, 19 frontend tests and 19 Chrome workflows.

- [x] A. Versioned Function DNA records, immutable DSL snapshots, explicit parameters, nested dependency analysis and SQLite reference integrity. All 13 focused tests passed, including concurrent edits, bounds, cycles and restart.
- [x] B. Function and composition routes, pinned arguments, interpreter snapshots, paired orders and guarded atomic execution. 34 focused tests passed across Function DNA, provenance, composition and existing program APIs. A race test changed a function between verification and commit and confirmed rollback.
- [x] C. Composition Studio, Function DNA editor, order comparison, shared cyan ghosts and interpreter playback. All 23 Chrome scenarios passed. A separate browser run verified real drag-and-drop, AI import, a manual variant, direct Laboratory import, Apply, grouped undo and redo. The guard for parameterized variant links also passed an additional backend test.
- [x] D. Final regression passed with 167 backend tests, 19 frontend tests and 25 Chrome workflow groups. TypeScript and the production build passed. Median local API latency for 76 targets was 17.501 ms for preview and 33.212 ms for comparison. The running app preserved all six pre-existing SQLite tables.

See the [walkthrough](README.md#try-composition-studio), [composition contract](FUNCTION_COMPOSITION_SPEC.md) and [test report](TEST_REPORT_PHASE_6.md). The production ranker and prior experiments remain unchanged. Device-specific graphics performance remains unmeasured.

### Phase 7 complete · Paradox Engine

The initial baseline matched all 160 files in the Phase 6 archive and the frozen ML dataset. The pre-change run passed 167 backend tests, 19 frontend tests and 25 Chrome workflows. The later interrupted checkpoint contained the constraint evaluator, solver, search, API, benchmark, 183-line API test, editor and visualization components. These were retained when work resumed. The workspace has no Git metadata, so the release archive is the comparison baseline.

- [x] A. Implemented typed versioned constraints, scoped evaluation and oriented footprint measurements. All 10 focused constraint tests passed.
- [x] B. Bounded search, Z3, independent replay, localization, versioned analysis, job cancellation and report history. On resumption all 30 existing Phase 7 cases passed. The expanded API suite passed all 11 tests including pinned versions, 2,850 pairs and solver timeout.
- [x] C. Constraint Laboratory and Paradox Chamber integrated. All five focused Chrome workflows passed. Verified measured overlap, plan view, city focus and scoped Z3 results on an isolated 76-building database.
- [x] D. Final checks passed 200 Python tests, 19 frontend tests, TypeScript, the production build and 31 Chrome workflows. The live server loaded 7.0.0. All eight previous SQLite tables matched the pre-launch backup. The paired benchmark found 7/15 failures by random sampling, 12/15 by boundary search and 13/13 in the native Z3 subset. Two explicit fallbacks found the remaining cases. All 34 confirmed traces replayed.

See the [walkthrough](README.md#try-paradox-chamber), [engine contract](PARADOX_ENGINE_SPEC.md), [test results](TEST_REPORT_PHASE_7.md) and [benchmark](BENCHMARK_REPORT_PHASE_7.md). Verification is restricted to successful executions on declared supported integer domains. Oriented footprints remain available to the concrete evaluator. No repair or automatic application was introduced.

### Phase 8 · Intelligent program repair

Baseline verified against the 191-file Phase 7 release, including model and dataset integrity. All 200 backend tests passed before implementation.

- [x] A. Recovered typed policies, evidence and six bounded repair strategies. All 10 generation tests passed, including exact preservation of both unmodified coordinates for an oblique pair. The first run had incorrectly expected rounding on an untouched coordinate.
- [x] B. Completed optimization, guided search, interpreter replay, ranking, storage, API and atomic approval. The 18 search/API checks and two added regressions passed. Single-building probes now avoid generating a Cartesian product over 76 buildings. Binding a correction to a different city role rechecks protected evidence.
- [x] C. Repair Multiverse, 3D comparisons, explicit preview and atomic application passed Chrome checks with real interpreter output and isolated SQLite data.
- [x] D. Passed 48 focused repair checks, the integrated backend and Chrome suites and the build. [Paired results](BENCHMARK_REPORT_PHASE_8.md) and [acceptance](TEST_REPORT_PHASE_8.md).

### Release integration

- [x] 9. Explicit verification scopes, independent replay, versioned certificates and Verification Laboratory. Five verification tests and a learned integration scenario passed.
- [x] 10. Linked alternative realities and guided demonstration passed the production Chrome suite. [Browser coverage](TEST_REPORT_PHASE_10.md).
- [x] 11. Consolidated evidence and measured performance. [Experiments A–G](FINAL_BENCHMARK_REPORT.md).
- [x] 12. [Release notes](RELEASE_NOTES.md), [portfolio script](DEMO_SCRIPT.md), [launch and regression](FINAL_TEST_REPORT.md) and audited local source package. The release preserves the complete earlier scene and model artifacts.

## Suggested three-month learning and review schedule

| Time | Practice | Evidence to collect |
| --- | --- | --- |
| Weeks 1–2 | Trace the seeded generator through FastAPI to the React store. Inspect API validation failures in a disposable scene. | Reproduce the original district and explain a building's data path. |
| Weeks 3–4 | Review the geometry generator, instanced transforms, lighting and camera projection. | Compare overhead, street and isometric screenshots. |
| Weeks 5–6 | Trace one drag from preview to commit, then undo and redo it. | Export an action log and compare all before and after snapshots with the inspector. |
| Weeks 7–8 | Exercise persistence, server restarts and competing saves. | Show a successful reload and a rejected stale revision. |
| Weeks 9–10 | Measure active orbits and long edits on the target laptop at its normal resolution. | Record browser, actual graphics adapter, resolution, preset, sample duration and frame-time distribution. |
| Weeks 11–12 | Demonstrate a condition and a sequence in the laboratory. Preview, cancel, apply, undo and reload. Rerun the complete suite. | Show that a later step reads the earlier result, that preview leaves the scene untouched and that one undo reverses a full run. |

## Gate before further development

Review the demonstration schema, backup strategy and target-device measurements with the project owner. Large histories may eventually benefit from an append-only SQLite table and periodic snapshots. Multiple named projects and a migration policy are open design questions.

Verification is restricted to supported arithmetic and explicit domains. Keep new research experiments isolated from the user project. Preserve explicit approval of revalidated previews.

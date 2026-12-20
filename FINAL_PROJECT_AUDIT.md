# PARADOX project audit

**Verdict.** The twelve planned phases are complete for the local, single-user product within the limits below. The public release is prepared locally. External publication, live-provider verification, a genuinely clean machine and target-GPU evaluation remain unverified. This distinction matters for a portfolio or assessment.

## Evidence by phase

Source paths in the next table are relative to [backend/app](backend/app/) or [frontend/src](frontend/src/). Test names refer to [backend/tests](backend/tests/) and [frontend/tests](frontend/tests/). Status reflects the delivered objective and its executable checks.

| Phase and goal | Implementation inspected | Evidence | Status and boundary |
|---|---|---|---|
| 1. Edit a reproducible district | generator.py, scene/Architecture.tsx, scene/Viewport.tsx, recorder.ts, store.ts | test_api.py, browser.mjs, [baseline](docs/VERIFICATION.md) | Complete. 76 buildings, geometry, picking, edits, save and history. Static surroundings, one local project per database. |
| 2. Execute mathematical rules | dsl/ast.py, dsl/evaluator.py, dsl/interpreter.py, programs.py, lab/ | test_dsl.py, test_program_api.py, laboratory.mjs | Complete. Bounded AST, conditions, sequences and atomic application. No arbitrary code. |
| 3. Synthesize executable programs | intelligence/enumeration.py, intelligence/engine.py, intelligence/Studio.tsx | test_synthesis.py, test_intelligence_api.py, intelligence.mjs | Complete. Typed enumeration, comparison and replay. Unsupported edits and finite search can leave a miss. |
| 4. Clarify intent | intelligence/questions.py, intelligence/active.py, intelligence/Chamber.tsx | test_questions.py, test_active_api.py, active.mjs | Complete. Outcome partition, information gain, corrections, undo and session restore. Some hypotheses remain indistinguishable. |
| 5. Rank candidates | intelligence/ml/features.py, ranker.py, ranker.json, intelligence/ModelLab.tsx | test_ml_ranking.py, ml.mjs, [validation](ML_MODEL_REPORT.md) | Complete. JSON inference and symbolic fallback. Generalization drops on the affine split. |
| 6. Compose learned functions | dna.py, dna_store.py, compositions.py, composition/Studio.tsx | test_compositions.py, test_dna_evidence.py, composition.mjs | Complete. Versioned calls, dependencies and order comparison. An outdated dependency invalidates a pending write. |
| 7. Generate failing inputs | paradox/constraints.py, geometry.py, symbolic.py, search.py | test_constraints.py, test_symbolic.py, test_paradox.py | Complete. Confirmed witnesses require replay. This search can restrict itself to successful executions. |
| 8. Generate repairs | repair/generate.py, optimize.py, validation.py, approval.py | test_repair_generation.py, test_repair_search.py, test_repair_api.py | Complete. Six edit families, constraints and approval. The lowest tested cost need not be globally minimal. |
| 9. Verify within scope | verification.py, verification_routes.py, paradox/Verification.tsx | test_verification.py, test_flagship.py | Complete. Exact integer-role queries include invalid execution. Unsupported translations abstain. Finite evidence is replayed separately. |
| 10. Inspect alternatives | repair/Comparison.tsx, repair/Multiverse.tsx, ui/Tour.tsx | realities.mjs, repair.mjs, [record](TEST_REPORT_PHASE_10.md) | Complete. One shared camera and canvas, only affected roles. Comparison measured below 60 submitted FPS on Intel. |
| 11. Compare methods | backend/benchmark_suite.py, benchmark_repair.py, benchmark_verification.py, performance.mjs | [all seven experiments](FINAL_BENCHMARK_REPORT.md) and stored trial files | Complete. Benchmark conclusions concern these tasks and measurements, without claims about other hardware. |
| 12. Ship a local portfolio release | setup.cmd, start.cmd, README, testing and presentation materials | [acceptance](FINAL_TEST_REPORT.md), [release controls](CODE_CLEANUP_REPORT.md) | Complete for local use. Public hosting readiness and licensing are separate gates. |

## Flagship trace recovered during this review

The isolated project contained three teaching edits, one clarification and one saved function at interruption. The second question was resumed from its persisted session. The review kept the existing personal project out of the test. The recordings and measurements below refer to this specific demonstration.

1. **Teach and discover.** Meridian Heights moved from X 16 to 34 at width 18. Meridian Point moved from −16 to 6 at width 22. ML-guided search evaluated 230 programs, with 11 consistent hypotheses. The demonstrator selected `MOVE(width, 0)`.
2. **Clarify.** Alder House was widened from 24 to 48. The first answer selected 22 → 44. Two hypotheses still agreed. On resuming the question session, 8 → 16 distinguished doubling. The resulting `SET_WIDTH(width × 2)` was saved as a second learned function.
3. **Compose and break.** Shift then expand read width before doubling it. The final-only requirement applied to BLD-001. Z3 returned an input of width 6, X 0. Replay measured displacement 6 against required 12, a 6 m shortfall.
4. **Repair.** With dimensions protected, the engine tried three candidates. Two passed. Moving the first operation to second place cost 2 and passed eight additional tests.
5. **Verify.** The solver returned UNSAT for the violation and execution-error query. The role allowed integer width 6–30, height 10–90, depth 8–34, X −60…60, Z −50…50, rotation zero, and all three categories. Three updates and two clarification records replayed. This result is specific to that domain and those pinned definitions.
6. **Visualize and cancel.** The unseen Meridian Tower retained its initial width 25 and X 16 in the scene. The approved-order preview showed width 50 and X 66. A direct scene comparison before and after cancellation passed. The separate isolated regression test exercises actual approval and restart.

The prior [end-to-end test](backend/tests/test_flagship.py) deliberately uses one clarification and an explicit program selection. It has four protected records. The interactive walkthrough answered two questions and has five. Both exercise the real engine.

## Release boundary

The current release adds an opt-in browser-isolated service. Its [deployment guide](DEPLOYMENT_GUIDE.md) covers the hosting boundaries. The private editor remains loopback-only by default. Independent local automated checks support this audit. They cannot establish arbitrary internet load tolerance, cross-browser compatibility, domain-independent correctness or actual performance on an RTX 4050.

# PARADOX development instructions

## Product boundary

Read README.md, PROJECT_SPEC.md, DEVELOPMENT_PLAN.md and FINAL_COMPLETION_STATUS.md before changing the project. The local release covers Phases 1–12. Keep hand-authored examples distinct from discovered programs. Apply only after explicit approval and revalidation.

## Ownership

- Keep TypeScript editor state in frontend/src/store.ts and pure record operations in recorder.ts. Scene modules render immutable building descriptions. UI controls call the same store methods as the viewport. Never serialize Three.js objects.
- Keep architecture generation separate from static streets, controls and UI. Use metre units and degrees on the wire. Keep IDs stable through edits and undo. Treat building names as design seeds for the current generator.
- Pydantic schemas live in backend/app/models.py. Keep frontend/src/model.ts, generator bounds, docs and API tests consistent. Route handlers delegate persistence and validation to store.py and demonstrations.py.
- Keep enumeration and scoring independent of FastAPI, SQLite and rendering in backend/app/intelligence. Keep the action format reusable outside graphics. New schema versions need a backward compatibility or migration plan.
- The Python DSL under backend/app/dsl owns the grammar, typed AST, budgets, evaluator, interpreter and trace text. The frontend builder in frontend/src/lab edits typed data. Use only the interpreter's results for previews and commits. Keep the wire types aligned with the Python contract.

## Invariants

1. Preserve deterministic defaults. No ambient randomness for geometry, colours or street layouts. Coordinate changes to reserved park and parking blocks across both generators. Unique action and new building IDs may use cryptographic randomness.
2. Every completed modification has one immutable before/after pair. Capture the baseline on the first preview. Commit on release, blur or explicit submission. Discard cancelled and unchanged previews. Undo and redo append events. New edits invalidate the redo branch.
3. Validate snapshots, exact changed keys, IDs and undo targets before writing. Preserve the revision comparison and atomic SQLite update. Do not silently resolve conflicting saves, erase a user's working database or reset a live scene during tests.
4. Use instancing and cached geometry for repeated details. Keep static geometry out of frame loops. Refresh shadows after scene changes. Measure the actual browser and GPU before reporting performance. Avoid external asset or service dependencies.
5. Keep the city prominent. Retain keyboard access and clear feedback for unsaved edits, connection failures and destructive resets.
6. Never evaluate arbitrary Python, JavaScript or user-supplied source. Validate every branch, check bounds before rounding, retain deterministic order, and leave the input state immutable. Extend tests alongside every new operation.
7. Preview must leave scenes, undo stacks and demonstrations untouched. Invalidate stale comparisons. Apply must verify the input revision, rerun the rule, compare the preview and commit the entire batch and trace together. Keep one event per changed building with one shared groupId per run. Undo and redo must consume the entire group.
8. Preserve Phase 1 data. Material follows architectural category. Compute ratios only for numeric changes with a nonzero baseline and a finite result. Test older snapshots when modifying validation or persistence.

9. Only selected manual updates may teach. Replay pending edits, reject invalid selections and preserve the recorded snapshots. Keep session selection independent from the scene log. Do not persist training examples as a prediction table.
10. Generate bounded typed programs. Run each through the same interpreter and compare complete outputs. Keep distinct hypotheses, exact unchanged fields, actual counts and visible rejection reasons. Never infer a user's intent from rank. Validate discovery provenance again on save. Keep preview and Apply on the shared execution path.

11. Generate hypothetical inputs outside the scene. Evaluate the entire surviving set on every probe. Exclude invalid probes as a whole. Use uniform hypothesis weights, the existing tolerance and deterministic information-gain selection. Keep symbolic rank separate from information gain. Treat unresolved ambiguity explicitly.
12. Store active sessions, immutable manual evidence and clarifications separately from city edits. Reject stale session versions and question IDs. Restore previous sets precisely on undo. A skipped question cannot eliminate a candidate. Revalidate before saving. Never apply a rule without explicit preview and approval.
13. Render the chamber with the shared architecture and facade shader, one orthographic camera, a common scale across pages and one isolated demand-driven canvas. Display exact interpreter measurements alongside motion indicators.
14. Freeze the bounded pool before ranking. A ranker can only permute it. Verify every candidate with the interpreter and restore symbolic tie breaks for results, saving and Active Learning. Keep scores out of the question weights. Fall back to generation order on missing, incompatible or failed inference.
15. Use the same ordered feature extractor offline and online. Bump the schema and retrain when feature semantics change. Exclude hidden programs, probes, labels, IDs, splits and verification results from features. Keep complete tasks together, fit transforms on training rows and use validation alone for model selection.
16. Serve only validated numeric JSON. Keep NumPy, scikit-learn and synthetic data generation outside the web process. Preserve the frozen model, manifest, shards and benchmark outputs during routine checks. Direct experimental runs to separate paths. Replay only actual engine responses and clear stale results on evidence changes.

17. Keep Function DNA records immutable by version and protect all references, including historical versions and manual variants. Bind only declared numeric constants in detached trees. Validate the complete expanded DSL before running it. Reject logical cycles, stale edits and stale previews.
18. Only saved server-verified discoveries receive AI attribution. Preserve evidence links. Label variants and compositions as manual. Display actual interpreter snapshots. Use isolated model previews and the existing ghost layer for playback. Keep application atomic and verify dependency heads inside the scene transaction.

19. Keep analysis in `backend/app/paradox/` and `frontend/src/paradox/`. Never call commit, program execution endpoints that write the scene, or teaching recorders from analysis. Use immutable version references and frozen traces. Preserve named reports separately from the recent-run window.
20. Report a violation only after independent interpreter replay. Reserve verification for a non-vacuous symbolic exclusion on the declared domain. Preserve the requested method, actual fallback, valid counts and timeout reason. Derive distance and intersection overlays from the corresponding measured states.

## Verification

For repairs preserve the [policy and replay contract](REPAIR_ENGINE_SPEC.md). Use stored confirmed reports and immutable candidate IDs. Validate the actual mapped pair, surrounding buildings, protected evidence and current dependencies before consuming a preview in the scene transaction. Never generate a Cartesian product over the district. Keep comparisons on a shared camera and render only the measured roles.

Follow the [verification contract](VERIFICATION_ENGINE_SPEC.md). Treat invalid executions as possible failures in the Verification Laboratory. Require applicable scopes and independent replay. Preserve arithmetic exclusions, distinct finite and formal verdicts, version checks and cancellation. Keep generated certificates out of the teaching log.

Run tests against disposable databases. Include test_flagship.py, the complete Chrome runner and a production build before release. Audit the [benchmark inputs](FINAL_BENCHMARK_REPORT.md) before repeating work. Keep personal SQLite files, caches, credentials, build output and training shards out of portable source archives.

For analysis work read [PARADOX_ENGINE_SPEC.md](PARADOX_ENGINE_SPEC.md). Run the constraint, symbolic, API and paired benchmark tests before the full regression suite. Use `backend/benchmark_paradox.py --details` for paired measurements. Keep native solver trials and fallbacks distinguishable. Check overlapping, touching and separated footprints, temporary violations, stale versions, scoped proofs, cancelled searches, report replay, and unchanged city and evidence in an isolated database.

For composition work read [FUNCTION_COMPOSITION_SPEC.md](FUNCTION_COMPOSITION_SPEC.md). Test both orders, parameters, versions, conditional branches, stale updates, rollback, grouped history, evidence isolation and 3D replay. Use `backend/benchmark_composition.py` with a temporary database for latency measurements. Preserve the Phase 5 dataset, model, validation and benchmark records.

Run the commands in README.md. At minimum run the backend tests for API changes, frontend tests and production build for UI changes, and the isolated browser suite for changes crossing the API, renderer or controls. Inspect the four views and verify selection, gizmos, numeric edits, placement, history and reload. Update browser input coordinates if the visual layout intentionally changes. Record failures, untested hardware and behavior changes honestly.

Include ambiguity reduction, new inputs, unsupported actions, history isolation, budget limits, stale selections, cancellation and saved discovery reuse. Keep the isolated wider-lot numerical benchmark separate from the 60 m Harbor District bound.

For active learning changes test skip, undo after correction, no-solution recovery, stale submissions, session restoration, equal outcomes and city immutability. Compare both selectors using the same seeded tasks and limits in `backend/benchmark_active.py`. Record measured latency and unresolved sessions.

For ML changes use `backend/requirements-ml.txt` to run the full suite. Confirm schema and export parity, both search orders, fallback, a deliberately bad ranking, full survivor equality and interactive replay. Follow [model reproduction](ML_MODEL_REPORT.md) and the [benchmark protocol](BENCHMARK_REPORT_PHASE_5.md). Report first match, probe agreement, ranking time and full verification cost separately. Preserve misses and report regressions.

Do not edit generated dependencies, dist files, caches or local databases as a shortcut. Keep the npm lockfile and Python pins current when dependencies change. Use a separate PARADOX_DB file for experiments. Preserve existing work in the workspace.

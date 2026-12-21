# PARADOX v1.0.2 · Guided demonstration and startup recovery

The [launch page](https://dk2328.github.io/PARADOX/) offers the existing walkthrough and an optional server check independent of opening a city. Guided demo now highlights the editable movement example. The editor explains startup failures and offers a video fallback. The demo caches fingerprinted assets and permits credential-free cross-origin reads of the existing health status only. The model, search rules, verification semantics and stored scenes are unchanged.

See [targeted tests and limits](PATCH_TESTS.md). A gateway failure before the editor loads can still affect direct visits to Render. The separate launch page does not keep a service awake.

## v1.0.1 · Licensed source release

This patch packages the approved [MIT license](LICENSE) with the source. It retains the [third-party notices](THIRD_PARTY_NOTICES.md), adds a system diagram and the recorded demonstration, and reorganises the README around the reasoning workflow. Application code, model parameters and benchmark measurements are unchanged. The [acceptance record](FINAL_TEST_REPORT.md) describes the tested application in v1.0.0.

The original tag `v1.0.0` still identifies `ec300d4`. Its archived ZIP predates the LICENSE file. Use v1.0.1 for a self-contained licensed distribution. The API and private frontend package keep their existing internal identifiers.

## v1.0.0 · Local portfolio release

**Teach it. Break it. Let intelligence rebuild it.**

This source distribution covers Phases 1–12. Open [README](README.md) for Windows setup. The [user guide](USER_GUIDE.md) includes a separate database for demonstrations. No server, database export or public hosting is required from a previous installation.

The first Git snapshot also adds [temporary hosting mode](DEPLOYMENT_GUIDE.md), its five regression tests, dependency notices and an illustrated teaching, repair and verification walkthrough. Keep the default desktop service on loopback. The distribution version is 1.0.0. The API retains its Phase 12 marker 12.0.0 and the private npm package retains its build identifier 0.1.0.

| Phase | What changed |
|---|---|
| 8 | [Program repair](REPAIR_ENGINE_SPEC.md) generates bounded DSL edits, preserves evidence and versions, replays proposed changes and requires approval for an atomic commit. |
| 9 | [Verification Laboratory](VERIFICATION_ENGINE_SPEC.md) distinguishes solver results, numerical checks, counterexamples and unresolved work. It saves scoped JSON certificates. |
| 10 | [Interactive realities](TEST_REPORT_PHASE_10.md) link camera, playback, inspection, measurements, alternative costs and a comparison slider. Guided demo offers editable entry points. |
| 11 | [Experiments A–G](FINAL_BENCHMARK_REPORT.md) include held-out inference, question selection, failure search, repair, verification and WebGL measurements. |
| 12 | [Acceptance tests](FINAL_TEST_REPORT.md), [architecture](ARCHITECTURE.md), [technical explanation](AI_ENGINE_DOCUMENTATION.md), [demo script](DEMO_SCRIPT.md), [interview guide](INTERVIEW_GUIDE.md) and [résumé bullets](RESUME_PROJECT_DESCRIPTION.md). |

## Upgrade and rollback

Stop any previous server with Ctrl+C. Back up your SQLite project while stopped. Extract into a new folder, run `setup.cmd` there and start with `start.cmd`. To try an existing project, point `PARADOX_DB` at a copy of the database using an absolute path. Startup creates five additional tables. Existing records remain in their original tables. To revert, stop this server and reopen the previous program with its untouched backup.

The ZIP omits private databases, generated dependency trees, caches, build output and offline training shards. It includes the trained ranker, package pins and recorded experimental summaries. The full historical Phase 5 dataset is kept in its original separate archive. No model retraining is needed to use the editor.

**Limitations.** Keep the editor on localhost. Repair search is bounded. Symbolic verification covers supported one- and two-role domains. Current measurements are from Intel Graphics. Comparison throughput and the RTX 4050 target remain areas for further work.

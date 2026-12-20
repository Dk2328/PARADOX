# PARADOX · Release acceptance

## v1.0.0 release verification

| Check | Observed result |
|---|---|
| Focused public demo tests | 5 passed in 2.65 s. These are included in the backend total. |
| Final backend regression with offline dependencies | 259 passed in 44.50 s, 0 failed, 0 skipped. |
| New dependency directories on the same Windows host | Python 3.14.3, 15 production distributions compatible under uv pip check. npm ci installed 149 packages from the lockfile on this platform. |
| Frontend regression from the isolated install | 19 passed, 0 failed, 0 skipped. TypeScript no-emit check passed. Vite 7.3.8 transformed 2,306 modules and built in 5.78 s. |
| Recovered browser demonstration | Teaching and clarification continued in a dedicated SQLite project. An interpreter-confirmed failure, two viable repairs, five preserved teaching records, an UNSAT certificate and a cancelled city preview are documented in the [audit](FINAL_PROJECT_AUDIT.md). The original project file retained its initial SHA-256. |
| Hosted entry point on loopback | Two cookie jars, each with the model, 76 buildings, a confirmed failure, 26 candidates, a reorder and UNSAT. Both scenes and the private-file sentinel remained unchanged. The fresh install peaked at 154.7 MiB working set. The earlier development environment measurement is in the [deployment guide](DEPLOYMENT_GUIDE.md). |
| Existing browser suite | Retained 37 successful Chrome workflow checkpoints from Phase 12. The new checks used the walkthrough and isolated service. The full desktop browser suite was not repeated. |
| v1.0.0 source | 280 files, including all 253 previous source paths. No missing local links, excluded data paths or matches for the reviewed credential and personal-path patterns. The ranker digest matched. See the external release folder for the ZIP checksum and archive verification record. |

The numbers below document the earlier integrated release. They are not additional tests to add to the current totals. The separate media package contains a 67.5-second silent walkthrough assembled from two screen recordings. The 90-second script remains a speaking plan.

## Phase 12 acceptance baseline

Tested locally on Windows with Python 3.14, Node 22.19.0, Chrome 159.0.8154.107, WebGL 2 and Intel Graphics via ANGLE D3D11. Production frontend served by FastAPI. All state-changing tests used temporary databases.

| Check | Result |
|---|---|
| Backend, including offline ML dependencies | 254 passed in 52.76 s, 0 failed, 0 skipped |
| Frontend unit tests | 19 passed, 0 failed, 0 skipped |
| TypeScript and production Vite build | Passed, 2,306 modules, Vite 7.3.8 build stage 7.88 s |
| Dependency tree | npm ls --depth=0 exited successfully. Python 3.14.3 loaded the local model and Z3 5.5.0. |
| Chrome integration runner | Exit 0, 37 passing workflow checkpoints including a real WebGL canvas |
| Paired experiment audit | Frozen A–E sources checked, 2,000 held-out tasks replayed, F and G recorded separately |
| Live local smoke test | Version 12.0.0 served on loopback. 76 buildings, revision 18, zero scene events. Loaded the model, studios, chamber and verification dialog. No page or HTTP errors. |
| Migration | SQLite integrity check passed. Ten existing tables compared row for row with the private online backup. Five new repair and verification tables were initialized empty. |
| Source distribution | 253 unique files. ZIP CRC, source bytes, local links and model digest checked. Personal data folders and dependency trees excluded. No matches in a scan for common credential patterns and private key files. |

## Acceptance trail

1. Chrome rendered Harbor District, picked actual meshes, dragged and edited buildings, inspected before/after evidence, exercised camera controls, saved, reloaded and restored the isolated fixture.
2. Intelligence Studio tests taught rules, excluded cancelled edits, compared symbolic and Random Forest ordering, clarified outcomes, skipped and undid answers, saved learned definitions and tested unseen inputs. The available model branch ran in Chrome. Backend tests exercise missing or malformed model fallback.
3. Function DNA, parameter bounds, composition playback, both execution orders, scoped constraints, failure search, intermediate states and replay passed. Repair tests rejected impossible policies, stale state and unapproved writes.
4. The [continuous API scenario](backend/tests/test_flagship.py) starts with the original district, learns movement and expansion from three real update events, ranks both lessons with the trained model and records a generated clarification. It saves both learned definitions, composes them and confirms a Z3 counterexample. It rejects a doubly locked policy, verifies the reorder with four protected records and checks an unseen building. Denied approval preserves the city. Approval commits once. The saved result and certificate survive reopening the database.
5. Chrome drove the guide, numerical and formal runs, spatial and movement repairs, certificate export, reality comparison and playback, preview cancellation, approval, undo, redo, save and reload. The API scenario connects the learned program throughout. Browser checks also exercise editable built-in scenarios to isolate the UI behaviors.

## Fixes and exclusions

The initial integrated guide left closed content in the DOM, causing the earlier ambiguity test to time out. Its content now unmounts when closed. The first performance script observed an orbit-axis midpoint. The revised script asserts actual movement using the projected labels together. See the [repair](TEST_REPORT_PHASE_8.md), [verification](TEST_REPORT_PHASE_9.md) and [comparison](TEST_REPORT_PHASE_10.md) reports for details. Existing acceptance assertions remain in place.

No RTX 4050, mobile, Edge, clean-machine network install or long-session measurements were performed. No external release or remote deployment was attempted. The [demo schedule](DEMO_SCRIPT.md) is a recording guide. Its duration was not measured as a live performance.

## Reproduction

Run the [installation and regression commands](README.md) and [benchmark commands](FINAL_BENCHMARK_REPORT.md). The browser runner launches a local server, uses an isolated project, then shuts it down. To inspect the working project, run `start.cmd` from the root and open [localhost](http://127.0.0.1:8000). To rehearse edits safely, follow [the separate database instructions](USER_GUIDE.md).

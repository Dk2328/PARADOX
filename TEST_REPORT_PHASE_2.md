# PARADOX Phase 2 test report

15 December 2026 · Windows · Python 3.14.3 · Node 22.19.0 · Chrome 158.0.8127.109

**Final result** — 75 backend tests, 16 frontend tests and 7 browser scenarios passed. No final failures. TypeScript and the production build passed.

## Recovery and verification

This workspace had no Git metadata. Comparing the recovered source with the Phase 1 ZIP found 17 changed files, 19 additions and no removals before resuming work. The comparison excluded generated files, dependencies and local data. The local SQLite database was backed up before restarting. Existing suites ran before new browser coverage was added.

| Working directory | Command | Final result |
| --- | --- | --- |
| `backend` | `.\.venv\Scripts\python.exe -m pytest -q --tb=short` | 75 passed in 2.80 s, covering 22 editor API, 44 DSL and 9 program API cases |
| `frontend` | `npm test` | 16 passed, 0 skipped |
| `frontend` | `npm run build` | `tsc --noEmit` and Vite production build passed |
| `frontend` | `npm run test:browser` | 4 existing editor scenarios and 3 new laboratory scenarios passed |

The initial browser test found the material label inside the building ID. Separating those elements restored the exact ID and kept the label visible. The original assertion passed unchanged. The first extended run also reported the deliberate division-by-zero response as a browser error. The test now checks for the expected HTTP 422 on that route, checks the building and step in the error, and verifies the scene remains unchanged. Unexpected errors still fail the suite.

## Verified behavior

- **Engine.** Tests covered arithmetic, comparisons, branch selection, order of operations, reproducibility, immutable input, invalid dimensions, unsupported operations, zero division and program limits.
- **Preview.** Chrome loaded the production app at [localhost](http://127.0.0.1:8000/). The height rule proposed changes for 53 of 76 buildings. Alder Court went from 22.4 to 44.8 m in preview. Meridian Tower failed the condition and kept its height. Preview and Cancel left revision 3, all 76 buildings and the empty demonstration history unchanged.
- **Sequence.** Meridian Tower's width changed from 25 to 31.25 m in preview. The second instruction read 31.25 m and moved X from 16 to 47.25 m. The browser suite compared preview and execution traces and tested a two-building undo.
- **Persistence.** The browser suite used a separate database. It applied 53 changes, reversed the group in one undo, saved, reloaded and redid the group. It also exercised a custom saved rule, invalid drafts and all six examples. Backend tests checked stale revisions, failed later steps and rollback on a trace write failure.
- **City.** Browser checks exercised WebGL, picking, transforms, inspector edits, creation and deletion, history, save, reload, reset and camera controls. Visual review covered translucent cyan geometry, original bounds, movement arrows and readable traces at 1440 × 900 and 1280 × 720.

## Limits and reproduction

Headless Chrome used Intel Graphics through ANGLE Direct3D 11. At 1440 × 900 on Balanced, the orbit test counted 344 main-framebuffer clears over 3,397 ms. This measures rendering activity. Presented frame rate and NVIDIA RTX 4050 performance remain unverified.

Use the [manual walkthrough](README.md#test-the-rule-laboratory) for a separate test database and expected values. See the [district preview](docs/rule-district.png) and [resize and move preview](docs/rule-laboratory.png).

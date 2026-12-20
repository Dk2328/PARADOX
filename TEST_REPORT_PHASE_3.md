# PARADOX Phase 3 verification

15 December 2026 · Windows · Python 3.14.3 · Node 22.19.0 · Chrome 158.0.8127.109

**Final result** — All 100 backend tests, 19 frontend tests and 11 browser scenarios passed. Zero failures and zero skips in the final runs. TypeScript and the production build passed.

## Recovery and checkpoints

The baseline passed before implementation with 75 backend tests, 16 frontend tests, seven browser scenarios, TypeScript and Vite. The Phase 1 and 2 assertions were retained. Changes were checked against the existing source and the Phase 2 archive.

| Checkpoint | What ran | Result |
| --- | --- | --- |
| A | DSL and symbolic engine | 44 existing DSL cases and 17 synthesis cases passed in the final suite |
| B | API | 22 editor, 9 program and 8 intelligence API cases passed |
| C | Studio, city and teaching workflow | Four new Chrome scenarios and seven previous scenarios passed |
| D | Full regression and release | 100 pytest cases in 6.01 s, 19 Node cases, type check, Vite build and 11 Chrome scenarios passed |

Use the [verification commands](README.md#verification). The frontend build invokes `tsc --noEmit` followed by Vite. Browser tests use a temporary FastAPI server, SQLite file and browser profile. The existing division-by-zero test explicitly verifies its expected HTTP 422 response. Other browser errors fail the suite.

## Requested cases

| Test | Evidence and outcome |
| --- | --- |
| 1. Multiplication | 20 → 40, 30 → 60 and 45 → 90 yielded `SET_HEIGHT(height × 2)`. |
| 2. Addition | 20, 40 and 60 increasing by 10 yielded `SET_HEIGHT(height + 10)`. |
| 3. Subtraction | 40, 60 and 80 decreasing by 10 yielded `SET_HEIGHT(height − 10)`. |
| 4. Assignment | Starting heights 20, 30 and 80 changing to 50 yielded `SET_HEIGHT(50)`. |
| 5. Ambiguity | With other fields held fixed, 20 → 40 retained 16 of 112 tested trees. They included ×2, +20 and fixed 40. |
| 6. Reduction | Adding 30 → 60 left one survivor in that fixture. +20 predicted 50 and fixed 40 predicted 40. Both were rejected. |
| 7. Movement | Widths 20 and 35 with X changing 10 → 30 and 50 → 85 yielded `MOVE(width, 0)`. Two-axis motion also passed. |
| 8. Percentage | The isolated numerical test found `SET_WIDTH(width × 1.25)` for 20 → 25, 40 → 50 and 60 → 75. The district verified the same program through 48 → 60. See the limit below. |
| 9. Generalization | Running the learned program on unseen heights 15, 35 and 50 returned 30, 70 and 100. Chrome also verified 35 → 70. |
| 10. Contradiction | The exact same initial building paired with final heights 40 and 42 yielded zero survivors. A cached prediction was compared with both labels. |
| 11. Empty input | The engine and API rejected empty evidence with an actionable selection message. |
| 12. Immutability | Engine inputs and stored scene were unchanged through search, saving a rule, preview and cancellation. |
| 13. Preservation | The height program preserved all unrelated fields. A width edit on height evidence was rejected and identified the unexpected property. |
| 14. Regression | WebGL picking, pointer transforms, camera presets, customization, CRUD, reset, history, six Laboratory examples, custom programs, traces and 53-building grouped undo passed. |

## Findings and fixes

The first percentage run failed because Harbor District has always limited width to 60 m. Increasing that limit would break the existing API validation test for 61 m. The pure interpreter now validates against the concrete input model. The exact numerical benchmark uses a test-only building subclass with a wider width range. The HTTP API, city model, UI and live interpreter retain 6–60 m bounds. The suite separately verifies that a 75 m building and a 60 → 75 m transformation are both rejected in Harbor District.

A two-axis example with X initially unchanged at zero could hide a later scale factor. Seeding the ratio from the next nonzero input fixed it. Both forward and reversed evidence orders now produce `MOVE(x × 2, 5)` in the regression fixture.

## Browser and live checks

Chrome verified that previews, cancelled edits, undo, redo, program events and unrelated earlier edits were excluded from automatic teaching. Clearing a session preserved the action log. A prior manual edit was then selected in a fresh session. A saved discovered rule survived reload and was reused. The browser also compared preview and Apply, inspected execution traces, undid and redid a learned transformation, and saved the resulting scene.

In a separate screenshot run, Meridian Spire (53 → 106) and Meridian Heights (61 → 122) produced 116 programs, 232 comparisons, five consistent programs and 111 rejected programs. The chosen doubling rule previewed 80 → 160 on Meridian Tower. The original scene was unchanged and Chrome emitted no warnings or errors. See [teaching](docs/teaching.png), [hypotheses](docs/intelligence-studio.png) and [preview](docs/discovery-preview.png).

The live project was backed up with SQLite and passed its integrity check. After restart, API version 3.0.0 served the same revision 9, 76 buildings and one original program action. The complete scene matched the backup. Chrome opened Intelligence Studio, Saved rules and Rule Laboratory without errors. No teaching examples or test edits were added to this project.

## Limits

Search is bounded and may return competing or incomplete explanations. The [algorithm notes](backend/app/intelligence/README.md) describe the grammar and ordering. Inspection covered 1440 × 900 and 1280 × 720. The final orbit check counted 308 main-framebuffer clears over 3,397 ms using Intel Graphics through ANGLE Direct3D 11. This measures renderer activity only. Presented FPS and RTX 4050 performance remain unverified. No Phase 4 features were implemented.

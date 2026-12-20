# Phase 8 · Repair acceptance

The baseline passed 200 Python tests. After integration, 246 passed in 53.52 s. After adding two final guard tests, the targeted run passed 48 repair tests (200 deselected, zero failures). All 19 Node tests passed. TypeScript and Vite succeeded. The production browser runner exited successfully in Chrome with Intel Graphics via ANGLE D3D11. See the [final regression report](FINAL_TEST_REPORT.md) for the later combined release.

## What was exercised

- Generation and optimizer tests cover ordering, parameter bounds, expression and conditional edits, corrective operations, mixed edits, symmetry, individual movement permissions, exact dyadic optimization, unsupported encodings and timeouts. Counterexamples rejected edits that fit only the observed input.
- The movement example produced width 40 m and displacement 20 m for input width 20 m and X 10 m. Reordering moved X to 50 m and gave displacement 40 m. Replays at widths 7, 18 and 26 also passed.
- Clearance search found 1.25× expansion, a 5 m move on one side, a 2.5 m move on each side and mixed adjustments. A 30 m initial separation with 30 m final widths has no clearance. Both 25 m final widths at fixed positions and a 35 m separation at full width give 5 m clearance. Locking both positions and sizes left no permitted solution.
- API tests exercised version pins, protected evidence, multiple requirements, cancel, save, restart, role mapping, rejected approval, consumed previews, transactional rollback and grouped history. The height cap checked all 76 buildings.
- Browser checks opened both examples, measured actual results, scrubbed and played traces, inspected ranking, saved a new version, compared immutable previews, cancelled, approved, undid, redid and reloaded via the API. Browser data was disposable.

A memory regression came from treating a 76-building snapshot as a Cartesian probe input. The unary sampler now varies one affected building within its original surroundings. Other fixes included role-specific evidence replay, exact identity of the satisfied building or pair, timeout progress and preserving untouched coordinates. No city or model regeneration was required.

To reproduce, run `python -m pytest -q -k repair` from backend and the [frontend checks](README.md) after building. In Paradox Chamber open Built-in demos → Movement or Clearance → Run Analysis → Generate Repairs → Find repairs. Inspect the program, validation and cost. Preview on a named building and cancel to leave the scene intact. [Movement](docs/repair-movement.png) · [Clearance](docs/repair-clearance.png) · [Scope](REPAIR_ENGINE_SPEC.md).

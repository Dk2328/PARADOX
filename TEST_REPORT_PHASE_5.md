# Phase 5 verification report

**Complete · 16 December 2026**. All four checkpoints passed. The regular benchmark met the evaluation-count objective and recorded a latency regression. [Model and validation](ML_MODEL_REPORT.md) · [Paired benchmark](BENCHMARK_REPORT_PHASE_5.md) · [Manual walkthrough](README.md#try-ml-laboratory)

## Recovery

The project folder had no Git metadata. The Phase 4 source archive provided the comparison baseline. Before documentation edits, the recovered tree differed in eight existing archive files and added 20 source, test and experiment files. The differences covered the development plan, API version, engine and routes, Studio, hypotheses, client and browser entry point, plus the ML modules, trained artifact, tests and experiment records. The renderer and default city generator matched Phase 4 byte for byte.

The preserved 100-shard dataset, three-model validation report, fitted Random Forest and completed 2,000-task benchmark were available. No production data generation, fitting or benchmark timing run was repeated. The regression suite builds small temporary fixtures for reproducibility and serialization. It never replaces the production model. The pre-implementation Phase 4 baseline recorded 116 backend tests, 19 frontend tests, 15 browser workflows, type checking and a production build passing.

## Results

| Check | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Python / pytest, including 25 new ML cases | 141 | 0 | 0 |
| Frontend Node tests | 19 | 0 | 0 |
| Isolated Chrome workflow groups | 19 | 0 | 0 |
| **Combined tests and workflow groups** | **179** | **0** | **0** |

TypeScript `tsc --noEmit` passed and Vite 7.3.8 built the production editor in 7.53 s. The backend rerun completed in 22.03 s. The test machine used Windows, Python 3.14.3, scikit-learn 1.10.0, Node 22.19.0 and Chrome 158.0.8127.109. Chrome reported Intel Graphics via ANGLE/D3D11. The RTX 4050 performance target was not measured.

The initial restricted browser launch encountered a loopback access error before running a scenario. A stalled restricted backend attempt was stopped. The complete local runs with socket access passed, with the same assertions. The browser suite uses disposable SQLite databases and a separate Chrome profile. The following supplemental checks are outside the 179 count.

## Coverage

| Requirement | Exercise and observation |
| --- | --- |
| Dataset, labels and leakage | [Task tests](backend/tests/test_ml_tasks.py) and [shard tests](backend/tests/test_ml_dataset.py) checked reproducible snapshots and programs, valid outputs, held-out structure, independent probes, all four labels, duplicate groups, fresh generation, resume, broken signatures and tasks that lack solutions. |
| Feature schema | [Feature tests](backend/tests/test_ml_features.py) checked training and wire parity, column order, finite results including tiny denominators, dimension-dependent movement, rotation and an aggregate feature match whose program still fails. |
| Training and export | [Ranking tests](backend/tests/test_ml_ranking.py) trained three small temporary models, loaded their numeric JSON and compared predictions with scikit-learn. The frozen production forest independently reproduced validation MRR 0.96775. |
| Execution and unseen input | Interpreter calls matched the returned order, including rejected candidates. Placing every survivor behind every rejection preserved the complete result, including the Active Learning question groups. A discovered doubling rule mapped unseen height 35 to 70. |
| Fallback and API | Missing JSON, malformed JSON, an incompatible schema, a broken tree, a feature failure and duplicate indices all recovered the symbolic order. Invalid modes returned 422. Both search modes had identical verdicts and left the saved scene intact. |
| Fair comparison | Both held-out task types have a test using the actual pool and seeded permutation. The full saved experiment was checked against per-task records, stored labels, model digest and feature vectors. All 6,000 method-task pairs reproduced the first hit and first match positions. |
| ML Laboratory | [Chrome tests](frontend/tests/ml.mjs) compared model details, importance order, validation, elapsed times, order cards, verdicts, counts and replay with API responses. Switching modes reused the evidence. Changing selected edits cleared stale comparisons. |
| Existing features | The [browser suite](frontend/tests/browser.mjs) exercised WebGL picking, camera views, transforms, creation, deletion, history, save and reload, the six example rules, invalid operations, group undo/redo, cyan previews, cancellation, teaching, saved discoveries and Hypothesis Chamber clarification, skip, restoration, correction and undo. |

## Live checks

The production build and API version 5.0.0 launched together at [localhost](http://127.0.0.1:8000). A clean Chrome page loaded all 76 buildings, the model details and validation panel without page or HTTP errors. A separate discovery request used an in-memory working copy with two manual height examples, 53 → 79.5 and 61 → 91.5.

- Both orders checked 117 programs, retained six and rejected 111. The first demonstration match appeared at position 9 for symbolic and 1 for ML. A single live ML request measured 1.895 ms for ranking and 11.851 ms for the full search. These individual timings are separate from the paired experiment.
- The live scene and saved Active Learning table matched the pre-restart backup after the checks. The saved project stayed at revision 11 with 76 buildings, zero saved edits and one saved clarification session.
- In two disposable browser sessions the [manual walkthrough](README.md#try-ml-laboratory) passed with the shipped ranker and with an absent model path. The latter displayed the fallback and disabled ML selection. Both previewed 80 → 120 m and cancelled without changing the stored scene. The original ranker stayed in place.
- Inspected the [paired search](docs/ml-laboratory.png) and [model details](docs/ml-features.png) at 1440 × 980 and the scrollable result view at 1280 × 720. Automated workflows used 1440 × 900.

## Reproduce

From the project folder run `.\setup.cmd` on a fresh extraction, then the following commands. Chrome must be installed. The test command uses a temporary backend on a free loopback port.

```powershell
Set-Location backend
uv pip install --python .\.venv\Scripts\python.exe -r requirements-ml.txt
.\.venv\Scripts\python.exe -m pytest -q -ra
Set-Location ..\frontend
npm test
npm run build
npm run test:browser
Set-Location ..
.\start.cmd
```

## Limits

The saved benchmark measures synthetic tasks. The four probes cannot certify equivalence on all buildings. Ten-candidate recovery measures the prefix of a full search. Production preserves every hypothesis and does not stop early. ML increased median full time by 20.12% on the regular split and 19.47% on the held-out affine split. On the latter, first-match generalization decreased by 0.5 percentage points. Real user intent, other browsers and target-GPU frame rates remain unmeasured. No Phase 6 functionality was added.

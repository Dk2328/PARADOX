# PARADOX benchmark results

The learned ranker brought matching programs forward and added latency. Information gain reduced clarification questions, with the same number of exact recoveries. Guided repair and deterministic enumeration each solved 17 of 20 tasks. Enumeration was faster on this workload.

[Audit script](backend/benchmark_suite.py) · [Paired results and source digests](docs/benchmark-suite.json) · [Test record](FINAL_TEST_REPORT.md)

## Reading the evidence

Each group compares the same tasks within that experiment. Bar lengths are rounded. The numbers are exact. Higher is better for agreement and recovery. Fewer questions are preferable at equal recovery.

```text
A · All four unseen probes matched, regular tasks
Last absolute value    ██                    111 / 1,000
Last delta             ████                  222 / 1,000
First consistent       █████████████         669 / 1,000
Simplest consistent    ███████████████       754 / 1,000

B · Clarification questions across 30 tasks
Random                 ████████████████████   74
Information gain       █████████████          49

C · Regular tasks recovered in ten evaluations
Random                 ██                     90 / 1,000
Symbolic               █████████████████     841 / 1,000
Random Forest          ████████████████████  985 / 1,000

D · Failures found in the common supported domain
Random                 █████████              6 / 13
Boundary               ███████████████       10 / 13
Z3                     ████████████████████  13 / 13

E · Validated repairs
Random                 ████████████████      16 / 20
Enumeration            █████████████████     17 / 20
Guided                 █████████████████     17 / 20
```

The release audit recomputed B–E summaries from their saved task records, checked the model digest and replayed selected symbolic programs against the stored demonstrations and hidden probes. The new A comparison reused the original task shards. The timings for B, C, D and E are from their respective experiments. Single-run timings depend on load and hardware. These synthetic workloads measure behavior within the listed limits. They cannot establish human preference or general correctness.

## A · Symbolic synthesis and macro replay

Two separate sets each contain 1,000 tasks with one to three demonstrations and four unseen buildings per task. The regular split covers nine families. The other holds out affine target expressions. Seed 4050. All methods receive the same examples and must match every example before attempting the hidden probes. A missing match counts as a miss on every probe. The exact column compares tree structure with the hidden target. Equivalent programs can succeed on all probes with a different tree.

| Split | Selection | Exact trees | All 4 probes | Individual hits / 4,000 | No match | Unresolved | Evaluations | Median ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Regular | Absolute macro | 111 | 111 | 450 | 588 | 889 | 1,000 | 0.130 |
| Regular | Delta macro | 222 | 222 | 896 | 515 | 778 | 1,000 | 0.150 |
| Regular | First consistent | 659 | 669 | 2,702 | 1 | 331 | 141,217 | 12.123 |
| Regular | Simplest consistent | 744 | 754 | 3,042 | 1 | 246 | 141,217 | 12.123 |
| Affine | Absolute macro | 0 | 0 | 9 | 669 | 1,000 | 1,000 | 0.121 |
| Affine | Delta macro | 0 | 0 | 9 | 669 | 1,000 | 1,000 | 0.139 |
| Affine | First consistent | 665 | 669 | 2,685 | 0 | 331 | 118,954 | 11.589 |
| Affine | Simplest consistent | 665 | 669 | 2,685 | 0 | 331 | 118,954 | 11.589 |

Each macro emits one DSL instruction from the last edit, either assigning the observed value or adding the recorded difference. Its measured time covers construction and demonstration checking. Both symbolic selections use the same full Phase 5 run and share its cost. One takes the first demonstration match in generation order. The other minimizes nodes, depth and constant count with stable ties. The cap was 384 programs and 6,144 example checks. The design compares the behavior and cost of recording one edit with bounded search. It does not equalize their compute or run dates. The archived macro and symbolic timings exclude hidden-probe scoring.

Unresolved counts every task missing at least one probe, including all tasks without a match. All 2,000 tasks used supported numerical edits. Separate negative controls rejected an appearance edit and a mixed height/width edit before search. Two incompatible height updates with the same input yielded zero survivors from 109 programs.

## B · Active Learning

[Paired trial records](docs/phase4-benchmark.json) · [Protocol](TEST_REPORT_PHASE_4.md)

| Selector | Questions | Mean per task | Eliminated | Per answer | Exact / 30 | Unresolved | Median generation ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Random | 74 | 2.47 | 768 | 10.38 | 17 | 13 | 17.25 |
| Information gain | 49 | 1.63 | 768 | 15.67 | 17 | 13 | 17.12 |

Each selector starts from the same surviving hypotheses. A hidden executable program answers the generated questions. Both selectors used up to 40 hypothetical inputs per call and eight answers per task, with seed 4050. All 13 unresolved sessions in each arm exhausted useful questions. Timings cover calls that produced a question. Including unsuccessful calls gives medians of 15.69 and 14.39 ms respectively. Exact recovery requires a singleton matching the intended program.

## C · Machine learning and search order

[Model validation](docs/ml-validation.json) · [Held-out results](docs/ml-benchmark.json) · [Task records](docs/ml-benchmark.jsonl) · [Protocol](BENCHMARK_REPORT_PHASE_5.md)

The 131,878-byte Random Forest was chosen using 7,000 training tasks and 1,000 separate validation tasks. Validation MRR was 0.96775, with 95.4% top-1 and 98.6% top-5 recovery. The frozen model reordered a common pool under the same limits as A. Each test split below has 1,000 held-out tasks.

| Split | Order | Top 1 | Top 5 | MRR | Hit by 10 | Mean evals to hit | Median hit ms | Median full ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Regular | Random | 7 | 44 | 0.0471 | 90 | 62.37 | 5.821 | 12.488 |
| Regular | Symbolic | 167 | 310 | 0.2709 | 841 | 12.88 | 1.832 | 12.123 |
| Regular | Forest | 962 | 985 | 0.9728 | 985 | 1.03 | 3.454 | 14.563 |
| Affine | Random | 3 | 21 | 0.0257 | 41 | 61.23 | 7.049 | 11.511 |
| Affine | Symbolic | 0 | 0 | 0.0608 | 1 | 11.00 | 2.239 | 11.589 |
| Affine | Forest | 392 | 649 | 0.5112 | 654 | 2.07 | 3.600 | 13.846 |

Top-k counts tasks with **any** program matching demonstrations and all four probes within the prefix. MRR averages reciprocal first-hit rank with zero on misses. Both measure ranking. Evaluations include the first hit. Hit counts and times condition on hits. Full synthesis covers generating, ordering and checking every candidate, including the 15 regular and 331 affine tasks without a hit anywhere. Each method evaluated 141,217 regular and 118,954 affine candidates. Ranking preserves the final hypotheses for clarification. On the regular set the forest took longer than symbolic enumeration to reach a hit despite the smaller evaluation count.

## D · Counterexample search

[Paired task records](docs/paradox-benchmark.json) · [Protocol](BENCHMARK_REPORT_PHASE_7.md)

| Requested method | Found / 15 | Common subset / 13 | Tested / valid inputs | Median ms | Solver timeouts | Replayed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Random | 7 | 6 | 341 / 320 | 1.224 | — | 7 / 7 |
| Boundary | 12 | 10 | 212 / 196 | 0.229 | — | 12 / 12 |
| Z3 with fallback | 15 | 13 | 17 / 17 | 7.120 | 0 | 15 / 15 |

A concrete oracle identified 15 failing and five nonfailing tasks. The common set excludes decimal scaling and rotated footprints, which used numerical fallback. Of 18 native Z3 tasks, 13 produced confirmed failures and five received the Phase 7 scoped verdict over supported successful executions. The counts exclude internal solver work. Every reported failure replayed in the interpreter. Budgets were 24 sampled inputs, 3,000 ms per search and 1,000 ms for the solver, with seed 4050 plus task index. Numerical misses remain unresolved.

## E · Automated repair

[Paired task records](docs/repair-benchmark.json) · [Protocol](BENCHMARK_REPORT_PHASE_8.md)

| Search | Solved / 20 | Candidates | Median first ms | Median total ms | Mean cost on 16 shared wins | Protected checks passed | Replayed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Random permitted mutations | 16 | 160 | 2.580 | 6.205 | 1.682 | 7 / 7 | 74 / 74 |
| Enumeration | 17 | 160 | 2.331 | 6.691 | 1.666 | 9 / 9 | 74 / 74 |
| Guided with Z3 | 17 | 163 | 24.419 | 28.441 | 1.666 | 9 / 9 | 77 / 77 |

The 10 manual and 10 generated tasks used seed 8047 plus index, at most 12 candidates and six additional probes per candidate. Each method had 6,000 ms, including at most 700 ms for guided solver proposals. First times cover successes. Total times include misses. Protected checks count manual and clarification evidence on validated candidates. The separate audit found 32, 30 and 30 evidence violations among 39 attempted checks in each method, respectively. None passed validation.

Locked placement and size, district plus clearance, and protected expansion remained unresolved in all three methods. Random search also ran out of budget on the original and final width task. Guided search prioritized dependencies and previous failed probes and supplied three winning Z3 proposals. Enumeration matched its success and mean cost at lower latency.

## Reproduce A–E on Windows

From the project directory after setup, use the offline dependencies. The first command sequence audits the saved run without training or loading dataset shards.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pip install -r requirements-ml.txt
.\.venv\Scripts\python.exe benchmark_suite.py
```

To repeat the paired macro comparison, restore the original Phase 5 dataset archive under `backend/data/ml5` as described in [the model report](ML_MODEL_REPORT.md). Stay in `backend` and choose an unused output name. The replay checks the shard versions, runs the macros, replays both symbolic selections and checks their agreement with the archived task rows. The separate commands reproduce B through E. Use a new output directory for each run.

```powershell
.\.venv\Scripts\python.exe benchmark_suite.py --replay --output data\checks\release\suite.json
.\.venv\Scripts\python.exe benchmark_active.py --seed 4050 --details
.\.venv\Scripts\python.exe -m app.intelligence.ml.benchmark --output data\checks\release\ml.json
.\.venv\Scripts\python.exe benchmark_paradox.py --details
.\.venv\Scripts\python.exe benchmark_repair.py --details
```

The JSON suite records each A task by the matching index in the ML task records. A null probe count indicates no demonstration match. The suite includes summaries for B–E and digests of the source files. Preserve the published files when conducting a new experiment.

## F · Verification

The [paired verification runner](backend/benchmark_verification.py) uses 12 fixed cases. Each program was checked formally and with up to 64 interpreter tests, with seed 4050 and a 3,000 ms budget per method. Repair discovery and certificate storage are outside the measured engine time. The cases include intended failures and unsupported translations. [Individual results](docs/verification-benchmark.json)

| Method | Verified | Samples passed as a suite | Replayed failures | Unsupported | Inconclusive | Timeouts | Median / mean ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Z3 5.5.0 | 4 | — | 5 | 2 | 1 | 0 | 7.52 / 9.09 |
| Interpreter tests | — | 5 | 6 | 0 | 1 | 0 | 3.31 / 4.20 |

Ten cases admitted formal translation. One had an unreachable category, which prevented a positive verdict. Reverse order, the discovered reorder, protected expansion with a movement correction, and a fixed-center parameter repair verified within scope. The original order, an excessive width, coordinate overflow, uncorrected clearance and closer centers yielded replayed counterexamples. A decimal factor and rotated footprints were unsupported. The numerical method could evaluate both. No universal guarantee follows from its five passes.

## G · Application performance

The [Chrome runner](frontend/tests/performance.mjs) used a fresh headless Chrome 159.0.8154.107 profile on Windows 10.0.26300, Intel Core 5 210H, 12 logical CPUs, 15.6 GiB RAM, Intel Graphics with ANGLE D3D11, Node 22.19.0, Balanced quality, 1440 × 900 and device scale 1. [Raw intervals, heap and requests](docs/performance-benchmark.json)

| Measurement | Observed |
|---|---:|
| Window load / first WebGL clear / 76 buildings observed | 73.5 / 1,043.3 / 1,669.2 ms |
| Health GET median / p95 | 1.278 / 1.984 ms |
| Scene GET median / p95 | 2.196 / 3.043 ms |
| City orbit / comparison orbit | 88.63 / 27.47 submitted frames per second |
| Comparison playback with settling pauses | 23.85 submitted frames per second |
| City preview click until change row | 155.88 ms |
| Used JS heap after collection, city / comparison / preview | 7.35 / 10.58 / 11.40 MiB |
| Preview change relative to comparison / city | +0.82 / +4.05 MiB |

One cold page used a warm loopback server. Each API path had one warm-up and 25 measured requests including JSON parsing. Each orbit used 3.5 seconds of pointer input. The counter samples main framebuffer clears once per view group. It measures submissions, not completed display refreshes. Heap changes include code and caches and exclude GPU allocations and other process memory. Preview preserved the source scene. This is a short development measurement. Comparison did not reach the 60 FPS target on this adapter. The RTX 4050 target remains unmeasured.

Run the following from the project folder in a working copy. These commands replace the corresponding measurement files under docs. Add `--screenshots` to the final command to capture the five application views.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe benchmark_verification.py
Set-Location ..\frontend
npm run build
node tests/performance.mjs
```

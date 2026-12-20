# Phase 5 model report

**Selected model** · Random Forest, 24 trees, 131,878 bytes, 61 features. The [frozen JSON](backend/app/intelligence/ml/ranker.json) and [validation record](docs/ml-validation.json) came from a local scikit-learn run. The resume audit rescored the saved validation vectors and reproduced MRR **0.96775**. The deployed model and original dataset were preserved.

## What the model controls

For a selected set of edits, the generator produces the same bounded DSL pool as Phase 3. The model estimates which programs are promising from syntax and visible examples. A stable sort places higher scores earlier. The interpreter still executes every program on every example, checks edited fields at absolute tolerance 10⁻⁶ and requires exact preservation of unrelated properties. The application reconstructs the original symbolic result order and retains all distinct survivors. Active Learning gives each survivor equal weight. A model score cannot approve a rule, select an answer, change geometry or override a failed execution.

## Dataset and leakage controls

The [task generator](backend/app/intelligence/ml/tasks.py) uses separate random streams for the intended DSL tree, demonstrations and probes, keyed by seed 4050 and task index. It samples legal buildings from the existing schema, across categories, colours, dimensions, positions and angles. It resamples invalid target executions and unchanged demonstrations. It uses one to three edits per task and four distinct unseen inputs from the valid domain of the intended program. Each output comes from the deterministic interpreter.

A 100-task pilot yielded 13,484 candidate rows including 136 agreements. Six tasks lacked an agreeing candidate. The [dataset writer](backend/app/intelligence/ml/dataset.py) reused the pilot shard for the 10,000-task run. Each of ten families contributes 1,000 tasks. Families cover increases and decreases including rotations, multiplication, division, fixed assignments, dimension-dependent movement, percentage scaling, cross-property assignment, two-property arithmetic and scale followed by an offset. Each task receives the real bounded candidate pool. The intended program is never inserted to improve coverage.

| Split | Tasks | Candidate rows | Tasks without an agreeing candidate |
| --- | ---: | ---: | ---: |
| Training | 7,000 | 992,701 | 116 |
| Validation | 1,000 | 142,366 | 14 |
| Regular test | 1,000 | 141,217 | 15 |
| Held-out affine intentions | 1,000 | 118,954 | 331 |
| Total | 10,000 | 1,395,238 | 476 |

Each block of 100 consecutive task IDs uses 70 training, 10 validation, 10 regular test and 10 affine tasks. All candidates of a task stay together. Numeric before/after fingerprints ignore example order and object IDs. All 10,000 groups are distinct. A separate audit found 60,000 distinct numerical inputs including probes. The regular split shares rule families and parameter choices with training. The stricter split reserves the nested scale-and-offset **intention**. The enumerator can still generate that structure among training alternatives.

Each compressed NPZ shard contains feature rows `X`, label codes `y`, task offsets `edges`, split names, generator signature and audit records with programs, snapshots and probes. The manifest records the source digest, seed, feature schema and label order. Loaders reject incompatible sources, schemas or shard signatures. Audit records stay separate from the matrix. No Harbor District edits or user history enter training.

### Label construction

The interpreter compares full building outputs. A failed execution on any demonstration takes precedence. Probe checks use the existing numeric tolerance and exact identity and appearance fields.

| Label | Rows | Observed behavior |
| --- | ---: | --- |
| Agreement | 12,988 | Matches every demonstration and all four probes |
| Spurious | 91,637 | Matches the demonstrations but fails or disagrees on a probe |
| Incorrect | 382,442 | Executes on the demonstrations but mismatches at least one |
| Invalid | 908,171 | Execution fails on a demonstration |

Multiple trees can earn agreement. Four probes establish empirical agreement within the sampled domain. They cannot prove universal equivalence or identify a person's intentions.

## Features and fitting

[All 61 feature definitions](backend/app/intelligence/ml/FEATURES.md) use schema `paradox.features.v1`. Both training and inference call [the same extractor](backend/app/intelligence/ml/features.py). There are 21 structural features, 21 evidence statistics and 19 relationships between syntax and observations. Examples include depth, operator counts, property reads, difference and ratio consistency, and associations between source values and observed changes. The branch count is zero under the current grammar. Extraction excludes labels, intended programs, probe outcomes, identifiers, task families, split membership, verification results and completed program execution.

The [training command](backend/app/intelligence/ml/train.py) targets agreement versus the other three classes. It keeps every training agreement and samples up to eight rows per negative class per task with a deterministic seed. The resulting **149,943** fit rows include 9,558 agreements, 29,810 spurious, 54,703 incorrect and 55,872 invalid candidates. Validation and test use the complete pools. Only Logistic Regression standardizes inputs, using training rows alone. Local versions were Python 3.14.3, NumPy 2.5.5 and scikit-learn 1.10.0.

| Estimator | Configuration | Fit and export |
| --- | --- | ---: |
| Logistic Regression | L2 regularization, alpha 2 (equivalent to C 0.5), max 400 iterations | 1.510 s |
| Random Forest | 24 trees, depth ≤ 9, minimum 4 samples per leaf, one worker | 2.487 s |
| Gradient Boosting | 48 trees, depth ≤ 3, learning rate 0.13, minimum 6 samples per leaf | 24.465 s |

## Validation and selection

Each row describes the first observed agreement in each of 1,000 validation tasks. A miss contributes zero to mean reciprocal rank (MRR). Top-k and recovery report the fraction with an agreement within k evaluations. Rank time is the median per task for feature extraction, serving scores and sorting. The symbolic reference uses the existing generation order and has no fitted scoring stage.

| Method | Top 1 | Top 5 | MRR | Recovery at 10 | Rank ms | JSON bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Symbolic | 0.166 | 0.301 | 0.268056 | 0.833 | — | — |
| Logistic Regression | 0.938 | 0.986 | 0.958750 | 0.986 | 1.1227 | 3,195 |
| **Random Forest** | **0.954** | **0.986** | **0.967750** | **0.986** | **1.9278** | **131,878** |
| Gradient Boosting | 0.954 | 0.986 | 0.967667 | 0.986 | 1.9604 | 22,024 |

Selection used validation only. Models had to fit within 2 MiB and 25 ms median ranking time. Utility was MRR + 0.25 × recovery at ten. For models within 0.003 of the best utility, lower measured latency won, with size as the next tie break. The forest narrowly led Gradient Boosting and ranked slightly faster in this run. Logistic Regression was faster and smaller but outside the quality margin. Timings and a close tie break can vary on another run. No test results were used to select the artifact.

On rescoring, the forest placed the first agreeing candidate at ranks 1, 2, 3 and 4 on 954, 19, 12 and 1 tasks respectively. The remaining 14 lacked an agreement. The three largest normalized impurity importances were `pair_mean` (0.09953), `equals_response` (0.09193) and `literal_factor` (0.07915). These describe aggregate split contributions. They do not quantify an individual prediction's reliability.

## Serving and reproducibility

[Serving](backend/app/intelligence/ml/ranker.py) reads numeric weights or forward-only trees from validated JSON. It checks the schema and exact feature order, model shape, finite numbers and tree references. The largest absolute validation score differences from scikit-learn were 1.14 × 10⁻¹³ for Logistic Regression, 5.56 × 10⁻¹⁶ for Random Forest and 1.78 × 10⁻¹⁵ for Gradient Boosting, rounded upward. The model file SHA-256 is `4feaae9e7646b1f19e92daf3143f1a03dc12eff17c318e24505f9f8df2ad26df`. Serving needs no training libraries or pickle files.

The default prioritizes useful candidates early. The [held-out report](BENCHMARK_REPORT_PHASE_5.md) shows the extra time this costs with full verification. `PARADOX_RANKING=symbolic` makes the deterministic baseline the default. An explicit request can choose either mode. Missing or incompatible JSON, failed feature extraction, nonfinite scores or an invalid permutation restore deterministic traversal. The response gives the effective mode and reason.

### Windows reproduction

Use PowerShell from the PARADOX folder after `.\setup.cmd` has installed the application dependencies. These optional commands use separate paths to preserve the shipped artifacts. To reuse the saved data, extract the dataset archive into PARADOX, set `$data = 'data\ml5'` and skip both dataset commands. No retraining is required for [benchmarking the shipped model](BENCHMARK_REPORT_PHASE_5.md#reproduce-the-comparison).

```powershell
Set-Location backend
$py = '.\.venv\Scripts\python.exe'
uv pip install --python $py -r requirements-ml.txt
$data = 'data\reproduction'
& $py -m app.intelligence.ml.dataset --out $data --tasks 100 --seed 4050 --workers 1
& $py -m app.intelligence.ml.dataset --out $data --tasks 10000 --seed 4050 --workers 5
& $py -m app.intelligence.ml.train --data $data --output data\check\ranker.json --report data\check\validation.json
$env:PARADOX_MODEL = (Resolve-Path data\check\ranker.json).Path
& $py -m app.intelligence.ml.benchmark --data $data --output data\check\benchmark.json
Remove-Item Env:PARADOX_MODEL
Set-Location ..
```

Run the commands in a fresh terminal. The generator resumes matching 100-task shards. Training logs timing metadata, so the exported file digest can change even when fitted scores match. The saved validation report and frozen artifact identify the benchmarked run.

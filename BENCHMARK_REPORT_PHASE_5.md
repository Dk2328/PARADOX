# Phase 5 held-out search benchmark

**Random Forest brought agreeing rules forward but increased elapsed time.** On 1,000 regular tasks the median number of candidate evaluations fell from 8 to 1, an 87.5% reduction. Median time to reach that rule increased 88.54%. Completing verification for Active Learning took 20.12% longer. The ranking objective was met. This build makes no claim of a wall-clock speedup.

[Aggregate measurements](docs/ml-benchmark.json) · [2,000 individual records](docs/ml-benchmark.jsonl) · [Benchmark code](backend/app/intelligence/ml/benchmark.py) · [Model selection](ML_MODEL_REPORT.md)

## Experiment

The saved run used seed 4050, the frozen 131,878-byte Random Forest and two disjoint 1,000-task sets. Each regular task uses one of nine transformation families seen in training. The stricter set holds out intended expressions of the form scale × input ± offset. Affine trees can still appear among generated alternatives in training. Each task supplies one to three demonstrations and four hidden valid-domain probes.

All three methods ran the real synthesis engine with the same inputs, candidate IDs, 384-program cap, 6,144-example-check limit, interpreter and numerical tolerance. The budget for early recovery was the first ten candidates of each complete run. The engine always completed verification. The benchmark asserted equal pools, equal survivor IDs and equal first agreement in the final displayed list. It randomized the method execution sequence per task using a separate seeded shuffle.

- **Symbolic** follows the original deterministic enumeration order. The Phase 3 presentation score uses interpreter results and becomes available only after checking candidates. Its retrospective ranking is reported separately below.
- **Random** applies a deterministic permutation seeded by task index and seed.
- **ML** computes the shared features, scores the frozen forest and sorts stably before checking every program. The model selected on validation stayed fixed for both test sets.

The resume audit recomputed the summaries from the saved rows and checked the model digest against the shipped JSON. It also reconstructed the first agreement and first demonstration match in all 6,000 task-method pairs using stored features, labels, tree weights and seeded permutations. These agreed with the saved records. The tables retain the measured timings of the original completed experiment.

### How to read the results

A **hit** requires agreement with every demonstration and all four additional probe outputs. This checks observed behavior on sampled inputs. An interactive search has access only to the demonstrations. Its first verified candidate may fail on probes. The benchmark uses the hidden labels only to evaluate the order after a run.

- **Top 1**, **Top 5** and **Recovered at 10** count tasks with any hit in the first 1, 5 or 10 positions. Unresolved at ten includes tasks that have no hit anywhere.
- **MRR** is the mean of 1 divided by the first hit's one-based rank, with zero for each miss. It measures position. It is neither classification accuracy nor a confidence score.
- **Evaluations** count whole candidate programs through and including the first hit. Mean and median counts and hit times condition on tasks where any hit exists. All methods have the same hit-eligible tasks. Other metrics include every task.
- **First match generalized** counts tasks whose first demonstration-consistent program also passed all four probes. This differs from finding any agreeing candidate within a prefix.
- Timings use the engine's monotonic clock. **Rank** includes feature extraction, inference and sorting for ML. **To hit** includes validation, generating the complete bounded pool, ordering and checking programs up through the hit. **Full** includes these costs, all remaining checks, result ordering and trace collection. Timings exclude offline label generation, training, transport and rendering. Each task-method pair ran once. Absolute times depend on load and hardware.

## Regular held-out set

| Method | Top 1 | Top 5 | MRR | Recovered at 10 | Unresolved at 10 | First match generalized |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Symbolic | 167 | 310 | 0.270896 | 841 | 159 | 669 |
| Random | 7 | 44 | 0.047058 | 90 | 910 | 431 |
| **ML** | **962** | **985** | **0.972833** | **985** | **15** | **962** |

| Method | Mean evaluations | Median evaluations | Median rank ms | Median to hit ms | Median full ms | Mean full ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Symbolic | 12.881 | 8 | 0.0018 | 1.8321 | 12.1234 | 14.5660 |
| Random | 62.366 | 58 | 0.0201 | 5.8211 | 12.4882 | 14.7831 |
| ML | 1.027 | 1 | 2.2455 | 3.4542 | 14.5631 | 17.4567 |

ML improved ten-candidate recovery by **14.4 percentage points** (84.1% to 98.5%, a 17.12% relative increase). Mean evaluations fell 92.02%. Median evaluations beat the proposed 30% reduction target. The roughly 2.25 ms ranking overhead outweighed the time saved on early checks.

Each method evaluated **141,217 programs** in full. There were 985 tasks with a hit and 15 without one. A single task had no demonstration-consistent candidate. Another 742 had multiple survivors. The original symbolic presentation order, available only after full verification, achieved 754 top-one hits, 985 top-five hits and MRR 0.851.

## Held-out affine intentions

| Method | Top 1 | Top 5 | MRR | Recovered at 10 | Unresolved at 10 | First match generalized |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Symbolic | 0 | 0 | 0.060827 | 1 | 999 | 669 |
| Random | 3 | 21 | 0.025658 | 41 | 959 | 389 |
| ML | 392 | 649 | 0.511174 | 654 | 346 | 664 |

| Method | Mean evaluations | Median evaluations | Median rank ms | Median to hit ms | Median full ms | Mean full ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Symbolic | 10.999 | 11 | 0.0017 | 2.2390 | 11.5894 | 11.6566 |
| Random | 61.229 | 61 | 0.0197 | 7.0487 | 11.5113 | 11.6864 |
| ML | 2.069 | 1 | 2.2430 | 3.5998 | 13.8458 | 14.1383 |

Median evaluations fell **90.91%** for ML versus symbolic. Median time to a hit rose **60.78%** and median full time rose **19.47%**. First-match generalization fell from 669 to 664 tasks, a **0.5 percentage point regression**. A program matching the visible examples can precede a better-generalizing alternative.

All three methods evaluated **118,954 programs** each. Of 1,000 tasks, 669 had a hit and 331 had no agreeing program in the bounded pool. All had at least one demonstration match and 661 had multiple matches. The post-verification symbolic list placed an agreeing candidate first in 669 tasks, giving MRR 0.669. This final ordering outperformed ML's pre-execution order here and remains the one presented to the user.

## Decision and limits

The model stays the default for prioritization because it improved validation utility and early recovery. **Symbolic** is the lower-latency option for complete searches on this machine. Both modes verify 260,171 programs across the two sets, with identical survivor sets and no reduction in total evaluations. The full pass protects ambiguity and the information-gain questions. No ranking method can recover a rule left out of the generated pool. These synthetic results do not establish performance on a population of human users.

## Reproduce the comparison

Extract the dataset ZIP into the PARADOX folder so `backend/data/ml5/manifest.json` exists. Use the [model report](ML_MODEL_REPORT.md#windows-reproduction) for optional regeneration. After application setup, start a fresh PowerShell terminal in PARADOX. This command uses the bundled ranker and a separate report directory.

```powershell
Set-Location backend
$py = '.\.venv\Scripts\python.exe'
uv pip install --python $py -r requirements-ml.txt
& $py -m app.intelligence.ml.benchmark --data data\ml5 --output data\check\benchmark.json
```

The paired JSON summary and JSONL records are written side by side. Compare task counts, positions, survivor counts and digest across runs. Timing samples will vary. The application and benchmark do not need access to the live scene database for this experiment.

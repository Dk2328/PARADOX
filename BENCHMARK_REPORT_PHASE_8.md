# Phase 8 · Paired repair benchmark

Run `python benchmark_repair.py --details` from backend. The [recorded trials](docs/repair-benchmark.json) use seed 8047 plus task index, ten manual and ten generated cases, at most 12 distinct candidate evaluations and six additional probes per candidate, 6,000 ms per task and at most 700 ms solver time. The three methods share policies, inputs, evidence and replay checks. Random shuffles enumerated edits. Bounded follows generator order. Guided prioritizes dependencies and failed probes, adding local Z3 proposals within the same evaluation cap. It can therefore test different edits. Search times include generation and exclude the independent post-run audit.

| Method | Solved | Evaluations | First ms mean / median | Search ms mean / median | Mean cost solved / shared | Independent replay | Counterexamples |
|---|---:|---:|---:|---:|---:|---:|---:|
| Random | 16/20 | 160 | 3.66 / 2.58 | 9.29 / 6.21 | 1.682 / 1.682 | 74/74 | 9 |
| Bounded | 17/20 | 160 | 2.91 / 2.33 | 9.15 / 6.69 | 1.706 / 1.666 | 74/74 | 9 |
| Guided | 17/20 | 163 | 33.84 / 24.42 | 42.22 / 28.44 | 1.706 / 1.666 | 77/77 | 10 |

First times condition on success. The shared set contains 16 tasks. All methods solved all ten generated tasks. All missed Locked placement and size, District and clearance, and Protected expansion. Random also left Original and final widths inconclusive. Four searches per method were truncated, including searches with winners. No guided solver timeout occurred. Three guided winners came from Z3. Guided incurred higher latency with no improvement over enumeration on success rate or shared mean cost.

Of 39 attempted evidence checks per method, mismatches numbered 32, 30 and 30 respectively. Accepted candidates preserved every applicable manual snapshot (2/2, 4/4, 4/4) and clarification (5/5 each). These figures cover a small finite suite. Timing depends on host load. Common translations of pairs test position variation at fixed relative spacing.

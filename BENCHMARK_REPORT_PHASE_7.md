# Phase 7 · Counterexample search benchmark

Measured on 18 December 2026 with Python 3.14.3 and Z3 5.5.0 on Windows 11. The [recorded JSON](docs/paradox-benchmark.json) contains all 60 trials and the aggregate tables. The [benchmark](backend/benchmark_paradox.py) runs in memory without reading the project database or trained model.

## Results

There were 20 tasks, including 15 known failures and 5 safe controls. Two failing tasks required symbolic fallback. The comparison below isolates the 18 tasks supported by all three methods.

| Method | Failures discovered | Discovery rate | Verified | Unresolved | Concrete inputs / valid | Replay passed | Median ms | Total ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Seeded random | 6/13 | 46.15% | 0 | 12 | 316 / 295 | 6/6 | 1.2239 | 20.0312 |
| Boundary-guided | 10/13 | 76.92% | 0 | 8 | 208 / 192 | 10/10 | 0.2609 | 15.0891 |
| Native Z3 | 13/13 | 100% | 5 | 0 | 13 / 13 | 13/13 | 7.2351 | 134.1361 |

The following numbers include all 20 requests per strategy. The last row combines 13 native symbolic discoveries with **two boundary-guided discoveries**. The rotated footprint and the 1.1 scale factor were outside the supported translation.

| Requested method | Failures discovered | Discovery rate | Verified | Unresolved | Concrete inputs / valid | Replay passed | Median ms | Total ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Seeded random | 7/15 | 46.67% | 0 | 13 | 341 / 320 | 7/7 | 1.2239 | 21.4355 |
| Boundary-guided | 12/15 | 80.00% | 0 | 8 | 212 / 196 | 12/12 | 0.2291 | 15.4196 |
| Z3 with fallback | 15/15 | 100% | 5 | 0 | 17 / 17 | 15/15 | 7.1204 | 143.6256 |

- Solver timeouts were 0/18 native and 0/20 requested (0%). Two of 20 requests used fallback (10%). Numerical methods made no solver calls. No method hit the wall-time budget in this run.
- The independent follow-up replay reproduced 34/34 confirmed traces across the three arms. No candidate contradicted the concrete oracle.
- The numerical searches completed with 13 and 8 `not_found` reports. These count as unresolved, including the five controls. Only Z3 verified the controls, under the [declared semantics](PARADOX_ENGINE_SPEC.md#formal-semantics-and-limitations).
- Both samplers missed the three failures called *invalid tail*, *interior category* and *interior conjunction*. Random search also missed *single width endpoint*, *depth floor*, *district edge*, *decimal scale* and *rotation bound*. The seed and task order matter.

## Method

From `backend`, run the following command in the prepared environment.

```powershell
.\.venv\Scripts\python.exe benchmark_paradox.py --details
```

1. Construct small, fixed integer domains for order, arithmetic, scope, conditional, geometry and preservation cases. The independent oracle enumerates inputs using the deterministic interpreter until it finds a valid witness or exhausts the domain. The oracle shares the application's evaluator. Separate geometry and arithmetic tests check the evaluator itself.
2. Give each method an independent copy of the same plan, requirements, category set, templates and bounds per task. Use seed 4050 plus the zero-based task index, at most 24 concrete proposals, a 3,000 ms wall-time limit and 1,000 ms solver limit. Each method stops at its first confirmed failure. Boundary-guided sampling mixes threshold cases with a seeded random draw every fourth proposal.
3. Time the search with the performance counter. Include Z3 translation, model extraction, numerical generation, execution and built-in replay as applicable. Exclude oracle work, the additional independent replay, HTTP, storage and rendering. Compare confirmed results with the oracle and replay the complete returned trace.
4. Divide confirmed discoveries by the number of known failing tasks. The median includes both failing tasks and safe controls. Concrete inputs include rejected executions. Internal solver operations and repeated validation passes are excluded from that count.

This is one timed pass on a small constructed suite. Symbolic solving reached more cases and had a higher median latency here. A proof may need zero concrete proposals, so proposal counts alone cannot compare computational cost. Larger scenes, continuous geometry, other seeds and arbitrary learned programs may behave differently.

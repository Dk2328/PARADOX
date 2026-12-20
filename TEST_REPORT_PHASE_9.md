# Phase 9 · Scope and replay

Five focused tests passed in 2.55 s. The separate learned workflow passed in 1.52 s. All six also ran in the [complete suite](FINAL_TEST_REPORT.md). Run `python -m pytest -q tests/test_verification.py tests/test_flagship.py` from backend.

| Case | Observed |
|---|---|
| Movement | The original order produced SAT with a replayed shortfall equal to starting width. The generated reorder gave UNSAT at width 6…30. Width 31 exposed a real assignment failure. |
| Spacing | The movement-only repair preserved expanded dimensions and passed on the 0/30 m centers. Shifting the second domain to 28…30 exposed a spacing failure. Rotated symbolic geometry was unsupported. Numerical execution found a violation. |
| Conditional sequence | A final 30 m result passed the cap. The 100 m intermediate outcome failed the every-step version. Function and constraint version changes marked older certificates stale. |
| Negative coverage | Invalid inputs were rejected. A non-dyadic factor was unsupported. Injected timeout returned inconclusive. An unexercised category could not pass. A protected manual edit failed before the solver ran. |
| Learned workflow | The engine composed learned movement and expansion, rejected locked repairs, verified the generated reorder, replayed three manual edits and one clarification, and restored the saved certificate after restarting the app. |

Chrome also exported and parsed the certificate, compared it to the server response and showed the returned status on the selected alternative. For all 12 benchmark scenarios and both verification modes see [benchmark F](FINAL_BENCHMARK_REPORT.md). The [scope specification](VERIFICATION_ENGINE_SPEC.md) defines the formal claim.

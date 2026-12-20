# PARADOX · Executable rule discovery and repair in a 3D editor

**Python, FastAPI, SQLite, Z3, scikit-learn, TypeScript, React and Three.js**

- Built a symbolic program synthesizer, typed DSL and deterministic interpreter to learn building transformations from human edits. Information-gain selection used 49 answers versus 74 with random questions across 30 paired synthetic tasks, with 17 exact recoveries for each method.
- Integrated a Random Forest ranker with symbolic search. Across 1,000 regular held-out tasks, 962 first-ranked programs matched the demonstrations and hidden probes, versus 167 in generation order. Median full-search latency increased from 12.12 to 14.56 ms.
- Connected versioned function composition, Z3 counterexample search, automated repair and domain-scoped verification to an interactive 76-building city. Guided repair and deterministic enumeration each solved 17 of 20 benchmark cases, with interpreter replay and explicit approval before city updates.

[Clarification experiment](TEST_REPORT_PHASE_4.md) · [Held-out ranking](BENCHMARK_REPORT_PHASE_5.md) · [Repair evidence](BENCHMARK_REPORT_PHASE_8.md) · [Verification scope](VERIFICATION_ENGINE_SPEC.md)

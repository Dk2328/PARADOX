# PARADOX

**Teach it. Break it. Let intelligence rebuild it.**

PARADOX is an AI reasoning platform that learns executable programs from examples, finds inputs that break them and searches for repairs. In Harbor District, a 76-building experiment in Three.js, a change in a building’s position becomes evidence for a rule. You can inspect the competing programs, answer a question that distinguishes them and follow a failing input through to a solver-checked repair. The same interpreter runs the demonstrations, counterexamples and final preview.

![Harbor District, the interactive 3D environment for teaching and testing programs](docs/release-harbor.png)

**[Start the demo](https://dk2328.github.io/PARADOX/)** · [Open Harbor District](https://paradox-harbor-demo.onrender.com/) · [Watch the premium showcase (5:22)](https://dk2328.github.io/PARADOX/#film) · [Release v1.0.3](https://github.com/Dk2328/PARADOX/releases/tag/v1.0.3) · [Run locally](#installation-and-startup)

**First visit** · [Try reversing two instructions](https://dk2328.github.io/PARADOX/#showcase) and compare the distance moved with the final width. The preview and film work even when the free server is full or asleep. For live analysis, open Harbor District on a desktop with WebGL 2 and choose **Guided demo → Quick experience**. Use sample data only. **End session** frees your temporary editor for another visitor.

## When two correct rules fail together

A user teaches two operations. Move a building right by its width. Double its width. The combined program must move the building by its **final** width. Which operation comes first?

Take a building at X = 0 with width 6 m. Moving first reads the old width. Moving second reads the new one.

| Execution order | Final width | Actual displacement | Required displacement | Shortfall |
|---|---:|---:|---:|---:|
| Move → double | 12 m | 6 m | 12 m | **6 m** |
| Double → move | 12 m | 12 m | 12 m | **0 m** |

The two operations work in isolation. Their interaction creates a dependency that neither set of teaching examples captures.

## How PARADOX approaches the problem

A bounded search generates programs in a typed domain-specific language (DSL). A learned model orders the candidates. The interpreter tests each one. If several programs explain the edits, information gain helps choose a useful follow-up question. After composition, Z3 searches for an input that violates the user’s requirement. A repair must survive concrete replay and preserve the original evidence before the user can inspect and approve it.

## Flagship experiment

| Step | Interaction | Observed outcome |
|---|---|---|
| **01 · Teach** | Move two buildings of widths 18 m and 22 m. | X changes from 16 to 34 and from −16 to 6. |
| **02 · Learn** | Run discovery in Intelligence Studio. | 230 programs evaluated, 11 consistent. Select `MOVE(width, 0)`. |
| **03 · Clarify** | Teach width 24 → 48. Choose 22 → 44 and 8 → 16 in the hypothetical comparisons. | The surviving rule doubles width. |
| **04 · Compose** | Move first and double second. Require displacement to equal final width. | The move reads a value that the next step changes. |
| **05 · Break** | Search for failure in Paradox Chamber. | Z3 returns the 6 m input above. The interpreter reproduces the shortfall. |
| **06 · Repair** | Compare candidate edits in Repair Multiverse. | Two of three pass. The reorder passes eight additional probes. |
| **07 · Verify** | Check the selected order in Verification Laboratory. | No violation or execution error exists in the declared integer domain. Three edits and two answers replay successfully. |
| **08 · Preview** | Try the repair on a different building. | Width 25 → 50 m, X 16 → 66 m. Cancel leaves the original city intact. |

**Try the built-in example** · Choose **Guided demo → 05 · Break an execution order → Run Analysis**. The preset uses a 20 m input, so the expected movement is 40 m. Select **Generate Repairs → Find repairs**, choose the reorder and run **Verify repair → Run formal verification**. To teach both functions yourself, follow the [illustrated walkthrough](PARADOX_USER_MANUAL.md#the-flagship-demonstration).

## Technical capabilities

| Workspace | Engineering question | Implementation |
|---|---|---|
| Rule Laboratory | What does each expression or condition do? | [Typed trees, validation and sequential execution](backend/app/dsl/) |
| Intelligence Studio | Which rules explain the observations? | [Symbolic search, ranking and evidence replay](backend/app/intelligence/) |
| Hypothesis Chamber | Which example separates the remaining predictions? | [Entropy reduction over grouped outcomes](backend/app/intelligence/questions.py) |
| Composition Studio | Which values can one function change before another reads them? | [Versioned functions and dependency analysis](FUNCTION_COMPOSITION_SPEC.md) |
| Paradox Chamber | Can any permitted input expose a failure? | [Random, boundary-guided and SMT search](PARADOX_ENGINE_SPEC.md) |
| Repair Multiverse | Which edits restore the requirement and preserve teaching evidence? | [Bounded repair generation and cost ranking](REPAIR_ENGINE_SPEC.md) |
| Verification Laboratory | Exactly what was checked? | [Scoped verification, counterexamples and certificates](VERIFICATION_ENGINE_SPEC.md) |

## System architecture

![PARADOX architecture showing the 3D client, FastAPI services, reasoning engines and persistent state](docs/system-architecture.png)

The browser owns transient previews and renders the comparison views. FastAPI validates inputs and coordinates the reasoning services. SQLite stores revisions, demonstrations, function versions and analysis records. Applying a preview rechecks the inputs and commits the change atomically. [Architecture and data flow](ARCHITECTURE.md)

## Machine learning pipeline

**Offline training.** A synthetic generator produced 10,000 tasks and 1,395,238 candidate records. Each task and all its candidates stayed in one split. The split reserved 7,000 tasks for training, 1,000 for validation and two sets of 1,000 for testing. The [61 features](backend/app/intelligence/ml/FEATURES.md) describe syntax, demonstration statistics and their relationships. Hidden probes provide evaluation labels and are excluded from the input features.

**Model selection.** Logistic Regression, Random Forest and Gradient Boosting were compared on validation. The 24-tree Random Forest achieved a mean reciprocal rank (MRR) of **0.96775**, narrowly ahead of boosting at 0.967667. MRR rewards placing the first agreeing program early and assigns zero when none agrees. [Training and validation evidence](ML_MODEL_REPORT.md)

**Runtime.** The [bundled JSON model](backend/app/intelligence/ml/ranker.json) changes evaluation order. The interpreter still checks the complete candidate set within budget, preserving alternatives for clarification. Inference needs no hosted AI service or training environment. Symbolic ordering is available if the model cannot load.

## Symbolic reasoning, repair and verification

1. **Translate the requirement.** Pin function versions, target roles, input ranges and the property to check. In the walkthrough, the final displacement must equal final width.
2. **Find and replay a witness.** Search for a violation. Re-execute the input through the deterministic interpreter and inspect the measured difference.
3. **Compare repairs.** Generate permitted edits, reject candidates that fail protected evidence and rank remaining changes by explicit costs. The user chooses a candidate.
4. **State the guarantee.** For supported arithmetic, ask whether any allowed input violates the requirement or causes an execution error. An unsatisfiable query establishes the property within that domain. A numerical pass only describes the sampled inputs.

> **Why bounds matter**
>
> The walkthrough used integer widths 6–30 m, heights 10–90 m, depths 8–34 m, X from −60 to 60, Z from −50 to 50, zero rotation and all three categories. Extending width to 31 m lets doubling produce 62 m, above the editor’s 60 m limit. The original certificate cannot cover that enlarged range.

## Inside the application

| Discover executable hypotheses | Clarify a prediction |
|---|---|
| [![Ranked candidate programs in Intelligence Studio](docs/walkthrough/03-discover.png)](docs/walkthrough/03-discover.png) | [![Hypothetical outcomes in the active learning session](docs/walkthrough/06-question1.png)](docs/walkthrough/06-question1.png) |
| **Inspect a failing input** | **Read the verification result** |
| [![Measured displacement and failure report](docs/walkthrough/11-failure.png)](docs/walkthrough/11-failure.png) | [![Solver verdict and declared verification domain](docs/walkthrough/15-certificate.png)](docs/walkthrough/15-certificate.png) |

![Comparison of original, failing and repaired states with interpreter measurements](docs/release-realities.png)

## Measured results

These experiments use synthetic tasks and controlled fixtures. Each row has its own success criterion.

| Experiment | Result | Interpretation |
|---|---|---|
| [Program synthesis](FINAL_BENCHMARK_REPORT.md) | 754/1,000 regular tasks passed all four probes with the simplest consistent rule, versus 222 with last-delta replay. | A program can generalize beyond the last edit. |
| [Question selection](TEST_REPORT_PHASE_4.md) | Information gain used 49 questions versus 74 random questions across 30 paired tasks. | Both recovered 17 exact rules and left 13 unresolved. |
| [Program ranking](BENCHMARK_REPORT_PHASE_5.md) | On regular tasks, the first candidate agreed on 962/1,000 with the forest versus 167/1,000 in enumeration order. | Forest agreement fell to 392/1,000 on unfamiliar scale-and-offset intentions. |
| [Counterexample search](BENCHMARK_REPORT_PHASE_7.md) | Z3 with numerical fallback found 15/15 known failures, boundary search 12/15 and random search 7/15. | Thirteen failures used native Z3 support. Every witness replayed. |
| [Repair](BENCHMARK_REPORT_PHASE_8.md) | Guided search and enumeration each solved 17/20. Random mutation solved 16/20. | Guided median total time was 28.441 ms versus 6.691 ms for enumeration. |
| [Formal verification](FINAL_BENCHMARK_REPORT.md) | 12 cases produced 4 verified results, 5 replayed failures, 2 unsupported cases and 1 inconclusive result. | A missing counterexample alone cannot establish safety. |

**Better order had a cost.** Top-1 agreement requires matching every demonstration and four hidden probes. On regular tasks the median complete search took **14.563 ms** with the forest and **12.123 ms** in symbolic order. The model brought useful programs forward while increasing elapsed time. The [full report](FINAL_BENCHMARK_REPORT.md) includes methodology, per-task records and rendering measurements.

## Technology stack

| Layer | Tools |
|---|---|
| Interface and rendering | TypeScript, React, Zustand, Three.js, React Three Fiber, Drei, Vite |
| Execution and persistence | Python, FastAPI, Pydantic, SQLite |
| Learning and reasoning | scikit-learn for offline training, local JSON inference, custom DSL interpreter, Z3 |
| Delivery | Windows launchers, optional Docker service with temporary visitor sessions |

## Installation and startup

Use Windows PowerShell, [uv](https://docs.astral.sh/uv/), Node.js 22.12+ with npm, and a hardware-accelerated WebGL 2 browser. Extract the source ZIP or clone the repository. From the directory containing `setup.cmd` run the two commands below.

```powershell
.\setup.cmd
.\start.cmd
```

First-time setup downloads the Python 3.14 environment and dependencies, installs the locked frontend packages and builds the editor. On subsequent launches use `.\start.cmd`. Open [the local editor](http://127.0.0.1:8000/) or [API documentation](http://127.0.0.1:8000/docs). Stop with Ctrl+C.

<details>
<summary>Rehearse with a separate SQLite database</summary>

In another PowerShell window at the project root, run these commands after setup. Save the printed path if you want to reopen the rehearsal later.

```powershell
Set-Location backend
$env:PARADOX_DB = "$PWD\data\demo-$([guid]::NewGuid()).sqlite3"
Write-Output $env:PARADOX_DB
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

Open [the separate rehearsal](http://127.0.0.1:8010/). Each new invocation of the unique-path line starts a fresh project. The persistent desktop editor should stay on loopback. For temporary public sessions follow the [deployment guide](DEPLOYMENT_GUIDE.md).

</details>

<details>
<summary>Manual installation and live development</summary>

Use an installed Python 3.14 and pip as an alternative to the setup launcher.

```powershell
Set-Location backend
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Set-Location ..\frontend
npm.cmd ci
npm.cmd run build
Set-Location ..
.\start.cmd
```

For live edits, stop the process on port 8000. Open two PowerShell windows at the repository root.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

```powershell
Set-Location frontend
npm.cmd run dev
```

Open [Vite](http://127.0.0.1:5173/). The dev server proxies `/api` to port 8000. On Linux and macOS, create the environment with `python3 -m venv .venv` and use `.venv/bin/python` in place of the Windows executable.

</details>

## User documentation

- **Learn by doing** · [Illustrated manual](PARADOX_USER_MANUAL.md) · [Quick guide](USER_GUIDE.md) · [Demo script](DEMO_SCRIPT.md)
- **Study the implementation** · [Technical explanation](PARADOX_TECHNICAL_EXPLANATION.md) · [AI algorithms](AI_ENGINE_DOCUMENTATION.md) · [Project report](PARADOX_PROJECT_REPORT.md)
- **Audit the release** · [Project audit](FINAL_PROJECT_AUDIT.md) · [Test results](FINAL_TEST_REPORT.md) · [Release notes](RELEASE_NOTES.md)

## Testing and reproducibility

The [v1.0.0 acceptance record](FINAL_TEST_REPORT.md) reports **259 backend tests** and **19 frontend tests** passing, with zero failures and zero skips. TypeScript and the production build passed. A separate, earlier Chrome run passed **37 workflow checkpoints**.

Run from the root after setup. Install the offline requirements for complete numerical and training test coverage. The browser runner uses desktop Chrome, its own profile and a temporary database.

```powershell
Set-Location backend
uv pip install --python .\.venv\Scripts\python.exe -r requirements-ml.txt
.\.venv\Scripts\python.exe -m pytest -q
Set-Location ..\frontend
npm.cmd test
npm.cmd run build
npm.cmd run test:browser
```

The [benchmark protocol](FINAL_BENCHMARK_REPORT.md) describes the seven experiments and reproduction commands. The repository includes the fitted ranker and recorded results. The offline training shards are excluded. Use the [model report](ML_MODEL_REPORT.md) to reproduce training separately.

## Known limitations

- Search is bounded by grammar, depth and execution budgets. The intended program can be absent from the pool.
- Formal verification supports one or two integer-valued roles, exact supported arithmetic and axis-aligned spatial constraints. Rotated geometry can require numerical checks.
- Harbor District is an experimental environment. The system has no validated zoning or structural engineering model.
- The local editor assumes one active project per database. Temporary hosted sessions expire. Back up persistent projects with the server stopped.
- Recorded rendering measurements used Intel Graphics. Performance on an RTX 4050 remains unmeasured.

## Future research

Investigate rankers that generalize to unfamiliar expression families, benchmark clarification with human participants, extend exact spatial reasoning to rotated footprints and profile the comparison renderer under larger workloads.

## License and Attribution

Copyright © 2026 S Dhilip Kumar.

PARADOX is released under the [MIT License](LICENSE). Third-party software, libraries and assets retain their respective licenses and attribution requirements. See [Third-Party Notices](THIRD_PARTY_NOTICES.md) for details.

The application integrates symbolic artificial intelligence, machine learning, automated reasoning and mathematical verification within a self-contained computational architecture.

All core intelligence operations execute independently without relying on external language model APIs. AI-assisted development tools were utilized during the engineering process.

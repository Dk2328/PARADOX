# PARADOX

**Teach it. Break it. Let intelligence rebuild it.**

PARADOX is a local 3D programming-by-demonstration environment. A building moves by its width. A second operation doubles the width. If movement runs first, the final displacement is only half the intended distance. How can software learn the two operations, expose that interaction and suggest a safe change?

![Harbor District with 76 buildings, the inspector and guided demo](docs/release-harbor.png)

The same typed program travels from a human edit to a replayable counterexample, ranked repairs and a scoped verification certificate. A learned ranker changes the order in which hypotheses are tried. The deterministic interpreter evaluates each one. You can inspect the program, compare alternatives and decide whether to commit the result.

**Start here** · [User guide](USER_GUIDE.md) · [90-second demo](DEMO_SCRIPT.md) · [Architecture](ARCHITECTURE.md) · [Benchmarks](FINAL_BENCHMARK_REPORT.md) · [Test results](FINAL_TEST_REPORT.md) · [Release notes](RELEASE_NOTES.md)

**v1.0.0** · [Illustrated walkthrough](PARADOX_USER_MANUAL.md) · [Project report](PARADOX_PROJECT_REPORT.md) · [Technical guide and 30 questions](PARADOX_TECHNICAL_EXPLANATION.md) · [Phase audit](FINAL_PROJECT_AUDIT.md) · [Deployment](DEPLOYMENT_GUIDE.md)

For the local editor, use Windows with uv, Node.js 22.12+ and a WebGL 2 browser. From this folder run `.\setup.cmd` once, then `.\start.cmd` and open [PARADOX](http://127.0.0.1:8000/). Follow the illustrated walkthrough to use a separate demonstration database. Keep private projects on loopback. For a hosted trial, use only the dedicated temporary-session entry point and follow the deployment checklist.

## See a repair in under a minute

1. Open **Guided demo → Break an execution order**. This loads editable example inputs. Select **Run Analysis** to measure the shortfall.
2. Choose **Generate Repairs → Find repairs**. Inspect the reorder, its expression alternatives and the cost breakdown. Drag the linked camera, expand a pane or use the comparison slider.
3. Select the reorder, choose **Verify repair → Run formal verification** and export the certificate. Change maximum width from 30 to 31 and rerun to see why assignment bounds matter.
4. Restore the original range and rerun before returning to **Preview → Preview in city**. Review the mapped target. **Cancel preview** leaves the scene unchanged. **Apply repair** explicitly commits one undoable group and saves pending edits. The [isolated demo project](USER_GUIDE.md) is useful for rehearsals.

![Real interpreter states with measured displacement and ranked alternatives](docs/release-realities.png)

## From demonstration to verified behavior

Record manual changes → discover DSL programs → clarify ambiguous predictions → save Function DNA → compose functions → define constraints → find a failure → generate repairs → verify a selected program → compare realities → approve a preview.

```mermaid
flowchart LR
    A[React and Three.js] --> B[FastAPI]
    B --> C[Teaching and active learning]
    C --> D[Symbolic enumeration and forest ranking]
    D --> E[Typed DSL and interpreter]
    E --> F[Versioned compositions]
    F --> G[Constraints and counterexamples]
    G --> H[Repair search]
    H --> I[Z3 and numerical verification]
    H --> E
    I --> A
    B --> J[(SQLite)]
```

The TypeScript editor uses React, Zustand, React Three Fiber, Drei and Vite. Python supplies FastAPI, Pydantic, SQLite, the DSL and Z3. Offline scikit-learn training produced the bundled Random Forest. Inference is local. See the [AI algorithms](AI_ENGINE_DOCUMENTATION.md), [repair engine](REPAIR_ENGINE_SPEC.md) and [verification contract](VERIFICATION_ENGINE_SPEC.md).

![Verification Laboratory with declared ranges, program and solver outcome](docs/release-verification.png)

## Measured results

| Experiment | Observed result |
|---|---|
| Synthesis | Simplest consistent program matched all four hidden probes on 754/1,000 regular tasks. A last-delta macro matched 222. |
| Clarification | Information gain used 49 questions across 30 tasks. Random selection used 74. Each recovered 17 exact rules. |
| Ranking | Regular top-1 recovery was 962/1,000 with the forest and 167/1,000 with symbolic ranking. Forest top-1 fell to 392/1,000 on affine tasks. |
| Counterexamples | The Z3 route with explicit fallback found and replayed 15/15. The common supported subset contained 13 tasks. |
| Repair | Random mutations solved 16/20. Enumeration and guided search each solved 17/20. Enumeration was faster. |
| Formal checks | Of 12 cases, 4 verified, 5 produced confirmed counterexamples, 2 were unsupported and 1 was inconclusive. |

[Methods, machine-readable results, timing and reproduction commands](FINAL_BENCHMARK_REPORT.md) include all seven experiments. The [interview guide](INTERVIEW_GUIDE.md) and [résumé description](RESUME_PROJECT_DESCRIPTION.md) explain how to present these results.

## Run on Windows

Run the commands below in PowerShell from the project folder. The prepared workspace already has the dependencies and compiled editor. In that folder, only the last command is necessary.

```powershell
.\setup.cmd
.\start.cmd
```

Open [the editor](http://127.0.0.1:8000) in a WebGL 2 browser with hardware acceleration. Keep the terminal open. Press Ctrl+C in it to stop. The same process serves the built app and [interactive API documentation](http://127.0.0.1:8000/docs). The server binds to loopback only.

For a fresh checkout or the source ZIP, install Node.js 22.12+ with npm and the Python package manager uv. Setup uses uv to create a Python 3.14 environment, installs the pinned backend packages, runs npm ci and builds the editor. It requires internet access the first time. Run setup again after moving the project to a new computer. Rebuild the frontend after changing its source.

### Manual setup and development

Python 3.11+ with venv and pip can replace uv. From the project folder, run the following in PowerShell with a local Python installation.

```powershell
Set-Location backend
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Set-Location ..\frontend
npm ci
npm run build
Set-Location ..
.\start.cmd
```

For live development use two terminals, both initially in this folder. Stop any server using port 8000 first.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

```powershell
Set-Location frontend
npm run dev
```

Open [Vite on port 5173](http://127.0.0.1:5173). Vite forwards `/api` to port 8000. Use this address to see live edits. Port 8000 serves the most recent production build. On macOS or Linux, create the environment with `python3 -m venv .venv`, replace `.venv\Scripts\python.exe` with `.venv/bin/python` and invoke uvicorn directly.

## Try Paradox Chamber

Open **Paradox Chamber** with **P** or the rose shield in the top bar. Narrow windows use icons. Existing installations upgrading from Phase 6 need the new pinned Z3 dependency in `backend/requirements.txt` and a fresh frontend build. The prepared workspace already includes both.

1. Select **Built-in demos → Movement → Run Analysis**. Moving by the starting width of 20 m changes X from 10 to 30. Doubling the width then makes the required displacement 40 m. The report shows a 20 m shortfall at step 2. Use **Play trace**, the step buttons and **Execution** to see which operations read and write width.
2. Close the report, enable **Reverse order** and rerun. The final X is 50 m. Both actual and required displacement are 40 m. For a different input, use **Edit inputs** in the report. Each rerun has a separate ID.
3. Try **Clearance**. Two widths grow from 20 m to 30 m. Edge clearance falls from 10 m to 0 m, violating a 5 m minimum. Set the width factor to 1.75 for overlapping footprints. Toggle **Footprint plan** to see the clipped intersection.
4. Select **Movement** again, then **Search for Failure**. Choose **Z3 symbolic** and set width bounds to 7…15 in **Input domain**. The engine must find its own input. Turn on **Reverse order** and run again to see the scoped verification result. Try the two sampling methods and compare their results and counts.
5. Use **Save report** and optionally **Save as regression** on a confirmed violation. Reopen it in **Analysis history** and use **Replay** to check the original trace. **Export JSON** downloads the complete report. Named reports and the last 24 unnamed runs persist separately from the scene.

### Check the working city

Select **Check Current City → Constraint Laboratory**. Save the default maximum height of 60 m, then choose **Open Paradox Chamber → Run Analysis**. Inspect any affected building using **Observation** and **Focus in city**. **Clear focus** removes the overlay. Edit a requirement to append a version, or disable it using its switch. A requirement can target one building, a group, a category or the entire scene.

Select a saved program, discovery, Function DNA version or composition to simulate its effects. Transformation targets and requirement scopes are independent. Neighbours remain in the analysis. Timing can cover every execution block or only the final state. An IF with a nested sequence forms a single block. Confirmed violations can open Repair Multiverse. Every enabled saved requirement is checked during repair. An unrelated restriction can therefore block a preset.

**Verified within supported domain** covers successful executions on the specified integer input ranges and fixed templates. Z3 spatial checks require axis-aligned footprints at zero rotation. Unsupported translations switch to boundary testing with an explanation. Sampling can return **No violation found** even when failures exist. A timeout, missing applicable execution or replay mismatch is **Inconclusive**.

See the [engine specification](PARADOX_ENGINE_SPEC.md), [test report](TEST_REPORT_PHASE_7.md) and [paired benchmark](BENCHMARK_REPORT_PHASE_7.md).

## Try Composition Studio

![Two execution orders beside the original Harbor District](docs/composition-orders.png)

Open **Composition Studio** or press **C**. The library starts empty. For a clean district without touching your project, use the [isolated workspace](#teach-a-rule-in-intelligence-studio) on port 8010. The following values assume the original Meridian Tower (BLD-001).

1. Click **New function**, choose **DOUBLE_WIDTH** from the manual examples, then **Save function**. Repeat with **MOVE_BY_WIDTH**. Keep its adjustable multiplier at 1. These examples are hand-authored.
2. Drag **DOUBLE_WIDTH** followed by **MOVE_BY_WIDTH** into the sequence, or use each **+** button. The amber width label means a later operation can read an earlier change. Use the up and down buttons or drag the block headers to reorder.
3. Choose **Selected** with BLD-001 selected. Click **Preview composition**. Step 0 shows width 25 m and X 16 m. The first function doubles width to 50 m. The next uses that new width, moving X to 66 m. Use **Play**, pause, the step controls or the slider to inspect the cyan ghost and exact trace. **Cancel** returns to editing.
4. Click **Compare Execution Order** and leave B reversed. Choose **Compare orders**. Both widths finish at 50 m. The two X positions are **66 m** and **41 m**, a 25 m difference. **Inspect order A** and **Inspect order B** change the timeline and the city preview. Differences are informational.
5. **Cancel** and choose **Back to sequence**. Click **Save composition**, enter a name, then **Save function**. Find it by name and click it. **Load sequence** opens the pinned calls for editing. The **+** button adds the whole saved composition as one nested block. Save the current draft before changing workspaces or reloading.
6. To execute, select one building, **Choose…** a group, or target the **Entire scene**. Preview again, stop at the last step and use **Apply composition** or the selected **Apply order** button. Apply saves the run and pending edits. One **Undo composition** reverses the group. **Redo** restores it. Save after undo or redo to persist history. Out-of-range values on any building block the entire run.

[Function editor](docs/function-dna.png) · [Connected function blocks](docs/composition-studio.png) · [Execution trace](docs/composition-trace.png)

### Save your own functions

- In **Rule Laboratory** use **Save to Function DNA** on a valid program. In Composition Studio, **New function** also lists saved programs and AI discoveries. **Custom program** opens the familiar DSL builder for conditions and sequences.
- In **Intelligence Studio** choose a consistent hypothesis or a surviving Active Learning rule. Click **Save discovered rule**, name it, choose **Save and open Function DNA** and confirm with **Save function**. For an existing rule, open **Saved rules**, select it and choose **Save to Function DNA**. The violet entry keeps its verified code and evidence references.
- To change a learned function, open its details and choose **Create variant**. Select a literal, give it a parameter name and bounds, then save the manual variant. The learned version stays unchanged. Try the manual **GROW** example with factor 1.5 on a 40 m building to preview 60 m.
- **Edit function** and **Update composition** create new versions. Select an older version in the details to inspect or reuse it. Existing calls keep their chosen versions. Remove dependents before deleting a referenced function. Refresh the library after editing it in another tab.

See the [composition specification](FUNCTION_COMPOSITION_SPEC.md) and [Phase 6 verification report](TEST_REPORT_PHASE_6.md) for limits, provenance, endpoints and measurements.

## Try ML Laboratory

![ML Laboratory comparing the two execution orders beside Harbor District](docs/ml-laboratory.png)

The trained model is included. Normal setup requires no training, dataset download or ML packages. To keep trial edits separate, use the [isolated teaching workspace](#teach-a-rule-in-intelligence-studio). These values assume the original district.

1. Press **I** for **Intelligence Studio**. Expand **ML Laboratory** in Teaching. Open **Validation & feature importance** to inspect the model, 7,000 training tasks, 149,943 fitted rows, 61 features and validation results. Collapse the details to make room.
2. Click **Start teaching**. Use the building count to find **BLD-002**. Change Height from 53 to **79.5** and press Enter. Find **BLD-003** and change 61 to **91.5**. Click **Stop teaching** and confirm two selected edits. You can also select previous manual edits.
3. Under **Next search** select **Symbolic**, then **Discover rules**. In Hypotheses, click **Compare methods**. Select either timing row to inspect its order. **Replay**, pause, step or drag through the completed search. Cyan marks the current step, violet identifies ML order and green marks verified programs.
4. Both runs should evaluate 117 candidates and verify six on this example. With the bundled model the first match moved from ninth to first. It fits the two examples. Several explanations remain possible. **Ranking** includes feature extraction and scoring. **Total** includes generation and every check. The replay uses a fixed viewing speed and displays the server's measured times.
5. Choose **ML-guided** and **Discover again** to run that mode directly. Review the consistent programs below the lab, or **Start active learning**. To test a rule, select `SET_HEIGHT(height × 1.5)`, select **BLD-001**, preview the 80 → 120 m result, then **Cancel**. Applying a preview also saves pending manual edits.

The default prioritizes bringing useful candidates to the front. On 1,000 regular held-out tasks ML cut median evaluations to a probe-agreeing rule from 8 to 1, while median full search time increased from 12.12 to 14.56 ms. Choose **Symbolic** for the lower measured total latency. Timing varies. The **Hypotheses** list keeps its symbolic ordering and Active Learning still compares every survivor.

Set `$env:PARADOX_RANKING = 'symbolic'` before starting the server to change the default. Use `'ml'` to request ML by default. `PARADOX_MODEL` optionally selects a local numeric JSON file. Missing, incompatible or failed inference triggers symbolic fallback. Inspect [live model metadata](http://127.0.0.1:8000/api/intelligence/model) or the [feature importance view](docs/ml-features.png).

### Reproduce the ML experiments

From the project folder after setup, install the offline dependencies. The supplied dataset archive can be extracted into the project folder to restore `backend/data/ml5`. The benchmark below uses the shipped model and writes to a separate output path. To reproduce generation and training independently, follow the [model report](ML_MODEL_REPORT.md).

```powershell
Set-Location backend
uv pip install --python .\.venv\Scripts\python.exe -r requirements-ml.txt
.\.venv\Scripts\python.exe -m app.intelligence.ml.benchmark --output data\check\benchmark.json
Set-Location ..
```

See the [feature definitions](backend/app/intelligence/ml/FEATURES.md), [held-out benchmark](BENCHMARK_REPORT_PHASE_5.md) and [Phase 5 test report](TEST_REPORT_PHASE_5.md).

## Try Active Learning

The fastest example starts from a single 20 → 40 m height edit. Teaching changes the working scene. To keep all experiments separate, use the [isolated workspace instructions](#teach-a-rule-in-intelligence-studio) below.

1. In the inspector, set Meridian Tower's height to **20** and press Enter. This is setup. Press **I**, choose **Start teaching**, change the height to **40**, press Enter and **Stop teaching**. Check that exactly one example is selected.
2. Click **Discover rules**, then **Start active learning**. The Hypothesis Chamber shows a hypothetical original and real program outputs. The measurements above the models describe the input. The numbers below each model show its output and change. Violet indicates alternatives and emerald indicates your choice.
3. To teach doubling, choose the outcome whose height is twice the hypothetical input. For example, choose 50 m if the input is 25 m. Navigate pages or use **Find outcome by value**. Click **Select intended outcome**. A new question appears only when it can distinguish survivors.
4. **Skip question** and **Another question** leave all programs intact. **None of these** lets you enter the expected final value, including an unchanged value. For two-axis movement enter both final coordinates. Submit the correction to reevaluate the candidates. When none match, the engine searches again with all evidence.
5. **Undo last answer** restores the previous set and question with a fresh ID. Close the chamber to inspect survivors, eliminated programs and evidence. After reloading, open **Intelligence Studio → Active Learning → Saved sessions** and select the session by ID. Pending city edits still require the editor's Save command.
6. Once a rule remains, or after choosing a survivor explicitly, **Save discovered rule** stores it for reuse. Select another building and **Preview discovered rule**. Check the cyan ghost and execution trace. **Cancel** keeps the city intact. **Apply discovered rule** commits the run and pending city edits. **Complete session** closes questioning without applying anything.

Clarifications, questions and original evidence snapshots are stored separately in SQLite. They survive a restart, a cleared teaching selection and even a city reset. Resuming a session restores its evidence without restoring older geometry. Additional manual demonstrations can start a new search. A single survivor only establishes consistency within the bounded search.

[Hypothesis Chamber](docs/hypothesis-chamber.png) · [Motion question](docs/chamber-motion.png) · [Rotation comparison](docs/chamber-rotation.png) · [Resolved session](docs/active-result.png)

## Teach a rule in Intelligence Studio

Use the original district for these values. To experiment in a separate database while your project is running, open PowerShell in the project folder and run these commands. Open [the separate teaching workspace](http://127.0.0.1:8010). This uses the existing production build.

```powershell
Set-Location backend
$env:PARADOX_DB = "$PWD\data\teaching-$([guid]::NewGuid()).sqlite3"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

1. Press **I** or click **Intelligence Studio**. Click **Start teaching**. Open the building count at the upper left to find **Meridian Spire** (BLD-002). Change Height from 53 to 106 m and press Enter. A violet marker appears on the building and in **Demonstrations**.
2. Click **Stop teaching** and **Discover rules**. The same example fits doubling, adding 53 and assigning 106. Select any candidate to see its actual output.
3. Return to **Teaching**, click **Start teaching** again and find **Meridian Heights** (BLD-003). Change 61 to 122 m. Stop and discover again. Under **Rejected**, inspect the fixed and additive rules. Under **Consistent**, select `SET_HEIGHT(height × 2)`. Other expressions may still match both examples.
4. Use **Save discovered rule** to name the program. Under **Saved rules** you can reuse it after reopening the application. Saving a rule leaves pending manual edits unsaved.
5. Find **Meridian Tower** (BLD-001), check the target is **Selected**, and click **Preview discovered rule**. The cyan preview shows 80 → 160 m and the actual computation. Zoom out if needed. **Cancel** leaves the building untouched. Preview again and use **Apply discovered rule** to commit the run **and pending edits**. **Undo program** reverses that run. **Redo** restores it. Use **Save** to persist navigation.
6. **Clear teaching session** clears the selection and hypotheses, retaining the scene, demonstrations and saved rules. Expand **Previous edits** to select earlier manual examples. Changing workspaces pauses recording. Reloading clears the tab's teaching session. Previously saved manual edits remain available.

[Teaching view](docs/teaching.png) · [Cyan preview on an unseen tower](docs/discovery-preview.png)

### How the system learns

The computer builds a list of small arithmetic programs. It runs each one on the original building from every selected edit. A program survives only if it produces every requested change and leaves everything else alone. A saved rule contains the calculation itself, so it can run on values it has never seen. Several programs may agree with your examples. Choose the one you intend to use.

Teach one dimension, angle or X/Z movement at a time. Inputs include height, width, depth, rotation, X and Z. The search tries constants, differences, factors, ratios, property references, arithmetic between properties and scale-plus-offset expressions. It can search both movement axes together. Colour, lifecycle changes, mixed outputs and automatically executed actions cannot train the search. The Laboratory still supports hand-written conditions and sequences.

Up to 24 examples, 384 candidate programs and 6,144 comparisons are allowed per request. Counts appear when the search finishes. Unchanged fields must match exactly. Edited fields allow an absolute difference of 0.000001 m or degree. See the [search algorithm and ranking](backend/app/intelligence/README.md) for limits and ordering.

## Test the Rule Laboratory

These values assume the original district. To experiment without touching your saved work, start the server in a fresh PowerShell session with `$env:PARADOX_DB = "$PWD\backend\data\lab-demo.sqlite3"` before running `.\start.cmd`. Do not reset an existing project to run this walkthrough.

1. Open **Rule Laboratory** in the header or press **L**. Start with **Double height below 30 m** and **Entire scene**. Click **Preview rule**. On the original district the interpreter tests all 76 buildings and proposes changes to 53.
2. Orbit the scene. Cyan shows the proposal and violet marks the original bounds. In the result menu, select **Alder Court** to see 22.4 m become 44.8 m. Select **Meridian Tower** to see the condition return FALSE. **Cancel** removes the preview without creating any demonstrations.
3. Select **Meridian Tower** in the city and choose **Resize then move** with **Selected**. Preview again. Width changes from 25 to 31.25 m. The movement uses that new width, so X changes from 16 to 47.25 m.
4. **Apply & save** writes the new scene, the trace and any pending manual edits to SQLite. Inspect **Demonstrations** to see the before and after states, differences and ratios. **Undo program** reverses all the buildings in that run together. Try **Redo** in the bottom bar. Use **Save** after undo or redo to persist the position in history.
5. Try **Choose…** to tick individual buildings, or **New** to build a rule from scratch. Use a field's dropdown to choose a number, a building property or an arithmetic operation. Enable a condition, combine predicates, or use **Add step** to compose a sequence. The pseudocode comes from the server. **Save as** stores a named program for later use. Save drafts before closing the laboratory.
6. For a safe failure test, choose **Increase width by 25%**, switch × to ÷ and type 0. Preview should identify the building and step where division failed and leave the current scene unchanged.

![District-wide conditional preview with the execution trace](docs/rule-district.png)

## Try a manual demonstration

1. Meridian Tower is selected on first launch. Drag Height or enter a new height in metres and press Enter. The cyan outline follows the new dimensions.
2. Open **Demonstrations** at the bottom. Expand the edit to compare both snapshots. One continuous drag produces one completed action. Use the download icon to export the complete JSON array.
3. Undo and redo. Both navigation actions are recorded separately. Save, reload the page and check that the geometry and history return.
4. Choose **Add building** or **Duplicate**. Move the ghost to a location and click the ground to place it. Press Esc to cancel. The editor allows overlaps and placements over roads or parks.
5. Use the building count above the toolbar to find a building by name, category or ID. This also works when two structures overlap.

| Interaction | Control |
| --- | --- |
| Orbit, pan, zoom | Left drag, right drag, wheel |
| Select or focus | Click or double-click a building. F focuses the selection |
| Change view | Camera menu for perspective, bird’s-eye, street or isometric |
| Reset the camera | Home or the focus icon beside the camera menu |
| Select, move, rotate, resize | V, G, R, S then drag a coloured handle |
| Add, duplicate, delete | A, Ctrl+D, Delete |
| Undo, redo, save | Ctrl+Z, Ctrl+Y or Ctrl+Shift+Z, Ctrl+S |
| Quality and help | Sliders icon in the header. Press ? for shortcuts |
| Toggle the Rule Laboratory | L |
| Toggle Intelligence Studio | I |
| Toggle Composition Studio | C |

## Where your work goes

**Save** commits the current geometry and full action log to `backend/data/paradox.sqlite3`. Unsaved edits live in this tab. Reload restores the last saved revision. The app warns on leaving with pending edits. Camera, selection and graphics quality are session settings. Reset camera is safe for edits. **Reset scene** asks for confirmation and immediately replaces the saved project and clears history. There is no undo for this operation.

This build has one active project per database. To keep another project, shut down the server, set `$env:PARADOX_DB` to a different absolute SQLite file path, then start again. Back up the file while the server is stopped. If another tab saved first, export your local history and reload the newer scene. There is no automatic merge or JSON import.

**Preview rule** records a diagnostic trace separately from the scene. The database keeps the 32 most recent preview and execution traces, including their input and output building states. Resetting the scene leaves the named programs and retained traces in the same database. Program names need not be unique. Each save gets an independent ID. **Save as** saves the program only, without its current building selection.

## Verification

Run from the project folder after setup. Install the offline requirements below for full coverage. Otherwise some numerical and training tests skip. The browser suite needs desktop Chrome. For Edge, set `$env:BROWSER_CHANNEL = 'msedge'`. The suite starts its own temporary backend, database and Chrome profile. It does not reset the working project.

```powershell
Set-Location backend
uv pip install --python .\.venv\Scripts\python.exe -r requirements-ml.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe benchmark_paradox.py --details
Set-Location ..\frontend
npm test
npm run build
npm run test:browser
```

See [Phase 6 results](TEST_REPORT_PHASE_6.md), [Phase 5 experiments](TEST_REPORT_PHASE_5.md), [Phase 4 results and benchmark](TEST_REPORT_PHASE_4.md), [Phase 3 results](TEST_REPORT_PHASE_3.md), [Phase 2 results](TEST_REPORT_PHASE_2.md) and the [Phase 1 baseline](docs/VERIFICATION.md). The browser test drives a real canvas using a fixed 1440 × 900 viewport. If camera framing changes, review its pointer coordinates.

Run `.\.venv\Scripts\python.exe benchmark_active.py --seed 4050 --details` from `backend` to reproduce the paired experiment. It uses no live project data. Latencies vary by machine.

## How the pieces fit

- `backend/app/paradox/` owns requirements, geometry, frozen plans, Z3 translation, bounded search, replay and report storage. `frontend/src/paradox/` renders the editor, jobs, measurements and 3D evidence using the existing architecture and façade shaders.

- `backend/app/dna.py` analyzes and compiles function calls. `dna_store.py` manages version pins and SQLite references. `compositions.py` records interpreter snapshots and rechecks them during Apply. `frontend/src/composition/` implements the library, editor and playback. The original Rule Preview renderer animates only affected ghost instances.

- `backend/app/intelligence/ml/` contains the offline task generator, training and benchmark commands, the shared feature extractor and the JSON ranker. `frontend/src/intelligence/ModelLab.tsx` displays server metadata, comparisons and recorded execution order.

- `backend/app/intelligence/questions.py` scores hypothetical inputs using Shannon information gain. `active.py` reevaluates answers and preserves the prior set for undo. Each answer is checked against a session version and a question ID.
- `frontend/src/intelligence/Chamber.tsx` presents the comparisons. `ChamberModels.tsx` shares the city's architectural instances and facade shader in one demand-rendered canvas. The angle and scale remain fixed across all pages of a question. Long movements are compressed for display. Exact changes are shown numerically.

- `backend/app/intelligence/` generates, evaluates and ranks programs. Its routes verify evidence against the stored scene and replay pending actions. SQLite stores discovered programs separately from the Laboratory library.
- `frontend/src/intelligence/` manages teaching selections and renders the actual search report. Both workspaces use `frontend/src/lab/execution.tsx` for target selection, previews and execution.

- `frontend/src/store.ts` holds the active document in Zustand. Preview values are separate from the original snapshot so dragging does not flood the log.
- `frontend/src/recorder.ts` computes changed keys, numerical differences and ratios. It rebuilds undo and redo stacks from the saved history.
- `frontend/src/lab/` turns form choices into a tree of operations. For example, multiplying height by two has two inputs, the current height and the constant 2. `backend/app/dsl/` validates those choices and evaluates the tree on a copy of each building. Later steps see earlier results.
- `backend/app/programs.py` coordinates validation, previews and execution. Apply reruns the program against the same inputs, verifies the result and commits once. A failure on any target prevents the entire write.
- `frontend/src/scene/RulePreview.tsx` reuses the renderer's architectural parts. The animated transition changes only the rendered instances. Intermediate frames never enter the recorder.
- `frontend/src/scene/` renders shared meshes, generates architectural parts and surfaces, and handles picking and cameras. `ui/` contains the inspector, toolbars and history.
- `backend/app/models.py` defines the Pydantic contract. `generator.py` creates the original buildings. `demonstrations.py` replays edits before `store.py` commits a revision in SQLite.
- [Project specification](PROJECT_SPEC.md) covers units and endpoints. [Development plan](DEVELOPMENT_PLAN.md) records scope and future gates. [Agent guidance](AGENTS.md) captures safeguards for future changes.

## Limitations and troubleshooting

- The Verification Laboratory checks for execution errors as well as violations. Formal verification supports at most two roles on explicit integer domains, exact supported arithmetic and axis-aligned spatial checks. Numerical tests and repair probes provide finite evidence. Changing a domain, dependency or requirement calls for a fresh report.

- This is a desktop, single-user editor. Keep it on localhost. There are no accounts, permissions or multi-user synchronization.
- Streets, cars and landscaping are static. Buildings can intersect. The chamber reports user-defined footprint conflicts. It does not enforce zoning, prevent edits or certify a real development.
- A rule that fits the training data can still fail on a new building. Harbor District allows widths from 6 to 60 m. Applying a 25% increase to 60 m would produce 75 m, so preview rejects the entire run. Use a smaller target or another rule.
- Glass reflections and local contact shading are procedural approximations. Thin details may shimmer at distance. Use the Economy preset for lighter rendering or High for sharper shadows. The RTX 4050 target still requires hardware testing.
- Geometry and history are saved as one snapshot. Very large histories increase load and save work. Export and back up a project before resetting.
- For a blank view, check WebGL 2 and browser hardware acceleration. For a connection error, check [API health](http://127.0.0.1:8000/api/health). If the API works and the editor returns 404, run `npm run build` in `frontend` and restart FastAPI. If port 8000 is busy, use the existing PARADOX server or stop your previous server before starting a new one.

## Future research

Useful next experiments include varying relative placement in pair probes, extending exact coverage to rotated geometry, evaluating the ranker on unfamiliar expression families and profiling the comparison renderer on the target laptop. The current [release status](FINAL_COMPLETION_STATUS.md) records the tested scope.

## Credits and release terms

OpenAI Codex assisted with development, testing and documentation. The executable learning and verification pipeline runs locally using the DSL, the bundled ranker and Z3. No external language model service is needed. Original PARADOX work is available under the [MIT License](LICENSE). See the [dependency and asset review](THIRD_PARTY_NOTICES.md) and [browser notices](frontend/public/third-party-notices.txt).

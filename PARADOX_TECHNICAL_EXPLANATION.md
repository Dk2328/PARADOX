# PARADOX engineering study guide

**How an edit becomes an executable rule, a counterexample and a verified repair**

Read sections 1–3 to trace an edit through the code. Sections 4–8 explain the algorithms and the evidence behind each decision. Sections 9–10 cover deployment and the engineering trade-offs. Use the 30 questions at the end for interview practice. For the exact controls and screenshots, follow the [user manual](PARADOX_USER_MANUAL.md).

## 1. The example to remember

Imagine teaching an editor by moving two buildings to the right. One has width 18 m and moves from X = 16 to X = 34. The other has width 22 m and moves from −16 to 6. The differences are 18 and 22. A plausible explanation is “move by the current width.” A separate edit doubles another building’s width from 24 to 48. There are several ways to explain that edit. A clarification on a different building helps identify the intended one.

Now ask that the distance moved equal the **final** width. Both lessons can be individually correct and still fail together. On Meridian Tower, start at X = 16 with width 25.

| Order | After the first step | Final X and width | Distance moved |
|---|---|---|---|
| Move then double | X 41, width 25 | X 41, width 50 | 25 m, short by 25 m |
| Double then move | X 16, width 50 | X 66, width 50 | 50 m, requirement met |

The numbers follow from the program semantics. They describe a proposed change to the tower. A solver can choose a different input to expose the same error. A report on that input leaves the tower unchanged.

**Engineering lesson.** Keep three claims separate. A program can reproduce an observation, agree with a user's choice, and satisfy a mathematical requirement on a specified domain. Each claim needs a different check. A learned model can help decide which program to test first. Its score establishes none of these claims on its own.

## 2. Trace one action across the application

```text
Pointer or inspector edit
    -> React controls -> Zustand working scene and recorder
    -> JSON request -> FastAPI -> Pydantic validation
    -> candidate DSL trees -> forest or symbolic order
    -> interpreter checks -> consistent hypotheses
    -> question -> user answer -> surviving rule
    -> versioned functions -> compiled sequence
    -> constraint checks or Z3 -> replayed failure
    -> repair proposals -> evidence and probe checks
    -> verification request -> scoped certificate
    -> city preview -> explicit approval -> SQLite commit
    -> returned scene -> Zustand -> Three.js instances
```

This is a user-driven path. Each laboratory can also run independently. A certificate and a preview serve different purposes. A certificate describes a particular query. Only approval of a current city preview can apply that repair.

### Browser and rendering

**Start with** [App.tsx](frontend/src/App.tsx), [store.ts](frontend/src/store.ts), [recorder.ts](frontend/src/recorder.ts) and [Interaction.tsx](frontend/src/scene/Interaction.tsx). React components read the part of the editor state they need. TypeScript describes the shapes of buildings, actions and API responses. Zustand gives the inspector, viewport and timeline a common state. Keeping independent copies in each component would make undo and cancellation harder to coordinate.

During a drag, the user may see dozens of intermediate positions. The editor retains the initial building, updates the preview and commits the net difference once. The recorder infers which fields changed. A cancelled drag provides no training evidence. This protects learning from the pointer's path and the browser's frame rate.

**Rendering path.** [Viewport.tsx](frontend/src/scene/Viewport.tsx) hosts React Three Fiber, which connects React components to Three.js. [Architecture.tsx](frontend/src/scene/Architecture.tsx) packs architectural parts into instance matrices and colors. One shared mesh can draw many transformed parts. Compared with one draw per window, instancing reduces CPU submission work, at the cost of maintaining instance indices and per-instance updates. Camera movements and building changes trigger redraws on demand.

The ground is the X/Z plane. Y is vertical. Wire angles use degrees and rendering transforms use radians. The 76-building seed comes from [generator.py](backend/app/generator.py). The environment renderer adds roads, landscaping and other visible scenery. A decorative feature has no constraint semantics unless a corresponding mathematical requirement represents it.

### API, persistence and history

**Start with** [api.ts](frontend/src/api.ts), [main.py](backend/app/main.py), [models.py](backend/app/models.py), [demonstrations.py](backend/app/demonstrations.py) and [store.py](backend/app/store.py). FastAPI routes JSON requests to Python functions. Pydantic checks actual input values, including dimensions and material/category compatibility. TypeScript cannot enforce these checks on another client sending its own HTTP requests.

An update contains a building ID and before/after snapshots. The server can replay the submitted history and check that it describes the proposed scene. Saving compares the expected revision with the current one. If two tabs start at revision 7 and one saves revision 8, the second still expects 7. The server rejects the stale save with HTTP 409. There is no automatic merge.

SQLite makes local deployment and atomic updates straightforward. A snapshot plus ordered action history makes recovery easy to inspect, but its read and write costs grow with history. An append-only event table with periodic snapshots would help long sessions and require a new recovery strategy.

## 3. Programs are inspectable data

**Start with** [grammar.py](backend/app/dsl/grammar.py), [ast.py](backend/app/dsl/ast.py), [validator.py](backend/app/dsl/validator.py), [evaluator.py](backend/app/dsl/evaluator.py) and [interpreter.py](backend/app/dsl/interpreter.py). The Rule Laboratory builds a small domain-specific language, or DSL. Its abstract syntax tree, or AST, is a nested data structure. This example is the executable representation of doubling width.

```json
{
  "op": "SET_WIDTH",
  "value": {
    "op": "MULTIPLY",
    "left": {"op": "BUILDING_WIDTH"},
    "right": {"op": "CONSTANT", "value": 2}
  }
}
```

Read from the leaves up. For width 24 the property returns 24, the constant returns 2 and multiplication returns 48. The assignment validates the result before storing it. A later instruction sees width 48. A relative MOVE adds offsets to the current coordinates. SET_POSITION assigns absolute values. Both coordinate expressions use the same pre-instruction state.

**Why an interpreter?** A closed instruction vocabulary allows the server to validate all branches, measure complexity and translate supported expressions to Z3. Pseudocode is a readable view of the tree. There is no need to execute arbitrary source text.

Validation checks both arms of an IF. At runtime only the selected arm executes, and Boolean operators short-circuit. Arithmetic and assignments can still fail. For example, division by an input that happens to be zero is a runtime issue. Assignments must fit their property bounds before rounding to six decimal places. The general DSL limits a tree to depth 16, 256 nodes and 64 instructions, with numeric magnitude bounded by one million.

## 4. Symbolic synthesis and active learning

### Generate and test candidate rules

[session.ts](frontend/src/intelligence/session.ts) records selected manual updates. The backend [routes](backend/app/intelligence/routes.py) resolve evidence against the saved or validated working scene. [enumeration.py](backend/app/intelligence/enumeration.py) derives possible offsets, ratios and other arithmetic expressions from the examples. [engine.py](backend/app/intelligence/engine.py) interprets candidates and checks the entire output. Edited numbers have an absolute tolerance of 0.000001. Unrelated fields must be identical. Invalid results fail.

For 24 → 48, setting width to 48, adding 24 and multiplying by two all match. At width 12 they predict 48, 36 and 24. The different predictions make these programs worth retaining even though their training errors are equal.

Discovery has a smaller grammar than the manual DSL. It targets a single numerical dimension, rotation or X/Z edit. With E selected examples the current pool can contain at most min(384, floor(6144 / E)) programs. E must be between 1 and 24. Each generated tree has at most 11 nodes and depth 5. This gives a predictable work ceiling and can exclude the intended program.

The interpreter checks every member of the bounded pool. Result sorting favors matches and preservation, then fewer invalid executions, nodes, levels and constants. Distinct consistent hypotheses can survive. A failed search means that no tested tree met all the evidence.

### Select the next useful question

[questions.py](backend/app/intelligence/questions.py) runs every survivor on each proposed hypothetical building. An input is discarded if any survivor cannot execute safely. The remaining outputs are grouped by equivalence. A person chooses a building outcome, which can retain several programs.

For N equally weighted programs and outcomes containing nᵢ programs each, the prior entropy is log₂ N. After the user answers, the expected entropy is the sum of (nᵢ / N) × log₂ nᵢ. The difference is information gain in bits. Four candidates split 2–2 give one bit. A split of 3–1 gives about 0.811 bits. Under this assumption the balanced question is more informative.

The engine considers up to 40 probes. It breaks gain ties using fewer choices, greater numerical separation and simpler displayed values. [active.py](backend/app/intelligence/active.py) maintains session versions, question IDs and answer history. Skip adds no evidence. Undo restores prior survivors. A correction outside the proposed choices can trigger a fresh bounded search. Answers live separately from city edits.

In the [paired experiment](TEST_REPORT_PHASE_4.md), information gain used 49 questions and random selection used 74. Both recovered the exact intended rule in 17 of 30 tasks. Shorter sessions can still end with unresolved ambiguity.

## 5. Where machine learning helps

### Offline training

[tasks.py](backend/app/intelligence/ml/tasks.py) generates synthetic lessons from executable target programs. [dataset.py](backend/app/intelligence/ml/dataset.py) constructs evidence and candidate rows. Four unseen probes support the behavioral labels. Several distinct expressions can agree on all probes. Such agreement is empirical evidence.

All rows of a task stay in one partition. There are 7,000 training tasks, 1,000 validation tasks, 1,000 regular held-out tasks and 1,000 tasks with an affine intention such as scaling followed by an offset. Holding out the intention tests a distribution change. Similar syntax can occur among the training alternatives.

[features.py](backend/app/intelligence/ml/features.py) computes 61 numeric features. Twenty-one describe program structure, 21 describe the lesson and 19 relate syntax to evidence. For example, a constant ratio between observed final and initial widths supports multiplication. Near-zero denominators are excluded from ratios. Hidden probe labels, the target program and evaluation outcomes remain unavailable to the predictor.

[train.py](backend/app/intelligence/ml/train.py) uses scikit-learn to fit agreement against other outcomes. Sampling negatives by task and class leaves 149,943 fit rows. Only the logistic model standardizes features, using training statistics. Full validation pools determine selection.

| Validation model | Top 1 | Top 5 | Mean reciprocal rank |
|---|---:|---:|---:|
| Logistic Regression | 93.8% | 98.6% | 0.958750 |
| Random Forest | 95.4% | 98.6% | 0.967750 |
| Gradient Boosting | 95.4% | 98.6% | 0.967667 |

The forest had a small lead in validation mean reciprocal rank. The boosted model produced a smaller artifact. The recorded comparison supports the selected configuration, with little margin between the two tree ensembles. See the [model report](ML_MODEL_REPORT.md) for parameter choices.

### Online ranking

[ranker.py](backend/app/intelligence/ml/ranker.py) checks a local numeric [forest artifact](backend/app/intelligence/ml/ranker.json) and feature schema. Each of 24 trees follows threshold tests to a leaf, at depth at most nine. The export scales each leaf's agreement fraction by 1/24. Summing the selected values produces a ranking score. Float32 feature comparisons mirror the training library. The JSON model is 131,878 bytes. No model training is needed to edit the city.

If r is the rank of the first candidate that meets the benchmark criterion, the task earns 1/r, or zero for a miss. Mean reciprocal rank (MRR) averages this over tasks. For ranks 1, 2 and a miss, MRR is 0.5. A classification accuracy calculation would instead count correct predicted labels across individual rows.

The regular held-out forest result was 962 top-1 successes out of 1,000, with MRR 0.9728. On the affine split it fell to 392 and 0.5112. Median complete search on regular tasks took 14.563 ms for the forest and 12.123 ms for symbolic order. A better early candidate can cost extra time when the entire pool still has to run. A missing or incompatible ranker restores deterministic ordering. [Benchmark details](FINAL_BENCHMARK_REPORT.md)

## 6. Composition, geometry and counterexamples

### Link the two lessons

[dna_store.py](backend/app/dna_store.py) retrieves a saved function by ID and version. [dna.py](backend/app/dna.py) checks argument values, binds declared parameter sites and forms a SEQUENCE. [compositions.py](backend/app/compositions.py) returns intermediate snapshots. Pinning lets a user replay the earlier call after a newer version has been created. A manual derivative retains a link to its origin.

For each pair of calls, the compiler intersects the sets of properties they access. It then identifies shared fields written by at least one call. The mover reads width and the doubler writes it. This makes order worth checking. A branch might skip a write on a particular input, so the trace must establish the actual effect.

### Turn intent into a measurement

[engine.py](backend/app/paradox/engine.py) expands sequence blocks and associates rules with their property dependencies. [constraints.py](backend/app/paradox/constraints.py) evaluates the selected input IDs or categories. A target identifies what the program changes. A scope identifies what the requirement checks. A spacing check on a selected building can therefore include an unedited neighbour.

For the movement example the residual is the absolute difference between the absolute X displacement and the final width. In symbols, with initial coordinate x₀, final coordinate x₁ and final width w₁, the residual is abs(abs(x₁ − x₀) − w₁). A value over the tolerance violates the requirement. Every-step timing evaluates after each expanded block. A sequence inside an IF remains part of that conditional block.

For two unrotated buildings the horizontal gap is max(0, abs(x₂ − x₁) − (w₁ + w₂)/2). Compute the other gap using Z coordinates and depths. Euclidean clearance is the square root of the sum of the squared gaps. Centers 30 m apart on X with 30 m widths and equal Z produce zero clearance. To meet 5 m spacing, either increase separation to 35 m or reduce both widths to 25 m.

For rotated rectangles [geometry.py](backend/app/paradox/geometry.py) projects them onto the local axes of both rectangles. This separating axis test detects penetration. Polygon clipping provides an overlap region. For disjoint rectangles, closest vertex-to-rectangle pairs provide the distance and measurement line. Touching and strict penetration have different meanings even when their clearance is zero.

### Search for a failing input

[search.py](backend/app/paradox/search.py) can sample seeded random inputs or probe domain boundaries. [symbolic.py](backend/app/paradox/symbolic.py) translates supported statements into symbolic expressions. A symbolic variable represents a set of possible inputs. Z3 solves a logical query for a member that breaks the requirement. Its proposed values must reproduce the problem through the interpreter. This independent replay helps expose translation errors.

Sampling can miss narrow failures. The Z3 route found 15 of 15 failures with fallback enabled, including 13 on the shared supported subset. Report the method actually used for each task. A sampled miss cannot justify a proof. See [counterexample results](BENCHMARK_REPORT_PHASE_7.md).

## 7. Generate a repair and decide whether to trust it

### Generate, reject, rank

[context.py](backend/app/repair/context.py) reconstructs a confirmed failure, current requirement catalogue, parameter constraints and linked evidence. [generate.py](backend/app/repair/generate.py) proposes DSL edits such as reversing order, changing a multiplier, substituting an expression, adding a conditional clamp or appending a corrective move. Combined edits can distribute a spacing correction.

[search.py](backend/app/repair/search.py) can try a dependency reversal early, add local solver alternatives and reuse previously failing probes as priority tests. [optimize.py](backend/app/repair/optimize.py) searches for small changes in 1/64 increments on supported fixed inputs. For example, 25 m divided by an initial width of 20 m suggests a factor of 1.25. A local optimum for the selected parameter has no guarantee of being the best program across all edit strategies.

[validation.py](backend/app/repair/validation.py) executes a candidate, checks applicable requirements and protections, replays the evidence and repeats the original test. The search also runs the declared probes. Linked evidence checks the originating learned steps. Explicit manual evidence checks the entire candidate. A field protected by repair policy is compared with the failing program's final output. To preserve a value from the input, use a preservation requirement.

Among validated candidates the default cost adds program edit cost, twice the normalized geometry change, parameter cost, half the complexity growth term and preference penalties. Program edits include inversions of the original call order. Costs reflect design preferences. In the [20-task trial](BENCHMARK_REPORT_PHASE_8.md), enumeration and guided repair both solved 17, while random ordering solved 16. Enumeration had the lower median total time. A pair probe that translates both buildings together preserves their separation, so it cannot test closer placement.

### Check the domain

The [Verification Laboratory](frontend/src/paradox/Verification.tsx) sends a frozen program or repair reference and explicit ranges. [verification.py](backend/app/verification.py) first replays protected evidence. For the formal route, it asks whether any input in the domain can produce an execution error, a requirement violation or a broken repair protection. Including execution errors makes this stronger than checking the requirement only where the original operations succeeded.

For the reordered program and positive starting width w, the final width is 2w and X becomes x + 2w. Their displacement relationship follows directly. If w is from 6 to 30 and x is from −60 to 60, width remains at most 60 and X stays in bounds. Verify the other declared fields and scopes as well. A width of 31 requires 62, outside the assignment limit. That input invalidates a claim over the larger domain.

The solver supports one or two roles with inclusive integer ranges. Arithmetic intermediates must be exactly representable with at most six binary fractional places. Values on the 1/64 lattice survive the interpreter's six-decimal rounding at the enforced bounds. The translator rejects unsupported divisors, excess precision and rotated footprint checks. Concrete tests can evaluate cases beyond that fragment.

| Outcome | What you can defend |
|---|---|
| Formally verified | The failure query was unsatisfiable and every mandatory scope was reachable within the declared domain. |
| Confirmed counterexample | The solver supplied an input and independent interpreter replay reproduced the failure. |
| Requirement violated | Numerical replay or protected evidence exposed a mismatch. |
| Passed declared tests | The selected numerical cases passed and exercised every mandatory requirement. |
| Inconclusive | Examples include an unreachable requirement, timeout and disagreement on replay. |
| Unsupported | The requested translation could not faithfully represent the case. |

[verification_routes.py](backend/app/verification_routes.py) stores certificates separately from city history. An exported certificate describes a run at the time of export. Reopening a saved report checks relevant versions, evidence and changes in declared scope. The export is an audit record. Independent confirmation requires rerunning the query.

## 8. Compare and commit safely

[Comparison.tsx](frontend/src/repair/Comparison.tsx) extracts only the measured roles from each execution trace. One orthographic camera and several scissored viewports share one canvas. A scissor rectangle restricts drawing to a region. The slider varies the revealed region while keeping scale constant. Picking projects the pointer into the chosen pane's coordinates and intersects rotated building bounds.

[Visual.tsx](frontend/src/paradox/Visual.tsx) interpolates position, size and rotation for the display. Crimson marks violations, emerald marks satisfied evaluations and cyan shows proposed geometry. Inspect the measured state at the selected step. A rendered frame between steps has no independent verdict.

[approval.py](backend/app/repair/approval.py) binds hypothetical roles to specific city buildings, rechecks evidence and evaluates the full city including neighbours. A preview fingerprint ties the proposed changes to the supplied snapshot. Approval requires a current preview. A SQLite write transaction checks revisions and dependency versions, consumes the preview and records the application. A failed guard rolls the write back. The returned actions share a group ID, so undo reverses all affected buildings together.

## 9. Performance, deployment and failure handling

**Where time goes.** Let C be candidates, E examples, L tree nodes, P probes, H survivors, B buildings and F function blocks. The following are bounds for specific stages. They exclude I/O, rendering, result serialization and unrelated work.

| Stage | Work and trade-off |
|---|---|
| Discovery checks | O(C × E × L) for tree evaluation. A cache within one candidate reuses repeated inputs while checking each label separately. |
| Forest traversal | O(C × T × D) for T trees of depth D, plus feature extraction and sorting by score. |
| Question selection | O(P × H × L) for execution. Group scans and pairwise outcome comparisons can add O(P × H²). |
| Dependencies | O(F²) comparisons over a small fixed vocabulary of fields. |
| Spatial checks | Up to B(B − 1)/2 distinct pairs per check. For 76 buildings that is 2,850. Scope and budgets limit the work. |
| Trace storage | Up to O(F × B) building snapshots plus per-instruction steps and observations. |
| Solver | Runtime depends on the formula and arithmetic. A deadline bounds waiting. A timeout leaves the result unresolved. |

**Deployment boundary.** Vite builds the static frontend. In local mode Uvicorn serves FastAPI and the built editor from the same origin. A browser handles WebGL rendering. Backend CPU and memory are still required for validation, SQLite, symbolic queries and simultaneous jobs. The local entry point assumes trusted access to one project. The optional [public demo wrapper](backend/app/public_demo.py) uses temporary visitor databases. Its session registry lives in one process. Treat temporary demonstrations as disposable and keep personal databases outside the deployment. See the [deployment guide](DEPLOYMENT_GUIDE.md) for prerequisites and verification status.

## 10. How to investigate a surprising result

1. Check the selected action IDs. Were they real manual updates? Inspect changes to unrelated fields and the reported input and output values.
2. Check the generated tree and candidate evaluation log. Changing ranking should preserve the bounded candidate set. If the intended program is absent, inspect the grammar and budget before adjusting the model.
3. Check question outcomes and saved answers. Confirm that a choice actually separates the competing hypotheses.
4. Inspect the exact call order, version pins, target IDs and requirement timing. Compare the intermediate and final states by stable ID.
5. Read the witness, check the replay and inspect the policy's protected fields. Distinguish a failed replay from a valid candidate that loses on cost.
6. Read the certificate domain. If the user changed a parameter or target after verification, run a fresh check. Inspect a real city preview before approval.

The [flagship integration test](backend/tests/test_flagship.py) connects the real API stages using an isolated database. The [browser repair workflow](frontend/tests/repair.mjs) covers comparison, certificate export, approval, undo and redo. Use the [final test report](FINAL_TEST_REPORT.md) to distinguish tested behavior from hardware that still needs measurement.

## 11. Thirty interview questions and answers

### Foundations

**1. How would you describe PARADOX in 30 seconds?**

It learns executable building transformations from examples. The user answers questions when several rules fit. Combining those rules can expose order-dependent failures. The application shows the failure, proposes changes and checks a selected solution within explicit limits before the user approves it.

**2. Why use a 3D city?**

Buildings expose measurable properties such as width, height and location. A positional mistake becomes visible as a gap or overlap. The editor can display that consequence alongside the exact calculation.

**3. What is the difference between a macro and a learned rule?**

A macro might record “set width to 48.” A learned rule could double the current width. On a building 20 m wide the two produce 48 m and 40 m respectively. A new input can distinguish them.

**4. Why does one drag create only one demonstration?**

The path depends on mouse speed and frame rate. The committed start and end describe the transformation. Keeping a baseline lets cancellation remove the preview without adding evidence.

**5. Why use TypeScript and Pydantic together?**

TypeScript catches mistakes in client code during development. Pydantic validates real requests at runtime, including requests sent by clients other than the editor.

**6. Why maintain a typed DSL?**

The grammar limits permitted actions and makes the same tree executable, inspectable and potentially translatable to logic. Supporting another operation requires validation, execution, tracing and an explicit decision about symbolic support.

### Synthesis and learning

**7. How do you infer addition and multiplication from examples?**

Derive candidate offsets by subtraction and factors by division where the denominator is valid. Propose executable expressions and run them on every selected input. One example can support both explanations.

**8. What happens when two identical inputs have different labels?**

A deterministic program cannot produce two different results for the same complete input. The interpreter can reuse the prediction and still compare it with both labels. An incompatible task has no fully matching candidate.

**9. How do you prevent accidental changes to other properties?**

Discovery compares predicted changes with the demonstrated change set. A height candidate that also moves the building fails, even if its height is exact.

**10. Why does the question generator group outputs?**

Two different trees can produce the same building. Choosing that building supports every tree in the group. Grouping also means the user sees a meaningful visual choice for each distinct outcome.

**11. What does one bit of information gain mean here?**

With equally likely hypotheses, a clean two-way split into equal groups reduces uncertainty by one bit. Four candidates become two after either answer. The gain is expected over possible answers.

**12. Can active learning always find the user's true rule?**

No. The right rule might be outside the grammar. Several candidates might agree on all safe probes. The system can request a correction through the interface or let the user inspect remaining alternatives.

**13. Why choose a Random Forest over a linear model?**

Decision trees can combine evidence and syntax through thresholds, such as whether a ratio is stable and the candidate multiplies the relevant property. The forest had the highest validation MRR among the three fitted configurations. Its larger artifact is a trade-off.

**14. How did you avoid leakage?**

Keep whole synthetic tasks in one split and exclude hidden probes, labels, task identity and target programs from feature extraction. Validate on separate tasks. Test a held-out intention family to expose sensitivity to distribution change.

**15. Why can a model improve rank and increase total latency?**

Feature extraction and scoring take time. The engine still tests the complete bounded set so clarification sees all survivors. Earlier agreement helps a limited evaluation budget more than a full-pool run.

**16. What happens when the ranking model cannot load?**

The loader validates schema and tree structure. The application falls back to deterministic order on failure. Candidate evaluation still uses the same interpreter and evidence checks.

### Composition, repair and verification

**17. Does sharing a field imply a conflict?**

No. Two readers may be compatible. A shared field with a writer marks a possible interaction. A concrete execution or formal check must establish whether it violates the selected requirement.

**18. How do timing and call order interact?**

Doubling before movement can satisfy the final displacement rule. Immediately after doubling, displacement is still zero. Requesting a check after every block changes the problem and can reject that same program.

**19. Why can touching buildings pass one constraint and fail another?**

Touching creates zero penetration and zero clearance. A no-overlap requirement can pass, while a requirement for a positive gap fails.

**20. What makes a solver witness credible?**

The interpreter must run the proposed inputs and reproduce a failure. Replay helps catch disagreements in scoping, arithmetic and geometry. If the computations disagree, report the discrepancy as unresolved.

**21. Why might solver-assisted repair lose to simple enumeration?**

Building a symbolic model and optimizing it have overhead. A small edit space can expose the right change quickly by enumeration. The recorded 20-task comparison had equal success counts for enumeration and guided repair.

**22. Is the top-ranked repair guaranteed to be optimal?**

No. It has the lowest observed cost among validated candidates under the current weights and search bounds. An untried program or different policy could produce a preferable result.

**23. How does the system protect learned behavior?**

Original definitions keep their versions. Repair can lock learned bodies and replay their linked manual examples and clarifications. Protecting step order is a separate choice, which matters for a reorder repair.

**24. What does UNSAT establish?**

For the Verification Laboratory's failure query, no modeled input can trigger a failure under the encoded conditions. Each mandatory requirement also needs a reachable scope. The result depends on the program version, domain and semantics recorded in the certificate.

**25. Why decline symbolic verification of a scale factor of 1.1?**

That decimal lacks the exact representation required by this translator. An ideal rational model could diverge from the interpreter's arithmetic. A numerical run remains possible and should be labeled as finite testing.

**26. Why can checking a larger domain invalidate a good result?**

The expanded domain admits additional inputs. Doubling 30 m is allowed, while doubling 31 m exceeds the width limit. A mathematical identity alone does not guarantee a legal execution.

### Engineering judgment

**27. Why recheck the city after verifying an isolated repair?**

The real building can be outside the chosen domain and have neighbours absent from the query. Binding a hypothetical role can change how a scoped correction affects protected examples. The preview checks the actual mapping.

**28. How do you avoid a partial write?**

Recompute the preview, check the fingerprint and expected revision, confirm dependencies and consume the preview within the guarded commit path. A failed transaction leaves the prior scene intact. One group ID makes the batch undoable together.

**29. How would you measure rendering performance honestly?**

Report adapter, browser, viewport, quality and workload. Count submitted frames during a specified interaction. Distinguish CPU submissions from displayed frames and JS heap from total memory. The saved Intel measurement cannot establish RTX 4050 performance.

**30. Which improvement would you test first?**

I would vary relative spacing during pair probes. The current common translation keeps separation fixed. Add controlled near-boundary placements and compare missed failures, false rejections and search time on the same held-out cases. Preserve the original run for comparison.

## 12. Practice exercise

Without looking back, draw the data flow from a width edit to a saved certificate. Explain why an answer can eliminate multiple programs, calculate the endpoint of both call orders, and name the first invalid integer input for doubling width. Then explain what the real city preview still has to check. If you can answer those questions using the source files and one measured result, you can defend the complete workflow.

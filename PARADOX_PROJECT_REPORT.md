# PARADOX

## 1. Cover page

**Learning, repairing and verifying executable rules in an interactive 3D city**

Academic and engineering project report

Information Technology, artificial intelligence and software engineering

**Teach it. Break it. Let intelligence rebuild it.**

The reference environment is Harbor District, a reproducible scene of 76 buildings. This report documents the implemented system, its local evaluation and the limits of the available evidence. Software development and documentation used AI assistance.

## 2. Abstract

A user moves a building by its own width. A second lesson doubles the width. Both operations reproduce the demonstrations, yet applying them in that order violates a requirement that displacement equal the final width. PARADOX uses this example to connect learning from demonstrations with the analysis of executable programs. It generates expressions in a restricted language, tests them with a deterministic interpreter, asks questions when predictions disagree and ranks candidates with a trained Random Forest. Users can compose the resulting functions and specify requirements. The system searches for counterexamples, proposes repairs and checks a selected program over explicit input ranges.

On 1,000 regular held-out tasks, the first forest-ranked candidate matched the demonstrations and four hidden probes in 962 cases. On a separate split containing unfamiliar scale-and-offset intentions, this count fell to 392. Information-gain selection used 49 questions across 30 tasks compared with 74 for random selection. Both recovered 17 intended programs exactly. Guided and deterministic repair each solved 17 of 20 tasks, with lower latency for deterministic enumeration. In 12 formal cases, four verified within scope and five yielded reproducible counterexamples. Two were unsupported and one was inconclusive. These findings show where learning improves the order of search and why independent execution and explicit verification scope remain necessary.

## 3. Keywords

Programming by example, domain-specific languages, active learning, information gain, Random Forest, program composition, counterexamples, automated repair, satisfiability modulo theories, WebGL.

## 4. Table of contents

| Sections | Subject |
| --- | --- |
| 1–4 | Cover, abstract, keywords and contents |
| 5–9 | Introduction, motivation, problem, alternatives and literature |
| 10–14 | Proposed system, objectives, scope, requirements and technologies |
| 15–18 | Architecture, workflow, modules and database |
| 19–25 | Language, synthesis, active learning, data and ranking models |
| 26–33 | Composition, geometry, constraint solving, repair and verification |
| 34–38 | Rendering, development history, implementation and algorithms |
| 39–42 | Evaluation, test cases, comparative results and screenshots |
| 43–48 | Applications, trade-offs, contribution, future work and references |

## 5. Introduction

A building editor provides a useful laboratory for investigating how software learns a rule. Every edit has a visible interpretation and a precise numerical representation. A single height change from 20 m to 40 m could mean “set to 40”, “add 20” or “double the current height”. These alternatives predict different results at 30 m. An editor that exposes those predictions gives the user a practical way to specify intent.

PARADOX follows a rule beyond its first successful execution. The user can store it as a versioned function, reuse it, observe how another function changes its inputs and evaluate a repair. A saved result connects the original teaching evidence to an executable program that another engineer can inspect.

## 6. Background and motivation

Repetitive transformation tasks often combine a small number of operations with contextual rules. The same instruction to expand a building may have different consequences depending on its dimensions, nearby buildings and the order of earlier edits. A user can demonstrate the local transformation more easily than they can enumerate its interactions. Conversely, an engineer can express a global requirement such as a 5 m clearance without specifying how to achieve it.

The project separates these two sources of information. Demonstrations constrain candidate programs. Explicit requirements constrain their behavior, including behavior on inputs the teacher never supplied. If they conflict, visualized alternatives let the teacher decide which changes are acceptable.

## 7. Problem statement

Given examples of valid building states before and after an edit, find executable programs that reproduce all examples while preserving unrelated fields. If more than one program survives, select a useful hypothetical input and ask the user to choose its outcome. Given a composition of selected functions, an input domain and explicit requirements, find a reproducible violation or report the limits of the search. For a confirmed failure, propose small permitted changes that satisfy mandatory requirements and preserve protected evidence.

The central engineering problem is maintaining the meaning of each claim. A program can match every observed edit yet generalize incorrectly. A repair can remove the first violation yet fail elsewhere. An operation can satisfy a relation algebraically while producing a value outside the editor's legal range.

## 8. Existing approaches and limitations

| Approach | Useful property | Limitation in this task |
| --- | --- | --- |
| Absolute replay | Repeats an observed final value | Loses a dependency on the starting width |
| Delta replay | Repeats the observed change | A fixed shift cannot follow varying widths |
| Hand-authored rules | Make operations explicit | Require the user to supply expressions and ordering |
| Statistical ranking | Can bring promising programs forward | Depends on the training distribution and candidate coverage |
| Symbolic verification | Can exclude failures in an encoded domain | Requires faithful arithmetic, geometry and execution models |

The macro comparisons in Section 41 use two precisely defined replay policies. They do not characterize every commercial design or automation product.

## 9. Literature review

Gulwani demonstrated that an example-driven spreadsheet system can synthesize executable expressions, rank competing interpretations and ask for additional outputs [1]. PARADOX adopts the interaction pattern in a numerical setting. A transformation must preserve the identity of a building and fields unrelated to the edit.

Bickford Smith and colleagues studied information gain in prediction space [2]. PARADOX uses a simpler finite setting. An equal-weight set of programs replaces a learned posterior over model parameters. The system groups programs by identical predicted outcomes and chooses a question whose possible answers divide the set effectively.

Breiman's Random Forest combines randomized trees [3]. Kalyan and colleagues studied learned guidance for deductive synthesis [4]. Together these works motivate experimenting with a learned ordering while retaining executable candidates. PARADOX trains a small tree ensemble with scikit-learn [5] and measures rank under a fixed evaluation budget. It does not implement the neural deductive search of [4].

Solar-Lezama and colleagues described a synthesis process that adds counterexamples to refine a program sketch [6]. PARADOX uses a bounded adaptation. It gives previously failing probes priority when testing later edits within a fixed pool. A separate verification step uses the satisfiability modulo theories solver Z3 described by de Moura and Bjørner [7]. This distinction matters because a finite probe pool can miss a failing input.

## 10. Proposed system

The system stores manual edits as pairs of states. A symbolic enumerator constructs programs from the observed values, and the trained ranker orders the proposals. The interpreter checks the complete set against the evidence. A question engine helps the teacher distinguish remaining hypotheses. The teacher selects a program and saves a function version.

The composition editor exposes the order of reads and writes. A constraint evaluator compares outcomes against requirements. A confirmed counterexample becomes a concrete input to a repair search. The user can examine the proposed changes, run formal or numerical verification, and preview the chosen repair in the real scene. The city changes only through a separate approval operation.

## 11. Project objectives

1. Capture reproducible edits and distinguish them from previews, history navigation and program execution.
2. Learn executable rules and quantify the residual ambiguity of finite examples.
3. Compare question selection and ranking strategies under common task definitions.
4. Find and replay failures in composed programs, including spacing violations.
5. Generate explainable repairs without silently changing learned definitions.
6. Distinguish a finite test result from a formal conclusion about a declared domain.
7. Preserve the working scene during analysis and revalidate state before committing a repair.

## 12. Scope

The reference world uses metres for dimensions and horizontal coordinates, and degrees for orientation. It models buildings with rectangular ground footprints. Complex visual facades do not change that footprint model. Teaching covers numerical transformations on height, width, depth, X, Z and rotation. The executable language also includes branching and sequencing. Discovery covers a bounded subset of that language.

The study evaluates synthetic transformation tasks, prepared examples and automated interaction scenarios. It includes no field trial with architects, regulatory assessment or measured human learning study. Spatial results describe the implemented planar geometry. They convey no construction approval.

## 13. Hardware and software requirements

The release runs a local Python service and serves a compiled web editor. The recommended Windows setup uses Python 3.14, uv, Node.js 22.12 or later and npm. A hardware-accelerated WebGL 2 browser is required for the 3D interface. Installation needs network access for dependencies. The bundled ranking model runs without training, a paid inference service or a server GPU.

The performance run used Windows build 10.0.26300, Intel Core 5 210H, 12 logical CPUs, 15.6 GiB RAM and Intel Graphics via ANGLE D3D11. Chrome 159.0.8154.107 ran headless at 1440 × 900, device scale 1, Balanced quality. This describes one measured configuration. Minimum memory, clean-device installation and RTX 4050 performance were not established.

## 14. Technology stack

| Layer | Components and responsibilities |
| --- | --- |
| Interface | TypeScript, React, Zustand, CSS, Tailwind CSS, Lucide icons and Inter typography |
| Graphics | Three.js, React Three Fiber, Drei, WebGL 2, shared geometry and shaders |
| Build and testing | Node.js, npm, Vite, TypeScript compiler, tsx, Playwright Core and Chrome |
| Service | Python, FastAPI, Pydantic models, Uvicorn and SQLite |
| Intelligence | Typed expression trees, deterministic interpreter, symbolic enumeration, entropy scoring and JSON tree inference |
| Offline experiments | NumPy, SciPy, scikit-learn, joblib and threadpoolctl |
| Verification and QA | Z3, pytest, FastAPI TestClient and browser integration checks |

Exact Python pins are recorded in `backend/requirements.txt` and `backend/requirements-ml.txt`. The browser dependency closure is recorded in `frontend/package-lock.json`.

## 15. System architecture

The editor, program execution and persistent records have distinct responsibilities. The browser presents choices and renders immutable snapshots. The service owns program interpretation, solver queries, validation and commits. The offline pipeline contributes one fitted model artifact. Its training records stay outside the working project.

```text
                 React editor and Three.js viewport
                    | commands        ^ snapshots
                    v                 |
                  FastAPI and Pydantic models
                    |                 |
          +---------+-----------------+--------+
          |                 |                  |
   Rule discovery     Function library    Requirements
   Active learning    and composition     and repair
          |                 |                  |
          +--------- Typed DSL interpreter ----+
                            |                  |
                    Replay and evidence    Z3 queries
                            |
                   SQLite project records

   Offline scikit-learn training -> JSON ranker -> discovery
```

This separation permits the same test to run headlessly against the service or interactively in the city. A rendered position is a view of an outcome. The numerical check uses building data, independent of camera position and display resolution.

## 16. Workflow diagram

```text
Manual edits -> select evidence -> generate and rank
                                           |
                                   interpret examples
                                           |
         clarify and filter <- several valid programs
                  |                        |
                  +-----> select a rule <--+
                                |
                      save versioned functions
                                |
                 compose -> specify requirements
                                |
                 search for a failing input
                                |
                  replay a confirmed failure
                                |
                 generate and compare repairs
                                |
                 test or verify selected repair
                                |
              preview mapped targets and neighbors
                                |
          cancel without edits / approve and commit
```

A failed query can end with no suitable program. A teacher can correct an intended outcome or provide more evidence. An unsupported solver translation leaves the user free to run numerical tests. A verified hypothetical repair must still pass a fresh city preview.

## 17. Module responsibilities

| Module | Main implementation | Input and output |
| --- | --- | --- |
| Scene editing | `frontend/src/store.ts`, `recorder.ts` | Converts completed edits into before and after snapshots |
| Rule Laboratory | `frontend/src/lab/`, `backend/app/dsl/` | Validates a typed program and returns predicted changes and steps |
| Intelligence Studio | `intelligence/enumeration.py`, `engine.py` | Generates programs and records matches, invalid executions and rejections |
| Clarification | `intelligence/questions.py`, `active.py` | Chooses a probe, groups predictions and updates surviving programs |
| ML Laboratory | `intelligence/ml/`, `ModelLab.tsx` | Scores programs and exposes ranking order, time and model information |
| Function DNA | `dna.py`, `dna_store.py`, `compositions.py` | Stores reusable versions, resolves arguments and expands ordered calls |
| Paradox Chamber | `paradox/engine.py`, `constraints.py`, `symbolic.py` | Returns measurements, replayable witnesses and bounded conclusions |
| Repair Multiverse | `repair/generate.py`, `search.py`, `validation.py` | Produces intervention choices with costs, evidence and rejection reasons |
| Verification Laboratory | `verification.py`, `verification_routes.py` | Checks a frozen subject and stores a scoped certificate |
| Approval | `repair/approval.py`, `store.py` | Revalidates the preview and commits an undoable group |

Python paths in this and subsequent tables are relative to `backend/app/` unless a longer path is given. Browser paths are relative to `frontend/src/`.

## 18. Database design

SQLite stores one working scene per database. The schema combines relational keys for versions and associations with validated JSON snapshots for nested programs and traces. A single project file simplifies local startup and backup. Large histories increase the work needed to load and save the scene.

| Tables | Purpose and identity |
| --- | --- |
| `scene` | Current revision, buildings and chronological edit log |
| `programs`, `traces` | Named programs and recent execution records, each addressed by ID |
| `teaching_sessions`, `discovered_rules` | Teaching revision and saved rule linked to supporting evidence |
| `active_sessions` | Versioned session state, answers and remaining hypotheses |
| `dna_functions`, `dna_references` | Function versions and references to pinned calls |
| `requirements`, `analyses` | Versioned constraints and frozen analysis reports |
| `repair_runs`, `repair_versions` | Search context, candidate decisions and named repair versions |
| `repair_previews`, `repair_applications` | Target binding, result fingerprint and consumed preview history |
| `verification_reports` | Subject, timestamp, status and certificate data |

A preview can outlive the edit that produced it. Approval recomputes the result and compares the saved revision, dependency versions and preview fingerprint. The transaction consumes the preview, records its application and saves one group of program actions. Any failure rolls back the write. A single undo reverses the whole group. The recorder excludes program applications and history navigation from manual teaching.

## 19. Domain-specific language and interpreter

The wire format is a typed JSON tree. Expressions read a current building property or combine numbers using addition, subtraction, multiplication and division. Predicates compare values, test a category or combine conditions. Instructions assign a dimension or color, set position, move, rotate, scale, branch or run a sequence. The following pseudocode represents two valid instruction orders.

```text
Order A                    Order B
MOVE(width, 0)             SET_WIDTH(width × 2)
SET_WIDTH(width × 2)       MOVE(width, 0)
```

The interpreter evaluates a sequence against successive states. Both coordinate expressions in one movement use the state before that instruction. Boolean operators short-circuit. The selected conditional branch alone executes. The validator checks both branches structurally. It accepts at most 64 instructions, 256 nodes and 16 nested levels. A constant or intermediate arithmetic value may have absolute magnitude at most 1,000,000.

Each assignment must fit the building bounds before rounding to six decimal places. Width and depth range from 6 to 60 m, height from 4 to 180 m, horizontal coordinates from −230 to 230 m and rotation from −360 to 360 degrees. Division by zero or an invalid dimension aborts execution. The interpreter does not evaluate arbitrary source text.

## 20. Symbolic program synthesis

For a demonstration with input value x and output y, the enumerator considers y, the difference y − x and the ratio y / x where defined. It can also read other properties, derive movement from dimensions and construct short arithmetic combinations. Two distinct inputs can supply a slope for an affine expression. Such constants propose syntax. The interpreter decides which hypotheses survive.

```text
Input: selected manual edits E
Reject unsupported fields and action categories.
Generate distinct typed candidates up to the budget.
Optionally order the pool with the frozen model.
For each candidate P and each pair (a, b) in E:
    Run P on a and collect the predicted state.
    Compare the edited fields and every preserved field.
    Record mismatches and execution failures.
Retain every distinct P that satisfies the entire set.
```

The discovery limits are 24 examples, 384 candidates, 6,144 example checks, 11 nodes and depth 5 for the smaller generated grammar. Full DSL validation has separate limits. The system can miss a valid rule outside the generated set. When several surviving programs agree on the examples, a tie cannot establish intent.

## 21. Active learning and information gain

Let N be the number of surviving programs. For a hypothetical building, group the outputs into distinct alternatives with group sizes n₁ through nₖ. Each survivor has equal prior weight. The current uncertainty is log₂ N bits. After observing alternative i, the remaining uncertainty is log₂ nᵢ. The expected reduction is

**Gain = log₂ N − Σᵢ (nᵢ / N) log₂ nᵢ.**

For example, a 2–2 split among four hypotheses gives one bit. A 3–1 split gives approximately 0.811 bits. The first question is preferable when the other conditions are equal. The engine examines up to 40 inputs, excludes invalid comparisons and prefers readable outcomes on ties. It can skip a question, undo the previous answer or accept a corrected outcome. A correction can trigger a fresh bounded search.

The displayed alternatives come from interpreter executions. A session version and a question identifier prevent an answer from being applied to a newer question. Answers stay separate from the scene. If all useful questions have been exhausted, multiple consistent programs may remain.

## 22. Synthetic dataset generation

The offline generator uses seed 4050 and separate random streams for intended programs, examples and hidden probes. Each of ten families contributes 1,000 tasks. Transformations include offsets, scaling, division, assignment, cross-property arithmetic, movement and nested scale-and-offset intentions. Each task uses one to three demonstrations and four distinct valid probe inputs. Intended programs produce the outputs through the same interpreter used by the application.

Each candidate receives a label. Agreement requires a match on every example and probe. A spurious program fits the examples but misses at least one probe. An incorrect program executes but disagrees on the demonstrations. An invalid program fails during demonstration execution. The intended program is never injected into the pool to guarantee success.

| Split | Tasks | Candidate rows | Tasks with no agreement |
| --- | ---: | ---: | ---: |
| Training | 7,000 | 992,701 | 116 |
| Validation | 1,000 | 142,366 | 14 |
| Regular test | 1,000 | 141,217 | 15 |
| Held-out affine intentions | 1,000 | 118,954 | 331 |
| Total | 10,000 | 1,395,238 | 476 |

All candidates belonging to one task share a split. The affine test reserves a family of intended programs. An affine expression may still occur among alternative candidates during training. That distinction limits how strongly the experiment can establish structural generalization. The synthetic generation process uses no personal demonstration history.

## 23. Preprocessing and feature engineering

The same extractor serves training and inference. Its 61 features comprise 21 structural measures, 21 summaries of visible examples and 19 measures relating a candidate's syntax to the examples. Examples include tree depth, operator counts, property reads, fixed outputs, common differences, ratio coverage and whether changes correspond to another property.

Features omit the intended tree, unseen outputs, task family, identifiers, split, labels and results of verification. The audit records stay separate from the feature matrix. Candidate groups retain task boundaries. This prevents one task's competing programs from appearing on both sides of a train/test split.

Only 12,988 of the full 1,395,238 rows achieved agreement. The training sampler retains every training agreement and draws up to eight examples per negative category per task. The fitted sample has 149,943 rows, including 9,558 agreements, 29,810 spurious, 54,703 incorrect and 55,872 invalid programs. Validation and testing retain the complete pools.

## 24. Model training and Random Forest inference

The supervised target is agreement versus the other three labels. Logistic Regression uses standardized features with scaling fitted only on training rows. The Random Forest contains 24 trees with depth at most nine and a minimum of four samples per leaf. Gradient Boosting uses 48 trees of depth at most three with learning rate 0.13 and at least six samples per leaf. Training used Python 3.14.3, NumPy 2.5.5 and scikit-learn 1.10.0.

The selected forest is exported as a 131,878-byte JSON artifact. Inference follows each tree's feature thresholds and combines the tree outputs to produce an ordering score. A stable sort preserves the order of ties. If the model is unavailable or incompatible, symbolic search remains usable. All candidates still face the same interpreter checks. An ordering score never authorizes a change to the city.

## 25. Model selection and validation

On each task, the rank of the first agreeing program determines whether the candidate list contains a hit in its first k positions. A miss contributes zero to reciprocal rank. These are retrieval measures. They do not measure classifier accuracy on individual rows.

| Validation method | Top 1 | Top 5 | MRR | Median rank time |
| --- | ---: | ---: | ---: | ---: |
| Symbolic order | 16.6% | 30.1% | 0.268056 | No fitted stage |
| Logistic Regression | 93.8% | 98.6% | 0.958750 | 1.123 ms |
| Random Forest | 95.4% | 98.6% | 0.967750 | 1.928 ms |
| Gradient Boosting | 95.4% | 98.6% | 0.967667 | 1.960 ms |

The selection criterion was MRR + 0.25 × recovery at ten, subject to 2 MiB and 25 ms median ranking limits. Within 0.003 of the highest utility, lower measured latency won, followed by smaller model size. The forest narrowly led Gradient Boosting and was slightly faster in this run. Logistic Regression was smaller and faster but fell outside the quality margin. The held-out tests in Section 41 were reserved for evaluation after this choice.

## 26. Function composition and dependency analysis

A saved function stores its executable tree, provenance, parameters and version. A composition pins each call to a version and associates arguments with declared parameter sites. The compiler resolves nested calls into executable blocks. The system tracks which properties each block reads and writes. A shared property signals a potential interaction when at least one block writes it.

Consider initial width w = 20 and position x = 10. Movement reads w and adds it to x. Expansion writes 2w. Reversing these operations changes the movement input and therefore its result.

| Order | State after step 1 | Final state | Displacement |
| --- | --- | --- | ---: |
| Move, expand | X 30, width 20 | X 30, width 40 | 20 m |
| Expand, move | X 10, width 40 | X 50, width 40 | 40 m |

The static dependency identifies the relevant pair. Only execution against the selected requirement determines whether either order is acceptable. If the user required displacement by the original width, the first order would be appropriate.

## 27. Constraint evaluation

A requirement specifies a scope, relation and evaluation time. Scope can cover the scene, an explicit group or an input category. Timing can mean the final state or every expanded execution block. Nested steps within a conditional form part of that block. The evaluator checks preservation, numeric limits, position, footprint boundaries, restricted regions, spacing, overlap, displacement and supported height expressions.

For a minimum clearance r and measured distance d, violation magnitude is max(0, r − d). For displacement by final width, it is the absolute difference between horizontal displacement magnitude and final width. Numerical deviations up to 0.000001 fall within tolerance. Each observation includes the affected IDs, step and comparison. An inapplicable scope does not count as successful evidence.

## 28. Computational geometry

The service projects each building onto the horizontal X/Z plane. For two axis-aligned rectangles, let Δx and Δz be center differences, w the widths and d the depths. The nonnegative edge gaps are

```text
gx = max(0, |Δx| − (w₁ + w₂) / 2)
gz = max(0, |Δz| − (d₁ + d₂) / 2)
clearance = sqrt(gx² + gz²)
```

A zero distance can mean either contact or overlap. The engine separately computes penetration. For rotated rectangles it projects both shapes onto the two local axes of each rectangle. A separating axis rules out positive penetration. Intersecting footprints produce a clipped polygon. Disjoint footprints use the nearest vertex and edge pair to construct the distance line. These calculations supply the visible overlays.

Two buildings of width 20 m with aligned centers 30 m apart begin with a 10 m gap. Scaling both widths by 1.5 reduces it to zero. A minimum of 5 m can be recovered with widths of 25 m at the same centers or widths of 30 m and a separation of 35 m. The latter admits a single move of 5 m or a shared move of 2.5 m each.

## 29. Z3 symbolic solving

A satisfiability modulo theories solver checks whether symbolic variables can take values that satisfy a set of logical and arithmetic constraints [7]. PARADOX uses integer input ranges for one or two roles. Each role fixes IDs, names and starting colors. Category choices determine material. Call arguments are fixed after range validation.

The symbolic interpreter updates expressions as the sequence advances. A branch yields a conditional expression for each property it may change. Guards restrict arithmetic and assignment checks to reachable operations, including short-circuit predicates. Symbols for intermediate values represent exact arithmetic. The supported constants, reciprocals and intermediates must be multiples of 1/64, with conservative bounds on fractional precision.

This subset matters because the concrete interpreter rounds assignments to six decimal places. A supported dyadic value is representable in binary and unchanged by that decimal rounding within the enforced magnitude limits. The formal translation declines unsupported denominators, variable divisors and spatial checks on rotated footprints. A numerical test can still evaluate many of those cases.

## 30. Counterexample generation

The Paradox Chamber offers seeded random sampling, deterministic boundary search and symbolic search. A boundary search proposes extremes, intermediate values and points near relevant thresholds. A solver can instead search for a satisfying assignment of a violation formula. A solver witness is converted into a building state and replayed through the deterministic interpreter. The report preserves the input and observed failure.

The Phase 7 search can switch from an unsupported symbolic translation to identified boundary testing. Its positive symbolic exclusion covers the domain of successful executions. Missing failures in a random campaign cannot establish such an exclusion. The Verification Laboratory in Section 33 also checks whether programs are defined throughout the specified domain and reports unsupported translations explicitly.

## 31. Automated program repair

A repair request identifies a confirmed report and the violated observation to address. The service reproduces the original execution, resolves protected examples and checks current function and constraint versions. The policy can lock operations, their order, movement, resizing or particular output fields. A property lock compares against the failing program's output. To require the original input value instead, the user adds a preservation requirement.

Repair proposals include reordering blocks, adjusting parameters or literals, replacing expressions, inserting conditional limits, adding corrective operations and combining edits. Search retains the original function definitions. All candidates use the same DSL interpreter as the teaching workflow.

The guided strategy considers relevant dependencies and local solver proposals. It tests candidates on the original witness and additional inputs. When a probe rejects one candidate, the system can check that probe earlier on later candidates. This accelerates some rejections without making the finite pool exhaustive. By default the search tests at most 48 candidates, requests eight additional probes and permits 6,000 ms with a 700 ms local solver allocation. The benchmark in Section 41 uses smaller shared candidate and probe budgets.

## 32. Repair ranking and optimization

Hard conditions precede ranking. A candidate must satisfy applicable requirements, preserve protected evidence, survive independent interpreter replay and complete the requested tests. Rejected and provisionally checked candidates cannot be applied. With default weights, the cost for a validated candidate is

**Cost = program edits + 2 × geometry change + parameter change + 0.5 × complexity growth + preference penalties.**

Program edits count changed bodies, insertions and order inversions. Geometry includes displacement relative to building size, relative changes in dimensions and rotation normalized to a full turn. Literal shifts are normalized by a declared range or by the old magnitude with a lower bound. Complexity counts positive growth in syntax nodes divided by ten. These terms make different kinds of intervention comparable under an explicit policy.

For supported snapshots of up to eight buildings, a local Z3 query can vary a parameter or propose corrections along one dimension or axis. It minimizes absolute change on a 1/64 grid for the particular query. Other requirements, evidence and independent probes can subsequently reject the proposal. The best tested repair has no guarantee of global minimality.

## 33. Mathematical verification

Let D be the declared input domain, P the selected program and R the conjunction of applicable requirements and property locks at the specified steps. The formal query asks whether there exists an input b in D such that execution of P on b is undefined or R fails. Protected demonstrations and clarifications undergo a separate finite replay before the formal query.

For the reordered program, positive width w becomes 2w and X becomes x + 2w. Thus the displacement magnitude equals the final width. For w in 6…30 and x in −60…60, the new width is at most 60 and X lies in −48…120. Both assignments stay within the editor limits. Increasing the width upper bound to 31 admits a counterexample with proposed width 62. The equality alone would miss that execution error.

| Verdict | Evidence required |
| --- | --- |
| Formally verified within supported domain | Unsatisfiable failure query and a reachable scope for every mandatory requirement |
| Confirmed counterexample | Solver witness and repeated matching interpreter failure |
| Passed declared test cases | All planned numerical cases passed with requirement coverage |
| Requirement violated | Failed evidence replay or reproduced numerical failure |
| Inconclusive | Empty scope, timeout, unknown result or replay discrepancy |
| Unsupported | Translation or scope outside the supported semantics |

The default numerical run uses the lower and upper corners and seeded samples for a total of 64 inputs. A larger city repair can be checked on its original snapshot. A stored certificate includes version references, domain, operations, evidence, method, solver outcome, counts, timing and any relevant trace. Changed dependencies or altered declared scope can mark a historical certificate stale. Exported JSON describes the state when downloaded. It carries no authority to modify a city.

## 34. Interactive 3D rendering

The seeded district contains 12 skyscrapers, 39 residential buildings and 25 commercial buildings. Streets, cars, parks, vegetation and waterfront elements provide spatial context. The browser renders repeating parts with instanced meshes. A procedural shader provides windows, trim, panels and reflections. Cached directional shadows and local contact textures reduce repeated lighting work. Quality settings adjust shadow resolution and device pixel ratio.

The viewport renders on demand. Camera motion, a staged operation or a selection change requests updated frames. During an edit, the visual preview remains separate from the committed scene. Teaching records the completed action. This avoids treating every pointer movement as another training example.

## 35. Alternative realities

The comparison workspace shows the input, violating output and proposed repair. A second generated alternative can replace the input pane. Scissored viewports share an orthographic camera and one WebGL canvas. The application renders the measured roles and retains the working city behind the dialog. An expanded view and comparison divider help inspect smaller geometric differences.

Cyan marks proposed geometry. Crimson and emerald distinguish violated and satisfied observations. Violet identifies alternatives. Amber draws attention to changed properties. An interpolated display transition represents movement, rotation or resizing between real snapshots. Numerical readouts come from the recorded program states. The user can inspect the cost and trace before requesting a preview on named city targets.

## 36. Development history

The phases below describe engineering milestones recorded in the project reports. They do not imply twelve separate source-control commits.

| Phase | Delivered capability | Evidence |
| --- | --- | --- |
| 1 | Harbor District, direct edits and persistence | Seeded 76-building scene and browser interaction tests |
| 2 | Typed language, arithmetic, conditions and sequences | Execution traces, preview isolation and grouped undo |
| 3 | Discovery from examples | Ambiguity, contradictory inputs and unseen-value tests |
| 4 | Active clarification | Paired question-selection study and session restoration |
| 5 | Learned ordering | Frozen forest, held-out task records and fallback checks |
| 6 | Versioned function composition | Both orders, playback and dependency checks |
| 7 | Failure analysis | Geometry checks, symbolic and sampled witnesses |
| 8 | Automated repair | Protected evidence, policy and atomic approval tests |
| 9 | Scoped verification | Failure queries, witness replay and certificate persistence |
| 10 | Comparative 3D views | Linked camera, divider, playback and selection tests |
| 11 | Consolidated benchmarking | Seven experiments with machine-readable records |
| 12 | Local release and portfolio | Regression, database migration check and release audit |

## 37. Implementation methodology

The project extended one editor and one interpreter in stages. Each stage introduced a falsifiable test before its output was used by the next stage. For example, a solver only supplies a prospective input until the interpreter reproduces the failure. A repair remains a proposal until current requirements and the bound city targets are checked.

The implementation separated offline learning from live inference, used explicit versions for mutable definitions and exercised destructive operations against temporary databases. One regression showed the cost of mixing whole-scene and input-generation responsibilities. Passing an entire district into a Cartesian probe generator exhausted memory. The corrected search varies one affected role within the retained city. The hypothetical generator rejects oversized template sets before producing combinations.

## 38. Algorithms, formulas and cost

Let C denote candidate count, E the number of examples and L the maximum number of visited syntax nodes per execution. A complete demonstration pass takes at most order C × E × L interpreter work, before ranking and bookkeeping. Scoring a forest with T trees of depth h costs order C × T × h after feature extraction. Sorting adds order C log C. If the system checks the full pool, ranking can increase total latency even when the first useful program moves forward.

For Q question inputs and N current hypotheses, computing predictions costs order Q × N × L. Grouping equivalent outputs by scanning existing groups can add order Q × N² comparisons. For B buildings, checking all distinct unordered pairs entails B(B − 1)/2 comparisons per spatial requirement at one step. Harbor District therefore has 2,850 possible pairs. Explicit scopes and budgets bound the work. These expressions do not predict Z3 solve time.

For M tasks, let rᵢ be the rank of the first agreeing candidate on task i. Define its reciprocal as zero for a miss. The mean reciprocal rank is the sum of these reciprocals divided by M. Top-k recovery is the number of tasks with a hit at or before position k divided by M. For ranks 1, 2 and a miss, MRR equals 0.5 while top-1 recovery is one third. Neither statistic estimates the likelihood that the user intended a particular rule.

## 39. Software testing methodology

The test strategy separates software correctness from experimental performance. Unit tests check tree validation, arithmetic, conditions, grouping, footprints and protected fields. API tests use isolated SQLite files to test version conflicts, transaction rollback, stale approvals and restoration. Browser checks exercise WebGL rendering, pointer interaction, controls, previews and downloads. A continuous integration scenario links the actual learning and verification modules without substituting recorded answers for engine outputs.

The experimental studies use task-level splits, deterministic seeds and matched inputs within each comparison. The regular and unfamiliar-intention splits remain separate. A task without a matching candidate remains in the denominator. Where a latency is conditional on success, that condition is stated. Historical logs were reused when their method and software remained applicable. No new model fitting was required for this report.

## 40. Test cases and observed results

The Phase 12 local acceptance record reports 254 passing backend tests in 52.76 seconds, 19 passing frontend unit tests and 37 passing browser workflow checkpoints. Python and frontend unit suites recorded zero failures and zero skips. TypeScript checking and the Vite production build succeeded. A separate local startup check preserved all ten pre-existing SQLite tables when adding five repair and verification tables. These figures describe the recorded local baseline. The release audit documents subsequent packaging and deployment checks separately.

| Case | Expected behavior | Recorded outcome |
| --- | --- | --- |
| Illegal arithmetic | Reject division by zero before committing | API rejection and unchanged scene |
| Single height example | Keep multiple consistent interpretations | Doubling, fixed addition and constant assignment survived |
| Second height example | Eliminate incompatible hypotheses | Inconsistent fixed and additive rules were rejected |
| Learned sequence | Preserve demonstrations through repair | Three manual edits and one clarification replayed |
| Locked spatial conflict | Refuse unpermitted geometry changes | No selectable repair remained |
| Height cap at every step | Identify a temporary violation | Intermediate height 100 m failed a 50 m cap despite final height 30 m |
| Repaired width 6…30 | Exclude a failure in the declared domain | Z3 returned unsatisfiable |
| Width extended to 31 | Detect an illegal assignment | The interpreter reproduced the failure |
| Stale or denied approval | Keep the city intact | Rejected request and no committed edits |
| Approved group | Support undo, redo, save and reload | Browser checks restored and reapplied the group |

The continuous scenario in `backend/tests/test_flagship.py` creates a fresh city, records lessons, requests ML-guided discovery, answers an automatically generated question and saves the functions. It composes them, discovers a witness, rejects a locked policy and verifies the generated reorder. It then tests refusal and explicit approval on an unseen building. Reopening the isolated database recovers the applied result and certificate.

The subsequent release audit passed 259 Python tests, including five additional public-mode tests. A separate walkthrough resumed a saved demo database. On the generated witness, displacement was 6 m and the requirement was 12 m. Two of three proposed repairs passed. The selected reorder had cost 2, passed eight probes and preserved three manual edits and two clarification answers. The formal failure query returned unsatisfiable within the declared domain. On a different city input, the preview changed width from 25 to 50 m and X from 16 to 66 m. Cancelling preserved the scene. The solver witness, the city preview and the illustrative 20 m example in Section 26 are three distinct inputs.

## 41. Benchmark results and comparison graphs

### A. Symbolic synthesis and macro replay

Each macro emits one program based on the last observed assignment or difference. Both symbolic policies use the complete generated pool. The comparison asks whether one selected program agrees on all four hidden probes. A successful program may differ syntactically from the generator's intended tree.

| Selection | Regular hits out of 1,000 | Affine hits out of 1,000 |
| --- | ---: | ---: |
| Last absolute value | 111 | 0 |
| Last difference | 222 | 0 |
| First consistent | 669 | 669 |
| Simplest consistent | 754 | 669 |

```text
Regular tasks passing all hidden probes
Each # represents about 50 tasks.
Absolute     ##                111
Difference   ####              222
First        #############     669
Simplest     ###############   754
```

The simplest consistent rule matched the exact tree in 744 regular tasks and all probes in 754. This difference illustrates why syntax recovery and sampled behavior need separate measures. The macro policies each evaluated 1,000 candidates per split. Full symbolic search evaluated 141,217 regular and 118,954 affine candidates. The methods used different amounts of computation. Their timing records come from separate runs.

### B. Active learning

On 30 paired synthetic tasks, the random selector required 74 questions, and information gain required 49. The reduction was 25 questions, or 33.8%. Both eliminated 768 hypotheses, recovered 17 exact intended programs and left 13 tasks unresolved. Median generation latency for a returned question was 17.25 ms for random choice and 17.12 ms for information gain. The comparison used seed 4050, at most 40 probes per call and eight answers per task.

```text
Total questions across the same 30 tasks
Each # represents about five questions.
Random             ###############   74
Information gain   ##########        49
```

A hidden program answered the questions. This experiment establishes reduced query count on the prepared tasks. It did not measure how quickly a human understands a question or how often a person selects the desired outcome.

### C. Learned program ordering

Each row covers 1,000 held-out tasks. Top-1, top-5 and top-10 are task counts. The final column is median time to generate, order and check the entire candidate set.

| Split and method | Top 1 | Top 5 | Top 10 | MRR | Full ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Regular, random | 7 | 44 | 90 | 0.0471 | 12.488 |
| Regular, symbolic | 167 | 310 | 841 | 0.2709 | 12.123 |
| Regular, forest | 962 | 985 | 985 | 0.9728 | 14.563 |
| Affine, random | 3 | 21 | 41 | 0.0257 | 11.511 |
| Affine, symbolic | 0 | 0 | 1 | 0.0608 | 11.589 |
| Affine, forest | 392 | 649 | 654 | 0.5112 | 13.846 |

```text
First candidate agrees on all examples and probes
Each # represents about 50 tasks.
Regular symbolic   ###                   167
Regular forest     ###################   962
Affine symbolic                            0
Affine forest      ########              392
```

On successful regular tasks the forest needed a mean of 1.03 evaluations to reach agreement, compared with 12.88 in generation order and 62.37 in random order. Median time to the first agreement was 3.454 ms for the forest and 1.832 ms for symbolic order. Feature extraction and scoring explain why fewer candidate evaluations did not guarantee a faster first result. Moreover, 331 affine tasks had no agreeing candidate. No ordering of that fixed pool could recover them.

### D. Counterexample generation

A concrete reference identified 15 failing and five nonfailing tasks. The study used up to 24 sampled inputs, 3,000 ms per search and 1,000 ms for Z3. All reported failures replayed. No solver timeout occurred in this comparison.

| Method | Found out of 15 | Shared subset out of 13 | Inputs tested | Median ms |
| --- | ---: | ---: | ---: | ---: |
| Random | 7 | 6 | 341 | 1.224 |
| Boundary guided | 12 | 10 | 212 | 0.229 |
| Z3 with fallback | 15 | 13 | 17 | 7.120 |

The two unsupported cases involved decimal scaling and rotated footprints. The Z3 route used numerical fallback on those cases. The 17 input evaluations do not count internal solver work. Comparing only the 13 supported failing tasks avoids attributing numerical discoveries to the symbolic engine.

### E. Automated repair

The three methods ran the same ten prepared and ten generated tasks. The cap was 12 candidates and six additional probes per candidate, with 6,000 ms per task and at most 700 ms for guided solver proposals. The random strategy shuffles permitted proposals. Guided search can add Z3 proposals and therefore tests a different subset under the same cap.

| Method | Solved | Candidates | First ms | Total ms | Replay |
| --- | ---: | ---: | ---: | ---: | ---: |
| Random | 16/20 | 160 | 2.580 | 6.205 | 74/74 |
| Enumeration | 17/20 | 160 | 2.331 | 6.691 | 74/74 |
| Guided | 17/20 | 163 | 24.419 | 28.441 | 77/77 |

First times are medians among successes. Total times are medians across all tasks. Mean cost over the 16 common successes was 1.682 for random and 1.666 for both other methods. The accepted alternatives preserved all applicable evidence checks, seven for random and nine for each other method. All three missed locked placement and size, district combined with clearance, and protected expansion. The extra random miss exhausted its budget. Guided search produced three winning Z3 proposals but did not improve the aggregate success rate or shared cost over enumeration.

### F. Verification

Of 12 cases, ten admitted a symbolic translation. Four verified, five yielded confirmed counterexamples and one had an unreachable scope. Two unsupported cases involved a decimal factor and rotated footprints. The corresponding numerical runs produced five passing suites, six reproduced violations and one inconclusive case. Formal and numerical median engine times were 7.52 ms and 3.31 ms respectively. Neither method timed out. The selected cases deliberately include failures, so treating the fraction of verified programs as a system accuracy would be misleading.

### G. Application performance

The measured browser observed the 76-building scene after 1,669.2 ms. The health and scene endpoints had median loopback latencies of 1.278 and 2.196 ms over 25 warmed requests each. Used JavaScript heap after collection was 7.35 MiB for the city, 10.58 MiB for comparison and 11.40 MiB for preview. The transition from comparison to preview added 0.82 MiB. Heap measurements omit GPU memory and other process allocations.

The city orbit submitted 88.63 frames per second and the comparison orbit submitted 27.47. Comparison playback, including its settling pauses, submitted 23.85. The counters measured framebuffer clears rather than physical display refresh. The comparison view fell below the 60 FPS goal on the tested adapter. No inference about RTX 4050 performance follows from this run.

## 42. Application screenshots

![Figure 1. Harbor District, the inspector and the 76-building scene indicator.](docs/release-harbor.png)

The selected building connects a visible model to typed dimensions and coordinates. The manual editor supplies the before and after states used in learning.

![Figure 2. The Hypothesis Chamber compares predictions for a hypothetical input.](docs/hypothesis-chamber.png)

The teacher compares actual interpreter outcomes. Selecting a prediction filters candidates. This hypothetical action does not change the city.

![Figure 3. Original, violating and repaired movement with measured distances.](docs/release-realities.png)

The failing order displaced the building by 20 m. The proposed order displaced it by 40 m. Both finish at the same width, which makes the difference in execution order visible.

![Figure 4. Verification Laboratory displaying the domain, solver result and reordered program.](docs/release-verification.png)

The unsatisfiable result concerns the displayed query and its declared integer ranges. A program with the same name and different version, arguments or domain requires a fresh check.

## 43. Practical applications

The system provides a classroom exercise in state-dependent computation. Students can predict whether two functions commute, inspect the first divergent state and test a proposed explanation. In an interface design study, the same workspace can illustrate how alternative examples reduce ambiguity. In software engineering, the recorded witness and protected examples can serve as regression inputs for an edited transformation.

A similar architecture could support a constrained layout editor where the underlying operations and acceptance criteria are explicit. Adapting it would require a new domain schema, geometric checks, validated program operations and task-specific evaluation.

## 44. Advantages and limitations

The strongest practical advantage is traceability. A reviewer can examine which edits support a learned rule, which operation caused a failure, which policy excluded a repair and which domain a certificate covers. Version checks and independent previews reduce the risk of applying a stale result.

The evidence has several limits. Synthetic labels use only four unseen probes. Some intended programs do not occur in the bounded pool. Human response burden was not measured. The repair probes for pairs translate an arrangement together and leave relative spacing unchanged. The formal solver supports only one or two roles, restricted arithmetic and axis-aligned footprints for spatial proofs. The local editor uses one working scene per database. Performance measurements cover one short browser run on one adapter.

## 45. Engineering contribution and differentiation

The contribution is the integration of learning, clarification, composition, concrete failure replay, repair and explicit verification scope around a shared executable representation. Each stage can challenge the output of the preceding one. This is useful even when a technique provides no speedup. For example, the forest improved early agreement but increased total evaluation time. Guided repair found valid alternatives without outperforming deterministic enumeration on the paired tasks. These outcomes identify where additional complexity is justified and where a simpler policy remains competitive.

The study evaluates the implementation against internal baselines. It makes no priority claim about inventing the constituent algorithms or outperforming independent systems.

## 46. Future enhancements

1. Expand the learned grammar and measure the fraction of tasks that gain an agreeing candidate before fitting a new ranker.
2. Test active learning with human participants, recording decision time, mistakes and the effect of visually similar outcomes.
3. Vary center separation, relative orientation and independently perturbed dimensions in spatial repair tests.
4. Extend symbolic geometry only after demonstrating correspondence with concrete calculations near contact and tolerance boundaries.
5. Profile long comparison sessions on the target GPU and measure frame-time distributions, GPU memory and recovery after closing a preview.

## 47. Conclusion

The movement example demonstrates why correct local behavior can become incorrect after composition. Reversing two learned calls repairs the displacement relation while retaining both learned definitions. The proof remains conditional on legal execution and explicit ranges. Width 31 is enough to invalidate a broader claim.

The experiments support three conclusions. Choosing informative questions can reduce interactions while leaving unresolved cases. Learned ranking can improve early agreement while increasing runtime. Small repair search spaces may favor deterministic enumeration. By reporting these trade-offs alongside traceable failure cases, PARADOX provides a reproducible way to study how executable rules are learned, questioned and checked.

## 48. References

### Research literature

[1] Gulwani, Sumit. 2011. [Automating String Processing in Spreadsheets Using Input-Output Examples](https://www.microsoft.com/en-us/research/publication/automating-string-processing-spreadsheets-using-input-output-examples/). Proceedings of the ACM Symposium on Principles of Programming Languages.

[2] Bickford Smith, Freddie, Andreas Kirsch, Sebastian Farquhar, Yarin Gal, Adam Foster and Tom Rainforth. 2023. [Prediction-Oriented Bayesian Active Learning](https://proceedings.mlr.press/v206/bickfordsmith23a.html). Proceedings of Machine Learning Research 206, 7331–7348.

[3] Breiman, Leo. 2001. [Random Forests](https://www.stat.berkeley.edu/~breiman/randomforest2001.pdf). Statistics Department, University of California, Berkeley.

[4] Kalyan, Ashwin, Abhishek Mohta, Alex Polozov, Dhruv Batra, Prateek Jain and Sumit Gulwani. 2018. [Neural-Guided Deductive Search for Real-Time Program Synthesis from Examples](https://www.microsoft.com/en-us/research/publication/neural-guided-deductive-search-real-time-program-synthesis-examples/). International Conference on Learning Representations.

[5] Pedregosa, Fabian, et al. 2011. [Scikit-learn: Machine Learning in Python](https://www.jmlr.org/papers/v12/pedregosa11a.html). Journal of Machine Learning Research 12, 2825–2830.

[6] Solar-Lezama, Armando, Liviu Tancau, Rastislav Bodík, Vijay Saraswat and Sanjit Seshia. 2006. [Combinatorial Sketching for Finite Programs](https://people.csail.mit.edu/asolar/papers/Solar-LezamaTBSS06.pdf). Figure 4 describes counterexample-driven synthesis.

[7] de Moura, Leonardo, and Nikolaj Bjørner. 2008. [Z3: An Efficient SMT Solver](https://www.microsoft.com/en-us/research/publication/z3-an-efficient-smt-solver/). Tools and Algorithms for the Construction and Analysis of Systems.

### Project evidence and reproducibility

The project records below provide the numerical evidence used in this report. External publications supply the research background.

- Architecture, language and persistence follow the [project specification](PROJECT_SPEC.md) and [architecture document](ARCHITECTURE.md).
- Data splits, features and validation follow the [model report](ML_MODEL_REPORT.md) and [saved model validation](docs/ml-validation.json).
- Counterexample, repair and certificate semantics follow the [Paradox Engine](PARADOX_ENGINE_SPEC.md), [repair engine](REPAIR_ENGINE_SPEC.md) and [verification engine](VERIFICATION_ENGINE_SPEC.md) specifications.
- Test outcomes follow the [acceptance record](FINAL_TEST_REPORT.md), [Phase 8 checks](TEST_REPORT_PHASE_8.md), [Phase 9 checks](TEST_REPORT_PHASE_9.md) and [Phase 10 checks](TEST_REPORT_PHASE_10.md).
- The [benchmark report](FINAL_BENCHMARK_REPORT.md) provides reproduction commands. Supporting files include the [paired task audit](docs/benchmark-suite.json), [repair trials](docs/repair-benchmark.json), [verification scenarios](docs/verification-benchmark.json) and [performance trace](docs/performance-benchmark.json).

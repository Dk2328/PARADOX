# Explaining PARADOX in an interview

## The short version

“Suppose I change the height of a building from 20 to 40 metres. Did I mean double the height, add twenty, or make every building forty? PARADOX writes small programs that fit the edit. It finds a new example on which those programs disagree and asks me to choose the result. I can combine the programs, ask the computer to find a failure and inspect proposed fixes in 3D. Before I approve a fix, I can check what it guarantees over an explicit range of inputs.”

A macro that repeats “set height to forty” reproduces one action. Here, if the user chooses doubling, a new height of 35 becomes 70. The central challenge is that several programs can explain an observation, and even the intended program can interact badly with another one.

## Walk an engineer through a failure

Take a building with width `w = 20` and X position `x = 10`. The user has taught one rule to move by the current width and another to double it. The requirement says absolute displacement must equal final width.

| Order | First intermediate state (X, width) | Final state (X, width) | Displacement vs required |
| --- | --- | --- | --- |
| Move, expand | (30, 20) | (30, 40) | 20 vs 40 m |
| Expand, move | (10, 40) | (50, 40) | 40 vs 40 m |

The second program satisfies the **final** relationship. After its first step the displacement is still zero. If a requirement applies after every execution block, the same repair fails. Start a technical discussion by asking which timing the user intended.

## Design questions

**Why a small language?** Typed expression trees restrict what a generated program can do. One interpreter validates bounds and produces the trace used for discovery, simulation, repair and replay. New syntax increases the search space and requires a corresponding translation before formal verification can cover it. The manual language supports conditions and sequences. Automatic discovery deliberately searches a smaller grammar.

**Why use machine learning if every candidate still runs?** A trained model can bring useful ideas forward under a limited evaluation budget. Preserving the complete bounded pool protects the ambiguity analysis. The 24-tree forest takes 61 features from the example set and program syntax. An incompatible model falls back to deterministic enumeration. A challenge for a future implementation is adapting the work budget without silently hiding valid alternatives.

**How do you prevent test leakage?** Every candidate for one synthetic task stays in a single split. The ranker sees neither the hidden program nor probe outcomes, identifiers or verification results. The intended expression determines hidden probe labels offline. A regular split shares transformation families with training. A separate set holds out affine intentions. Similar syntax can occur among training alternatives, so that second experiment tests a shift in intended rules.

**What does active learning optimize?** It estimates expected reduction in uncertainty about the surviving program, assuming uniform weights. The engine runs every survivor on a proposed input. If any fails, it excludes the input. Otherwise it groups equivalent outputs, computes information gain and selects a useful question. Structurally different trees can remain tied on every usable probe. The user can choose a survivor or teach another example.

**How can saved functions be edited safely?** Calls pin versions. A learned function carries evidence links. A manual variant can expose a numeric literal as a bounded parameter without rewriting the original. Static read/write dependencies prioritize investigation. Program order still needs concrete execution because a conditional write may never occur.

**How is a counterexample established?** The engine asks for a failing input and runs the returned values through the interpreter. For geometry, the concrete evaluator measures footprints in the ground plane. Two touching 30 m buildings have zero clearance. They can satisfy a no-penetration rule while violating a 5 m spacing rule. A replay disagreement calls the result into question.

**What makes a repair good?** First satisfy applicable constraints, locks, linked evidence and declared probes. Then compare program edit cost, geometric change, parameter variation, extra complexity and soft preferences. The generator tries alternatives such as a reordering or a smaller factor. Guided search promotes a dependency reversal, can add locally optimized solver proposals and checks previously failed probes early. It samples a bounded set. Shared translations of a pair test location dependence but leave its separation unchanged.

**What exactly does verification establish?** For a fixed program and one or two input roles, the formal check asks whether any declared input causes execution failure, violates a protected property or breaks an applicable requirement. A satisfiable violation query yields a candidate witness for replay. An unsatisfiable query also needs nonempty requirement scopes. Protected example snapshots are replayed separately. The certificate identifies inputs, program and requirement versions, semantics and the actual solver result.

An important distinction is **defined execution**. Chamber searches can ask about successful executions only. The Verification Laboratory also checks whether the program can fail to execute. With widths up to 30 m, doubling respects the width ceiling of 60 m. Increase the maximum input to 31 m and the assignment can fail. Formal coverage uses integer input intervals and exactly represented arithmetic with at most six binary fractional places. Rotation in footprint checks or a decimal like 1.1 can require numerical testing.

**Why can a verified repair still be refused in the city?** The actual site might lie outside the declared domain or introduce a neighbour absent from the symbolic query. The preview reruns the programs in the real scene. Approval checks the preview, the scene revision and dependencies under a transaction. A stale change aborts the entire write. Undo works on a complete action group.

## Cost of the main operations

These are worst-case work estimates for the described loops. They exclude networking and rendering. Take a building record as fixed width.

| Operation | Dominant work | Space or scaling consequence |
| --- | --- | --- |
| Check C programs of at most L nodes against D examples | O(CDL) interpreter work plus O(C log C) sorting | Detailed per-example comparisons retain O(CD) records plus O(CL) program data. |
| Rank with T trees of depth H | O(CTH + C log C) after feature extraction | A feature matrix uses O(CF) values for F features. Complete interpreter checking still follows. |
| Choose from P probes with N survivors | O(P(NL + N²)) in the worst case, including linear group lookup and pairwise separation | Retaining useful groups across probes can require O(PN) output and membership records. |
| Evaluate K pair constraints on B buildings after S blocks | O(SKB²) before scope and pair limits | At 76 buildings there are 2,850 unordered pairs per full check. Trace snapshots cost O(SB) plus retained observations. |
| Validate R repair proposals on Q additional probes and E evidence records | Up to R times the cost of the original and repeated replay, Q probe executions and E evidence checks | Early rejection saves work. A failed probe can reject multiple later proposals. |
| Solve a symbolic query | Depends on branches, arithmetic and domain. Encoding size alone cannot predict solve time. | Deadlines bound waiting. Unsupported translations and timeouts stay visible. |

## Evidence worth quoting

| Experiment | Measured result | Interpretation |
| --- | --- | --- |
| [Active learning](TEST_REPORT_PHASE_4.md) | 49 answers with information gain, 74 random, 30 paired tasks. Each recovered 17 programs exactly. | Fewer questions on this sample. Both left 13 ambiguous sessions. |
| [ML ranking](BENCHMARK_REPORT_PHASE_5.md) | Regular test MRR 0.972833 ML, 0.270896 deterministic, 0.047058 random. ML median full search 14.56 ms vs 12.12 ms deterministic. | MRR averages reciprocal rank of the first agreement, using zero on a miss. Higher ranking quality came with higher full-search latency. ML MRR fell to 0.511174 on held-out affine intentions. |
| [Counterexample search](BENCHMARK_REPORT_PHASE_7.md) | On the common supported failures, native Z3 found and replayed 13/13, boundary-guided search found 10/13 and seeded random found 6/13. | Small controlled domains. The separate fallback cases are excluded from these figures. |
| [Repair](BENCHMARK_REPORT_PHASE_8.md) | Random solved 16/20. Enumeration and guided each solved 17/20. Median total latency was 6.69 ms for enumeration and 28.44 ms for guided. | More solver work did not increase recovery over enumeration here. Search can stop without a permitted solution. |

A useful final question is how to test whether these gains transfer to real design work. Collect consented tasks with independent user intent labels, hold out entire projects, compare methods at equal time budgets and report unresolved cases, edit acceptance and rollback rates. The current synthetic and controlled experiments cannot establish those outcomes.

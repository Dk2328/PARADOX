# Symbolic discovery

## Evidence and grammar

The API resolves 1–24 distinct action IDs from the saved scene or a verified working copy. Only manual updates with complete before and after snapshots qualify. Choose one output among height, width, depth and rotation, or a movement in X, Z or both. Changes to other fields, mixed dimension edits, creation, duplication and deletion are unsupported. Navigation and program runs are excluded.

`enumeration.py` builds a finite grammar of one-instruction DSL trees. A dimension uses its SET instruction. X/Z goals use both MOVE offsets and SET_POSITION values. The untouched axis receives zero displacement or its original coordinate. ROTATE adds a relative expression. Absolute rotation subtracts the starting angle from the intended result before rotating.

For each output, enumerate a literal, each of the six numeric property reads, shifts, multiplication and division, arithmetic on pairs of different properties, and expressions of the form `a × property + b`. The first input and target seed the literal, difference, factor and reciprocal. The first distinct input for each property can also determine a slope and intercept. When the first observation is 0 → 0, use a nonzero input for the factor. Literals are rounded to 12 decimal places. A variable denominator that becomes zero produces an invalid prediction.

## Search and comparison

The generator interleaves relative and absolute alternatives. Two-axis combinations traverse diagonals of the expression pairs. Commutative property pairs have one ordering. Binary power scaling and division by the exact reciprocal share a representation. The remaining programs are deduplicated by typed tree equality. Matching the same examples never suffices to remove a different expression.

Each program must pass the existing DSL validator and the discovery limits of 11 nodes and depth 5 including the instruction. Search evaluates at most 384 candidates or 6,144 example checks, whichever comes first. A candidate receives every selected example or is left untested. The ordering of evidence can matter when a budget limits the search. Exhaustion is reported along with the actual counts. Search is synchronous and has no simulated progress.

`engine.py` calls the deterministic interpreter for each candidate and distinct input snapshot. Repeated inputs reuse predictions within that program only. All expected outputs are compared independently. Each edited number must be within an absolute 0.000001 m or degree of its target, consistent with six-decimal assignments. Any unexpected change or execution error rejects the candidate. Rejected programs retain the predicted fields, unexpected changes and errors per example. Contradictory examples can therefore return no survivors without a special conflict detector.

Order by more matches, more examples preserving every unrelated property, fewer invalid executions, fewer nodes, lower depth and fewer constants. Enumeration order breaks ties. Only full matches can be selected for saving or execution. Every survivor remains available. This ordering expresses simplicity and agreement with training data. It provides no probability of correctness on unseen inputs.

## Execution and storage

`routes.py` separates saved discoveries from hand-authored definitions. Saving re-enumerates the selected evidence and verifies exact AST membership among survivors. SQLite stores program data, pseudocode, the name, a session identifier and evidence IDs. A rule executes without consulting its examples. IDs may outlive the original actions if a scene is reset or pending edits are discarded. Preview and Apply use the standard program routes and building bounds.

There is no exhaustive search over arbitrary sequences or branches. Any failure on a new city target blocks the batch. To check a saved function for conflicts or search for repairs, use Paradox Chamber and Repair Multiverse separately.

## Search prioritization

`search_with_stats` materializes the bounded generation order before calling [the ranker](ml/ranker.py). In ML mode the validated local model scores [61 features](ml/FEATURES.md) from program syntax and the current examples. Stable descending score order determines the next execution. A missing or incompatible model, scoring exception or invalid permutation restores the entire deterministic order. The benchmark alone can request a seeded shuffle.

The interpreter checks every program. Search reconstructs the original order before sorting consistent and rejected results. This preserves tie breaks, eligibility for saving and the full set used for clarification. The separate timing record supports UI replay. See the [model report](../../../ML_MODEL_REPORT.md) and [paired benchmark](../../../BENCHMARK_REPORT_PHASE_5.md).

## Active learning

Every candidate has an ID derived from the SHA-256 digest of its typed program JSON. Its symbolic score is the ordered tuple of matches, exact preservation count, negative invalid count, negative node count, negative depth and negative constant count. The score orders the display. Question selection gives every survivor equal prior weight.

`questions.py` perturbs the first example at several scales. It tries single-property changes and combinations, varies category together with material on some probes and validates the new building. The numeric grammar cannot distinguish category alone. Reject previously used numeric inputs. Each of at most 40 probes runs every surviving program. If even one execution fails, exclude that probe without pruning any program. Group matching outputs against a representative using the existing absolute tolerance of 0.000001 and exact categorical fields.

For N surviving trees the initial Shannon entropy is log₂ N. If answer groups have sizes nᵢ, each group occurs with probability nᵢ/N under the uniform prior. The expected remaining entropy is Σ (nᵢ/N) log₂ nᵢ. Subtract this from log₂ N to get information gain in bits. Ignore one-group probes. Maximize gain to 12 decimal places, then prefer fewer options, larger minimum pairwise distance and fewer long decimals. Generation order breaks remaining ties. Random IDs protect submissions and have no role in scoring.

`active.py` copies the session for each transition. Selected outcomes are resolved on the server, then every survivor is run again. A correction supplies only the target field values. If no program matches a correction, rerun the bounded generator with all manual examples and confirmed clarifications. Keep only trees that still match both kinds of evidence. No-change corrections are valid. Record the earlier survivor and eliminated IDs, allowing exact undo even after resynthesis. Undo reissues the prior probe under a fresh ID. Skip and request another both retire the current probe without adding evidence.

The next search stops on a single survivor, no survivors, no useful probe, 24 answers or the 80-event generation guard. Ambiguity can remain when structurally different expressions have indistinguishable outputs in the tested region. Completing the session preserves that uncertainty. Saving rechecks the current survivor against all original demonstrations and clarifications. No learning route writes the scene.

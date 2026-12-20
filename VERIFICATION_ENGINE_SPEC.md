# Verification Laboratory

The [engine](backend/app/verification.py) answers one question for a frozen sequence and a declared domain. Can an input cause an execution error, break a mandatory requirement, or violate a protected repair property? The same candidate can be safe at width 30 and fail at 31.

## Contract and domain

A source is one built-in example, immutable discovered rule, saved program, pinned DNA call or sequence of calls. The server expands versioned definitions, checks arguments against declared bounds and substitutes their fixed values. Select additional enabled requirements by ID and version. Repairs use the stored validated candidate, original targets, per-step scopes, evidence, locks and mandatory catalogue. An editor cannot replace its program in a verification request.

For one or two roles, each role has its own inclusive **integer** box. Height, width, depth, X, Z and rotation must lie inside the [editor limits](backend/app/paradox/domain.py). Categories range over the selected nonempty subset. Names, IDs and starting colors are fixed. Material follows category. Program parameters stay fixed throughout the query. The proof does not range over alternate parameter settings, unseen neighbors, different assignments of IDs, arbitrary real coordinates or different requirements.

The editable one-role preset uses width 6…30, height 10…90, depth 8…34, X −60…60, Z −50…50, rotation 0 and all categories. Two-role defaults set both widths to 6…20, X to 0 and 30 respectively, Z to 0 and retain the other ranges. These are explicit experimental inputs, independent of any original world placement. For larger repairs only the original snapshot can be tested. A report on a hypothetical role cannot authorize city application.

## Translation

1. Resolve [pinned context](backend/app/repair/context.py). Replay linked manual and clarification evidence through the originating steps in candidate order. Explicitly selected manual evidence runs through the entire candidate. Use exact categorical comparison and absolute tolerance 0.000001 for numbers. A failed observation prevents a positive result. Evidence remains a finite check.
2. Reuse the [symbolic interpreter](backend/app/paradox/symbolic.py). Constrain each role independently. Compose assignments in execution order, preserving simultaneous coordinate expressions, branch guards and short-circuit predicates. The scope of a requirement uses the input IDs and categories. Every-step timing means after each expanded block. A sequence inside an IF is internal to the block.
3. Numeric literals and intermediates must be exactly representable dyadics with at most six fractional bits. Supported division uses a nonzero literal with a representable reciprocal. The DSL bounds each expression by one million and checks each assigned property before rounding. Within these bounds exact 1/64 multiples fit binary64 and six-decimal rounding leaves them unchanged. Any difference between distinct lattice values exceeds the comparison tolerance. Reject unsupported precision, variable divisors and untranslatable operations.
4. Translate min/max, preservation, displacement, height formulas and spatial restrictions. Formal footprints require rotation zero and no rotation instruction. Axis gaps use doubled centers and extents. Squared separation is compared on the edge lattice against the tolerance-adjusted clearance. Thresholds too close for reliable replay are declined. Rotated footprints remain available to the numerical evaluator.
5. Query the disjunction of failing guarded arithmetic or assignment checks, invalid requirement expressions, violated applicable requirements and repair locks. When needed the original program also has to execute for baseline-relative locks. Include protected geometry, movement permissions and symmetric dimension deltas for inserted pair corrections. A Phase 7 preservation requirement instead refers to the input. Ranking weights, soft preferences and search heuristics are outside this contract.
6. A satisfiable query must produce a concrete witness that fails in the interpreter twice with identical outcomes. For an execution error, store the input and diagnostic even when no complete trace exists. A discrepancy is inconclusive. After UNSAT, require a satisfiable scope for each requirement. A category-scoped requirement only constrains matching inputs. Each scope must be reachable somewhere in the domain.

Phase 7 counterexample search allows verification over successful executions. Phase 9 also checks execution failure. Changing the semantics can change the verdict.

| Status | Meaning |
|---|---|
| verified | Formal exclusion in the exact declared scope with applicability and evidence checks |
| passed | Declared numerical tests passed |
| counterexample | Solver witness confirmed by interpreter replay |
| violated | Evidence mismatch or reproduced numerical failure |
| inconclusive | Timeout, unknown, empty scope, replay discrepancy or incomplete coverage |
| unsupported | No faithful translation for the requested method or scope |

The numerical mode uses the lower and upper corners followed by per-role seeded samples, default seed 4050 and 64 cases. Repeated inputs are possible. Larger scenes have one frozen test. Every selected requirement must be exercised. Formal runs never silently switch methods. The default method budget is 3,000 ms, capped at 5,000. Queue cancellation suppresses publication. An in-flight solver call can continue until its timeout.

## API and certificates

Under `/api/verification`, POST `/scope` resolves a draft. POST `/jobs` starts a bounded job. GET or DELETE `/jobs/{id}` polls or cancels. GET `/reports` lists stored runs. GET `/reports/{id}` retrieves a JSON certificate and refreshes its stale flag. The [laboratory](frontend/src/paradox/Verification.tsx) can export this data. A minimal request is shown below.

```json
{"source":{"demo":"movement","reverse":true},"method":"formal","domains":[{"width":[6,30]}]}
```

The [SQLite record](backend/app/verification_routes.py) includes the timestamp, request, source and call versions, expanded AST, scopes, baseline operations, evidence, policies, constraint versions, solver outcome, semantics, attempted and passing sample counts, elapsed time, any witness and the relevant failure or last numerical trace. For UNSAT no failing trace exists. Reports remain historical records. Function version changes, changed requirement catalogues and lost protected history mark reports stale on retrieval. For the same subject, the latest completed domain, selected requirements and explicit evidence are compared on retrieval. Editing ranges clears the current UI result. Downloaded JSON is a snapshot without signatures or an independently checkable proof object. Reopen a report to check freshness. See [tests](TEST_REPORT_PHASE_9.md).

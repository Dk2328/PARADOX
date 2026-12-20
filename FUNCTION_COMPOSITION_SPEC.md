# Function DNA and Composition Studio

Phase 6 lets a user combine verified discoveries and manually authored programs in an explicit sequence. A saved function has an immutable version, a validated DSL tree and its provenance. A composition is a manual function whose body is a sequence of pinned calls. The interpreter remains the only authority on building state. No model generates, diagnoses or repairs the sequence.

[Manual walkthrough](README.md#try-composition-studio) · [Test report](TEST_REPORT_PHASE_6.md) · [Building and DSL contract](PROJECT_SPEC.md)

## Records and origins

[The function models and compiler](backend/app/dna.py) use the existing Pydantic record conventions. Unknown fields are rejected. The library stores a complete snapshot of each version in the local project database.

| Field | Contract |
| --- | --- |
| `id`, `version`, `createdAt` | Stable UUID, positive version beginning at 1, UTC creation time for this version |
| `name`, `description` | Nonblank trimmed name up to 72 characters, description up to 500 |
| `program`, `pseudocode`, `valid` | Validated expanded DSL, server-formatted display code and structural validation status. Execution can still fail on a particular target. |
| `parameters` | Explicit bindings for constants of an individual program |
| `calls` | Null for an individual program. Otherwise an ordered array of exact function IDs, versions and argument maps |
| `reads`, `writes` | Sorted building properties the program may access or modify |
| `provenance` | Manual or discovered source, verified rule ID, teaching session and demonstration references where available, optional Active Learning session ID, version and clarification snapshots, and a versioned parent for a manual variant |

Manual code and predefined examples have manual provenance. A discovered import accepts only a saved discovery ID and display metadata. The server retrieves the executable tree from the verified rule library. Both ordinary discovery and Active Learning verify the selected survivor before saving it. Newly saved clarifications retain question IDs, outcome IDs or corrections, input and expected output snapshots and the session version. Later undo in that session leaves the stored evidence intact. Pre-Phase 6 discoveries can carry only the evidence their saved records contain. Historical demonstration IDs can outlive the scene log.

Learned originals reject edits. A manual variant keeps a protected reference to its source version. A composition built entirely from learned functions is still a manual assembly. A group's `program` events, undo and redo are excluded from teaching evidence.

## Parameters

The following request to `POST /api/functions` creates a reusable example.

```json
{
  "name": "GROW",
  "description": "Multiply the current height.",
  "program": {
    "op": "SET_HEIGHT",
    "value": {
      "op": "MULTIPLY",
      "left": { "op": "BUILDING_HEIGHT" },
      "right": { "op": "CONSTANT", "value": 2 }
    }
  },
  "parameters": [
    { "name": "factor", "path": "value.right", "min": 0.1, "max": 5, "default": 2 }
  ]
}
```

The path identifies the **constant node**. An example inside a sequence could use `steps.0.value.right`. The compiler enumerates actual nodes and matches declared paths against the constants it found. It never evaluates a path as source. Each path and name must be unique. Names use letters, digits and underscores with a leading letter or underscore and at most 32 characters. Strict finite numbers in ±1,000,000 are required. The default must equal the literal and lie within the inclusive range.

A call supplies exactly the declared arguments, including defaults. The studio initializes these from the saved function. For the example above, passing `{"factor":1.5}` on a 40 m input produces 60 m. The compiler binds the number on a detached copy and revalidates the expanded tree. Undeclared values cannot be overridden. A saved composition pins the chosen numbers. To change them, load its sequence, edit the individual blocks and save a new version.

## Execution and dependencies

Each sequence has 1–63 calls. Repeating a function is legal. The compiler walks the dependency graph, resolves pinned versions, validates argument sets and builds one existing `SEQUENCE` node with a direct child per call. Saved compositions can nest to six levels. The transient workspace can wrap a saved composition, subject to the overall DSL caps of 16 levels, 256 nodes and 64 instructions including sequence wrappers and all conditional branches. A maximal program may need to be loaded as a sequence instead of embedded as another block.

Static analysis includes every property read in arithmetic, comparisons and predicates. It accounts for implicit reads by relative movement, rotation and scaling. MOVE and SET_POSITION write X and Z conservatively, including when one axis passes through unchanged. SCALE reads and writes all three dimensions. For IF, both branches contribute. Nested functions are analyzed through their complete expanded trees.

Every pair with overlapping access sets receives zero-based `fromIndex`, `toIndex` and `shared` properties. The `properties` subset includes shared fields written by either block. Adjacent dependencies appear on the connector. The analysis panel includes nonadjacent pairs. A shared read alone is informational. An amber label flags possible order sensitivity. It makes no judgment about which result is desirable.

For each target in scene order, [composition execution](backend/app/compositions.py) calls the existing deterministic interpreter on each validated child and passes its returned building to the next one. A stage contains the actual before/after pair and the operation and branch trace. A nested function is one timeline stage with its inner instruction trace. Use **Load sequence** to inspect the nested calls individually. Every intermediate assignment obeys city bounds before six-decimal rounding. Invalid results, arithmetic errors or invalid targets abort the request. The caller can specify one ID, a distinct nonempty selection or explicit null for all buildings, up to 512.

| Stage | Double width then move | Move then double width |
| --- | --- | --- |
| Initial | Width 20, X 10 | Width 20, X 10 |
| First call | Width 40, X 10 | Width 20, X 30 |
| Second call | Width 40, X 50 | Width 40, X 30 |

The comparison accepts an actual permutation of the same calls, including duplicate counts, version pins and argument values. Both orders run independently from the same original input. The server returns both traces and each building's differing fields. The UI reports numerical differences as B minus A. A zero difference is valid.

## Version and transaction rules

[SQLite persistence](backend/app/dna_store.py) uses `dna_functions` keyed by ID and version and `dna_references` for protected edges. Library updates and deletes require the current version. Writers serialize validation and publication. Existing versions stay readable. A cycle through logical function identities is rejected even across versions. Deletion removes all versions only when no saved function, composition or manual variant references the ID. Changing the latest version leaves older pinned behavior intact.

Preview verifies the scene revision, submitted history and pending edits. It stores a diagnostic trace separately from the city. The trace contains a scene fingerprint, ordered targets, calls, expanded program, current version heads for all transitive dependencies and the per-building journeys. A paired comparison produces two preview IDs. The project keeps the latest 32 diagnostic reports across both laboratories. An expired report requires a new preview.

Apply uses the chosen preview ID and the same inputs. It checks revision, input fingerprint, targets, arguments and dependency versions, recompiles, reruns every stage and compares all outputs against the preview. A changed dependency requires a fresh preview even if its older version remains reproducible. The final SQLite write compares the scene revision and rechecks the dependency heads under the same write lock. A failed check rolls back the scene and trace. A successful run saves pending edits, one grouped program event per changed building and the report in one transaction. Undo reverses the group together. Redo restores it. A run with no final changes cannot be applied.

## API

All paths below begin with `/api`. The interactive schema is available [on the local server](http://127.0.0.1:8000/docs). Bodies use the standard JSON building and scene format.

| Method and path | Action |
| --- | --- |
| POST /functions | Save a manual program with optional parameters or a manual variant with `derivedFrom` |
| POST /functions/discovered | Supply `ruleId`, `name` and optional `description` to import a verified discovery from the local library |
| GET /functions | Latest versions. Add `?history=true` for every version |
| GET /functions/{id} | Latest version or a specific `?version=N` |
| GET /functions/{id}/versions | Version history, newest first |
| PUT /functions/{id}?expected=N | Append a version using a complete manual program or composition definition |
| DELETE /functions/{id}?expected=N | Delete an unused function family |
| POST /compositions | Save `name`, optional `description` and `calls` as a reusable function |
| GET /compositions | List current compositions |
| GET /compositions/{id} | Retrieve a composition, optionally by `?version=N` |
| POST /compositions/validate or /compositions/dependencies | Submit `calls` to compile and inspect code, read/write sets and dependencies |
| POST /compositions/preview | Submit `calls`, `targets` and optional working `scene`. Return a trace |
| POST /compositions/compare | Submit the preview body plus `alternate` calls. Return `a`, `b` and `differences` |
| POST /compositions/execute | Submit the chosen preview's calls, targets and working scene plus `previewId`. Return committed scene and execution report |
| GET /compositions/traces/{id} | Retrieve a retained composition preview or execution report |

Use the actual returned UUID in place of `function-id` in this preview body.

```json
{
  "calls": [
    { "functionId": "function-id", "version": 1, "args": { "factor": 1.5 } }
  ],
  "targets": ["BLD-001"]
}
```

Missing references and expired traces return 404. Conflicting versions, stale previews and protected edits or deletes return 409. Validation or interpreter errors return 422. Storage errors use the existing 503 response.

## Visual playback

[Composition Studio](frontend/src/composition/Studio.tsx) binds the [library editor](frontend/src/composition/Editor.tsx), [authoring form](frontend/src/composition/Author.tsx) and [playback](frontend/src/composition/Playback.tsx). Each cursor position reads the original building or the corresponding stage output. The comparison reuses the Hypothesis Chamber's common camera and architectural models. Its miniature movement distances are scaled to fit. The measurements and city coordinates remain exact.

The viewport retains the original city. [Rule Preview](frontend/src/scene/RulePreview.tsx) uses cyan instanced geometry for affected buildings, animates local scale, rotation and position, then restores the exact destination matrices. Playback advances between verified snapshots. Pause stops at a stage, and the render transition can finish moving to that stage. Scrubbing changes the displayed snapshot without recording a city edit. Apply requires the final step of the inspected order.

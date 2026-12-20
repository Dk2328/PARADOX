# PARADOX · Application specification

**Teach it. Break it. Let intelligence rebuild it.**

Harbor District is an editable reference world with reproducible human demonstrations. The Rule Laboratory evaluates user-authored programs. Intelligence Studio enumerates symbolic programs using selected manual updates.

## Release workflow

The [guided demo](DEMO_SCRIPT.md) links teaching, clarification, function composition, requirements, counterexamples, repairs and scoped verification. Visual comparisons operate on affected roles. A saved certificate is separate from permission to change a scene.

| Component | Contract |
|---|---|
| Repair Multiverse | [Bounded edits, policy, search, versions and approval](REPAIR_ENGINE_SPEC.md) under `/api/repairs` |
| Verification Laboratory | [Declared domains, solver semantics and certificates](VERIFICATION_ENGINE_SPEC.md) under `/api/verification` |
| Alternative realities | [Shared canvas, playback, inspection and divider](TEST_REPORT_PHASE_10.md) |
| Release evidence | [Paired experiments](FINAL_BENCHMARK_REPORT.md) and [regression coverage](FINAL_TEST_REPORT.md) |

Phases 8 and 9 add SQLite tables for repair runs, versions, previews, applications and verification reports. All earlier tables remain in place. One local process serves both the production bundle and API.

## World and camera

The generator uses a private Python random stream seeded with 4050. Five rows and five columns have centres 82 m apart. Six blocks belong to parks or parking. The other 19 blocks hold four independent buildings apiece. There are 12 skyscrapers, 39 residential buildings and 25 commercial buildings in the original scene. Static scenery uses separate seeded streams so changing a building never moves the roads.

Three.js uses a right-handed coordinate system. Y is vertical and the base is at 0. X and Z describe the footprint centre. Rotation is about positive Y. All distances are metres and wire angles are degrees. Buildings may overlap. Only the centre is constrained to the editable area.

| Property | Allowed values |
| --- | --- |
| id | Unique per building, immutable, up to 96 identifier characters |
| name | Nonblank, up to 120 characters |
| category | Residential, Commercial, Skyscraper |
| material | Residential uses Masonry, Commercial uses Composite and Skyscraper uses Glass. Legacy buildings receive the matching material on load. |
| height | 4 to 180 |
| width, depth | 6 to 60 each |
| x, z | −230 to 230 each |
| rotation | −360° to 360° |
| color | Six hexadecimal digits after # |

The inspector supports one decimal place for manual numeric edits. Program assignments preserve up to six decimal places. Rendered dimensions include roof structures. A building's category changes the generated architecture and facade material together. The viewport uses perspective, overhead, street and orthographic isometric presets. Orbiting, panning or zooming can interrupt a camera flight. Navigation never produces a demonstration.

## Action contract

The scene carries a monotonically increasing revision, a buildings array and a demonstrations array. A demonstration contains a unique id, buildingId, type, before, after, timezone-aware ISO timestamp and changedProperties. The snapshots are complete building values. The property list contains exactly the changed keys except the immutable ID. Action order in the array defines replay order.

| Type | Before | After |
| --- | --- | --- |
| create or duplicate | null | New building with a fresh ID |
| update | Current value | Edited value |
| program | Value at the start of a run | Final value after every executed step |
| delete | Current value | null |
| undo | Result of latest active edit | Original value of that edit |
| redo | Restored value | Reapplied value |

An 80 m to 94 m height edit has before.height equal to 80, after.height equal to 94 and changedProperties equal to [`height`]. A drag that returns to its starting value emits nothing. New edits after undo clear the future stack. Undo, redo and prior branches remain in the exported log. Consumers must distinguish navigation from edits. There are no learned labels.

Every record also has a category, differences, ratios and a nullable groupId. The categories are lifecycle, appearance, transform, mixed, program and history. For each changed number with two snapshots, store after minus before and, where defined and finite, after divided by before. A 20 m to 40 m change gives a difference of 20 and a ratio of 2. A zero baseline has no ratio entry. The API derives missing legacy metrics and verifies any supplied values.

One executed program produces one event per changed building, all sharing the execution trace ID as groupId. A run that changes multiple properties of one building still yields one event for it. Undo reverses a complete group in reverse order. Redo reapplies the group in forward order. Previews and animation frames never enter the demonstration log.

## Rule language

Programs are JSON data. A program is a single instruction, often a sequence or an IF. Every node has an `op` discriminator. The editor displays pseudocode formatted by the Python backend. There is no source-code execution or text parser.

| Node | Operands and semantics |
| --- | --- |
| CONSTANT | A finite number in `value` |
| BUILDING_HEIGHT, BUILDING_WIDTH, BUILDING_DEPTH, BUILDING_ROTATION, POSITION_X, POSITION_Z | No operands. Read the current building. |
| ADD, SUBTRACT, MULTIPLY, DIVIDE | Numeric expressions in `left` and `right`. Division by zero fails the entire run. |
| GREATER_THAN, LESS_THAN, EQUAL_TO | Two numeric expressions in `left` and `right`. Equality is exact. |
| BUILDING_TYPE_IS | A valid building `category` |
| AND, OR, NOT | AND and OR use short-circuit `left` and `right` predicates. NOT negates `condition`. |
| MOVE, SET_POSITION | Evaluate `x` and `z` from the same input state. MOVE adds offsets. SET_POSITION assigns absolute coordinates. |
| SET_HEIGHT, SET_WIDTH, SET_DEPTH | Assign the expression in `value` in metres. |
| ROTATE, SCALE | ROTATE adds degrees in `value`. SCALE multiplies all dimensions by the same factor in `value`. |
| SET_COLOR | Assign the six-digit hexadecimal string in `color`. |
| IF | Evaluate `condition`, run the `then` instruction if true or the optional `otherwise` instruction if false. |
| SEQUENCE | A nonempty `steps` array. Each instruction sees the state returned by the preceding one. |

This example increases the width by 25% and moves along X by the resulting width.

```json
{
  "op": "SEQUENCE",
  "steps": [
    {
      "op": "SET_WIDTH",
      "value": {
        "op": "MULTIPLY",
        "left": { "op": "BUILDING_WIDTH" },
        "right": { "op": "CONSTANT", "value": 1.25 }
      }
    },
    {
      "op": "MOVE",
      "x": { "op": "BUILDING_WIDTH" },
      "z": { "op": "CONSTANT", "value": 0 }
    }
  ]
}
```

The validator visits both branches and limits each tree to 16 levels including the root, 256 nodes and 64 instructions including IF and SEQUENCE. The absolute value of a constant or arithmetic result cannot exceed 1,000,000. Each assignment must be inside building bounds before rounding. No silent clamping or angle wrapping occurs in a rule. The interpreter accepts at most 512 target buildings per API run. Each building is evaluated independently in scene order.

## Local API

All routes use the prefix `/api`. The schema is available at `/openapi.json` and the interactive explorer at `/docs`.

| Method and path | Behavior |
| --- | --- |
| GET /health | Returns service status |
| GET /scene | Loads the current snapshot and revision |
| PUT /scene | Accepts the full scene at its expected revision, validates the saved prefix and replays appended actions, then returns the saved scene |
| POST /reset | Accepts a revision object and returns the seeded world with an empty log |
| GET /buildings/{id} | Returns one building |
| POST /buildings | Creates a building and its action, returns the new scene |
| PUT /buildings/{id} | Replaces one existing building and records the difference |
| DELETE /buildings/{id} | Removes one building and records the deletion |
| GET /demonstrations | Returns saved actions in order |
| POST /demonstrations | Applies one validated action to the saved scene and returns that scene |
| POST /programs/validate | Accepts a program object in the `program` field and returns pseudocode. Input-dependent checks run during preview. |
| POST /programs | Saves a new named definition with `name` and `program`. Returns its ID and definition. |
| GET /programs, GET /programs/{id} | List the saved library or load a single definition |
| POST /programs/preview | Accepts `program`, `targets` and optional `scene`. Returns the trace ID, pseudocode, before/after states and steps, including unchanged buildings. |
| POST /programs/execute | Repeat the preview body plus `previewId` equal to its trace ID. Returns the newly committed scene and execution report. |
| GET /traces/{id} | Read a retained preview or execution report. The latest 32 reports are stored per database. |
| POST /intelligence/sessions | Create a session ID at the current revision. Optionally supply a verified working scene. |
| GET /intelligence/demonstrations | List eligible saved updates and unsupported manual actions with reasons. Omit navigation and programs. |
| GET /intelligence/model | Return availability, effective default, model type, schema, training counts, size, validation metrics, importance and any fallback reason. |
| POST /intelligence/discover | Resolve an ordered selection and return consistent and rejected programs, checks, counts, tolerance, a budget message and the evaluation order with timings. |
| POST /intelligence/evaluate | Evaluate one numeric DSL program against a selection and return its checks. |
| POST /intelligence/rules | Accept a selection, name and program. Repeat discovery and store a verified survivor. |
| GET /intelligence/rules, GET /intelligence/rules/{id} | List or retrieve saved discoveries, including executable program and evidence IDs. |

Discovery requests carry `sessionId`, `demonstrationIds` and optionally `scene` and `mode`. Allowed modes are `default` (also used when omitted), `symbolic` and `ml`. Invalid modes yield 422. The UI tracks the selected IDs inside one tab and sends them explicitly for each search. Start and Stop delimit capture of new manual updates. Historical examples require explicit selection. Clear removes the current selection and results without editing the action log. See [symbolic discovery](backend/app/intelligence/README.md) for the search grammar, ranking, budgets and comparison rules.

The `ranking` result records `requested`, effective `mode`, `model`, fallback `reason`, `generated`, `rankMs`, `totalMs`, `order` (evaluated program IDs) and aligned `elapsedMs` (cumulative time after each evaluation). `firstVerified` is a one-based position for the first match on selected evidence, or null. Ranking time includes feature extraction and inference. Total engine time includes generation and verification, excluding HTTP. The bounded pool and final symbolic ordering stay the same in both modes. ML Laboratory replays the recorded order after the search returns. Training and hidden probes remain offline.

The editor batches demonstrations on Save so the scene and log persist together. The direct building and demonstration endpoints commit immediately. Each write compares the expected revision inside SQLite. A stale revision or inconsistent history yields 409. Invalid shapes and out-of-range fields yield 422. An unknown building lookup yields 404. SQLite errors yield 503. No client should call both a direct write and a batch save for the same action.

For program calls, `targets` is either an explicit null for the entire scene or a nonempty list of distinct existing building IDs. Omitting `scene` uses the latest saved scene. The UI submits its working scene including pending manual edits. The API verifies those edits against the saved revision before evaluation. Preview stores only a separate diagnostic report. Apply rechecks the revision, input fingerprint, program and complete recomputed results against that preview. The scene, its action log and the new trace commit in one SQLite transaction. A stale preview requires a fresh comparison. A failed run or a run with no changes cannot be applied. Only the execution endpoint can create program records.

## Active Learning API

All paths below begin with `/api/intelligence/active`. Sessions are local to the project database. The browser submits only explicit choices or target corrections. A saved active session remains independent of later scene revisions.

| Method and suffix | Result |
| --- | --- |
| POST at the root | Start from the same selection as discovery. Store original examples and initial survivors. Return the first useful question if available. |
| GET at the root | Summaries in most recently updated order |
| GET /{id} | Current question, evidence, hypothesis sets, status and version |
| GET /{id}/history | Generated questions and transitions including skipped and undone events |
| POST /{id}/next or /{id}/skip | Retire the current question and request another without changing the survivors |
| POST /{id}/answer | Accept a listed outcome ID and compare every surviving program with that building |
| POST /{id}/correct | Validate an absolute numeric patch and refine the search with that expected outcome |
| POST /{id}/undo | Restore the previous set and reissue the question with a new ID |
| POST /{id}/complete | Stop questioning and retain surviving rules for inspection |
| POST /{id}/save | Revalidate and store a named surviving rule in the discovered library |

After creation every POST requires a current integer `version`. Question actions require `questionId`, and choosing an answer requires `outcomeId`. Correction uses `correction` with exactly the taught fields. Save takes `candidateId` and `name`. A stale version or question yields 409. Invalid selections and out-of-range corrections yield 422. SQLite compares versions again at commit. The [algorithm notes](backend/app/intelligence/README.md#active-learning) cover scoring, limits and undo.

## Composition Studio

The [function composition specification](FUNCTION_COMPOSITION_SPEC.md) defines the Function DNA records, argument and dependency rules, endpoints under `/api/functions` and `/api/compositions`, playback, order comparison and atomic execution. The original DSL is the execution format. Composition events use the existing grouped program action contract. Newly saved Active Learning rules include a versioned session reference and frozen clarification evidence.

## Constraint Laboratory and Paradox Chamber

The [engine specification](PARADOX_ENGINE_SPEC.md) defines typed versioned requirements, read-only simulations, geometry, symbolic and numerical search, replay, budgets and result classifications. The chamber uses the same building units, camera conventions, validated programs and interpreter as the editor. Requirement versions and analysis reports have separate SQLite tables. The only city overlay is explicitly requested by the user for a matching city snapshot. Hypothetical buildings stay in the isolated viewer.

## Rendering budget

Repeated geometry uses instanced meshes. The renderer sleeps while idle and uses a cached directional shadow map. A procedural shader draws windows, trim, reflections and panel details. Local contact textures approximate occlusion under architecture, cars and vegetation. The graphics selector controls shadow resolution and device pixel ratio caps.

| Preset | Shadow map | Pixel ratio cap |
| --- | --- | --- |
| Economy | 1024² | 1.0 |
| Balanced | 2048² | 1.4 |
| High | 4096² | 2.0 |

The performance target is approximately 60 FPS on the intended RTX 4050 laptop during ordinary interactions. Verification requires actual hardware measurements. Idle frame counts do not characterize an on-demand renderer.

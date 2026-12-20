# PARADOX architecture

A changed building, an answer to a hypothetical question and a solver witness all contain building data. Only the first belongs in the editor's history. Keeping these records separate lets an engineer investigate a failure without teaching the system that the failure was intentional.

## Runtime boundaries

```mermaid
flowchart TB
  subgraph Client["Browser · React and TypeScript"]
    E["Zustand editor and recorder"] --> R["Three.js district"]
    W["Studios and laboratories"] --> P["Isolated comparisons and ghost previews"]
    W --> E
  end
  subgraph Server["Local FastAPI process"]
    A["Validated API requests"]
    D["Typed DSL and deterministic interpreter"]
    S["Enumeration, ranking and active learning"]
    F["Function DNA and compilation"]
    C["Constraints, search and verification"]
    G["Repair generator and validation"]
    Z["Z3 symbolic encoding"]
    T["Revision and approval checks"]
    A --> S & F & C & G & T
    S --> D
    F --> D
    C --> F & D & Z
    G --> C & D & Z
    T --> D
  end
  E <-->|scene and edits| A
  W <-->|programs, evidence, traces| A
  M["Frozen JSON forest"] --> S
  A <-->|libraries, sessions and reports| DB[("SQLite")]
  T -->|committed scene| DB
```

[FastAPI](backend/app/main.py) serves the compiled editor and local API from the same origin. During development Vite proxies API calls. Python and TypeScript exchange plain JSON snapshots. Positions lie on the X/Z plane, dimensions and coordinates use metres and rotation uses degrees. Stable IDs join observations to visual objects across frames.

## One approval through the system

1. [The recorder](frontend/src/recorder.ts) compares a committed edit with its baseline. A drag can draw many frames and still produce one action. Undo and redo append navigation events. A pending edit can be visible before it reaches disk.
2. [Evidence selection](backend/app/intelligence/routes.py) resolves eligible manual updates from saved history or a validated working copy. Discovery returns executable trees. A separate active session stores each hypothetical question and answer. A saved discovery retains its provenance.
3. [Function DNA](backend/app/dna.py) resolves pinned calls, checks bounded parameters and expands sequences. Analysis freezes the expanded program, requirements and input snapshots. The concrete evaluator measures actual state changes. A candidate counterexample must replay before it can seed a [repair context](backend/app/repair/context.py).
4. Repair alternatives carry their own operations and scopes. Independent replay, protected evidence and extra probes gate ranking. Verification checks a selected program over its explicitly declared domain. A certificate records that particular query. It grants no permission to change the project.
5. [City preview](backend/app/repair/approval.py) binds input roles to actual building IDs, rechecks evidence, executes with neighbours present and fingerprints the result. The UI displays the returned changes. Cancellation leaves the city, demonstrations and undo stack untouched.
6. Approval reruns the checks. [The scene store](backend/app/store.py) compares the expected revision and verifies version heads inside a SQLite transaction. The repair guard checks the requirement catalogue, consumes the preview and records its application. A failure rolls the transaction back. One event per changed building shares a group ID, so a single undo restores the entire batch.

## Ownership and lifetime

| State | Owner and lifetime | Important failure mode |
| --- | --- | --- |
| Working project | [Editor store](frontend/src/store.ts) in one tab, saved as one SQLite scene snapshot with its ordered event log | A competing save advances the revision. Preserve pending work before reloading. |
| Geometry, camera and selection | [Scene renderer](frontend/src/scene/) in the browser | Resetting a camera has no effect on the project. Resetting a scene replaces the saved snapshot. |
| Programs, discoveries and functions | [Program routes](backend/app/programs.py), discovery records and [versioned definitions](backend/app/dna_store.py) | Old calls retain their version pins. Editing a source makes a prior repair unsafe to approve without fresh analysis. |
| Clarifications | Separate active sessions with versions and question IDs | Stale answers are rejected. Skipping does not create evidence. |
| Analyses and repairs | [Analysis modules](backend/app/paradox/) and [repair records](backend/app/repair/storage.py) | A stored result can still describe a former project state. Preview can fail even when the historical example passed. |
| Verification | [Certificate storage](backend/app/verification_routes.py) holds each dated request, subject, scope, verdict and supporting evidence separately from the scene | Check the current report before reuse. A downloaded JSON file describes the run at export time. |
| Ranking model | [Local model loader](backend/app/intelligence/ml/ranker.py) with schema and size checks | A model failure restores deterministic ordering. The interpreter still runs. |

## Rendering and deployment

The [viewport](frontend/src/scene/Viewport.tsx) draws on demand. Architectural instances share geometry and materials. Shadows refresh on changes. Economy, Balanced and High cap pixel ratio at 1, 1.4 and 2, with 1024, 2048 and 4096 shadow maps respectively. Comparisons reuse building descriptions and render the relevant objects. Animated frames interpolate recorded states. Only interpreter observations supply verdicts and measurements.

The local deployment assumes one trusted user. Keep the server on loopback. One database holds one project and its supporting libraries. Back up the database before workspace changes. A demonstration export contains actions, so retain the full database for recovery. Longer histories increase snapshot read and write costs. Solver deadlines and bounded search spaces constrain expensive jobs.

See the [wire contract](PROJECT_SPEC.md), [intelligence algorithms](AI_ENGINE_DOCUMENTATION.md), [verification semantics](VERIFICATION_ENGINE_SPEC.md) and [operator guide](USER_GUIDE.md).

# PARADOX user manual

**Teach it. Break it. Let intelligence rebuild it.**

This guide follows one question through the entire application. If you teach a building to move by its width and also teach it to double its width, which operation should happen first? You will learn both rules from your own edits, answer a clarification question, combine the rules, find a failure, inspect a repair and check precisely where the repair works.

**Already running a fresh demo?** Open [the isolated editor](http://127.0.0.1:8010/) and start at [the first lesson](#1-teach-movement). If the demo already contains work you want to keep, use a new database for your own recording.

[Installation](#installation-and-safe-startup) · [Complete demonstration](#the-flagship-demonstration) · [Control reference](#control-reference) · [Troubleshooting](#troubleshooting) · [Technical guide](PARADOX_TECHNICAL_EXPLANATION.md)

![Harbor District with the inspector, camera menu, edit tools and history](docs/release-harbor.png)

## Installation and safe startup

### First use on Windows

1. Extract the project and open the directory containing `setup.cmd`, `backend` and `frontend` in PowerShell. Install Node.js 22.12 or newer with npm, the uv Python package manager and a browser with WebGL 2 and hardware acceleration.
2. Run `.\setup.cmd` once. It creates a Python environment, installs dependencies and builds the editor. The first setup requires internet access. The supplied trained model is ready to use.
3. For the **ordinary project**, run `.\start.cmd` in a fresh terminal with no database override. Open [port 8000](http://127.0.0.1:8000/). For the **walkthrough**, use the instructions below instead.

### Start an independent demo

Open another PowerShell window at the project root. This creates a unique path for each new rehearsal and leaves the ordinary project alone.

```powershell
Set-Location backend
$env:PARADOX_DB = "$PWD\data\demo-$([guid]::NewGuid()).sqlite3"
Write-Output $env:PARADOX_DB
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

Copy the printed path into your own notes. Open [http://127.0.0.1:8010/](http://127.0.0.1:8010/) and check that the top left lists **76 buildings** and the bottom bar shows **0** demonstrations. The browser address identifies the server. The database path determines which city it saves. If port 8010 is in use, use another free port in both the command and URL.

**To resume**, keep the same terminal and run just the final command again. In a fresh terminal, change to `backend`, set `$env:PARADOX_DB` to the quoted absolute path you saved and run the final command. Starting the entire block again creates a different project. Stop the server with **Ctrl+C**. Keep a backup of the SQLite file taken while the server is stopped.

## The flagship demonstration

Allow time to read the evidence. The [90-second filming script](DEMO_SCRIPT.md) uses alternate prepared inputs. This walkthrough uses buildings already present in a fresh district and follows the [integrated acceptance scenario](backend/tests/test_flagship.py).

### 1. Teach movement

1. Click **76 buildings** and search for **BLD-003**. Choose Meridian Heights. Check that Width is 18 m and Position X is 16 m.
2. Press **I** to open **Intelligence Studio**. Under **Teaching**, select **Start teaching**. The panel now shows the selected building's editable fields. Keep the studio open while teaching.
3. In the **X** position field enter **34** and press Enter. You just moved the building 18 m, exactly its width. Leave Z alone.
4. Open the building count again, find **BLD-004**, Meridian Point, and choose it. Its width is 22 m and its X is −16 m. Enter **6** for X and press Enter. The second displacement is 22 m.
5. Choose **Stop teaching**. Check for **2 selected**. Use the checkboxes to exclude accidental edits. Press **Ctrl+S** to save the evidence.

| Building | Width | Starting X | Ending X | Difference |
|---|---:|---:|---:|---:|
| BLD-003 | 18 | 16 | 34 | +18 |
| BLD-004 | 22 | −16 | 6 | +22 |

The displacements differ. A rule that always adds 18 cannot explain both rows. A rule that reads each building's current width can.

![The recorded movement lesson and learned rule](docs/walkthrough/03-discover.png)

### 2. Discover and save the movement function

1. Expand **ML Laboratory**. Under **Next search**, pick **ML-guided** if available. **Symbolic** also works. Select **Discover rules**.
2. Open **Consistent** under **Hypotheses**. Scroll to the pseudocode equivalent to `MOVE(width, 0)`. Confirm its predicted X and Z values for both examples. **Rejected** explains other candidates' failures.
3. Select **Save discovered rule**. Enter **Move by width**. Choose **Save and open Function DNA**, keep the name and select **Save function**. You should see an entry for version 1. If you picked **Save rule** instead, use **Saved rules → Move by width → Save to Function DNA**.

You saved an executable rule and a reusable function. The original manual examples remain available for future checks.

### 3. Teach width expansion and answer the AI

1. Return to **Intelligence Studio → Teaching** with **I**. Select **Clear teaching session**. Check that no movement edits are selected. This leaves the saved function and scene intact.
2. Find **BLD-005**, Alder House. Its width is 24 m. Select **Start teaching**, enter **48** for **Width**, press Enter, then select **Stop teaching**. Confirm **1 selected** and save the scene.
3. Choose the desired ranking mode again and click **Discover rules**. Several rules can explain 24 → 48. Setting width to 48, adding 24 and multiplying by two agree on that example.
4. Choose **Start active learning**. In **Hypothesis Chamber**, read the original hypothetical width. Find the outcome with exactly twice that width. For example, if the generated input is 17 m, choose 34 m. The actual question varies. Click its card, then **Select intended outcome**. Use **Find outcome by value** if several pages exist.
5. Check the remaining programs. You can answer more questions or close the chamber and inspect **Surviving programs**. Select `SET_WIDTH(width × 2)` if several remain. A single survivor is selected automatically. Check **Discovered pseudocode**.
6. Choose **Save discovered rule**, name it **Double width**, then **Save and open Function DNA → Save function**.

A hypothetical answer eliminates inconsistent candidates. It never resizes a building in your actual district. One answer may leave several programs that behave alike on the available examples.

![The second question in this run. Width 8 becomes 16.](docs/walkthrough/06-question1.png)

### 4. Combine the functions

1. Select **BLD-001**, Meridian Tower. Its initial width is 25 m and X is 16 m. It was outside both lessons. Keep it selected.
2. Open **Composition Studio** with **C** if it is closed. In **Function DNA**, click the **+** beside **Move by width**, then **+** beside **Double width**. Check that the **Sequence** has exactly those two blocks in that order. Use the learned entries you saved.
3. Under **Apply to**, choose **Selected**. Choose **Preview composition**. Inspect step 1, then step 2. The preview should end at X = 41 m and width = 50 m. Choose **Cancel**.
4. Choose **Compare Execution Order**. Check that **Order B** doubles first, then moves. Use the block arrows or **Reverse** if needed. Select **Compare orders**. Inspect both orders. Cancel the preview and choose **Back to sequence**.
5. Keep the original mover-first sequence. Choose **Save composition**, enter **Shift then expand** and click **Save function**.

| State | Width | X | Absolute X displacement |
|---|---:|---:|---:|
| Input | 25 | 16 | 0 |
| Move, then double | 50 | 41 | 25 |
| Double, then move | 50 | 66 | 50 |

Only the second order moves by the final width. Both orders are legal programs. You must now specify which result you want.

![Movement followed by expansion in Composition Studio](docs/walkthrough/08-composition.png)

### 5. Define the requirement and discover the failure

1. With **BLD-001** selected, press **P**. Choose **Constraint Laboratory** and **New**. For **Constraint type**, choose **Move by final width**. For **Evaluation timing**, choose **Final state only**. Set scope to **Selected**. Name it **Travel equals final width**, leave **Enabled** checked and select **Save requirement**.
2. Choose **Open Paradox Chamber → Search for Failure**. Under **Function or composition**, select the saved sequence **Shift then expand**. Check that **Travel equals final width** is selected.
3. Choose **Z3 symbolic**. Expand **Input domain · integer bounds**. Use the ranges below. Press **Run Analysis**.
4. Read the **Findings**, **Execution** and **Run details**. A replayed witness shows actual displacement equal to starting width and required displacement equal to twice that width. The shortfall equals the starting width. The solver may choose any input in range. The earlier 25 m example is one possible case.
5. Use **Save report**, enter a name and select **Save** if you want to revisit it. **Replay** checks the stored example again.

| Width | Height | Depth | X | Z | Rotation | Categories |
|---|---|---|---|---|---|---|
| 6–30 m | 10–90 m | 8–34 m | −60 to 60 m | −50 to 50 m | 0° to 0° | All three |

**Why final timing matters.** In the repaired program the building first grows in place. Displacement is still zero at that intermediate step. Requiring the relation after every step would change the problem.

![An execution-order violation with actual and required displacement](docs/walkthrough/11-failure.png)

### 6. Generate and compare repairs

1. Select the violated observation in the report. Click **Generate Repairs**. Under **Policy**, allow **Reorder functions**, leave **Lock operation order** off, and keep **Learned operations**, **Linked demos** and **Clarifications** protected.
2. Select **Protect dimensions** if the expansion must survive. Leave **Protect positions** off. Locking the wrong final X would prevent the intended change.
3. Click **Find repairs**. Choose the candidate that places **Double width** before **Move by width**. Inspect **Program**, **Validation**, **Cost**, **Trace** and **Outcome**. Read the evidence results. A test count describes the tested examples.
4. In the three aligned panes, compare the original, violating and repaired states. Play the trace, drag to orbit and use the step slider. The repaired displacement should equal the resulting width. Use **Compare alongside selected repair** to compare real alternatives if available.

![A measured example with original, violating and repaired states rendered together](docs/walkthrough/13-repair.png)

The screenshot illustrates the predefined movement example. Your learned function names, solver input, timings and number of alternatives may differ.

### 7. Verify the repaired program

1. With the reorder selected, click **Verify repair**. Check the displayed program, requirement version and role. Expand **Protected evidence** to inspect the original manual edits and clarification answers.
2. Set the ranges from step 5. Select **Run formal verification**. A successful result reads **Formally verified within supported domain**. The solver status **unsat** means no permitted input can cause the encoded failure. Here doubling a width no greater than 30 m stays within the 60 m building limit. Moving by the new width makes the equality hold.
3. Select **Export JSON** to save the report. The laboratory also stores completed runs in **Saved certificates**.
4. For a useful negative test, change maximum width to **31** and run again. Doubling 31 produces 62 m. Expect a counterexample for an invalid assignment. Restore 30, rerun and review the fresh result before continuing.

The formal check covers the declared integer ranges, supported arithmetic, selected roles and requirements. It does not certify a larger city, continuous real-valued inputs or every possible use of either function.

![Verification Laboratory with role bounds, a program and a scoped solver verdict](docs/walkthrough/15-certificate.png)

### 8. Preview safely and optionally apply

1. Close verification. **Save repair → Save version** preserves a named alternative separately from the source functions.
2. Choose **Preview**, bind the hypothetical role to **BLD-001**, then select **Preview in city**. Confirm width 25 → 50 m and X 16 → 66 m on the real demo building. A solver witness can have different dimensions.
3. Choose **Cancel preview** to finish without committing. To demonstrate approval in your separate demo project, preview again, inspect the change and choose **Apply repair**. This saves the change and any pending edits.
4. Choose **Undo** to restore the previous building, **Redo** to restore the repair, then **Save**. Reload the same URL to inspect the saved result and grouped history.

![The final preview on a mapped city building before approval](docs/walkthrough/16-preview.png)

## Control reference

### City, inspector and history

| Control | How to use it and what changes |
|---|---|
| Building count, **Find building** | Search name, ID or category. Click a row to select. Click a building directly for the same inspection. |
| Camera menu | **Perspective** gives depth, **Isometric** supports comparison, **Bird’s-eye** shows the plan and **Street level** lowers the view. Click the compass for north-up overhead. |
| Orbit, pan and zoom | Left-drag on the background, right-drag, or scroll. Double-click a building or press **F** to focus. **Reset camera** or Home restores framing. |
| **Graphics quality**, **Toggle fullscreen**, help | Economy reduces rendering work. Balanced is a useful starting point. High favors detail. Fullscreen expands the view where supported. **Controls & keys**, the question mark and the mouse hint display shortcuts. |
| **Select** V, **Move** G, **Rotate** R, **Resize** S | Select a building, choose a tool, drag its handles and release to record one completed action. Esc cancels a pending edit. |
| **Add building** A, **Duplicate building** Ctrl+D | Choose the tool, then click the ground to place the new building or copy. Esc cancels placement. **Delete building** or Delete removes the selected building. |
| **Inspector** | Hide and reopen with the panel icons. Height ranges from 4–180 m. Width and depth range from 6–60 m. Position X and Z are center coordinates from −230 to 230 m. Rotation ranges from −360° to 360°. Enter accepts a numeric draft. Esc cancels it. Drag sliders for quick changes. |
| **Category**, **Colour** | Category selects the architectural material. Skyscraper uses glass, Residential uses masonry and Commercial uses composite. Pick a swatch or open the custom color field. These appearance changes are recorded separately from learnable numeric examples. |
| **Demonstrations** | Expand the bottom bar and open an entry to inspect the before and after states, changed fields, differences and available ratios. Violet diamonds identify selected teaching examples. The download icon exports history as JSON. |
| **Undo**, **Redo**, **Save** | Ctrl+Z, Ctrl+Y and Ctrl+S. A new edit after undo starts a new branch. A grouped program requires one undo. Loading is automatic on opening the same project URL. Exported history is for inspection, with no JSON import button. |
| **Reset** | **Cancel** keeps your project. Confirming **Reset scene** replaces the saved city and clears its action history. This can invalidate linked evidence. Use a fresh demo database to start over safely. |

### Rule Laboratory · L

Use the laboratory to express a rule yourself or to check how a generated rule works. In **Program**, select **Double height below 30 m**. Choose a building 20 m tall, select **Preview rule** and inspect the trace. The predicted height is 40 m. A height of 30 m skips the change. **Cancel** returns to editing.

![Editing a conditional program in the Rule Laboratory](docs/rule-laboratory.png)

- **New** creates a custom draft. **Save as → Save program** stores a named copy. **Save to Function DNA** opens a reusable function definition.
- **Set height**, **Set width** and **Set depth** assign values. **Move** adds X/Z offsets. **Set position** assigns absolute coordinates. **Rotate** adds degrees. **Scale all dimensions** multiplies all three dimensions. **Set colour** changes appearance.
- Choose **Number** or a building property as the value source. Choosing an operator under **Calculate** expands it into two operands. Try Width × 1.25. On a 20 m width, the result is 25 m. Addition, subtraction and division work the same way. Avoid zero divisors. **Keep left** or **Keep right** simplifies a calculation.
- **Enable condition** adds a test. Select a comparison or **Building type**. **AND** requires both clauses, **OR** accepts either, and **NOT** reverses a result. The condition menu modifies or removes nested clauses. **Then** runs on success, **Otherwise** on failure. Remove the optional branch before switching off the condition.
- Add a step, use arrows to reorder and the remove icon to discard a step. A later step reads earlier changes. Compare **Resize then move** with **Move by one width** to see a different displacement. Other examples include **Increase width by 25%**, **Rotate by 45°** and **Recolour commercial buildings**.
- **Selected** targets one building, **Choose…** opens a searchable checklist and **Entire scene** targets all. **Change** returns to target selection. **Inspect result** changes which building's trace is shown. The focus icon centers that building. **Apply & save** commits the reviewed group. **Undo program** reverses it and **Edit rule** returns to the draft.

### Intelligence Studio · I

**Teaching** records manual edits. Closing the studio stops recording. **Previous edits** lets you reuse older examples. Select up to 24 edits of the same output type. Use a single dimension, rotation or X/Z movement. A cancelled edit, program, undo or redo cannot teach. Deselect accidental edits even if you later undid them. Changing the evidence clears old search results.

**Hypotheses** shows matching and rejected programs. **How these rules are ranked** explains the comparison. Choose an entry to compare observed and predicted values and inspect unrelated changes. **Back to evidence** returns to teaching. **Saved rules** retrieves named discoveries. Select one to **Preview discovered rule**, then **Apply discovered rule** or **Cancel**. **Back to rule** returns from the trace.

| Hypothesis Chamber control | Purpose |
|---|---|
| **Open Hypothesis Chamber**, outcome cards and page arrows | Reopen a question, choose a proposed answer or browse more values. Only confirming **Select intended outcome** submits the choice. |
| **Another question**, **Skip question** | Request a different question or skip the current one without providing a training answer. |
| **None of these → Submit correction** | Enter the intended output. The engine checks the correction and can search again for matching programs. |
| **Undo last answer**, **Reload session** | Restore the earlier hypotheses, or retrieve current server state after a stale submission. |
| **Complete session**, **Add a manual example** | Finish clarification with surviving candidates or return to collect stronger evidence. Inspect **Evidence and questions** and **Eliminated programs** to explain decisions. |
| **Saved sessions** | Reopen a stored active session by its ID and answer count. The close icon dismisses the chamber. |

**ML Laboratory** explains search order. Choose **Default**, **Symbolic** or **ML-guided** for the next run. **Validation & feature importance** describes the trained model. **Discover again** runs a new search. **Compare methods** uses the same evidence. Inspect each order and use replay, previous, next, the slider or an individual candidate to see the recorded evaluations. Playback speed is illustrative. Use **Search timing** for actual latency. A top-ranked candidate still needs interpreter checks.

![The model and recorded ranking comparison](docs/ml-laboratory.png)

### Composition Studio · C

**Function DNA** is the versioned library. Expand or refresh it, search by name, and inspect **Function version** and **Version & origin**. **New function** offers **Function source** for a custom program, example, saved program or AI discovery. Expose a numeric constant for manual functions, give it a parameter name, set minimum and maximum and supply a default in the expression. For example, expose a growth factor to try 1.5 or 2 in different blocks.

- **Edit function → Save version** retains prior versions. **Create variant** makes a separate manual function from a learned definition. **Delete function** requires confirmation for all versions and can be blocked by references.
- **Add v…**, **+** or dragging into **Sequence** inserts a specific version. **Load sequence** restores saved calls. Use the block controls to move, duplicate, remove or reset parameters. **Clear sequence** empties the draft. **Update composition** saves another version when available.
- During playback, use **Initial state**, **Previous step**, **Play sequence**, pause, **Next step**, **Final state** or the step slider. Select a building or a step and inspect **Compiled pseudocode**. The comparison switches between orders A and B. **Apply composition** or **Apply order A/B** commits the chosen final state. **Undo composition** reverses the group.

### Constraint Laboratory and Paradox Chamber · P

A requirement is a test on program behavior. Choose **New**, fill the fields and select **Save requirement**. Click an existing requirement to edit it and choose **Save changes** for a new version, or **Cancel**. Its switch changes whether it is enabled.

| Requirement family | Example and interpretation |
|---|---|
| **Maximum value**, **Minimum value**, **Position range** | Set a 60 m height cap or center bounds. A 75 m height exceeds that cap by 15 m. |
| **Preserve position**, **Preserve dimensions**, **Preserve category**, **Keep a property unchanged** | Compare against the input. For example, preserve depth during a widening program. |
| **Minimum spacing**, **No footprint overlap** | Measure edge clearance or penetration against neighbors. Touching can pass no-overlap and fail a positive clearance requirement. |
| **Stay within district**, **Avoid restricted region** | Test the whole footprint against a rectangle. A center inside a district can still leave a corner outside it. |
| **Move by original width**, **Move by final width**, **Height formula** | Compare absolute X displacement to starting or ending width, or compute the target height from input properties. |

Choose **Entire scene**, **Selected**, **Choose…** or **Category** as requirement scope. **Final state only** and **After every execution step** differ when temporary changes occur. A nested condition can contain several internal operations in a single execution block.

- **Check Current City** evaluates the current input or a proposed transformation. **Transform in report** controls which buildings execute it. Requirement scope separately controls what gets checked. Use **Focus in city** for a matching city report, then **Clear focus**.
- **Search for Failure** creates hypothetical buildings. **Boundary-guided** checks selected edges, **Seeded random** samples inputs and **Z3 symbolic** searches the supported mathematical domain. Review the reported method for fallback. **Reset domain** restores preset ranges. **Analysis limits** controls candidate, time, solver and pair budgets. **Cancel search** stops a pending campaign.
- **Built-in demos** exposes **Movement** and **Clearance**. Edit width factor, starting widths and X positions. **Reverse order** swaps movement operations. **Minimum gap (m)** sets the clearance test.
- Inside the report, use **Observation** or the filter and range controls for large lists. Step arrows, **Play trace**, pause, the slider and **First violation** locate the relevant execution point. **Edit inputs → Run edited inputs** changes a small hypothetical example. **Save as regression** flags a failing report for future replay. **Analysis history** opens previous runs. **Export JSON** downloads the result.

### Repair Multiverse

**Policy** sets the allowed changes. Use the strategy checkboxes to permit reordering, parameter or constant edits, expression replacements, conditions, insertions, movement, resizing and combinations. **Symmetric adjustments** constrains pair resizing. **Restore defaults** returns to the initial policy.

- **Mandatory protections** preserve the failing program's output. In **Protected fields and preferences**, **Allow changes** leaves a field free, **Prefer unchanged** adds cost and **Protect** forbids changing it.
- **Operations and movable buildings** can lock individual steps or restrict which buildings may move. **Protect demonstrations** adds saved manual examples to replay against the entire candidate. **Linked demos** and **Clarifications** protect the originating learned steps. **Mandatory requirements** includes other enabled saved constraints.
- **Ranking weights** changes how program edits, geometry, parameters, complexity and preferences affect cost. **Search budget and solver** controls candidate and generated test counts, time limits, seed and **Use Z3 where supported**. Larger budgets may take longer.
- **Alternatives** lists validated candidates and rejection reasons. **History** reopens recorded runs and saved versions. **Back to report** returns to the analysis. A bounded miss means that the search did not find a permitted solution.
- Click a building or use **Inspect building**. **Show input** switches the reference view, **Comparison slider** reveals aligned results and the expansion icon isolates one pane. **Restore comparison** returns to the group. Use **3D view**, **Footprint plan**, **Focus comparison**, step controls and the timeline. Cyan shows proposals, violet denotes alternatives, crimson shows violations, emerald indicates a satisfied observation and amber marks changes or uncertainty.

**Practice spacing** in a clean demo with no unrelated restrictions. Two 20 m widths at X = 0 and 30, identical Z and zero rotation grow by a factor of 1.5. The new gap is 30 − 15 − 15 = 0 m. Require 5 m. Protect positions and look for factor 1.25. Protect dimensions instead and look for a 5 m movement or a pair of 2.5 m movements apart. Protect both to see the blocked case.

![Clearance measured before and after a parameter change](docs/repair-clearance.png)

### Verification Laboratory

Open it from **Paradox Chamber** or **Verify repair**. Choose a program in **Program or repair** and select mandatory requirements. A stored repair retains its own requirements. Expand each role under **Integer domain · inclusive** to edit bounds and categories. **Run bounded tests** evaluates finite inputs, including numerical cases outside symbolic support. Larger city repairs use a frozen snapshot. **Cancel verification** stops a pending job. **Saved certificates** retrieves past results. Expand **Execution trace** when available and **Evidence and version pins** to inspect the actual query.

| Verdict | What to do |
|---|---|
| Formally verified within supported domain | Read the exact ranges, arithmetic and requirements before relying on it. |
| Passed declared test cases | Treat the result as evidence about those tests. |
| Confirmed counterexample | Review the failing input and interpreter replay. |
| Requirement violated | Inspect the numerical failure or protected evidence mismatch. |
| Unsupported | Try bounded tests or a faithfully representable program and domain. |
| Inconclusive | Inspect scope, timeout or replay details before retrying. |
| Stale certificate | Retrieve current versions and run a fresh check. Downloaded files do not update automatically. |

### Guided demo

The toolbar opens eight shortcuts. **Teach a transformation** and **Clarify intent** lead into Intelligence Studio. **Compose functions** opens the library. **Define requirements** opens Constraint Laboratory. **Break an execution order** and **Resolve a clearance conflict** load editable preset inputs. **Verify a solution** opens verification. **Compare and approve** leads back to the chamber for selecting an existing failed report and its repair history. These shortcuts leave the decisions to you.

## Troubleshooting

| Symptom | Next check |
|---|---|
| Incorrect starting values | Check the URL and database path. Start a fresh demo on another free port if needed. |
| No building view | Enable hardware acceleration and WebGL 2. Try Economy. Check [demo health](http://127.0.0.1:8010/api/health). If the API works but the editor is absent, build the frontend and restart. |
| Discover rules is disabled | Stop teaching and select compatible manual edits. Exclude appearance changes, automatic operations and unrelated setup edits. |
| No questions appear | There may already be one survivor, no distinguishing input or no matching program. Inspect the message and add a different useful example if needed. |
| Rule missing in composition | Save the discovery, import it into Function DNA, click **Save function**, then refresh the library. |
| No permitted repair | Inspect every enabled requirement and the locked fields. Verify that movement is permitted and the final position is free to change. |
| Preview or approval rejected | Recheck the target, neighboring buildings, field bounds and dependency versions. Repeat the analysis if its snapshot is stale. |
| Another tab saved first | Export your local history, then reload the current scene. There is no automatic merge. |

For a technical explanation of each step, continue to [the engineering guide](PARADOX_TECHNICAL_EXPLANATION.md).

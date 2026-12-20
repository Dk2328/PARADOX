# PARADOX user guide

To see the repair engine immediately, open **Paradox Chamber → Built-in demos → Movement → Run Analysis → Generate Repairs → Find repairs**. Inspect the two execution orders, then choose **Verify repair**. These inputs are predefined. The interpreter runs the program, the search generates the edits and the solver checks the selected domain. You can leave the report without touching the city.

For a longer demonstration, open the guided demo from the city toolbar or follow the steps below. The [90-second presentation](DEMO_SCRIPT.md) includes exact input presets for two learned functions.

## Keep experiments separate

Follow the [Windows setup instructions](README.md) first. In a new PowerShell window at the project root, start a separate project on port 8010.

```powershell
Set-Location backend
$env:PARADOX_DB = "$PWD\data\demo-$([guid]::NewGuid()).sqlite3"
Write-Output $env:PARADOX_DB
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

Open [the demonstration project](http://127.0.0.1:8010). Keep the printed database path if you want to continue this project another day. Stop the server with Ctrl+C. To reopen it, set `PARADOX_DB` to that same absolute path before starting the server. Each execution of the full block above chooses a new path.

**Reset scene** replaces the saved city and clears its action history. Use a separate database to explore. Resetting the camera with Home is safe.

## 1. Find a building and teach a rule

The building count opens a searchable list. Select **BLD-001**, Meridian Tower. Left-drag to orbit, right-drag to pan, scroll to zoom and press **F** to focus. Double-clicking also focuses a building. If the view is slow, choose **Economy** in graphics settings.

1. Set Height to **20** and press Enter before recording. This is a setup edit.
2. Open **Intelligence Studio** with **I**. Choose **Start teaching**, change Height to **40**, press Enter and **Stop teaching**. Confirm one selected demonstration. Save the scene so its evidence survives reload.
3. In **ML Laboratory**, select **ML-guided** under **Next search**. Choose **Discover rules**. Inspect the candidates that doubled height, added 20 or assigned 40. Each can match the same edit. **Compare methods** shows execution order and timings. The forest prioritizes candidates while the interpreter decides which fit.
4. Choose **Start active learning**. For each hypothetical building, find the outcome twice the original height, then **Select intended outcome**. The generated building can change. Read the input each time. **Find outcome by value** helps with many options.
5. Use **None of these** to give a corrected final value. **Skip question** preserves the current candidates. **Undo last answer** restores the previous choice. Saved sessions let you resume after reloading. If ambiguity remains, inspect the surviving code before selecting one.
6. Pick the doubling program, **Save discovered rule**, enter a name, then **Save and open Function DNA → Save function**. Saving a rule and saving your edited city are separate operations.

**Clear teaching session** clears the selection, leaving saved edits and rules available. The learner accepts one dimension, rotation or movement in X/Z per example. Use the same output type throughout a session. Appearance changes, undo, redo and automatic program runs cannot teach.

![Hypothetical input and interpreter-generated alternatives](docs/hypothesis-chamber.png)

## 2. Compose two transformations

Open **Composition Studio** with **C**. Use the [learned movement and width presets](DEMO_SCRIPT.md) or create the hand-authored **MOVE_BY_WIDTH** and **DOUBLE_WIDTH** examples with **New function → Save function**. Keep their default factors. The examples are useful if you want to skip teaching.

Add the mover first and the doubler second using each **+** button. Select BLD-001. With starting width 25 m and X = 16 m, **Preview composition** should end at width 50 m and X = 41 m. **Compare Execution Order** with the reverse sequence gives X = 66 m at the same final width. Play or scrub the trace, then cancel. **Save composition**, name the mover-first sequence and choose **Save function**.

To edit a learned body, use **Create variant**. The original remains available. A composition calls particular versions. Save the composition before switching workspaces.

## 3. Ask the engine to find a failure

1. Keep BLD-001 selected. Open **Paradox Chamber** with **P**, then **Constraint Laboratory**. Set **Constraint type** to **Move by final width**, timing to **Final state only** and building scope to **Selected**. Name the requirement and **Save requirement**. A scope of the entire scene would also check stationary neighbours.
2. **Open Paradox Chamber**, choose **Search for Failure** and select the saved sequence in **Function or composition**. Choose **Z3 symbolic**. Try integer widths 6–30 m, X from −60 to 60 m and rotation fixed at 0°. Choose **Run Analysis**.
3. Inspect the failing input and execution trace. With starting width `w`, the original order moves by `w` and ends at width `2w`. Its shortfall is `w`. A solver can return any admissible witness. **Save report** preserves the analysis, and **Replay** checks the stored trace.
4. To inspect the actual district, choose **Check Current City** and the correct transformation targets. **Focus in city** is available for a matching city report. Hypothetical inputs stay separate.

## 4. Compare repairs

Select a confirmed violation, choose **Generate Repairs**, review the policy and choose **Find repairs**. Leave reordering enabled. For the movement case, look for doubling before moving. Read **Program**, **Validation**, **Cost** and **Trace**. A change can cost less because it sacrifices a property you care about. Set a mandatory protection if the property must remain unchanged.

- When several repairs pass, choose another under **Compare alongside selected repair**. Drag in the 3D view to orbit the linked cameras. Scroll to zoom. **Focus comparison** restores framing.
- Select a building in the 3D view or use **Inspect building**. Compare numeric differences at the same execution step. Use the expansion control to inspect one reality and restore comparison afterward.
- **Footprint plan** shows spatial relationships from above. **Comparison slider** reveals aligned states. The play button and step slider follow actual trace states.
- Crimson indicates a violation and emerald a satisfied observation at that evaluation. Cyan marks proposed geometry, violet identifies alternatives and amber flags changes or uncertainty. Check the measured values and scope before drawing broader conclusions.

### Try the clearance case independently

In a fresh demonstration project, select **Built-in demos → Clearance**. Start with two 20 m widths, X = 0 and 30 m, equal Z, zero rotation, factor 1.5 and minimum gap 5 m. After expansion the two 30 m footprints touch. Run analysis and search for repairs.

| Policy | What to look for |
| --- | --- |
| Protect positions | Reducing the expansion factor to 1.25 leaves two widths of 25 m and a 5 m gap. |
| Protect dimensions | A 5 m move by one building or equal 2.5 m moves apart can preserve both expanded widths. |
| Allow both | Inspect alternatives that combine smaller changes. |
| Protect both | The selected example cannot gain clearance through movement or resizing. Read the bounded search result. |

Locks preserve the **failing program's output**. Use a preservation requirement to retain a property from the initial input. Every enabled saved requirement participates in repair validation, including requirements outside the selected example. A different project can give different results.

## 5. Check a proposed solution

Open **Verification Laboratory** from Paradox Chamber, or use **Verify repair** for the selected alternative. Check function versions, required observations, protected evidence and ranges for each input role. A repair keeps the requirements and evidence from its search. Use **Run formal verification** for a supported domain or **Run bounded tests** to inspect finite cases. A full-city repair can be tested on its original snapshot. Formal queries cover at most two input roles. The laboratory keeps certificate history. Use **Export JSON** to retain the query, result and supporting data.

For movement, include the real target's starting width and position in the domain. For the clearance example, fix each role's X to its original centre, both widths to 20, Z to 0 and rotation to 0. A result on those centres says nothing about closer centres. Independent ranges can allow coincident buildings, even if the example starts 30 m apart.

A confirmed counterexample identifies a failing input. A formal result is limited to its declared domain and execution semantics. A passed test suite covers only its listed probes. Treat unsupported, stale and inconclusive reports as unresolved. Review any change to an input range, function or requirement with a fresh run.

## 6. Approve or leave the project untouched

**Save repair → Save version** stores the alternative without applying it. Uniform programs can also become new Function DNA definitions. Corrections tied to individual building IDs stay in repair history.

1. Choose **Preview**. Bind hypothetical roles to distinct city buildings when prompted. Preserve an explicit ID scope, such as BLD-001. Choose **Preview in city** and check all returned changes. Nearby buildings can invalidate a repair that worked for an isolated pair.
2. **Cancel preview** leaves the scene untouched. To commit, preview again and choose **Apply repair**. This also saves pending edits. A changed revision, stale dependency or expired preview requires a new check.
3. Use **Undo** once for the group and **Redo** to restore it. Choose **Save** before reloading. Inspect **Demonstrations** for the recorded program and navigation events.

If the server rejects an outdated save, export local history before reloading. There is no automatic merge. For a blank canvas check WebGL 2 and hardware acceleration. For a connection failure check the health endpoint on the same port, such as [the demonstration API health check](http://127.0.0.1:8010/api/health).

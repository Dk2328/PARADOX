# A 90-second PARADOX demonstration

The question for the audience is **what should happen when one learned function changes a value another one reads?** The first scene shows why a human clarification matters. The second follows two independent learned functions from composition to an approved repair.

This is a presentation schedule. Prepare the two functions and the requirement ahead of time. For a 90-second cut, record the longer interactions in the same disposable project and use cuts between completed operations. Leave answer choices, verdicts and actual timings visible. For a live walkthrough, allow extra time for questions and solver runs.

## Prepare the project

Use the [isolated Windows launch](USER_GUIDE.md) to start a fresh Harbor District. Keep the project URL, database path and an open copy of the [benchmark report](FINAL_BENCHMARK_REPORT.md). The following values are **editable input presets**. They do not supply a program, witness or repair to the engine.

| Preset | Building | Setup before teaching | Manual action while teaching |
| --- | --- | --- | --- |
| Move A | BLD-002 | Width 20, X −16 | Set X to 4 |
| Move B | BLD-003 | Width 24, X 16 | Set X to 40 |
| Expand A | BLD-002 | Keep the resulting position and width 20 | Set width to 40 |
| Expand B | BLD-003 | Keep the resulting position and width 24 | Set width to 48 |
| Height | BLD-001 | Height 20, original width 25 and X 16 | Set height to 40 |

1. In the inspector, prepare the two widths **outside** teaching. Use **I → Start teaching**, perform just the two X edits and **Stop teaching**. Save the scene. Discover from exactly those two edits. Inspect the survivors and select the relative X displacement by width with zero Z movement, `MOVE(width, 0)`. Save the discovery as **Move by width**, then **Save and open Function DNA → Save function**.
2. Return to Intelligence Studio and clear the teaching selection. Record just the two width edits together. Stop, save the scene and discover. Select `SET_WIDTH(width × 2)`, then save the discovery and its Function DNA entry as **Double width**. Retain both original definitions. If you selected extra actions, use **Previous edits** to isolate the pair.
3. Select BLD-001. In **Paradox Chamber → Constraint Laboratory**, choose **Move by final width**, **Final state only** and **Selected**. Save this as the only enabled requirement. Its building ID will be the role used for search and city preview. Set BLD-001's height to 20 outside teaching, save the scene and clear the teaching selection. Leave BLD-001 selected.
4. In rehearsal, practise adding the two learned functions in order, saving the composition and selecting it under **Search for Failure**. Use the integer ranges in the table below. During the presentation, inspect the actual generated input. Any starting width `w` in this domain should give a shortfall of `w` for the mover-first order. For another take after applying a repair, undo the grouped application, save, then restore the height setup before starting a fresh teaching selection.

| Search and verification role | Width | Height | Depth | X | Z | Rotation | Category |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BLD-001 | 6–30 | 10–90 | 8–34 | −60–60 | −50–50 | 0 | Include Skyscraper |

## On screen

| Time | Action | Suggested narration |
| --- | --- | --- |
| 0–10 s | Orbit the district, focus BLD-001 and show the inspector. | “This district has 76 buildings. I can teach the editor by changing one of them.” |
| 10–25 s | Start teaching, edit height from 20 to 40 and stop. Select ML-guided discovery. Show the consistent expressions. | “Doubling, adding twenty and setting forty all explain my edit. The model orders candidates. The interpreter checks each one.” |
| 25–40 s | Start active learning. Read the generated input. Pick twice that height and show the survivors. | “The engine found an input where the predictions differ. My answer eliminates every rule that disagrees.” |
| 40–50 s | Save the scene. In Composition Studio add **Move by width**, then **Double width**. Save this sequence as **Shift then expand**. | “I taught these two functions separately. Now the movement reads the width before the next function changes it.” |
| 50–60 s | Under **Search for Failure** choose the saved sequence, the scoped requirement and **Z3 symbolic**. Run analysis and show actual and required values. | “I want the displacement to equal the final width. Here is an input where the two differ, replayed by the interpreter.” |
| 60–75 s | **Generate Repairs → Find repairs**. Keep learned bodies protected and order editable. Select the reorder. Play the comparison and inspect its code and cost. | “Changing the call order preserves both definitions. On this input the movement now uses the expanded width.” |
| 75–85 s | Choose **Verify repair**. Confirm the domain, run formal verification and show the solver status and scope. | If verified, say “Z3 excluded a failing execution within these integer ranges. Wider buildings need a new check.” Otherwise read the reported limitation or witness. |
| 85–90 s | Return to the repair, preview BLD-001, approve the reviewed change in the demo project and cut to the paired benchmark. | “Here is the approved result. Guided search and enumeration each solved 17 of 20 repair tasks.” |

## Rehearsal checks and alternate ending

- For the city target, width 25 doubles to 50. The original X of 16 becomes 41 in the violating order and 66 in the reordered program. The solver witness can have different values. Check the **city preview** before approving.
- If a repair is unavailable, inspect the rejection reasons, applicable requirements and evidence. Save demonstrations before starting a new analysis. A stale project requires a current report. Do not substitute a prerecorded success for a failed live run.
- After approval, show **Undo → Redo → Save**, reload and confirm the surviving change and grouped history.
- For a second clip, start a separate demo project. Use **Built-in demos → Clearance** with widths 20, centres 30 apart, factor 1.5 and a 5 m gap. Search once with positions protected and again with dimensions protected. Compare the observed spacing, cost and changed properties. Protect both to show an unsuccessful bounded search. See the [operator guide](USER_GUIDE.md) for verification of this pair.

The [repair comparison](BENCHMARK_REPORT_PHASE_8.md) includes the unsuccessful tasks and the higher guided latency. Keep those figures available during questions.

# PARADOX · Portfolio copy

## Professional announcement

Two rules worked on their own. Together, they moved a building six metres when it needed to move twelve.

I built PARADOX to explore a question I kept coming back to as an Information Technology undergraduate. If software can learn a rule from examples, how can a person check what it learned and fix it when it fails?

In a 76-building 3D district, I taught the editor to move a building by its width and to double that width. It generated executable programs, asked me to choose between outcomes and let me combine the two functions.

The order mattered. Moving first read the old width. Z3 found a failing input, the interpreter replayed the failure, and the repair engine proposed switching the operations. I could compare both outcomes in 3D before touching the city.

One result surprised me. Across 30 paired synthetic tasks, information-gain questions used 49 answers versus 74 for random selection. Both recovered the intended program in 17 cases. Better questions reduced the effort, while some ambiguity remained.

I used Python, FastAPI, SQLite, scikit-learn, Z3, React, TypeScript and Three.js, with OpenAI Codex assisting in development, testing and documentation.

My biggest lesson was to give each claim its own test. A program can match the examples, pass unseen probes and still need a precisely stated verification domain.

I’m looking for opportunities in AI engineering and software development. I’d love to hear how other teams make learned behavior easier to inspect.

GitHub · [insert approved repository URL]

Live demo · [insert tested public URL]

#AIEngineering #ProgramSynthesis #SoftwareDevelopment #FormalVerification #ThreeJS

## Short version

What breaks when two correct building transformations run in the wrong order?

In PARADOX, a 3D editor I built with help from OpenAI Codex, Z3 found a six-metre shortfall. The system replayed it, suggested a reorder and verified the repair over a bounded integer domain. I could inspect the result in a 76-building city before accepting it.

Building with Python, TypeScript and Three.js taught me why a good AI interface should show the counterexample alongside the recommendation.

GitHub · [insert approved repository URL]

Demo · [insert tested public URL]

#AIEngineering #SoftwareEngineering #FormalVerification

## Technical version

A building starts at X = 0 with width 6 m. The program moves it by its width, then doubles its width. The final position is 6 m. The intended displacement is the final width, 12 m.

I built PARADOX to make this kind of error inspectable from the original examples through to a proposed fix.

1. Manual edits become before-and-after records. Bounded search builds typed programs, and a deterministic interpreter tests them. Information gain selects an input that separates alternative predictions.
2. A Random Forest trained offline ranks candidates. On 1,000 regular held-out synthetic tasks, 962 first-ranked candidates passed the examples and hidden probes, versus 167 in generation order. The median full search took 14.56 ms with ranking and 12.12 ms without it. Better ordering carried a cost.
3. Saved functions carry their versions into a composition. Z3 searches for a violating input under explicit bounds. A concrete replay checks the witness.
4. Repair candidates must preserve protected examples. In the walkthrough, two of three passed. Reordering the functions doubled the width before the move. Three teaching edits and two clarifications still passed.
5. The repaired query for a violation or execution error was unsatisfiable for the specified integer domain, including widths 6–30 m and zero rotation. At 31 m, doubling exceeds the editor’s 60 m limit. That boundary belongs next to the result.
6. React and Three.js show a separate preview. A 25 m building at X = 16 became 50 m wide at X = 66. Cancelling kept the original state.

The part I learned most from was joining Python, FastAPI, SQLite, scikit-learn, Z3 and TypeScript around one executable rule. OpenAI Codex assisted with implementation, testing and documentation. I’m interested in AI and software engineering roles involving developer tools and reliable automation.

GitHub · [insert approved repository URL]

Live demo · [insert tested public URL]

#ProgramSynthesis #ExplainableAI #FormalMethods #Python #TypeScript

## Repository and posting notes

- **Name** · PARADOX
- **Description** · Interactive 3D programming by demonstration. Learn and compose typed rules, replay Z3 counterexamples, compare repairs and verify bounded behavior before applying changes.
- **Tagline** · Teach it. Break it. Let intelligence rebuild it.
- **Media order** · Start with the six-metre failure. Follow with the teaching question, comparison, certificate and city preview. The [90-second script](DEMO_SCRIPT.md) is a separate narration plan. The captured walkthrough is a shorter silent cut.
- Check personal statements before posting. Replace the two placeholders after publication or remove those lines. Use the [benchmarks](FINAL_BENCHMARK_REPORT.md), [walkthrough record](FINAL_PROJECT_AUDIT.md) and [three résumé bullets](RESUME_PROJECT_DESCRIPTION.md) for follow-up questions.

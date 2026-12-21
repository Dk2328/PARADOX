# PARADOX v1.0.2 · Targeted test record

These are checks of the patch on Windows with the production frontend. Earlier results in [the final test report](FINAL_TEST_REPORT.md) remain historical. No training, dataset generation or benchmark reruns were required.

| Check | Evidence |
|---|---|
| Temporary FastAPI and Starlette service | 6 passed with `python -m pytest -q tests/test_public_demo.py` in backend. Includes isolation, limits, no-store on scenes, a stateless health check, denied cross-site scene access and immutable caching for fingerprinted assets. |
| Editor | 9 passed with `npx tsx --test tests/editor.test.ts` in frontend. The first run caught a changed malformed-scene diagnostic. Restored the expected wording, retained the assertion and added a test for 502, startup HTML, full slots and recovery. |
| Frontend build | `npm run build` passed TypeScript checking and Vite production bundling. |
| Launch page | Local Chrome at 1366 × 768 and 390 × 844. No horizontal overflow. Simulated 502 and healthy responses produced appropriate states on successive button clicks. |
| Public-mode local rehearsal | Chrome at 1366 × 768 loaded 76 buildings and a live WebGL 2 context. Guided demo opened Movement. Analysis confirmed the conflict, the comparison rendered three panes and formal verification returned UNSAT. The first browser read its certificate with HTTP 200. The second had zero edits and received 404 for that certificate. |
| Full local workflow | In a separate database at 1440 × 820, recorded two movement examples and one expansion. The two searches returned 11 and 16 consistent candidates from 230 and 112 evaluated. Clarifying 22 → 44 and 8 → 16 left one width rule. Composed move then expand, found and replayed a 6 m versus 12 m contradiction. Two of three repair candidates validated. The winning reorder passed eight checks. Z3 returned UNSAT within the declared domain and five protected cases passed separately. Preview changed width 25 → 50 and X 16 → 66 without mutating the saved scene. Cancel preserved it. |

## How to reproduce

Use a fresh [local rehearsal](README.md#installation-and-startup) for the [teaching walkthrough](PARADOX_USER_MANUAL.md). To check the separate 20 m preset, follow [the temporary service instructions](DEPLOYMENT_GUIDE.md) and choose **Guided demo → Quick experience**. Check **Run Analysis → Generate Repairs → Find repairs → Verify repair**. Compare a second clean browser profile with the first. Never use your private city as a test fixture.

## Interpretation

The proof excludes defined failures and violations of the selected final-width requirement for the stated integer input bounds, including widths 6–30 m and zero rotation. No inference is made for arbitrary programs, continuous inputs or unrelated spatial requirements. A gateway 502 can happen before the app runs. Local checks do not certify hosted availability.

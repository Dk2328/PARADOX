# Phase 1 verification

Checked on Windows on 15 December 2026 with Node 22.19.0, npm 10.9.3, Python 3.14.3 and desktop Chrome 158.0.8127.109 in headless mode.

| Check | Result |
| --- | --- |
| setup.cmd | Passed. npm ci installed the locked dependencies, TypeScript checked the app and Vite built the production assets. |
| start.cmd | Passed. FastAPI served the built editor on 127.0.0.1 port 8000. |
| Backend tests | 22 passed, including database restart, optimistic revisions, validation and history integrity. |
| Frontend tests | 12 passed, including recorder behavior, save races, deterministic streets and architectural geometry. |
| Production browser integration | Passed against a temporary SQLite database. No uncaught page or browser console errors. |

## Browser coverage

The browser test picked multiple buildings, dragged the move, rotation and resize gizmos and reversed each edit. It changed dimensions, position, rotation, category and colour, duplicated a building, deleted the copy, placed a new building and saved the scene. It verified 19 recorded actions and checked the 80 m to 94 m height snapshots. It then reloaded, expanded history, undid a saved action and reset the temporary scene.

The test also exercised search, isometric picking, all camera presets, camera reset, double-click focus, pan, zoom, orbit and three graphics settings. Screenshots were inspected in perspective, isometric, overhead and street views. A separate production smoke check dragged the height slider from 80 m to 111 m and verified a single completed demonstration, then changed the custom colour and checked the second entry.

## Performance observation

With the default 76 buildings, the Balanced preset and a 1440 × 900 browser viewport, the automated orbit sample counted **357 main-framebuffer clears across 3.391 seconds**. The test instruments WebGL clears after warm-up to check that frames keep rendering during camera movement. It skips offscreen shadow passes. This measures work submitted by the renderer. Actual frames presented to a display and input latency were not measured.

Chrome reported Intel Graphics through ANGLE and Direct3D 11. The RTX 4050 target remains unverified. Repeat on the intended graphics adapter in a visible browser using a performance trace during sustained orbit and edits. Record the viewport, device pixel ratio, browser, power mode and quality setting alongside any frame-rate claim.

## Visual checks

![Orthographic isometric preset](isometric.png)

![Two recorded edits and the reserved intelligence panel](history.png)

# Dependency and asset review

## What ships

The project creates its city, facades, streets, vehicles and vegetation in code. The screenshots are application captures. The source includes an SVG mark, model JSON and numeric experiment summaries. The trained ranker uses synthetic transformations. This archive omits the underlying training shards and local user projects. Setup obtains the pinned packages through package managers.

[Dependency inventory](docs/dependency-inventory.json) records 225 package locations from the npm lock, including optional and build dependencies, and the versions and declared licenses for 22 distinct Python pins checked against installed distributions. The [npm lock](frontend/package-lock.json) and [production](backend/requirements-production.txt), [local](backend/requirements.txt) and [ML](backend/requirements-ml.txt) files specify the inputs. Python distributions can bring in additional dependencies and native components. Retain the metadata and bundled notices when shipping their binaries.

## Browser assets

The [browser notices](frontend/public/third-party-notices.txt) cover the 69 non-development entries, including packages removed from some builds by tree shaking. Vite copies them to the public root. Keep this file alongside deployed assets.

- Inter Variable from Fontsource uses SIL Open Font License 1.1. Retain its copyright and OFL text with the fonts.
- Lucide React declares ISC and carries attribution for inherited MIT icons. React, Three.js and React Three Fiber declare MIT.
- The installed webgl-constants license states MIT even though its lock record has no license field. For packages without a separate local license file, supporting sources include the [React Three Fiber license](https://github.com/pmndrs/react-three-fiber/blob/master/LICENSE), [maath license](https://github.com/pmndrs/maath/blob/main/LICENSE) and [stats-gl package project](https://github.com/RenaudRohlinger/stats-gl). The upstream default branches can change. Check the matching release notices before external redistribution.
- draco3d and @mediapipe/tasks-vision declare Apache-2.0. The shared Apache text is included. Review component-specific NOTICE requirements if distributing optional decoders, native assets or models separately.
- The Python runtime includes MIT and BSD packages, the MIT-licensed Z3 distribution and Apache-2.0 OpenTelemetry API. The offline numerical stack includes additional bundled notices, particularly NumPy and SciPy. The editor runs inference from JSON without shipping scikit-learn in the hosting image.

## Project ownership and disclosure

OpenAI Codex assisted with implementation, tests, reports and release preparation. Review authorship, publication permissions and applicable academic requirements before submitting or publishing.

The owner has yet to select terms for original project code, assets, documentation and model. For permissive reuse of original code, consider the [MIT license text](https://opensource.org/license/mit) after confirming the copyright holder and intended scope. This recommendation grants no license. Keep third-party terms intact. See [GitHub’s repository licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository). This inventory documents a metadata and notice review. It cannot establish complete legal clearance.

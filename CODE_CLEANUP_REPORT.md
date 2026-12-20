# Release cleanup and source audit

## Scope

The reference was the archived Phase 12 distribution with 253 files. All original paths are retained. No source history existed in the recovered directory. The first Git snapshot represents the reviewed application as it stands, with a neutral local release identity. The earlier reports document development history.

| File | Change and reason |
|---|---|
| [Analysis engine](backend/app/paradox/engine.py) | Removed the unused Scene import. The same interpreter and constraints handle analysis. |
| [Program API tests](backend/tests/test_program_api.py) | Removed an unused deepcopy import. All assertions remain. |
| [Paradox inputs](frontend/src/paradox/Inputs.tsx) | Removed an unused array index argument. The control still uses the building ID. |
| [Git exclusions](.gitignore) and [attributes](.gitattributes) | Keep databases and sidecars, environment files, key files, dependency trees, caches, recordings and exports out of source. Preserve the model bytes and Windows launcher line endings. |
| [Release status](FINAL_COMPLETION_STATUS.md) | Removed local backup paths. Kept prior measurements separately labeled. |

AST name use and TypeScript unused-identifier checks supported the three code edits. The source review checked obvious placeholders, debugger statements, console logging and temporary notes. The offline data generator, benchmark and trainer intentionally emit progress. They are command-line tools. No broad formatting pass or unproven dead-code removal was attempted. Technical comments, agent instructions, notices and AI assistance disclosures remain.

## Separate hosting work

[Public demo mode](backend/app/public_demo.py) is an opt-in entry point with its [own tests](backend/tests/test_public_demo.py). It supplies isolated temporary projects and resource limits. The default FastAPI entry point still uses the private desktop workflow. The frontend build copies a [dependency notice](frontend/public/third-party-notices.txt). The original generator, DSL, scene renderer, ranking code and trained model were compared with the Phase 12 archive. They remain unchanged. No training, city regeneration in the personal project or dataset rebuild was needed.

## Release checks and limits

- Compare the file manifest with the earlier archive. Require the full model, lockfile, setup scripts, runtime pins, environment example and attribution. Check the model digest against the [held-out run](docs/ml-benchmark.json).
- Scan paths and contents for common tokens, private keys, credential assignments, personal directories, names, confidential identifiers and local database paths. Check Markdown targets. Inspect the actual archive with CRC and content checks. Pattern matching alone cannot prove the absence of every possible secret.
- Keep only the synthetic walkthrough media and certificate in the separate portfolio package. No personal SQLite file, database dump or saved browser profile ships. The sample environment contains only public configuration defaults.
- See the [test record](FINAL_TEST_REPORT.md) for current and historical results, [third-party review](THIRD_PARTY_NOTICES.md) for terms and outstanding owner decisions, and [hosting guide](DEPLOYMENT_GUIDE.md) for deployment limits. The release package includes a separate file manifest and SHA-256 checksums.

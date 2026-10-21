# Sync verification — 2026-10-21

Verification used a separate clone of the destination repository, initially containing only its original `.gitignore` and initial commit. Application files were copied through an explicit allowlist. No preinstalled project virtual environment or node_modules was copied. The original local application and excluded local files were preserved.

## Environment and results

Windows PowerShell 5.1.26100.9444; Python 3.13.11; Node.js 22.11.0; npm 10.9.0; uv 0.10.4. These are the tested versions, not a claim of testing every version allowed by dependency metadata.

| Check | Result |
| --- | --- |
| README Setup.ps1 | Passed: fresh `uv sync --frozen` and `npm ci`; blank backend/.env created from example |
| Backend `python -m pytest -q` | 55 passed, including snapshot compatibility and flight scenario boundaries |
| Frontend `npm run typecheck` | Passed |
| Frontend `npm test` | 36 passed across 4 files |
| Frontend `npm run build` | Passed; Vite production bundle generated |
| Test-Services.ps1 | 12 ownership cases passed; unrelated project commands rejected |
| Test-Readiness.ps1 | Missing/delayed/foreign listeners, access errors, timeout, and early exit cases passed |
| Create-Shortcuts.ps1 | Both generated links target this clone and valid PowerShell; no policy override arguments |
| Test-ServiceLifecycle.ps1 | Start, repeated Start without duplicates, stale process identity refusal, Stop, repeated Stop passed |
| browser-smoke.mjs | 8 groups passed in headless Microsoft Edge |
| configuration-smoke.mjs | 5 groups passed in headless Microsoft Edge |

The backend was started with blank credentials, confirmed by health status. Browser tests used fresh contexts and intercepted chat requests. **Live provider calls: zero.** Test services were stopped afterward. No execution policy or security setting was changed. Automated sandbox execution initially blocked PowerShell scripts; the same checks passed in the authorized host context without policy overrides.

## Commit scope

The original remote `.gitignore` and history are preserved. Application source, tests, dependency manifests, and lockfiles were retained. Preparation changes are limited to portable README/documentation, ignore rules, public bibliography links in defaults, generic unrelated-project paths in ownership tests, background service window settings, and a project-local shortcut generator. Current prompt text, module behavior, and the legacy snapshot regression fixture remain unchanged.

Included documentation covers current design, API contract, module evidence, optional manual observations, and this verification record. Supplied PDFs, private research documents, local reference-inspection records, incident history, and obsolete implementation notes are not distributed. The legacy snapshot is a synthetic compatibility fixture with no chat messages; it is not a selectable built-in scenario or a user's conversation export.

The final Git index is checked for prohibited paths, credential patterns, absolute user paths, and local incident details. Examples contain blank credentials. Ignore checks cover real .env files, dependencies, virtual environments, caches, logs, `.run/`, backups, incident folders, conversation exports, supplied papers, and generated shortcuts. Files excluded from the sync remain in the original local project.

## Practical limits

Live authentication, model availability, generated response quality, prompt adherence, and behavioral effects were not tested. No scoring or evaluation functionality was added. The Windows local development workflow was tested; cloud hosting and cross-platform launchers were not. Shortcuts were generated and inspected; interactive double-click/browser opening was not automated. No source-paper verification was repeated during this sync; retained research notes describe prior local review.

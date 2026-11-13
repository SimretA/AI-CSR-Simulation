# Verification record

## Weekly research tasks: module verification, policy layer, expertise module, hosted checks: 2026-11-11 (America/New_York)

| Check | Result |
| --- | --- |
| Backend regression suite | 118 passed locally (`backend/.venv/Scripts/python.exe -m pytest -q`): the earlier 99 plus local-only suites for the one-factor harness (frozen snapshots, retries, paid-call gates, baseline prompt hashes) and for the policy layer and expertise module (compilation, validation, compatibility, participant isolation; expertise defaults, reordering, independence from Competence language). The new and updated test files are kept locally and are not part of this repository |
| Frontend suite | 70 passed in 10 files locally (`npm test`): the earlier 62 plus a local-only suite (policy card, built-in module offer, expertise controls, stale-draft reproduction and recovery, frozen session details, participant view, observation columns) |
| Type check / production build | `npm run typecheck` and `npm run build` passed |
| Headless Microsoft Edge, local build with model calls blocked | `browser-smoke.mjs` 8 groups, `configuration-smoke.mjs` 5 groups, `ui-tasks-smoke.mjs` 3 groups (with local expectation updates for the sixth module card and the policy section), and a local-only weekly check script (policy layer, expertise module, participant-session regression and recovery, participant isolation, researcher isolation). Provider calls from these checks: zero |
| Hosted system | Read-only inspection of <https://ai-csr-simulation.onrender.com>: no sign-in in effect, participant-session routes absent, frontend bundle identical to a build of `origin/main` (`1eaa3ba`). Nothing was changed or deployed. Details are in the research team's local evaluation notes |
| Live model behavior | 252 calls to `gpt-5.6-terra`, explicitly authorized on 2026-11-11, all successful: five modules High vs Low with 5 repetitions (120 through the API harness, 30 through the real interface for Response speed), policy probes (48), language modules with the policy layer on (24), expertise (18), expertise x competence language (12). Provider-reported usage: 392,745 input and 34,536 output tokens. Run files are kept locally and are not part of this repository |
| Existing prompts | Base prompt, scenario text and the five module definitions are unchanged; with the policy layer off, all ten single-module conditions compile to the same prompt as before (checked against a local baseline prompt-hash fixture) |
| Local services | Restarted once with `scripts/Stop.ps1` / `scripts/Start.ps1` so the running backend loaded the new schema; ports unchanged (8030, 5173). Verification instances used ports 8031 and 8032 and were stopped afterwards |

Not changed: launcher scripts, `backend/.env`, authentication, participant isolation, the provider request itself (only the returned usage is now recorded), Git history (nothing committed, pushed, merged or deployed).

## Phase 2: GitHub integration, access protection, team testing, expanded harness: 2026-11-05 (America/New_York)

| Check | Result |
| --- | --- |
| Backend regression suite | 98 passed: Phase 1 suites plus `test_auth.py` (session cookie, throttle, fail-closed settings), `test_participants.py` (server-side sessions, isolation, revocation, transcript export), `test_limits.py` (rolling budgets, per-client throttle, concurrency, prompt cap) and the v2 harness tests |
| Frontend suite | 61 passed in 9 files: Phase 1 suites plus `auth.test.tsx` (sign-in gate, sign-out), rewritten `participant.test.tsx` (token route, server-side chat, sessions dialog), `observations.test.tsx` (prefill, CSV, record/export) |
| Type check / production build | `npm run typecheck` and `npm run build` passed |
| Docker image | Built from the branch. Protected container (`CSAT_REQUIRE_AUTH=true`, temporary password): `/healthz` 200 public; `/api/health`, `/api/defaults`, `/api/compile`, `/api/chat`, `/api/participant-sessions` 401 anonymous; wrong password 401; correct password sets `csat_session` HttpOnly SameSite=lax; health 200 with cookie; participant link returns case data only, chat without a model 503 with a participant-safe message, configuration injection 422, bad token 404; sign-out invalidates; the password never appeared in any response. Unprotected container: existing routing checks unchanged |
| Headless Microsoft Edge against the container | `scripts/ui-tasks-smoke.mjs` with password: 4 groups passed (sign-in gate and cookie flags; reordering; resizable split; participant sessions created from the draft, opened in a fresh unauthenticated context, nothing hidden leaked, refresh keeps the transcript, sign-out). Without password: `browser-smoke.mjs` 8 groups, `configuration-smoke.mjs` 5 groups, `ui-tasks-smoke.mjs` 3 groups passed. Provider calls from browser checks: zero |
| Behavioral harness | Mock mode with 5 repetitions: 20 conversations, 60 mocked calls, no failures; estimate mode: 60 calls, about 122k input tokens. **No live calls were made in Phase 2** |
| Public Render URL | **Not deployed.** No Render credentials were available; code-side protections are complete and container-verified. Owner steps in docs/deployment.md |
| GitHub | Branch `feature/phase2-secure-deployment` created from `main` in a separate clone; see the final report for commit SHAs and push/PR status |

Not changed: `shared/defaults.json`, module prompt texts, the provider adapter, launcher scripts, `backend/.env`.

## UI tasks, Render deployment and behavioral harness: 2026-11-05 (America/New_York)

| Check | Result |
| --- | --- |
| Backend regression suite | 67 passed (`backend/.venv/Scripts/python.exe -m pytest -q`): existing 55 plus module-order assembly, reordered flight modules reaching the provider in display order, deployment settings/CORS/static serving, and the 2x2 harness with a mocked provider |
| Frontend suite | 50 passed in 7 files (`npm test`): existing 36 plus StackPanel reordering (arrows, disabled ends, preserved settings), App prompt-order flow (recompile, View Prompt order, frozen conversation order), split divider (clamping, keyboard, pointer, persistence), view-mode routing, participant view (hidden controls, configured condition sent to backend, unavailable-assistant message, researcher view intact) |
| Type check / production build | `npm run typecheck` and `npm run build` passed |
| Docker image | `docker build -t csat-prompt-stack:local .` succeeded (388 MB). Container run with `PORT=10000` and blank credentials: `/api/health` 200, `/` and `/participant` and `/participant/` return the app shell, hashed assets served, `/api/nope` 404 JSON, `/api/compile` 200, chat 422/503 paths intact, runs as non-root user, no key in the container environment |
| Headless Microsoft Edge against the container (production build) | `scripts/ui-tasks-smoke.mjs`: 3 groups passed (reorder + backend prompt order + persistence after reload; drag/keyboard resize with minimum widths, persistence, hidden on 390 px; participant view hides configuration, starts the configured condition, survives refresh). Existing `browser-smoke.mjs` 8 groups and `configuration-smoke.mjs` 5 groups passed. Provider calls from browser checks: zero |
| Live model behavior | 12 real calls to `gpt-5.6-terra` through the production adapter via `verification.behavioral_matrix --mode live`; all succeeded. Observations and limitations in docs/behavioral-verification.md |
| Public Render URL | **Not verified.** No Render account credentials or CLI were available in this session, so nothing was deployed. All code-side work is complete; docs/deployment.md lists the exact remaining steps |

Not changed: shared/defaults.json (scenario facts, policies, module instructions and conditions), the provider adapter, launcher scripts, references, and backend/.env. The container test used blank credentials; the live behavioral run used the researcher's local backend/.env outside Docker.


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

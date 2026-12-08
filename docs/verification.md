# Verification record

## CSR expertise and Add module restored to the behavioral modules: 2026-11-20 (America/New_York)

| Check | Result |
| --- | --- |
| Scope | Frontend only: the configuration panel, the module card, the helpers for reordering and for naming settings without a control, tests, smoke scripts and documentation. Not changed: backend source, schema, compiler, `shared/defaults.json`, stored browser data |
| Audit | Both features were hidden, not removed: the expertise module was still in the defaults (off) and custom modules still compiled, validated, saved, loaded, exported and imported. The compiler sorts every module by `(order, id)` and has no expertise-specific path. The older `csat-prompt-stack` project has the same Add module workflow and no expertise module |
| Compiled prompts | For the ten single-module conditions and the all-disabled prompt of the latest experiment, section list, display delay, prompt text, prompt hash and configuration fingerprint are identical to its locally frozen record, as are the scenario, policy, base-prompt and all six module-definition hashes and the default module order |
| Backend regression suite | 128 passed. New tracked test: the default prompt has no module section; expertise High or Low and a module as Add module creates it each add only their own section, with role, scenario and policy text byte-identical; expertise and Competence language combine independently; expertise given an earlier `order` is compiled ahead of Competence language with the same section texts and a different fingerprint, while the unmoved configuration keeps its fingerprint; a switched-off custom module leaves the prompt unchanged; the configuration passes import validation |
| Frontend suite | 91 passed in 10 files. New and rewritten tests: three areas and no fourth; expertise as a card inside the module list with exactly switch, condition, Instructions and two arrows; its arrows change `order` and nothing else about it; Add module as the last element after every card, also after a module is added; a new module switched off, opened, named, defined, given conditions, enabled; added fields only on custom cards; removal after a second confirmation and never for built-ins; an existing custom module still editable; a draft without the expertise module unchanged on opening, named as missing and completed only by Use standard settings; enabled expertise and custom modules not listed as unseen settings and untouched by Use standard settings; an edited expertise definition still listed; a custom module and a reordered expertise module compiled, stored, saved, loaded, exported and restored after a reload in the saved order |
| Type check / production build | `npm run typecheck` and `npm run build` passed |
| Headless Microsoft Edge, production build served by a separate backend instance on port 8031 with no model key | `browser-smoke.mjs` 10 groups (one new: six built-in cards with Add module last; expertise High/Low in the compiled prompt independent of Competence language; moving the expertise card ahead of Competence language moves its section ahead in View Prompt; a custom module created, written, enabled and compiled; the reordered expertise module and the custom module saved, exported, imported and still in place and editable after a reload), `configuration-smoke.mjs` 5 groups, `ui-tasks-smoke.mjs` 3 groups |
| Live model behavior | Not run: no prompt changed, and no new evidence about expertise behavior was collected. No provider call was made (0 chat requests; the verification instance had an empty API key) |
| Local services | The running backend (8030) and frontend (5173) were not restarted; the verification instance on 8031 was stopped afterwards. Screenshots are local, under `.run/restored-expertise-add-module-2026-11-20/` |

## Configuration screen reduced to scenario, policy and five modules: 2026-11-19 (America/New_York)

| Check | Result |
| --- | --- |
| Scope | Frontend only: the configuration panel, the module card, one menu entry, Session details, tests, smoke scripts and documentation. Not changed: backend, schema, compiler, `shared/defaults.json`, stored browser data |
| Compiled prompts | For all ten single-module conditions (five modules, two conditions each) and the all-disabled prompt, section list, display delay, prompt text, prompt hash and configuration fingerprint are identical to copies frozen locally before this change; scenario, policy, base-prompt and module-definition hashes are identical; no backend source file changed |
| Backend regression suite | 127 passed (unchanged suite) |
| Frontend suite | 87 passed in 10 files. New and rewritten tests: three areas with their questions and nothing after them; exactly three scenario fields with private background and resolution criteria carried through edits; module card limited to switch, condition, position and instruction text; no entry point for the base prompt, custom modules or other advanced settings; detection of every active setting without a control; standard settings applied without deleting anything and only on request, keeping the older draft as a saved configuration and the frozen conversation unchanged |
| Type check / production build | `npm run typecheck` and `npm run build` passed |
| Headless Microsoft Edge, production build served by a separate backend instance on port 8031 with no model key | `browser-smoke.mjs` 9 groups, `configuration-smoke.mjs` 5 groups, `ui-tasks-smoke.mjs` 3 groups, updated for the simplified screen. A one-off script checked: a new draft shows three areas, five modules and no notice; all eight High/Low and I/We prompt conditions receive identical scenario and policy sections, with the policy once and no customer task, private background or resolution criteria; an older draft with a customized base prompt, earlier scenario text, CSR expertise Low and a custom module loads unconverted, compiles to the same prompt as before and is named item by item, as is its frozen conversation; Use standard settings keeps that draft whole as a saved configuration and leaves the conversation and its frozen prompt untouched; the tracked pre-unified-policy snapshot imports with its compilation and fingerprint unchanged |
| Live model behavior | Not run and not needed: no prompt changed. No provider call was made (0 chat requests; the verification instance had an empty API key) |
| Local services | The running backend (8030) and frontend (5173) were not restarted; the verification instance on 8031 was stopped afterwards. Before and after screenshots are local, under `.run/ui-simplification-2026-11-19/` |

## Scenario simplified to a customer task and one case record: 2026-11-19 (America/New_York)

| Check | Result |
| --- | --- |
| Scope | Default scenario text, the Scenario panel, tests, smoke script and documentation. Not changed: the schema, the compiler, the default CSR policy text, the policy editor, the six module definitions, the base prompt |
| Backend regression suite | 127 passed locally (`backend/.venv/Scripts/python.exe -m pytest -q`). New tests: the default scenario layer is the case record alone with every case fact present and the earlier fields empty; customer task, private background and resolution criteria absent from the prompt; general rules present once, in the policy, and absent from the record; a draft and frozen conversation still carrying the earlier separate fields compile all of them and pass import validation; the unified scenario layout pinned as exact text |
| Conditions | Existing test unchanged and passing: scenario and policy sections are identical across all five prompt modules x two conditions and the neutral prompt (11 distinct fingerprints) |
| Frontend suite | 84 passed in 10 files (`npm test`). New tests: three main scenario fields and a collapsed researcher area, each field edits only itself, earlier fields shown and flagged only while they hold text, customer-task hint for earlier-format scenarios. One of seven full runs had a single failure in the existing policy save/reload test while a headless browser was starting on the same machine; it did not recur in four further full runs or four isolated runs |
| Type check / production build | `npm run typecheck` and `npm run build` passed |
| Headless Microsoft Edge, production build served by a separate backend instance on port 8031 with no model key | `browser-smoke.mjs` 9 groups (scenario checks added: three visible fields, researcher fields collapsed, case-record edit reaches the prompt and is saved, customer task, private background and resolution criteria never reach it), `configuration-smoke.mjs` 5 groups, `ui-tasks-smoke.mjs` 3 groups. A one-off script seeded a draft, a saved configuration and a frozen conversation carrying the earlier separate fields: all loaded unconverted, the two fields in use were flagged and editable, both prompts still contained them, and Load updated defaults brought in the consolidated scenario while keeping the earlier draft as a saved configuration and the conversation unchanged |
| Live model behavior | Not run. No provider call was made (0 chat requests; the verification instance had an empty API key). The consolidated case record has not been observed with a live model, so it is not established that CSR behavior is unchanged by the rewording |
| Local services | The running backend (8030) and frontend (5173) were not restarted: defaults are read per request and the frontend change arrived through the dev server. The verification instance on 8031 was stopped afterwards. Previous smoke screenshots were copied to `.run/before-scenario-simplification-2026-11-19/` before being regenerated |

## Unified CSR policy and three-area configuration: 2026-11-19 (America/New_York)

| Check | Result |
| --- | --- |
| Backend regression suite | 124 passed locally (`uv run pytest -q` in `backend/`), including local-only suites. New tracked tests: layered compilation (scenario, policy, behavioral instructions), identical scenario and policy sections across every High/Low and I/We condition, the policy text present exactly once, empty policy flagged, mixed policy formats rejected, earlier-format configurations compiling exactly as before, participant responses free of policy text |
| Earlier-format compatibility | The default configuration as committed before this change (kept as a local fixture) still compiles to the baseline prompt hashes for all ten single-module conditions and the all-disabled prompt; the tracked legacy snapshot still round-trips through import validation unchanged |
| Behavioral modules | The six built-in module definitions are byte-identical to the previous defaults (checked against the earlier defaults fixture) |
| Frontend suite | 81 passed in 10 files locally (`npm test`). New tracked tests: single policy text field without switch or condition, reset limited to the policy with undo, preview, expertise under advanced settings, conversion of earlier-format drafts and saved configurations without rewriting saved work, policy saved and reloaded with the draft |
| Type check / production build | `npm run typecheck` and `npm run build` passed |
| Headless Microsoft Edge, production build served by the backend with no model key | `browser-smoke.mjs` 9 groups (one new: policy editor, preview, reset and undo, expertise under advanced settings), `configuration-smoke.mjs` 5 groups, `ui-tasks-smoke.mjs` 3 groups. A one-off script seeded a draft, a saved configuration and a frozen conversation in the earlier format against the real backend: draft converted once, saved records untouched and still valid after reload, reset limited to the policy |
| Live model behavior | Not run. No provider call was made (0 chat requests; the verification server had an empty API key). The new default prompts have not been observed with a live model |
| Not re-verified | Local-only measurement scripts written for the earlier policy switch were not updated or re-run (one of them needs paid calls). The hosted deployment was not touched |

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

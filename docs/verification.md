# Verification record

## Local configuration and editor cleanup (2026-10-29)

- The new checkout had no `backend/.env`. The loader already resolves it from `settings.py`, independent of the launch directory; added a regression test for that default path and for blank process overrides remaining unconfigured. No production loader/provider change was needed.
- With authorization, copied only the existing key/model/output-cap/timeout settings into this checkout's ignored `backend/.env`; the original file remained unchanged. Preserved the existing OpenAI Responses adapter/default endpoint and Terra / 2048 / 45 profile. No secrets entered source, exports or the commit.
- Restarted only verified backend processes using the existing ownership/PID checks and launcher; the frontend process stayed running. Actual backend health and the unmocked browser dialog recognize the key and model. This verifies configuration readiness only: live authentication remains untested and no paid calls were made.
- Removed Advanced module Up/Down controls and their callback props, without replacement controls. Restore/remove action spacing remains aligned on desktop/mobile. Stored order fields, sorting, selected-condition editing, Restore defaults and frozen snapshots are unchanged.
- Regression first failed because both reorder buttons remained. Final checks: **104 backend tests**, **42 frontend tests**, TypeScript/production build, and **8 Edge browser smoke checks** passed. Actual desktop (1440x960) and mobile (390x844) dialog/editor screenshots were inspected under ignored `.run/local-config-ui/`; selection/restore retained ordering and snapshots. Browser tests blocked or intercepted chat requests; no provider requests were sent. Independent read-only review found no actionable issues. Original project and unrelated services were not modified. App remains at `http://127.0.0.1:5173`.

## Approved A-default decision (2026-10-29)

- Baseline: 95 backend and 36 frontend tests passed. Shipped defaults already used `promptMode: conditions`; retained that construction, shared wording and all generation settings unchanged.
- Added eight backend cases: exact recorded A/B instruction hashes across four self-reference/competence combinations, import/snapshot equality including metadata, and shared preview/chat prompt and history transport through a seven-turn flight flow. Provider replies are hand-authored fixtures, not live behavior or evidence of consent enforcement.
- Added five frontend cases using the real bundled defaults: fresh conversation creation and explicit defaults loading from missing/null/A/B modes, preserving the old draft and frozen conversation before creating a new snapshot. Four cases first failed on missing expanded-draft update guidance/new-conversation notice; they passed after the two UI copy changes. Existing validation, storage-full and concurrent-edit preservation tests also pass.
- Final offline checks: `.venv/Scripts/python.exe -m pytest -q` from `backend`: **103 passed**; `npm.cmd test -- --reporter=dot` from `frontend`: **41 passed**; `npm.cmd run build`: TypeScript and production build passed. No visual layout/CSS changes; no new browser smoke run. Independent read-only review found no actionable issues.
- Recorded premature reference disclosure was reviewed without modifying the raw result. A's selection does not establish a fix or superiority. No shared prompt revision, credentials access/change, paid calls, push or deployment in this task. Historical screening results remain in [their separate report](prompt-comparison-results.md).

## Experiment alignment revision (2026-10-29)

- Read only nonsecret model/output/timeout fields from the original application's `.env`: gpt-5.6-terra / 2048 / 45. No shell overrides found. The persistent checkout has no `.env`; the original recorded backend health endpoint was unreachable, so runtime settings are not claimed verified.
- Added regression tests that first failed on mismatched request settings and missing outcome/budget fields. All 48 experiment requests now match the actual application adapter's SDK payload under the intended demo profile, using only a fixture SDK client. Tests also verify unrevealed-history boundaries and exact A/B delta.
- Final full backend suite: **95 passed**. `git diff --check` passed. No frontend runtime code changed in this revision; prior frontend checks are recorded below.
- Offline artifacts: `local-exports/prompt-comparison-terra-002/`, including exact example-A.txt/example-B.txt. Literal prompt files also passed a byte-for-byte test after disabling Windows newline translation. Full I / High literal prompts and six added blocks also appear in `docs/prompt-comparison-example.md`; A6397, B7619 characters, delta1222. Other pairs and complete histories remain in requests.jsonl. Superseded artifacts remain preserved.
- Revised plan: 48 screening calls; optional follow-up at most40; maximum88. Terra rates and possible cache-write premium yield reserve$2.619648 + $2.183040 = $4.802688 (rounded stage allowances$4.81). No actual provider calls, push or deployment. Earlier mini-model estimate below is historical and superseded.

## 2026-10-29 CSAT feature branch (original verification)

Working copy: `C:\Users\xulunl\Desktop\AI-CSR-Simulation`, branch `feature/csat-prompts-demo`, based on remote `c4532f64e374f76772fb3a93558b426c2fce8b95`. Original desktop project, Temp publication clone, local credentials/data, Aidol and Privy were left unchanged. A fresh `backend/.venv` was created with `uv sync --frozen`; Node dependencies match the unchanged lockfile.

Checks actually run:

- Baseline: 55 backend tests and 36 frontend tests passed.
- New condition-mode tests first returned expected 422 failures; simplified editor test first found the unwanted metadata fields. Both passed after implementation.
- Final `backend/.venv/Scripts/python.exe -m pytest -q`: **93 passed**, including 30 deployment and 4 comparison tests. Covers shared compiler/preview/chat, old snapshot import equality, metadata preservation, identity-private field exclusions, authentication, rolling quotas, concurrency release, cross-site request rejection and static/API routing.
- `npm.cmd run typecheck`: passed. `npm.cmd test`: **36 passed**. `npm.cmd run build`: passed with Vite 6.4.4.
- Edge `scripts/browser-smoke.mjs`: **8 checks passed**. `scripts/configuration-smoke.mjs`: **5 checks passed**. Real backend compilation/import with intercepted provider requests; **zero live calls**.
- Desktop 1440x960 and mobile 390x844/390x667 screenshots inspected: monochrome workspace preserved; condition controls, tabs, notice and composer fit. Screenshots/test exports remain under ignored `.run/`.
- `scripts/gated-browser-smoke.mjs`: passed against the built single-service frontend and a real Vite proxy. Five protected routes reject anonymous access, public readiness exposes only status, authenticated compile/preview and new-session creation work. The proxy regression reproduced as403 before `changeOrigin:false`, then passed. No chat request sent.
- Offline comparison generated 48 exact proposed request records, eight frozen configurations, hypotheses and empty observations into `local-exports/prompt-comparison-plan-003/`. Prompt lengths6397-7770characters/UTF8bytes; conservative input estimates6915-11879tokens. The superseded 001 and 002 artifacts remain preserved. Actual calls0, actual cost$0.
- `git diff --check`: passed. Ignore rules checked for credentials, venv/node_modules, runtime data, backups and local exports. Staging audit performed before commit.

The tests validate **application logic, not live model compliance**. Neutral opening, information-use restraint, helpfulness, natural wording and consent are prompt requirements; no generated behavior was observed. The 48-call comparison is exploratory and unrun (12000 input/400 output token caps, estimated generation ceiling$0.5184 under documented rates/assumptions). No proof of causal independence or validated benchmark is claimed.

The Docker CLI is installed but no Docker daemon is available (`docker_engine` pipe missing), so the container build/runtime and Render deployment remain unverified. Official Render Docker, Blueprint and FastAPI instructions were consulted; the same built frontend/API routing and access gate were exercised locally. No resources were created, no service published, no credentials exposed, and no push performed. Activation steps are in deployment.md. In-memory limits reset on restart; retain one worker/instance and configure provider spend controls before exposure.

## Earlier verification (historical)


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

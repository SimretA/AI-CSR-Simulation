# Phase 2 plan: GitHub, secure deployment, team testing, expanded verification (2026-11-05)

- [x] Stage 1 GitHub: inspected `main` and `feature/csat-prompts-demo`, branched `feature/phase2-secure-deployment` from `main` in a separate clone, ported the verified Phase 1 work onto main's sanitized files, secret scan, tests, commit. Push/PR status in the final report.
- [x] Stage 2.1 Researcher access: password sign-in, HMAC session cookie, server-enforced dependency on all researcher routes, login throttle, fail-closed `CSAT_REQUIRE_AUTH`, `/healthz` public probe, frontend sign-in screen and sign-out.
- [x] Stage 2.2 Participants: server-side sessions with tokenized links, participant-safe responses, message limits, expiry, revocation, transcript export; frontend token route and dialog.
- [x] Stage 2.3 Cost protection: rolling per-minute/day/client/concurrency budgets, prompt size cap, env-configurable, 429 with Retry-After, in-memory limitation documented.
- [x] Stage 2.4 Render: Dockerfile health check `/healthz`, blueprint with secrets and generated session secret, container verification with and without password; public deploy pending account owner.
- [x] Stage 3 Team testing: observation record dialog with CSV/JSON export; `docs/team-testing-guide.md` with URL placeholder.
- [x] Stage 4 Harness v2: repetitions, action/progress separation, policy controls, estimate and analyze modes; mock 5x4 run and estimate executed; live 20-conversation run **not** executed (authorization/budget required).
- [x] Final verification recorded in docs/verification.md.

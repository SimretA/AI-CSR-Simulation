# UI improvements, deployment and behavioral verification plan (2026-11-05)

Implements the research-meeting request in the existing project. No Git repository exists locally; nothing was committed or pushed.

- [x] Task 1 Prompt module reordering: Base prompt first in the sidebar; arrow buttons in each module header; order persisted via the existing `order` field; backend assembly and View Prompt follow it. Tests: `StackPanel.test.tsx`, App prompt-order test, `test_compiler.py`, `test_flight_scenario.py`.
- [x] Task 4 Resizable panels: `SplitDivider.tsx`, CSS variable + clamp, local-storage persistence, keyboard support, hidden on narrow screens. Tests: `SplitDivider.test.tsx`.
- [x] Task 5 Researcher / participant view: route-based mode in `main.tsx`/`viewMode.ts`, `ParticipantApp` shell in `App.tsx`, `participant` flag in `ChatPanel.tsx`, menu link. Tests: `participant.test.tsx`.
- [x] Task 2 Render deployment: `Dockerfile`, `.dockerignore`, `render.yaml`, static serving + CORS settings in the backend, `VITE_CSAT_API_BASE`, docs/deployment.md. Verified locally in Docker and headless Edge; public URL pending Render credentials.
- [x] Task 3 Behavioral verification: `backend/verification/behavioral_matrix.py`, mocked integration tests, one live 2x2 run, docs/behavioral-verification.md.
- [x] Verification: backend 67, frontend 50, typecheck, build, Docker run, three browser suites. Recorded in docs/verification.md.

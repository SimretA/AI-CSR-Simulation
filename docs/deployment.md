# Team demo on Render

Use **New > Blueprint** with this repository's `render.yaml`. It creates one Docker Web Service: FastAPI serves the built frontend and `/api` on the same HTTPS origin. There is no separate frontend host. Prompt A, conversations, frozen snapshots and browser-local persistence are unchanged.

## Exact setup

1. In Render, connect GitHub repository **[SimretA/AI-CSR-Simulation](https://github.com/SimretA/AI-CSR-Simulation)**. Grant Render access to this repository if needed.
2. Choose **New > Blueprint**, select that repository and branch **`feature/csat-prompts-demo`**, and use Blueprint path **`render.yaml`**. Select this feature branch, not `main`. The service inherits the Blueprint's branch because no separate repository or branch is specified. Review the service before approving creation. [Blueprint reference](https://render.com/docs/blueprint-spec)
3. Leave **Root Directory blank** (repository root). The configuration uses **Docker**, Dockerfile **`./Dockerfile`**, context **`.`**, service name **`ai-csr-simulation-demo`**, one **Free** instance, automatic deploys **Off**, and health path **`/healthz`**. Leave build/start overrides, Docker Command and pre-deploy command blank. The Dockerfile builds with `npm ci` / `npm run build`, installs locked backend dependencies, includes the frontend output, and starts one Uvicorn worker on `0.0.0.0:$PORT`. [Docker settings](https://render.com/docs/docker)
4. Enter **`OPENAI_API_KEY`** and **`CSAT_DEMO_PASSWORD` privately in Render's environment settings** when prompted. These two Blueprint entries use `sync: false`; later changes must be entered in the service's **Environment** page and redeployed. Local `backend/.env` is ignored by Git and excluded from the Docker context: it is **not uploaded or available to Render**. Never put secret values in Git, commands, frontend variables, URLs, documentation or screenshots. [Secret input behavior](https://render.com/docs/blueprint-spec#prompting-for-secret-values)
5. Review all environment settings below, then create/deploy the Blueprint yourself. Creation triggers the initial deployment even though later automatic deployments are off. Wait for the build and health checks to pass; verify the deployed commit matches the pushed handoff commit. Use the generated HTTPS `onrender.com` URL. For later reviewed updates use **Manual Deploy > Deploy latest commit**.

If choosing **New > Web Service** instead, select the same repository/branch, **Docker**, blank root directory, `./Dockerfile`, context `.`, Free instance, `/healthz`, and automatic deploys Off. Enter every setting below manually; leave command overrides blank. Blueprint is preferred because it supplies those settings together.

## Environment settings

The Blueprint supplies all nonsecret values below. Enter only the two secrets privately; verify the rest before deployment.

| Name | Value / purpose |
| --- | --- |
| `CSAT_DEPLOYMENT` | `production`; missing/weak demo authentication causes startup to fail. Keep this value. |
| `CSAT_DEMO_USERNAME` | `researcher`; shared browser sign-in username. |
| `CSAT_DEMO_PASSWORD` | **Private secret** from a password manager: 24-256 random characters, at least 12 distinct characters. Protects UI, assets, API and model-call endpoints. Share privately with intended teammates. |
| `OPENAI_API_KEY` | **Private secret**: existing authorized server-side provider credential with access to the selected model. |
| `OPENAI_MODEL` | `gpt-5.6-terra`. |
| `OPENAI_MAX_OUTPUT_TOKENS` | `2048`, including reasoning tokens. Keep explicit; the generic production fallback is 512. |
| `OPENAI_TIMEOUT_SECONDS` | `45`. |
| `CSAT_CHAT_PER_MINUTE` | `6` shared admitted attempts per rolling minute. |
| `CSAT_CHAT_PER_DAY` | `100` shared admitted attempts per rolling 24 hours. |
| `CSAT_MAX_CONCURRENT` | `2` simultaneous model calls. |
| `CSAT_MAX_PROMPT_CHARACTERS` | `20000` compiled prompt characters. |
| `CSAT_MAX_HISTORY_CHARACTERS` | `20000` history plus new-message characters. |
| `PORT` | Provided by Render; do not override. Docker uses it, with a local fallback of `10000`. |

The existing OpenAI Responses adapter and default endpoint `https://api.openai.com/v1` are retained. Leave `OPENAI_BASE_URL` unset. Reasoning, sampling, verbosity, tools and service tier remain omitted; SDK retries stay **0**, with `store:false`, `stream:false` and disabled truncation. Provider credentials are consumed only by the backend; the frontend uses relative `/api/...` requests, never the local development server address.

## Verify access without a paid model call

1. Open a fresh private browser window. `/`, `/api/health`, `/docs` and `/openapi.json` must require the shared username/password (unauthenticated requests return 401). Static assets and `/api/chat` are also gated. Do not send a chat request yet.
2. Visit `/healthz` without signing in: expect HTTP 200 and only `{"status":"ok"}`. This public readiness endpoint is intentionally compatible with Render's HTTP health checks; it does not verify provider access. Do not use protected `/api/health` as Render's health path. [Health checks](https://render.com/docs/health-checks)
3. Sign in, open **Check configuration**, and confirm **API key: Present**, **Model: gpt-5.6-terra**, **Backend: Reachable**, **Live authentication: Not tested**. Missing provider settings remain visible and prevent chat; a healthy service alone does not prove configuration or authentication.
4. Inspect modules, **View Prompt**, and start a new conversation without sending a message. Confirm the prompt snapshot stays unchanged after draft edits. No Up/Down reorder controls should appear. In browser Network tools, API requests must use the deployed HTTPS origin, not localhost.
5. Give teammates the HTTPS URL and share sign-in credentials separately. Each browser/origin stores its own drafts and conversations. Localhost data does not automatically transfer; use the existing export/import flow. On an existing browser draft, **Menu > Load updated defaults**, then **New conversation**, adopts A without rewriting saved snapshots.

A **separately authorized live chat test** is still required to verify provider authentication and actual replies. Later, send one greeting and inspect success/model information before continuing through identification, proposed options, explicit consent and clearly simulated confirmation. Model behavior is not guaranteed by offline tests. No live test was performed for this handoff.

## Costs and operating limits

Official information checked 2026-10-29: the configured Free service has no instance charge, sleeps after 15 minutes without inbound traffic, and takes about one minute to wake. A workspace receives 750 free instance hours per month; exhaustion suspends its free services. Bandwidth and build minutes have separate allowances; overages can incur charges with a payment method or cause service/build suspension without one. High outbound API traffic can also trigger free-service suspension. Free filesystems are ephemeral and persistent disks are unavailable. This suits a small intermittent demo, not reliable production availability. [Free service limits](https://render.com/docs/free)

Paid web-service compute starts at **USD 7/month** (0.5 CPU / 512 MB), with other usage/workspace charges potentially additional. Confirm the current dashboard quote before choosing a plan; no plan has been purchased or activated here. Model API usage is billed separately from hosting. [Render pricing](https://render.com/pricing)

Keep one instance and one worker; do not enable autoscaling. In-memory quotas reset on restart/redeploy/sleep and can overlap during deployment, so they are not a guaranteed spending ceiling. All teammates share these limits. Unauthorized calls never reach the provider; limits reject excess traffic with 429/413 and failures are not automatically retried. Basic authentication has no reliable application logout: close private browsing sessions and rotate the password to revoke access. Use HTTPS.

## Verification and remaining limits

The deployment fix adds the shared defaults JSON to Docker's frontend build stage, where TypeScript tests import it. A regression reproduced its absence before the fix. Offline checks passed: **105 backend tests**, **42 frontend tests**, and the TypeScript/Vite production build. Authentication, anonymous-chat rejection, production fail-closed settings, static routing and budgets are covered with fixture providers, not paid calls. A separate native production-mode browser check served the built website behind a temporary password: five protected routes, public readiness, compilation and frozen-session creation passed; an anonymous chat POST returned 401. The temporary server was stopped. This was not a Docker run.

**Docker container build/run is unverified:** the local Docker daemon is unavailable. The native frontend build and source-copy check do not establish that Linux image assembly, image pulls or Render deployment will succeed. Render must perform the first container build, then the checks above. No Render resources were activated, and no provider calls were made.

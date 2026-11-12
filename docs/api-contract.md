# Shared contract, version 1
All JSON fields are camelCase. Strict rejection of unknown fields at API boundaries.
GET /api/defaults -> {configuration: Configuration, scenarios: Scenario[]}
GET /api/health -> {status:"ok", configured:boolean, apiKeyPresent:boolean, requestedModel:string|null, providerVerified:false}
POST /api/compile body Configuration -> Compilation
POST /api/chat body {configuration:Configuration, history:{role:"user"|"assistant",content:string}[], message:string, sessionId:string, requestId:string, requestedModel:string|null, fingerprint:string}
 -> {text:string, actualModel:string|null, fingerprint:string, modelLatencyMs:number, sessionId:string, requestId:string}
POST /api/validate-import body ExportBundle -> validated ExportBundle. This endpoint must validate snapshots by recompilation, including prompt/sections/runtime/fingerprint consistency; imported IDs cannot collide internally.
Errors: {detail:string}, sanitized; 422 input issues (detail names the failing field paths and constraint messages, never submitted values); 503 missing config; 409 model/fingerprint mismatch; 502 provider failure; 504 timeout; 413 limits. Frontend accepts string detail or generic safe fallback.

Configuration = {schemaVersion:1,id:string,name:string,revision:integer>=1,basePrompt:string,scenario:Scenario,modules:Module[]}
Scenario = {promptVersion?:2|null,privateCustomerBackground?:string|null,id:string,name:string,customerBrief:string,facts:string,policies:string,requiredInformation:string,permittedAssistance:string,researcherChecklist:string}
Module = {id:string,name:string,definition:string,scope:string,exclusions:string,applicability:string,kind:"prompt"|"runtime",enabled:boolean,order:integer>=0,options:Option[],selectedOption:string,revision:integer>=1,evidence:Evidence}
Option = {key:string,label:string,promptText?:string,runtime?:{targetDelayMs:integer 0..60000}}
Evidence = {sources:Source[],originalDefinition:string,originalMeasurement:string,adaptation:string,limitations:string,examplesAuthorCreated:boolean,localVerification:"pending"|"verified"|"not-applicable",behavioralValidation:"not-validated"|"pilot-reviewed"}
Source = {title:string,authors?:string,year?:integer,url?:string,doi?:string,location:string,excerpt?:string,verification:"supplied-unverified"|"locally-verified"}
Built-in identity detected against defaults by ID; not an extra schema flag. New modules default High/Low but arbitrary keys/labels/options are supported by editor.
Compilation = {prompt:string,sections:{id:string,label:string,text:string}[],runtime:{targetDelayMs:integer},fingerprint:string,warnings:string[]}
Only one enabled response-delay runtime module permitted (reject ambiguity). No runtime branches by module ID; runtime typed capability is targetDelayMs. Stable order sort (order,id).

ExportBundle = {schemaVersion:1,configurations:Configuration[],conversations:Conversation[]}
Conversation = {id:string,title:string,createdAt:string,configuration:Configuration,compilation:Compilation,requestedModel:string|null,messages:ChatMessage[]}
ChatMessage = {id:string,role:"user"|"assistant",content:string,status:"complete"|"failed"|"cancelled"|"pending",requestId?:string,actualModel?:string|null,error?:string,timing?:Timing}
Timing = {targetDelayMs:number,modelLatencyMs:number,actualVisibleLatencyMs:number,submittedAt:string,displayedAt:string,visibilityAtSubmit:string,visibilityAtDisplay:string,backgrounded:boolean}
Failed/cancelled user turns remain once and may be retried; only completed prior messages are sent as history. A conversation cannot send a new user turn while its last user turn is unresolved; retry or start new conversation.
Import adds configurations and conversations under fresh IDs (session identity only, configuration IDs remain frozen inside snapshots). Never overwrite existing data. Imported configured snapshot must pass backend recompilation.

Scenario promptVersion=2 excludes customerBrief from model instructions; only CSR facts/rules/information/permitted assistance enter the scenario section. Omitted/null promptVersion retains legacy brief inclusion. privateCustomerBackground and researcherChecklist are always excluded. The full configuration still participates in fingerprints, but absent new optional fields are omitted to preserve historical hashes. Defaults contain exactly one built-in flight-cancellation scenario. Existing user-created scenarios and snapshots remain accepted; imports preserve omitted new fields rather than materializing defaults.

Deployment additions (no change to API payloads): when CSAT_STATIC_DIR is set the server also serves the built frontend; GET /assets/* serves hashed bundles and any other non-/api path returns index.html (client routes such as /participant). Unknown /api/* paths return 404 {detail}. When CSAT_CORS_ORIGINS is set, only those origins receive CORS headers for GET/POST with Content-Type. Module `order` remains the single source of prompt section order; the UI's arrow buttons rewrite `order` for all modules and bump revisions.

## Phase 2 additions (version 1.1)

Authentication (active when CSAT_RESEARCHER_PASSWORD is set): GET /api/auth/session -> {authRequired:boolean, role:"researcher"|null}; POST /api/auth/login {password} -> same shape and Set-Cookie csat_session (HttpOnly, SameSite=Lax, Secure on https); POST /api/auth/logout. Failed logins beyond CSAT_LOGIN_ATTEMPTS_PER_MINUTE -> 429. All previously documented /api routes plus /api/limits and /api/participant-sessions* require the cookie (401 otherwise). GET /healthz is public and returns {status:"ok"} only.
Limits: every model call passes the budget first; exhaustion -> 429 {detail} with Retry-After. Compiled prompts over CSAT_MAX_PROMPT_CHARACTERS -> 413 for chat and participant-session creation (preview still compiles). GET /api/limits -> {minute,day,active,admittedTotal,perMinute,perDay,maxConcurrent}.
Participant sessions (researcher): POST /api/participant-sessions {configuration, label?, maxMessages?} -> ParticipantSessionSummary {id,label,url:"/participant/<token>",createdAt,expiresAt,status:"unused"|"active"|"complete"|"expired"|"revoked",customerTurns,maxMessages,requestedModel,fingerprint,conditions:string[]}; GET /api/participant-sessions -> summaries; GET /api/participant-sessions/{id} -> summary plus conversation (an import-compatible Conversation); DELETE /api/participant-sessions/{id} -> revoked summary.
Participant (token only, no cookie): GET /api/participant/{token} -> {status,scenarioName,customerBrief,privateCustomerBackground,targetDelayMs,remainingMessages,messages:[{id,role,content,createdAt}]}; POST /api/participant/{token}/chat {message} -> {reply:{id,role:"assistant",content,createdAt},remainingMessages}. 404 unknown/revoked, 410 expired, 409 limit reached or reply in progress, 422 for any extra field. Participant responses never include configuration, prompt, model or latency.

## Policy layer and expertise module (2026-11-11, schema version unchanged)

Scenario gains an optional field: csrPolicy?: {version:1, enabled:boolean, entries:{id:string,title:string,text:string}[]} | null. Entry ids are unique; an enabled layer needs at least one entry with text; unknown fields are rejected. When present and enabled, the compiler emits one extra section {id:"csr-policy", label:"CSR Policy & Task Knowledge"} directly after the scenario section and before the modules (blank entries are skipped); Compilation.sections may therefore hold up to 103 items. A disabled layer adds nothing to the prompt. An absent field is omitted from the fingerprint input, so historical fingerprints and exports are unchanged; a present field (on or off) is part of the frozen configuration and of the fingerprint. The layer is never returned by participant endpoints.
The default configuration contains a sixth built-in module, id "csr-expertise" (kind "prompt", options high/low, enabled false). It uses the generic module contract; no endpoint or model changed for it.
422 responses name the failing field paths and constraint messages (never submitted values), for example "Problem fields: configuration.scenario.promptVersion: Input should be 2; maxMessages: Input should be less than or equal to 10000."
The provider adapter records provider-reported token usage internally (ProviderResult.usage) for the verification harness; it is not part of any API response.

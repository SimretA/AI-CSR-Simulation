# Shared contract, version 1
All JSON fields are camelCase. Strict rejection of unknown fields at API boundaries.
GET /api/defaults -> {configuration: Configuration, scenarios: Scenario[]}
GET /api/health -> {status:"ok", configured:boolean, apiKeyPresent:boolean, requestedModel:string|null, providerVerified:false}
POST /api/compile body Configuration -> Compilation
POST /api/chat body {configuration:Configuration, history:{role:"user"|"assistant",content:string}[], message:string, sessionId:string, requestId:string, requestedModel:string|null, fingerprint:string}
 -> {text:string, actualModel:string|null, fingerprint:string, modelLatencyMs:number, sessionId:string, requestId:string}
POST /api/validate-import body ExportBundle -> validated ExportBundle. This endpoint must validate snapshots by recompilation, including prompt/sections/runtime/fingerprint consistency; imported IDs cannot collide internally.
Errors: {detail:string}, sanitized; 422 input issues; 503 missing config; 409 model/fingerprint mismatch; 502 provider failure; 504 timeout; 413 limits. Frontend accepts string detail or generic safe fallback.

Configuration = {schemaVersion:1,promptMode?:"conditions"|"expanded"|null,id:string,name:string,revision:integer>=1,basePrompt:string,scenario:Scenario,modules:Module[]}
Scenario = {promptVersion?:2|3|null,privateCustomerBackground?:string|null,id:string,name:string,customerBrief:string,facts:string,policies:string,requiredInformation:string,permittedAssistance:string,researcherChecklist:string}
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

2026-10-29 additions: Configuration.promptMode is optional `conditions` | `expanded` | null. Missing/null retains historical metadata assembly; conditions includes selected condition only; expanded adds definition/scope/exclusions but not applicability. Scenario.promptVersion accepts 2 or 3; both exclude customerBrief, and 3 labels facts as reservation reference usable after identification. Absent fields remain absent on import and in historical fingerprints. See design-decisions.md for the full field audit.

Deployment: optional server Basic authentication protects website and all API/docs routes. GET/HEAD /healthz is public and returns only {status:"ok"}. POST /api/chat can return 429 with Retry-After for shared budget/capacity limits, or 413 for deployment prompt/history limits; neither rejection invokes the provider. See deployment.md for settings and single-worker constraints.

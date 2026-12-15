export interface Source { title:string; authors?:string|null; year?:number|null; url?:string|null; doi?:string|null; location:string; excerpt?:string|null; verification:'supplied-unverified'|'locally-verified' }
export interface Evidence { sources:Source[]; originalDefinition:string; originalMeasurement:string; adaptation:string; limitations:string; examplesAuthorCreated:boolean; localVerification:'pending'|'verified'|'not-applicable'; behavioralValidation:'not-validated'|'pilot-reviewed' }
export interface Option { key:string; label:string; promptText?:string|null; runtime?:{targetDelayMs:number}|null }
export interface Module { id:string; name:string; definition:string; scope:string; exclusions:string; applicability:string; kind:'prompt'|'runtime'; enabled:boolean; order:number; options:Option[]; selectedOption:string; revision:number; evidence:Evidence }
/** What the CSR does after a scripted failure. appliesTo names the failure conditions (option keys) it is defined for. */
export interface FailureRecovery extends Module { appliesTo:string[] }
export interface PolicyEntry { id:string; title:string; text:string }
/** Earlier topic-by-topic policy layer. Still read from saved configurations and snapshots; new drafts use Configuration.policyText. */
export interface CsrPolicy { version:1; enabled:boolean; entries:PolicyEntry[] }
/** promptVersion 3 is the four-section layout: facts is the CSR case record and searchableRecords is what a lookup returns.
 promptVersion 4 is the same layout with lookup rules in each record section, and the only one the chat route answers. */
export interface Scenario { promptVersion?:2|3|4|null; privateCustomerBackground?:string|null; customerBooking?:string|null; csrPolicy?:CsrPolicy|null; searchableRecords?:string|null; id:string; name:string; customerBrief:string; facts:string; policies:string; requiredInformation:string; permittedAssistance:string; researcherChecklist:string }
/** policyText is the unified CSR policy: one Markdown document shared by every experimental condition. Absent only in configurations saved before it existed. */
export interface Configuration { schemaVersion:1; id:string; name:string; revision:number; basePrompt:string; policyText?:string|null; scenario:Scenario; modules:Module[];
 /** The scripted service failure and what the CSR does after it, in the module format. Switched off is the None condition; option keys are the Code V2 identifiers. Absent in configurations saved before they existed. */
 failure?:Module|null; failureRecovery?:FailureRecovery|null }
export interface Compilation { prompt:string; sections:{id:string;label:string;text:string}[]; runtime:{targetDelayMs:number}; fingerprint:string; warnings:string[] }
export interface Timing { targetDelayMs:number; modelLatencyMs:number; actualVisibleLatencyMs:number; submittedAt:string; displayedAt:string; visibilityAtSubmit:string; visibilityAtDisplay:string; backgrounded:boolean }
export interface ChatMessage { id:string; role:'user'|'assistant'; content:string; status:'complete'|'failed'|'cancelled'|'pending'; requestId?:string; actualModel?:string|null; error?:string; timing?:Timing }
export interface Conversation { id:string; title:string; createdAt:string; configuration:Configuration; compilation:Compilation; requestedModel:string|null; messages:ChatMessage[] }
export interface ExportBundle { schemaVersion:1; configurations:Configuration[]; conversations:Conversation[] }
export interface SavedState extends ExportBundle { draft:Configuration; activeId:string|null }
export interface Health { status:'ok'; configured:boolean; apiKeyPresent:boolean; requestedModel:string|null; providerVerified:false }
export interface Defaults { configuration:Configuration; scenarios:Scenario[] }
export interface ChatRequest { configuration:Configuration; history:{role:'user'|'assistant';content:string}[]; message:string; sessionId:string; requestId:string; requestedModel:string|null; fingerprint:string }
/** lookups names the record sections the request behind this reply held; actions names, among them, the outcomes of actions the customer accepted. */
export interface ChatResponse { text:string; actualModel:string|null; fingerprint:string; modelLatencyMs:number; sessionId:string; requestId:string; failureReasoning?:{invoked:boolean;excerpt?:string|null}|null; lookups:string[]; actions:string[] }
export interface SessionInfo { authRequired:boolean; role:'researcher'|null }
export interface ParticipantMessage { id:string; role:'user'|'assistant'; content:string; createdAt:string; actualModel?:string|null; modelLatencyMs?:number|null }
export type ParticipantStatus='unused'|'active'|'complete'|'expired'|'revoked';
export interface ParticipantView { status:ParticipantStatus; scenarioName:string; customerBrief:string; privateCustomerBackground:string|null; customerBooking?:string|null; targetDelayMs:number; remainingMessages:number; messages:ParticipantMessage[] }
export interface ParticipantChatResponse { reply:ParticipantMessage; remainingMessages:number }
export interface ParticipantSessionSummary { id:string; label:string; url:string; createdAt:string; expiresAt:string; status:ParticipantStatus; customerTurns:number; maxMessages:number; requestedModel:string|null; fingerprint:string; conditions:string[] }
export interface ParticipantSessionDetail extends ParticipantSessionSummary { conversation:Conversation }

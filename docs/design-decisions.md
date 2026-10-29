# Design decisions

## Approved A default after screening (2026-10-29)

Retain the shorter A construction for simplicity and maintainability. The [48-call screening](prompt-comparison-results.md) did **not** establish that A is superior. Current shipped defaults already set `promptMode: conditions`; this decision formalizes that choice without changing compiled text. For self-reference and competence language, A contains the module heading and selected condition only, excluding B's six definition/scope/exclusion blocks. Regression hashes pin all four tested combinations to the actual prompts from `1c5cba8`. Scenario facts, shared realism rules, selected instructions, model and generation settings remain unchanged. This is the exact tested A, with no post-experiment wording revision.

Modules still start disabled and remain stackable and data-driven. Other modules retain their existing condition-only assembly as a product convention; the screening supplies no evidence about those untested modules. Definitions, sources and legacy metadata remain in configuration/import/export and documentation; the editor stays focused on selection and condition instructions.

Existing drafts and frozen conversations are not migrated. Fresh workspaces use the shipped defaults. For saved work, **Menu > Load updated defaults** validates and saves the previous draft before replacement; storage/validation failure preserves it. Both legacy and expanded drafts now explain this route. Settings apply only when creating a new conversation from the draft. Missing/null, conditions and expanded modes retain compatibility.

The recorded We/Low B reply conditionally revealed UA-9934 before consent. Existing shared rules already reserve simulated confirmation until explicit agreement; they are retained without claiming this observation is fixed by selecting A. Neutral greetings, identification matching and consent remain prompt instructions, not a server-enforced state machine. Offline scripted-provider tests cover greeting, issue, identification, options, pre-consent clarification and explicit consent followed by simulated confirmation. They verify prompt/history transport and snapshots, **not live model adherence**. No paid calls were made for this decision.

Earlier sections below record the design and verification state before the screening and this decision.

## Experiment alignment review (2026-10-29)

Inspected original local nonsecret settings: Terra,2048 output tokens,45 seconds. Replaced the unrelated mini-model proposal with the exact app request profile and explicit matching Render values. No original `.env` or credentials changed.48 calls are screening only; up to 40 conditionally proposed repeated calls bring the maximum to 88. Reserve $4.81 including possible cache-write premium; token-limit incompletes are operational outcomes, not behavioral failures. See prompt-comparison.md and its literal prompt example. No live calls/push/deploy.

## Agreed CSAT work (2026-10-29)

### Working-copy decision

The maintained desktop folder `C:\Users\xulunl\Desktop\csat-prompt-stack` had no `.git`. The previous publication clone under `Temp/ai-csr-sync-20261021` was clean on main at `c4532f64e374f76772fb3a93558b426c2fce8b95`; live `git ls-remote` confirmed GitHub HEAD/main at that same commit. A fresh persistent clone at `C:\Users\xulunl\Desktop\AI-CSR-Simulation` retains remote history on feature branch `feature/csat-prompts-demo`.

Before edits, tracked-file comparison found application Python/TypeScript and lockfiles identical. Differences: broader remote ignore rules; portable README/launcher test paths and shortcut creation; remote hidden service windows versus local visible windows; research documentation trimmed for publication; source URLs changed from local PDFs to public DOI/arXiv URLs. The remote version is the branch base. Original local-only references, audit records, backups, launchers, credentials and browser data stay in place. Nothing was copied over the original project, Aidol or Privy. No credentials were copied. Browser storage belongs to origins, not checkouts: export/import to transfer work; two copies on the same origin share storage.

### Compilation and editor decision

Keep the monochrome chat layout and generic module/options system. Condition prompts are primary; remove metadata fields from ModuleEditor. Metadata survives ordinary edits, persistence and exports, with source documentation in module-evidence.md. No sliders, intermediate defaults, scoring or annotation features are added.

Optional configuration `promptMode` explicitly versions language assembly. Missing/null retains historical behavior. Fresh defaults set `conditions`; the developer comparison uses `expanded`. Mode participates in fingerprints when present, while absent fields remain absent. Imports and chat still use the same backend compiler as preview. Old frozen text/hash/runtime remains unchanged; loading updated defaults first saves the old draft and never rewrites conversations. Older app versions cannot consume new mode/version fields.

| Field | Legacy (mode missing/null) | conditions | expanded (comparison) |
| --- | --- | --- | --- |
| Base prompt | Included | Included | Included |
| Scenario name, facts, policies, required information, permitted assistance | Included | Included | Included |
| Human customer brief | Only when scenario promptVersion missing/null | Same version rule | Same version rule |
| Private customer background, researcher checklist | Excluded | Excluded | Excluded |
| Enabled prompt module name, selected label/condition text | Included | Included | Included |
| Definition, scope, exclusions | Included | Excluded | Included verbatim |
| Applicability/trigger text | Included | Excluded | Excluded |
| Source bibliography and evidence | Excluded | Excluded | Excluded |
| Unselected options and disabled modules | Excluded | Excluded | Excluded |
| Runtime modules/delay | Runtime only | Runtime only | Runtime only |

The entire configuration, including excluded metadata, participates in the provenance hash. That hash is not authentication. The old UI merely collapsed metadata; it did **not** remove it from prompts. The new UI describes legacy-draft compilation and how to load updated defaults. This is product simplification, not an empirical finding that extra sections are useless.

### Conversational realism and information boundary

The old prompt supplied the full reservation as immediately available and exposed phrases such as ?fictional scenario policy,? ?our adaptation,? and ?supplied options.? It had no explicit greeting-only rule. New default revision 4 and scenario promptVersion 3 retain flight facts but label them as reference usable only after identity matches; distinguish customer disclosure from reference information; prescribe a neutral greeting; require a matching name or reference before discussing a specific reservation; forbid repeated identification, unrelated fact dumps and implementation language; and require agreement before simulated confirmation. Private background/researcher criteria remain excluded. Competence High/Low wording is unchanged and both share helpfulness, accuracy, options and permissions.

Reservation facts remain in the system prompt from the first call. Identification, progressive disclosure and consent are **instructional constraints, not a server retrieval gate or transaction state machine**. No airline tools exist and the server performs no booking. Model adherence is untested; fixture tests check which instructions reach the provider. Historical conversations deliberately retain their earlier behavior. The interface notice makes simulation status visible without requiring implementation jargon in ordinary replies.

### Comparison and deployment decisions

The developer-only comparison adds exactly existing definition/scope/exclusions to the same conditions, using four I/We x High/Low combinations and six fixed prefixes. It cannot make live calls. Hypotheses, exact artifacts, conservative caps/cost and failure-recording procedure are in [prompt-comparison.md](prompt-comparison.md). No outcomes or causal independence are claimed. Future evidence can justify folding a useful exclusion into a condition/shared rule; none has been collected.

One FastAPI service serves the Vite build and API on one origin. Use Docker on Render, server-only credentials, HTTP Basic authentication over HTTPS, fail-closed production startup, shared rate/concurrency/input/output caps and one worker/instance. Public readiness exposes no configuration. Deployment, paid model calls and pushing remain separate activation steps; see [deployment.md](deployment.md). In-memory quotas reset on restart; no shared accounts/database or cross-device persistence is introduced.

## Historical decisions (2026-10-21; superseded where noted above)


## Flight cancellation and competence language revision (2026-10-21)

This revision supersedes the earlier built-in printer/return fixtures and demonstrated-problem-resolution High/Low operationalization. Earlier working notes remain in the original local project and are not distributed here. Academic citations are retained in module-evidence.md. User-created configurations and historical conversation snapshots remain in their owners' browsers; loading updated defaults does not overwrite them.

### Scenario provenance and role adaptation

Source: [flight_cancellation.txt](https://github.com/cmu-teleperformance-research/VC-CSR-training/blob/main/backend/prompts/scenarios/flight_cancellation.txt). Inspected on 2026-10-21 through GitHub's commits API and raw-file endpoint, pinned to its latest file-changing revision **d61daa878ec4fc5cacf5c05986ef819e1ea777b2**. [Pinned source](https://github.com/cmu-teleperformance-research/VC-CSR-training/blob/d61daa878ec4fc5cacf5c05986ef819e1ea777b2/backend/prompts/scenarios/flight_cancellation.txt). Source facts were paraphrased into our architecture; the AI-customer persona/reveal instructions were not transplanted into the CSR prompt.

The human remains the customer and the AI remains the CSR. Flight cancellation is the sole built-in example. Jordan Blake's UA-8821 booking, canceled UA 4492 via ORD to JFK, weather at ORD, direct replacement UA 4510 tomorrow at 8:00 AM (arrival 4:22 PM), purchased Business Class upgrade, overnight hotel question, and protected UA 4521 JFK-LAX return are retained. ORD is a connection, never the destination. The source's simulated confirmation UA-9934 becomes available only after explicit customer agreement.

Four information areas are separate: a short human role brief; CSR-accessible booking facts/service rules; optional private customer background; and researcher-only resolution criteria. Private client-pitch stakes, prior bad experience, personal payment/receipt, and unspoken preferences do not enter CSR instructions. The CSR may learn such information from the human's messages. Background and criteria remain in local configuration/snapshot exports, so this separation is a compiler boundary, not access control or encryption.

**Our adaptations:** use text chat, with no visible ID/boarding pass; match a name or booking reference supplied in chat and avoid asking again. Keep only relevant questions; do not demand a receipt. Treat source availability and upgrade carryover as fixed fictional options. Propose the itinerary, clarify the upgrade, and ask for agreement. Only afterward may the CSR describe a clearly labeled simulated confirmation in the conversation. There is no reservation API, transaction state machine, real rebooking, voucher issuance, or real account change. Consent and confirmation adherence depend on generated behavior and are not validated.

The source's hotel-coverage statement is used solely as a **fictional scenario policy**: weather cancellation does not include a covered hotel. It is not presented as a DOT requirement, verified legal statement, or current airline policy. Customer-arranged accommodation at their own expense is our added guidance; prices, availability, extra flights, compensation and refunds are not invented. Return protection remains in place even when the replacement is declined. Source identity details, tier, phone and case number not needed by this flow are omitted. Relative today/tomorrow times remain fictional; no calendar date or time-zone conversion is inferred.

Researcher criteria no longer require a particular pronoun, empathy phrase, or competence-signaling sentence. Such requirements would confound the separate modules. Declining the proposal remains a legitimate unresolved outcome, not permission to fabricate a resolution.

### Competence language: revised provisional operationalization

In the current definition, High/Low varies explicit linguistic emphasis on supported competence, actions and task progression. High makes these explicit; Low uses plainer service wording with less competence/progress narration. **Both provide the same complete, accurate and timely substantive assistance, options, required information, permissions and customer-consent requirements.** Low must not withhold solutions, omit necessary steps, confuse, introduce unnecessary questions or delay, or deliberately fail. Pronouns, empathy, small talk and runtime delay remain separate controls.

This is a revised team-authored, provisional operationalization, not a literature-validated contrast. Existing source references remain for taxonomy/context and construct boundaries; they do not establish this High/Low wording manipulation. The internal module ID remains problem-solving-competence for compatibility; its visible name is Competence language. Configuration, competence and self-reference revisions are now 3; I/We labels were shortened without changing their prompt instructions. All modules still start disabled; delay remains runtime-based with unchanged values.

### Interface and preservation

Chat is primary in the monochrome layout. The sole built-in scenario has a title/brief and Scenario details, with no preset selector. Module rows show name, enable switch and condition; Edit shows Conditions under actual labels and Prompt fields. Definitions and sources are collapsed. Advanced contains keys, labels, add/remove conditions, ordering, identity/revision and restore/remove controls. Arbitrary custom conditions remain supported. Metadata stays in prompt/session/response disclosures and configuration/import/export actions in Menu; compile errors remain visible outside the prompt dialog.

Menu > Load updated defaults is explicit. It validates and saves a separate copy of the current draft, persists the new state, and only then replaces the draft. Validation/storage failure or edits during validation retain the draft. Saved configurations and conversations are not migrated or overwritten. Per-module Restore defaults remains an explicit alternative; loading the full defaults also replaces the old scenario and base prompt.

The shared compiler handles preview and chat. Optional scenario.promptVersion=2 excludes the human brief from the language prompt; privateCustomerBackground and researcherChecklist never enter it. For historical scenarios with no promptVersion (or null), the earlier brief inclusion is retained. Absent new fields are omitted from canonical fingerprint input. The captured pre-change legacy snapshot is a regression fixture, not a selectable built-in example; import round-trips its entire saved configuration and compilation unchanged. Schema version stays 1; older app installations do not understand the added fields, so new exports need the updated app.

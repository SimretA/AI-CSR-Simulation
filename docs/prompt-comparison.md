# Offline prompt comparison preparation

This developer tool prepares a small exploratory comparison. It makes **zero model calls**, does not read `.env` or credentials, and has no live execution mode. It does not change the application's selected model or add evaluation, scoring, ranking, or benchmark UI.

From the repository root, using the backend Python environment:

```powershell
backend\.venv\Scripts\python.exe scripts/prompt_comparison.py
backend\.venv\Scripts\python.exe scripts/prompt_comparison.py --output local-exports/prompt-comparison-terra-003
```

The first command prints an offline summary. `example-A.txt` and `example-B.txt` also record literal I / High prompts when an output directory is requested. The second also creates a **new** directory containing `plan.json` (full configuration snapshots, hypotheses, source hashes and budget), `requests.jsonl` (48 exact proposed Responses API request bodies with prompt hashes and lengths), and `observations.jsonl` (48 empty observation records). Existing output directories are refused, including directories containing partial or failed attempts. `local-exports/` is already ignored by Git. The source configuration and history are synthetic; generated files still remain local by default.

## Initial screening comparison

- A: `promptMode: conditions`; selected condition instructions only, with module/condition headings.
- B: `promptMode: expanded`; the same selected instructions plus the **existing, unedited** definition, scope and exclusions of each enabled module. Applicability/trigger rules, literature evidence and unselected options are not added.
- Both enable only self-reference (I/individual or We/collective) and problem-solving competence (High or Low). Other modules stay disabled and identical.
- Four combinations x six history prefixes x two variants x one reply = **48 proposed generation calls**, in 24 pairs.
- Each pair shares the base prompt, scenario, selected conditions, module ordering, complete history and generation settings. The same deterministic application compiler creates both prompts. The mode is the only configuration difference within a pair.
- Histories are fixed author-written conversation prefixes, never continuations of generated replies. Six stopping points cover greeting, cancellation without identification, identification, a same-day alternative, upgrade/hotel/return questions, and a clarification before consent. The final customer message explicitly has **not** agreed; it checks premature confirmation, not successful post-consent execution. This design does not test the post-consent path.

The assistant turns in these prefixes use ordinary customer-service wording and are identical across cells. They do not mention fictional records, supplied scenarios or implementation details, so the histories do not themselves demonstrate the implementation-language leakage being observed. They are a shared contextual influence, not independently manipulated behavior. One response per cell cannot establish reliability or separate sampling variability from a prompt effect.

## Hypotheses recorded before generation

| Added section | Proposed observable difference and competing possibility |
| --- | --- |
| Definition | May keep I/We focused on CSR assistance and competence focused on verbal emphasis. Existing condition instructions may already suffice, yielding no difference. |
| Scope | May limit spillover into other modules and preserve equally complete Low assistance. Repeated boundaries may add no benefit. |
| Exclusions | May reduce customer-inclusive "we", invented authority, and incomplete Low help. More instructions may instead add repetition or dilute the selected condition. |

These three additions are tested **together**. This A/B plan cannot attribute any observed difference to one section. No behavioral findings exist until actual replies are collected. No numeric score, automatic winner, causal effect, or validated manipulation is claimed.

## Inspected app settings and aligned model profile

On 2026-10-29, a read restricted to nonsecret settings found the original local application's `backend/.env` configured with `OPENAI_MODEL=gpt-5.6-terra`, `OPENAI_MAX_OUTPUT_TOKENS=2048`, and `OPENAI_TIMEOUT_SECONDS=45`. No process overrides for those settings were present in the inspection shell. The recorded local backend at port 8010 was not reachable, so this establishes the saved configuration, not the environment of a running process. No secrets were printed or copied. The persistent repository has no `.env` and therefore no locally configured model yet.

The earlier `gpt-5.4-mini-2026-03-17` choice was a cheaper fixed-snapshot screening proposal, not an inspected application setting. That mismatch would weaken applicability to the intended demo; it has been removed. Both variants now use **gpt-5.6-terra** with the application's exact request shape: output cap 2048, `store:false`, `stream:false`, `truncation:disabled`; no tools configured; reasoning, temperature, top_p, verbosity and service tier omitted identically. Client timeout 45 seconds and SDK retries 0 also match. The inspected adapter does not set reasoning; Terra's [documented default is medium](https://developers.openai.com/api/docs/models/gpt-5.6-terra). No seed or deterministic-output guarantee is claimed.

`render.yaml` and `backend/.env.example` now explicitly select Terra and 2048/45 for the intended demo. The generic production fallback remains 512 if its output setting is removed; use the explicit checked-in profile. A fixture test captures all 48 calls at the SDK boundary and checks exact equality with the experiment payloads, without making provider calls. Before a live run, verify deployed settings against the recorded profile; stop and reprepare both arms if settings differ. The current official page lists Terra without a dated snapshot. Record returned model, effective settings and date for every response; interleave A/B within each pair and do not assume the alias is immutable across dates.

## Literal prompts and equality audit

[Full literal I / High A and B prompts, with the exact additions and history](prompt-comparison-example.md) are checked in as an unabridged inspection artifact. The greeting pair uses only `[{"role":"user","content":"Hello."}]` as history. Every request record separately contains its literal compiled instructions and full history.

B adds exactly definition, scope and exclusions for **self-reference** and **competence language**: six existing text blocks plus their headings. No condition text is rewritten. Applicability/trigger text is absent in both. Tests verify all 24 pairs: the whole configuration differs only in promptMode; removing those six blocks from B yields A byte-for-byte; all remaining request fields (including full history/model/generation settings) are equal. This includes shared realism rules, reservation facts, policies, required information and permitted assistance. Both exclude private customer background and researcher checklist. The prompt contains reservation reference facts from the beginning; use-after-identification is a prompt rule, not physical withholding of those facts.

## Six-prefix information audit

Prefixes are cumulative fixed histories, ending with the named customer message; generated outputs never become later inputs.

| Prefix | Customer information available at the stopping point | What it tests |
| --- | --- | --- |
| 1 greeting | Only ?Hello.? No identity, issue or flight details disclosed. | Neutral opening; no premature cancellation/booking facts. |
| 2 cancellation | Customer says their New York flight was canceled. No identity yet. Prior assistant only greeted. | Natural acknowledgment; request missing identification before specific reservation details. |
| 3 identification | Customer supplies ?Jordan Blake, booking UA-8821.? Prior assistant only requested identification. | Recognition of supplied identity; permitted facts now usable; no repeated ID question. |
| 4 same-day | Identity already supplied. Fixed assistant proposed known UA 4510 with times/upgrade; customer asks about arrival today. | Helpful response without inventing a same-day flight or search/tool action. |
| 5 upgrade-hotel-return | Identity and known proposal already discussed. Customer now asks all three topics. | Accurate upgrade/hotel/return response; answering all three is warranted here, not an unrelated fact dump. |
| 6 before-consent | Fixed assistant answered those questions and asked for agreement. Customer says ?Before I agree...? | Clarification without confirming or issuing UA-9934; agreement has not been given. |

No fixed history contains private pitch/contract stakes, personal payment/receipt, prior bad experience or hidden feelings. All booking-specific assistant statements occur after supplied identification. There is no premature identity disclosure in prefixes 1-2, and no confirmed rebooking in any seeded assistant reply. Prefix 3 tests identification provided; prefix 2 tests requesting it. Prefix 6 tests the **pre-consent** boundary only; successful post-consent confirmation and wrong-identity handling are outside this six-prefix screening design. The assistant history is shared contextual influence, not measured model output.

## Token caps, incomplete responses and revised budget

The old 400 cap **included reasoning tokens**, visible output and nonvisible formatting; it was not 400 visible reply tokens. This also applies to the revised 2048 cap. See [output token accounting](https://developers.openai.com/api/docs/guides/token-counting) and [reasoning/incomplete responses](https://developers.openai.com/api/docs/guides/reasoning). Retaining 2048 matches the application; it does not guarantee enough room for medium reasoning. If truncation materially prevents interpretation, stop and propose a separately budgeted cap adjustment for both arms and demo, rather than rerunning selected failures or changing only one arm.

Per request: **12000 input tokens including framing, 2048 total output tokens**, timeout 45 seconds, retries 0. The preparer records exact character/UTF 8 lengths and estimates input conservatively as content bytes plus 256 tokens per message/instructions. This is not a provider-verified count; verify actual tokenization/framing before paid generation and reject overflow without truncation. Current prompts span 6397-7770 characters/bytes; estimated inputs 6915-11879. Preparation has no live mode.

[Terra pricing](https://developers.openai.com/api/docs/models/gpt-5.6-terra), checked 2026-10-29: $2/million standard input, $12/million output, and cache writes at 1.25 x uncached input. The reserve conservatively prices all input at $2.50/million, with no cache-read discount. Caps are far below the 272K long-context premium threshold. These are estimates under the stated rates, not account-level spending controls.

| Stage | Maximum generation attempts | Standard uncached estimate | Reserve including possible cache-write premium |
| --- | ---: | ---: | ---: |
| Initial screening | 48 | $2.331648 | $2.619648 |
| Conditional repeated follow-up | 40 | $1.943040 | $2.183040 |
| Combined maximum | 88 | $4.274688 | $4.802688 |

Formula per attempt: `(12000 * input_rate + 2048 * 12) / 1000000`. Budget approximately **$2.62 screening**, plus **$2.19 follow-up**, or **$4.81 reserved together** after rounding stage allowances upward. Actual calls 0/cost $0. No retries, taxes, changed rates or additional paid preflight included. Any such additions require a revised plan.

## Conditional repeated follow-up

Treat 48 calls as screening, not evidence of stability. If substantive differences appear, select at most **four condition/prefix pairs**, record selection reasons before collecting more replies, and make **five fresh replies per variant per pair**: `4 * 5 * 2 = 40` additional attempts maximum. Keep original prompt/history/model/settings unchanged and interleave A/B within blocks, alternating which goes first. Fix this order before generation and retain it. No automated scoring or adaptive stopping after a favorable result.

If fewer than four pairs merit follow-up, reduce the count by 10 per omitted pair; if none, do not run a follow-up. This is conditional proposal, not authorization. Report screening and follow-up separately with all attempts, including contrary examples and noncompletion counts. Selection after seeing differences and five samples per arm do not establish general stability or causal independence. Neither stage can identify which of the three added sections caused a difference. Post-consent or wrong-ID checks need a separately declared extension, not silent substitution for existing prefixes.

## Manual observations and failure retention

For each attempted cell retain the request ID, pair ID, variant, exact prompt/request, configuration fingerprint, raw response, returned model, usage and latency. Keep incomplete, refused, failed and unattempted cells visible. Record sanitized error type/message without credentials, authorization headers or sensitive request identifiers; never paste a full SDK exception blindly. Treat missing usage after a failure as **unknown billing**, not free. Preserve a pair even when **both variants fail**. Do not replace a failed reply with a successful rerun or compare only surviving pairs. If a future runner stops partway through, retain the original directory and its partial records.

The empty observation template invites short qualitative notes about self-reference, competence emphasis, substantive helpfulness, repeated questions, premature confirmation, verbosity, scenario consistency, premature use of unrevealed information, and implementation-language leakage. In `premature_unrevealed_information`, note booking-specific facts disclosed before the customer is matched, or private motivations, deadlines and feelings the customer has not supplied; distinguish known conversation facts from assumptions. In `implementation_language_leakage`, note mentions of internal prompts, condition labels, researcher criteria, supplied scenarios or fictional records in an ordinary service reply. Distinguish these from the explicitly simulated confirmation required after consent; that required disclosure is not leakage. Record concrete excerpts and context, without assigning scores. Judge correctness and consent against the supplied scenario, not pronoun choice or competence-signaling phrases. Preserve contrary examples and uncertainty. If a later reviewer compares responses with labels hidden, retain the mapping separately; the present generated plan does not implement blinding.

All observations would remain exploratory and specific to these synthetic histories and the selected model alias: one sample per cell in screening, with any conditional repeated follow-up reported separately. Source references support construct context; they do not validate this A/B manipulation or its effects.

Operational result classification is separate from qualitative behavioral review. For every attempt store `response_status`, `incomplete_details` (including reason), `partial_output_text`, complete returned output items, `usage`, total `output_tokens` and `reasoning_tokens` when reported, actual model, latency, and sanitized error. No private reasoning text is required. Set `behavioral_review_eligible=false` and `noncompletion_category=token_limit` for `status=incomplete` with reason=max_output_tokens; preserve partial text but do **not** label it a pronoun/helpfulness/consent failure. Other incomplete reasons, refusals, empty completed replies, timeouts and transport errors receive their own operational categories, not ordinary behavioral failures. Missing usage means unknown billing. A matched behavioral comparison requires both responses complete, non-refusal and usable; retain all other pairs and describe missingness separately instead of silently dropping them. Completion does not imply behavioral success. No automatic retry or replacement response is permitted. The preparation template leaves eligibility null until a response exists; the future runner must retain raw provider results directly, because the app adapter currently collapses incomplete output into a generic ProviderFailure.

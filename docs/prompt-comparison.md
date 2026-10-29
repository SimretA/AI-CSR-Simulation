# Offline prompt comparison preparation

This developer tool prepares a small exploratory comparison. It makes **zero model calls**, does not read `.env` or credentials, and has no live execution mode. It does not change the application's selected model or add evaluation, scoring, ranking, or benchmark UI.

From the repository root, using the backend Python environment:

```powershell
backend\.venv\Scripts\python.exe scripts/prompt_comparison.py
backend\.venv\Scripts\python.exe scripts/prompt_comparison.py --output local-exports/prompt-comparison-plan-001
```

The first command prints an offline summary. The second also creates a **new** directory containing `plan.json` (full configuration snapshots, hypotheses, source hashes and budget), `requests.jsonl` (48 exact proposed Responses API request bodies with prompt hashes and lengths), and `observations.jsonl` (48 empty observation records). Existing output directories are refused, including directories containing partial or failed attempts. `local-exports/` is already ignored by Git. The source configuration and history are synthetic; generated files still remain local by default.

## Fixed comparison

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

## Model, lengths and bounded proposed budget

The proposed fixed snapshot is `gpt-5.4-mini-2026-03-17`, reasoning effort `none`, `max_output_tokens: 400`, temperature omitted identically, no tools, `store: false`, `stream: false`, and `truncation: disabled`. The future SDK retry count must be **zero**, with no automatic retry or failed-cell rerun. This model is specific to the proposed comparison; the app model configuration stays independent.

The [official GPT-5.4 mini model page](https://developers.openai.com/api/docs/models/gpt-5.4-mini), checked 2026-10-29, lists standard text rates of **$0.75 per million input tokens** and **$4.50 per million output tokens**. The estimate assumes uncached standard requests, without a Batch or cached-input discount.

Each record contains exact compiled prompt Unicode-character and UTF-8-byte counts. It also records input content bytes, a framing allowance of 256 tokens per message (including the instructions), and their sum as an **estimated conservative input-token bound**. It does not call a tokenizer or token-count endpoint. Byte-level content tokenization is bounded by content bytes; the provider's framing is not verified here, so the total is an estimate, not an exact or provider-guaranteed bound. Oversize plans are rejected offline.

The proposed cap is **12,000 input tokens per request** including framing, plus 400 output tokens. Before any later paid generation, verify actual model tokenization and framing stay under that cap, reconfirm pricing/model availability, and reject overflow without silent truncation. This preparation-only script cannot enforce billing for a separate future runner.

```text
48 x (12,000 x $0.75 + 400 x $4.50) / 1,000,000 = $0.5184
```

Thus the proposed 48-attempt generation budget is at most **$0.5184 under those assumptions**. Preparation costs **$0** and makes **0 calls**. Any future paid preflight, changed pricing, additional runs or retries would require a separate budget; they are not included in the 48 calls. Exact lengths are generated from the current checkout, so rerun preparation into a new directory after changing defaults or the compiler.

## Manual observations and failure retention

For each attempted cell retain the request ID, pair ID, variant, exact prompt/request, configuration fingerprint, raw response, returned model, usage and latency. Keep incomplete, refused, failed and unattempted cells visible. Record sanitized error type/message without credentials, authorization headers or sensitive request identifiers; never paste a full SDK exception blindly. Treat missing usage after a failure as **unknown billing**, not free. Preserve a pair even when **both variants fail**. Do not replace a failed reply with a successful rerun or compare only surviving pairs. If a future runner stops partway through, retain the original directory and its partial records.

The empty observation template invites short qualitative notes about self-reference, competence emphasis, substantive helpfulness, repeated questions, premature confirmation, verbosity, scenario consistency, premature use of unrevealed information, and implementation-language leakage. In `premature_unrevealed_information`, note booking-specific facts disclosed before the customer is matched, or private motivations, deadlines and feelings the customer has not supplied; distinguish known conversation facts from assumptions. In `implementation_language_leakage`, note mentions of internal prompts, condition labels, researcher criteria, supplied scenarios or fictional records in an ordinary service reply. Distinguish these from the explicitly simulated confirmation required after consent; that required disclosure is not leakage. Record concrete excerpts and context, without assigning scores. Judge correctness and consent against the supplied scenario, not pronoun choice or competence-signaling phrases. Preserve contrary examples and uncertainty. If a later reviewer compares responses with labels hidden, retain the mapping separately; the present generated plan does not implement blinding.

All observations would remain exploratory and specific to these synthetic histories, one model snapshot and one sample per cell. Source references support construct context; they do not validate this A/B manipulation or its effects.

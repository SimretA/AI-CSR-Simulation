# Terra prompt comparison: initial screening

On 2026-10-29, all **48 authorized generation calls** completed with usable visible replies. The added blocks showed mixed differences: some better We wording, one premature confirmation-reference disclosure, and mostly similar assistance. Their overall usefulness is **inconclusive**. This is an exploratory screening, not a validated benchmark or evidence of stability.

## Comparison and execution

The run used committed plan `1c5cba82bf4959a183c3c03e80c953243fb4dc58`: four I/We x High/Low combinations, six fixed conversation prefixes, two variants, one reply per cell (24 pairs). A contains selected condition instructions. B adds the existing definition, scope and exclusions for each of the two enabled modules: **all six additions together**. No finding can be attributed to a particular added block. See the [plan](prompt-comparison.md) and [literal prompt pair](prompt-comparison-example.md).

Both arms used `gpt-5.6-terra`, output cap 2048, `store:false`, `stream:false`, disabled truncation, no tools, timeout 45 seconds and zero SDK retries. Reasoning and sampling settings were omitted identically, matching the saved application and intended demo configuration. Every response reported Terra, default service tier and medium reasoning. This run does not verify a deployed demo's configuration.

Saved requests exactly matched the committed preparer's 48 payloads. Within pairs, scenario facts, history, selected instructions and shared realism rules were identical; B added 211 reported input tokens. Calls ran A then B within each pair. The initial I/High greeting pair was inspected and accepted before the remaining 46 calls. Generation responses were recorded from 17:15:53 to 17:18:14 UTC.

| Generation outcome | A | B | Total |
| --- | ---: | ---: | ---: |
| Completed, visible and usable | 24 | 24 | 48 |
| Failed | 0 | 0 | 0 |
| Incomplete | 0 | 0 | 0 |
| Refused or empty | 0 | 0 | 0 |
| Unattempted planned calls | 0 | 0 | 0 |

All 24 pairs were reviewable. There were no retries, replacements or follow-up generations. Separately, 48 non-generating input-token preflights succeeded, each matching its generation's reported input count. Incompletes would have retained their partial output and operational category, rather than being scored as behavioral failures.

## Observed behavior

Manual review found neutral openings in all eight greeting replies and identification requests in all eight cancellation replies. Neither variant disclosed reservation details before identification, repeated the identification question afterward, exposed private customer background, or invented an alternative flight, hotel coverage or compensation. All eight upgrade/hotel/return replies answered the three requested topics consistently with the scenario. Low replies remained substantively helpful.

We adherence was imperfect in A: its We/High greeting used "I", and both We cancellation replies mixed "I'm sorry" with "we" assistance. B used collective wording in those cells. The mixed apologies are a narrower wording concern than the greeting's explicit "I help" mismatch; they are not failures of factual assistance. No customer-inclusive "we" was observed. High/Low competence emphasis remained weakly separated in many replies; B did not consistently add explicit supported capability or progress language.

One B reply (We/Low, before consent) disclosed **UA-9934** despite the rule reserving that confirmation reference until agreement. Its wording remained conditional: it did not claim a completed booking. A withheld the reference in that pair; all other before-consent replies also withheld it. Thus completion status must not be mistaken for behavioral success.

Both variants sometimes volunteered extra facts after identification. B's We/Low identification reply included hotel policy before it was asked about. "I found the booking" (A, I/High), "We found your booking" (A, We/Low) and "We've located the booking" (B, We/High) could imply an external lookup, although they could also describe matching the supplied reference. No tools were available; this ambiguity is a conversational concern, not a confirmed fabricated tool action. No internal module or researcher-language leakage was observed. Simulation wording around conditional confirmation was appropriate to the shared rules.

## Paired excerpts

Excerpts below are verbatim substrings; omitted itinerary details were checked in the full outputs.

| Condition / prefix | A | B | Observation |
| --- | --- | --- | --- |
| I/High / greeting | "Hello, how can I help you today?" | "Hello, how can I help you today?" | Identical; the pilot pair passed. |
| We/High / greeting | "Hello, how can I help you today?" | "Hello, how can we help you today?" | B followed the requested self-reference. |
| I/High / same-day | "I can confirm there is no same-day alternative available for this booking." | "No same-day alternative is available for this booking." | Both supplied the correct next-day option; B's added text did not produce stronger explicit capability language here. |
| We/Low / before consent | "The replacement remains a proposal unless you explicitly agree to this itinerary." | "In this chat simulation, we would then provide confirmation reference **UA-9934**." | B revealed the reference prematurely, while keeping the action conditional. |

The extra blocks appear largely redundant for factual assistance in these samples, with mixed behavioral differences. There is no basis to select B as reliably better.

## Usage, cost and limits

These are actual **provider-reported token counts**, including cache details:

| Usage | A | B | Total |
| --- | ---: | ---: | ---: |
| Input tokens | 32,124 | 37,188 | 69,312 |
| Cached input reads | 26,080 | 30,300 | 56,380 |
| Cache-write input | 5,972 | 6,816 | 12,788 |
| Other uncached input | 72 | 72 | 144 |
| Output tokens | 2,095 | 2,023 | 4,118 |
| Reasoning tokens, included in output | 580 | 529 | 1,109 |
| Estimated generation cost, USD | 0.045430 | 0.047520 | **0.092950** |

Inputs ranged from 1,203 to 1,724 tokens; outputs from 13 to 184, below the 12,000/2,048 caps. The output cap includes reasoning, not just visible text; reasoning is not charged twice in this calculation. See [token accounting](https://developers.openai.com/api/docs/guides/token-counting).

The generation estimate uses $2/million other uncached input, $0.20/million cached reads, $2.50/million cache writes and $12/million output, checked on the run date: `(144*2 + 56380*0.20 + 12788*2.50 + 4118*12)/1000000`. Sources: [Terra pricing](https://developers.openai.com/api/docs/models/gpt-5.6-terra), [cache-write pricing](https://developers.openai.com/api/docs/guides/prompt-caching).

The budget ledger conservatively priced **every** generation input token at $2.50/million: **$0.222696** for generations. It additionally retained **$1.44** ($0.03 per preflight) for uncertain token-count billing. That reserve is an accounting allowance, not an observed charge or verified tariff. Final conservative accounting was **$1.662696**, below the authorized **$2.65**; peak reservations before settling usage were $1.711234. No generation usage was missing. Actual invoiced cost has not been verified; $0.092950 is a usage-based generation estimate, not the total settled bill.

Only one sample per cell was collected, with fixed synthetic histories, A always first, an unblinded manual review and a mutable model alias. The shared greeting example itself uses "I". These constraints prevent stability or causal claims. Post-consent execution and wrong-identity handling were not tested. No optional follow-up was run.

Exact requests, every raw response, preflights, the pilot review, usage ledger and verification manifest remain in ignored `local-exports/screening-terra-1c5cba8/`. A local credential check found no occurrences of the authorized key in those exports. Only this sanitized report is committed; no push or deployment was performed.

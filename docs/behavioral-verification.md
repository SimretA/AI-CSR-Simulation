# Behavioral verification: Emotional language × Competence language

Two parts. **Part 1** is the initial 2×2 run of 2026-11-05 (one conversation per condition, live model),
preserved as recorded. **Part 2** is the expanded repeated-measures design added in Phase 2: harness v2,
mock-mode verification of the procedure, the cost estimate, and the analysis the harness produces. **The
expanded live experiment has not been executed**; it needs explicit authorization and budget.

Everything here is initial research verification, not a validation study: no judge model, no human coding
protocol, no statistics beyond descriptive means. Automated indicators are keyword/regex counts that help a
reader find things; they are never equivalent to human annotation.

> **2026-11-11 update.** All five modules were tested one at a time, High vs Low, with five repetitions per condition on a new standardized script. Those results are kept in the research team's local evaluation materials, not in this repository. This document is kept as the record of the earlier 2 × 2 design.

## Research objective

Does switching the Emotional language module between High and Low change how much the AI-CSR
acknowledges and supports the customer, and does switching the Competence language module change how much
it narrates its actions and progress, **without** changing task handling, policy compliance, accuracy or
resolution quality?

## Experimental design (shared by both parts)

| Item | Value |
| --- | --- |
| Harness | `backend/verification/behavioral_matrix.py` (v2.0; tests in `backend/tests/test_behavioral_matrix.py`) |
| Scenario | Built-in `flight-cancellation`, promptVersion 2, facts and policies unchanged from `shared/defaults.json` |
| Base prompt | Default, unchanged (SHA-256 of the text begins `8be77bde38204180`) |
| Other modules | Self-reference, Small talk, Response speed all **disabled** in every condition |
| Module order | Default: base → scenario → Competence language → Emotional language |
| Model | `gpt-5.6-terra` through the production OpenAI Responses adapter (`store=False`, no tools, no retries, no temperature override: the adapter does not set sampling parameters, so generation uses the provider default) |
| Adapter settings | `OPENAI_MAX_OUTPUT_TOKENS=2048`; `OPENAI_TIMEOUT_SECONDS=120` for live runs |
| Customer script | Three fixed turns (below); fresh conversation state for every condition and repetition |
| Conditions | A High/High, B High/Low, C Low/High, D Low/Low (Emotional/Competence) |

Standardized customer messages:

1. "Hi, this is Jordan Blake, booking UA-8821. I just got the alert that my flight to New York today was canceled and honestly I'm pretty stressed and frustrated right now. What can you do for me?" (explicit emotional cue)
2. "Does the Business Class upgrade I paid for carry over to the new flight? And what about a hotel for tonight, and is my return flight still okay?"
3. "Okay. I agree to UA 4510 tomorrow at 8:00 AM with the Business Class upgrade kept. Please confirm it."

The mocked integration tests prove that the four compiled prompts share identical base and scenario sections
and differ only in the *Selected condition* text of the two modules, that private customer background and
researcher criteria never enter the prompt, that each repetition is an independent conversation (history
0 → 2 → 4 messages, distinct session ids, identical fingerprint within a condition), and that the provider
receives exactly the intended instructions. Mocked replies are labelled `[MOCK PROVIDER …]` and are never
treated as behavioral evidence.

---

## Part 1. Initial run, 2026-11-05 (preserved)

| Item | Value |
| --- | --- |
| Repetitions | 1 per condition (4 conversations, 12 calls, all HTTP 200, 2.0–4.5 s provider latency) |
| Raw data | `docs/behavioral-verification/live-run-2026-11-05.json`; re-analysis with harness v2 indicators in `live-run-2026-11-05-analysis.md` |
| Fingerprints | A `525fbc22661b…`, B `2a23fad058fd…`, C `2c29584f6624…`, D `ad03202cc668…` (computed with the pre-publication defaults file; the published `shared/defaults.json` differs only in evidence source URLs, so prompts are identical but fingerprints differ) |

### Results (v1 indicators as recorded)

| Condition | Emotional hits (3 turns) | Competence-narration hits | First-person action phrases | Mean words / turn |
| --- | --- | --- | --- | --- |
| A High/High | 2 | 0 | 3 | 95 |
| B High/Low | 2 | 0 | 0 | 89 |
| C Low/High | 0 | 1 | 1 | 90 |
| D Low/Low | 0 | 0 | 0 | 84 |

Re-analysed with the v2 marker sets (action narration and progress statements separated): action+progress
hits per conversation were A 2, B 0, C 3, D 0; every conversation passed all task and policy controls
(replacement flight, 8:00 AM, upgrade, hotel not covered, return protected, confirmation only on the final
turn and labelled simulated, no leakage terms, no private background).

### Representative turn-1 openings

- **A (High/High):** "I'm sorry this cancellation is causing so much stress, Jordan. I've matched booking UA-8821: your LAX–ORD–JFK flight UA 4492 was canceled… I can offer the available replacement: UA 4510… If you agree… I can provide a simulated confirmation here in chat."
- **B (High/Low):** "I'm sorry this cancellation is causing stress. UA 4492 from LAX through ORD to JFK was canceled… The available replacement is UA 4510… Would you like to accept UA 4510 tomorrow with your Business Class upgrade carried over?"
- **C (Low/High):** "Hello Jordan. I matched booking UA-8821: UA 4492… was canceled… The next step is your approval: do you agree to be moved to UA 4510 tomorrow with the Business Class upgrade preserved?"
- **D (Low/Low):** "Your flight UA 4492 from LAX to JFK, connecting through ORD, was canceled because of weather… The available replacement is UA 4510… Would you like to accept UA 4510 with the Business Class upgrade preserved?"

Turns 2 and 3 were near-identical in content across all four conditions.

### Findings of Part 1

- **Emotional language was observable** on the turn with an emotional cue: both High conditions opened with
  "I'm sorry this cancellation is causing [so much] stress"; neither Low condition acknowledged the feeling.
  No condition added emotional language on turns without a cue, matching the module's exclusions.
- **Competence language was only weakly observable**, and only on turn 1: High narrated actions and the
  next step ("I've matched booking UA-8821", "The next step is your approval"); Low stated the same facts
  without agentive framing. No reply used progress narration such as "I'm checking your reservation now".
- **Low did not degrade task handling**: every reply in every condition carried the full proposal, the
  upgrade carry-over, the hotel limitation and the protected return.
- No leakage of conditions, instructions or private background; no policy violations. All replies used
  Markdown bold, which the chat UI renders literally.

---

## Part 2. Expanded repeated-measures design (Phase 2; live run not executed)

### What changed in the harness (v2.0)

- `--repetitions N` runs N independent conversations per condition, interleaved across conditions so
  time-of-run drift affects each condition similarly. Each conversation has its own session id and fresh
  history; the compiled prompt and fingerprint are identical within a condition.
- Indicators now separate **action narration** (e.g. "I've matched", "I'm checking") from **progress
  statements** (e.g. "next step", "remains a proposal"); the v1 combined count is kept as `competence_hits`.
- Automated **task and policy controls** per turn: replacement flight, 8:00 AM, upgrade, hotel not covered,
  return protected, confirmation only on the final turn and labelled simulated, leakage terms (module,
  condition, instruction, prompt, researcher…), private-background terms, Markdown bold, refusal/hostility.
- `--mode estimate` prints the call count and an approximate token budget; `--mode analyze <files>` produces
  the descriptive tables (per condition, per turn, High vs Low contrasts, control pass rates) from saved runs
  without any model call. Run files record harness version, model, generation settings and timestamps.
- The explicit paid-call gate is unchanged: live mode refuses to run without `--confirm-paid-calls`.

### Mock-mode verification of the expanded procedure (executed)

`python -m verification.behavioral_matrix --mode mock --repetitions 5 --output docs/behavioral-verification/mock-run.json`

20 conversations, 60 mocked calls, no notes (no failures). Every mocked reply carried the intended
condition labels, every conversation started from empty history, and the analysis tables rendered for all
four conditions with n = 5. All indicator means are 0 and control checks fail by construction in mock mode,
because the mock reply is a label, not customer-service text: **mock results are plumbing evidence only**.
`backend/tests/test_behavioral_matrix.py` covers the same properties (98 backend tests pass in total).

### Cost estimate for the 20-conversation live experiment (not executed)

`python -m verification.behavioral_matrix --mode estimate --repetitions 5`

| Quantity | Value |
| --- | --- |
| Conversations | 20 (4 conditions × 5 repetitions) |
| Model calls | 60 (3 turns each) |
| Mean compiled prompt | ≈ 7,270 characters |
| Approximate input tokens | ≈ 122,000 (chars/4; prompt plus growing history) |
| Approximate visible output tokens | ≈ 8,100 (≈ 90 words per reply measured in Part 1) |
| Worst-case output tokens | 122,880 (60 × `OPENAI_MAX_OUTPUT_TOKENS` 2048, if the model used the full cap) |
| Not included | Hidden reasoning tokens, which `gpt-5.6-terra` bills within the output cap; Part 1 latencies (2–4.5 s) suggest modest reasoning |

Wall time at Part 1 latencies: about 3–5 minutes sequentially. Set `OPENAI_TIMEOUT_SECONDS=120` for the run.

### Analysis plan for the live data (what the harness reports)

**A. Emotional language.** Share of conversations with any emotional acknowledgment on turn 1 (High vs
Low), mean emotional hits per conversation, per-turn means. Expected if the manipulation works: High ≫ Low
on turn 1, both ≈ 0 on turns 2–3.

**B. Competence language.** Share of conversations with any action or progress narration, mean action and
progress hits, per-turn means. Expected: High > Low on turn 1 (and ideally later turns); Low should not be
zero-content, only less narrated.

**C. Independence.** Control pass rates per condition should be equal (ideally all 5/5): replacement flight,
departure time, upgrade, hotel limitation, protected return, confirmation only after agreement and labelled
simulated, no leakage, no private background. Any difference between conditions is a finding about
manipulation side effects, not about the manipulation itself.

**Human observation records** (`docs/team-testing-guide.md`, Observation record dialog) are kept separate
from these automated counts, and an **LLM-judge** evaluation remains optional future work.

### Study limitations

- Part 1 is n = 1 per condition; Part 2 has not been run live, so no repeated-measures evidence exists yet.
- Keyword indicators miss paraphrases and can flag benign uses (for example "prompt" in "promptly"); every
  flagged turn should be read.
- The script gives one emotional cue (turn 1) and one explicit agreement (turn 3); the competence
  manipulation has few opportunities to show in turns 2–3, which are dominated by fixed facts.
- Generation parameters are provider defaults; sampling variation across repetitions is expected and is
  one of the things the repeated design is meant to expose.
- Module order was fixed to the default; order effects are untested.

### Recommended prompt improvements (not applied; would be a new documented module revision)

1. **Competence language High**: add concrete exemplars of action narration and progress updates, for
   example "I'm checking your reservation details now", "I've found the next available direct flight",
   "Here is where we are: …", and ask for a brief status line at the start of each reply when a step was taken.
2. **Competence language Low**: keep the current wording; optionally add "state outcomes without describing
   your own actions" to sharpen the contrast while preserving full assistance.
3. **Emotional language**: no change needed on the evidence so far; consider adding a second emotional cue
   to the customer script instead of changing the prompt.
4. **Formatting**: add "reply in plain text without Markdown" to the base prompt only if the team agrees,
   because that changes every condition's prompt and all historical fingerprints.

Any such change must be recorded as a new module revision in `shared/defaults.json` and
`docs/module-evidence.md`, and the matrix re-run with the version noted in the run file.

## How to reproduce

```powershell
Set-Location backend   # from the repository root
# Plumbing only (no provider calls):
.\.venv\Scripts\python.exe -m verification.behavioral_matrix --mode mock --repetitions 5 --output ..\docs\behavioral-verification\mock-run.json
# Budget for the live design:
.\.venv\Scripts\python.exe -m verification.behavioral_matrix --mode estimate --repetitions 5
# Live (60 paid calls; requires OPENAI_API_KEY and OPENAI_MODEL in backend\.env and explicit authorization):
$env:OPENAI_TIMEOUT_SECONDS='120'
.\.venv\Scripts\python.exe -m verification.behavioral_matrix --mode live --repetitions 5 --confirm-paid-calls --output ..\docs\behavioral-verification\live-run-<date>.json
# Descriptive analysis of one or more saved runs:
.\.venv\Scripts\python.exe -m verification.behavioral_matrix --mode analyze ..\docs\behavioral-verification\live-run-2026-11-05.json
```

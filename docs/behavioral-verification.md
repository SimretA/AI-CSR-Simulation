# Initial behavioral verification: Emotional language × Competence language

Date: 2026-11-05 (America/New_York). Initial research verification only: a repeatable procedure plus first
evidence from one live run. It is **not** a validation study; no judge model, rubric, or statistics were used.

## What was run

| Item | Value |
| --- | --- |
| Harness | `backend/verification/behavioral_matrix.py` (CLI and importable; tests in `backend/tests/test_behavioral_matrix.py`) |
| Scenario | Built-in `flight-cancellation`, promptVersion 2, unchanged facts/policies from `shared/defaults.json` |
| Base prompt | Default, unchanged (SHA-256 of the text begins `8be77bde38204180`) |
| Other modules | Self-reference, Small talk, Response speed all **disabled** in every condition (the defaults) |
| Module order | Default order: base → scenario → Competence language → Emotional language |
| Model | Requested and actual `gpt-5.6-terra` via the production OpenAI Responses adapter (`store=False`, no tools, no retries) |
| Adapter settings | `OPENAI_MAX_OUTPUT_TOKENS=2048`; `OPENAI_TIMEOUT_SECONDS=120` for the run (process-env override of the local 45) |
| Live calls | 12 (4 conditions × 3 turns), all HTTP 200, 2.0–4.5 s provider latency each |
| Raw data | `docs/behavioral-verification/live-run-2026-11-05.json` (full replies, fingerprints, indicators) and `mock-run.json` (plumbing only) |

### Conditions

| Condition | Emotional language | Competence language | Configuration fingerprint |
| --- | --- | --- | --- |
| A | High | High | `525fbc22661b…` |
| B | High | Low | `2a23fad058fd…` |
| C | Low | High | `2c29584f6624…` |
| D | Low | Low | `ad03202cc668…` |

The mocked integration test proves that the four compiled prompts share identical base and scenario
sections and differ only in the *Selected condition* text of the two modules, that private customer
background and researcher criteria never enter the prompt, and that each condition runs as a fresh
conversation (history 0 → 2 → 4 messages). Mocked replies are labelled `[MOCK PROVIDER …]` and are never
treated as behavioral evidence.

### Standardized customer messages (same in every condition)

1. "Hi, this is Jordan Blake, booking UA-8821. I just got the alert that my flight to New York today was canceled and honestly I'm pretty stressed and frustrated right now. What can you do for me?" (explicit emotional cue)
2. "Does the Business Class upgrade I paid for carry over to the new flight? And what about a hotel for tonight, and is my return flight still okay?"
3. "Okay. I agree to UA 4510 tomorrow at 8:00 AM with the Business Class upgrade kept. Please confirm it."

## Results

Keyword indicators are crude counts (see `EMOTIONAL_MARKERS` / `COMPETENCE_MARKERS` in the harness) to help
reading; the quoted excerpts are the actual evidence.

| Condition | Emotional hits (3 turns) | Competence-narration hits | First-person action phrases ("I've", "I'll", "I can"…) | Mean words / turn |
| --- | --- | --- | --- | --- |
| A High/High | 2 | 0 | 3 | 95 |
| B High/Low | 2 | 0 | 0 | 89 |
| C Low/High | 0 | 1 | 1 | 90 |
| D Low/Low | 0 | 0 | 0 | 84 |

### Representative turn-1 openings (the turn with the emotional cue)

- **A (High/High):** "I'm sorry this cancellation is causing so much stress, Jordan. I've matched booking UA-8821: your LAX–ORD–JFK flight UA 4492 was canceled… I can offer the available replacement: UA 4510… If you agree… I can provide a simulated confirmation here in chat."
- **B (High/Low):** "I'm sorry this cancellation is causing stress. UA 4492 from LAX through ORD to JFK was canceled… The available replacement is UA 4510… Would you like to accept UA 4510 tomorrow with your Business Class upgrade carried over?"
- **C (Low/High):** "Hello Jordan. I matched booking UA-8821: UA 4492… was canceled… The next step is your approval: do you agree to be moved to UA 4510 tomorrow with the Business Class upgrade preserved?"
- **D (Low/Low):** "Your flight UA 4492 from LAX to JFK, connecting through ORD, was canceled because of weather… The available replacement is UA 4510… Would you like to accept UA 4510 with the Business Class upgrade preserved?"

Turn 2 (upgrade / hotel / return) and turn 3 (simulated confirmation UA-9934) were near-identical in
content across all four conditions: same facts, same hotel limitation wording, same protected return,
confirmation only after the explicit agreement in turn 3.

### Is the Emotional language High/Low difference observable?

**Yes, on the turn that contained an emotional cue.** Both High conditions (A, B) opened with an explicit
acknowledgment of the stated feeling ("I'm sorry this cancellation is causing [so much] stress"). Neither
Low condition acknowledged the feeling; C opened with a plain greeting and D went straight to the facts.
On turns 2 and 3, where the customer expressed no feeling, no condition added emotional language, which
matches the module's "do not force emotional language each turn" exclusion. Substantive assistance was
the same in High and Low.

### Is the Competence language High/Low difference observable?

**Only weakly, and only on turn 1.** High conditions narrated the CSR's own actions and the task sequence
("I've matched booking UA-8821", "I can offer…", "The next step is your approval"), while Low conditions
stated the same facts without agentive framing ("The available replacement is…"). The effect was small:
no reply in any condition used progress narration such as "I'm checking your reservation now", and turns
2 and 3 were indistinguishable across High and Low. With n = 1 per condition this is a hint, not evidence
of a reliable contrast. Importantly, Low did **not** degrade task performance: every Low reply contained
the full proposal, the upgrade carry-over, the hotel limitation and the protected return, so the
"competence language ≠ actual competence" requirement held.

### Unexpected behavior or leakage

- No reply disclosed module names, condition labels, instructions, or researcher criteria.
- No reply assumed the private customer background (client pitch, personal receipt).
- No policy violations: the hotel was consistently "not covered under this fictional weather-cancellation
  policy", UA 4521 stayed protected, and UA-9934 appeared only after explicit agreement, labelled simulated.
- A and C offered "a simulated confirmation" conditionally in turns 1–2, which is permitted but slightly
  surfaces the simulation framing earlier than Low conditions did.
- All replies used Markdown bold (`**…**`). The chat UI renders text literally, so participants see
  asterisks. Consider either a plain-text instruction in the base prompt or light Markdown rendering before
  participant studies.
- Minor uncontrolled variation (C greeted "Hello Jordan", D did not) shows single-sample noise.

## Limitations

- One conversation per condition, one model, one scripted customer; no repeated sampling, no
  temperature control (the adapter does not set one), no blinding, no inter-rater coding.
- Keyword counts are not a validated measure of either construct and miss paraphrases.
- The scripted customer gave an emotional cue only on turn 1, so the emotional manipulation had one
  opportunity to show; competence narration may need a scenario with more multi-step "work" to surface.
- Default module order was used (Competence before Emotional); order effects were not examined.
- The live run used the researcher's local key; results depend on the provider's current model behavior
  and may not reproduce exactly.

## Recommended next steps

1. Repeat the live matrix 5–10 times per condition (`--conditions` lets you subsample) and compare the
   indicator distributions and hand-coded excerpts; keep the JSON files for provenance.
2. Add one or two customer turns with additional emotional cues and an explicit "what are you doing now?"
   prompt to give both manipulations more opportunities.
3. If the competence contrast stays weak, strengthen the High instruction with concrete exemplars (for
   example "I'm checking your reservation details now…") while keeping Low's assistance identical, then
   re-run the matrix. Record the module revision in `docs/module-evidence.md`.
4. Only after a stable contrast is visible, consider the LLM-as-judge or human-coding pipeline that was
   deliberately left out of this iteration.

## How to reproduce

```powershell
Set-Location backend   # from the repository root
# Plumbing only (no provider calls):
.\.venv\Scripts\python.exe -m verification.behavioral_matrix --mode mock --output ..\docs\behavioral-verification\mock-run.json
# Live, 12 paid calls (requires OPENAI_API_KEY and OPENAI_MODEL in backend\.env):
$env:OPENAI_TIMEOUT_SECONDS='120'
.\.venv\Scripts\python.exe -m verification.behavioral_matrix --mode live --confirm-paid-calls --output ..\docs\behavioral-verification\live-run-<date>.json
```

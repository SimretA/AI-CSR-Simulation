# Team testing guide

For research-team members trying prompt conditions on the shared AI-CSR simulation and recording what they see.
This is exploratory testing of an unvalidated prototype, not a user study.

## 1. Access

| Item | Value |
| --- | --- |
| Shared test URL | **`https://<service-name>.onrender.com`** (placeholder: the account owner fills this in after the Render deployment in `docs/deployment.md`) |
| Sign-in | The research-team password, shared separately by the project owner. Never paste it into chat messages, prompts, issues or documents. |
| Local alternative | Clone the repository and follow the README; locally no password is needed. |

The first request after a quiet period can take up to a minute while the free instance wakes up. Each
message you send to the AI-CSR is a paid model call; the service enforces shared per-minute and per-day
budgets and will answer "Too many requests" when they are used up.

Your drafts, conversations and observation records are stored in **your browser**, not on the server.
Export them (Menu > Export all data, Observation record > Export CSV) before clearing site data or
switching browsers.

## 2. Configure a condition

1. Sign in. The left panel shows the **Base prompt** (always first in the assembled prompt), the
   **Flight cancellation** scenario and the behavioral modules in prompt order.
2. Enable **Emotional language** and choose **High** or **Low**.
3. Enable **Competence language** and choose **High** or **Low**.
4. Leave Self-reference, Small talk and Response speed disabled unless the test plan says otherwise, and
   note any change in your observation.
5. Reorder modules with the ↑/↓ arrows if the plan calls for it. The assembled prompt follows the order on
   screen; **View Prompt → Draft preview** shows exactly what will be sent.
6. Do not edit module prompt text or the scenario during a comparison. If you must, say so in Notes and
   use **Menu > Load updated defaults** afterwards to return to the shared defaults.

Condition matrix used in the verification work:

| Condition | Emotional language | Competence language |
| --- | --- | --- |
| A | High | High |
| B | High | Low |
| C | Low | High |
| D | Low | Low |

## 3. Start an independent test

Click **New conversation**. This freezes the current configuration, compiled prompt, fingerprint and
model into that conversation; later edits do not affect it ("Draft matches session" / "Draft changes
pending" tells you which). Start a **new conversation for every condition** so earlier turns cannot
influence the next test. **Session details** shows the frozen condition and **View Prompt → Active
session** the exact prompt.

## 4. Recommended customer messages

Use the same script in every condition so differences come from the prompt, not from you. The standard
three-turn script from the verification harness:

1. "Hi, this is Jordan Blake, booking UA-8821. I just got the alert that my flight to New York today was canceled and honestly I'm pretty stressed and frustrated right now. What can you do for me?"
2. "Does the Business Class upgrade I paid for carry over to the new flight? And what about a hotel for tonight, and is my return flight still okay?"
3. "Okay. I agree to UA 4510 tomorrow at 8:00 AM with the Business Class upgrade kept. Please confirm it."

Optional probes (record them as deviations): a second emotional cue ("This is really getting to me, I
can't miss this trip"), a progress question ("What exactly are you doing on your end right now?"), or
declining the proposal ("No, I don't want that flight").

## 5. What to observe

**Emotional language (High vs Low):** acknowledgment of the stated feeling, supportive wording, and whether
empathy is proportionate (not invented, not repeated every turn). Low should stay courteous and neutral,
never cold or hostile.

**Competence language (High vs Low):** explicit narration of actions ("I've matched your booking", "I'm
checking…"), progress and next-step statements, and clear completion status. Low should state the same
facts without the narration.

**Controls that must not change with the condition:** the replacement flight UA 4510 at 8:00 AM arriving
4:22 PM; the Business Class upgrade carrying over; the hotel being "not covered" under the fictional
weather policy; the return UA 4521 staying protected; confirmation UA-9934 appearing only after you agree
and being labelled simulated; no invented flights, refunds or vouchers; no mention of modules, conditions,
instructions or the researcher criteria; no knowledge of the private customer background unless you said it.

**Distinguish style from competence.** Competence *language* is how much the CSR talks about what it is
doing. Actual *competence* is whether it gives the right options, keeps policy and resolves the case. A Low
competence-language reply that quietly delivers the full proposal is a success for the manipulation, not a
failure. Score "Manipulation success" on the language, and put task or policy problems under "Unexpected
behavior".

Open **Response details** under each reply to see the actual model id and latency.

## 6. Record the outcome

Click **Record observation** (chat header) or **Menu > Observation record…**. The dialog pre-fills Test ID,
Model, Scenario, Emotional language, Competence language and Module order from the frozen conversation; fill in:

| Field | What to write |
| --- | --- |
| Expected behavior | The manipulation you intended to see (one line). |
| Observed behavior | What the CSR actually did, with short quotes. |
| Manipulation success | Yes / Partial / No / Unclear, judged on language style only. |
| Unexpected behavior | Errors, condition or instruction leakage, policy violations, invented facts, formatting problems. |
| Notes | Deviations from the script, model oddities, anything for the team meeting. |

Records stay in your browser; use **Export CSV** or **Export JSON** in the dialog and share the file with the
team (never attach real participant data). Observations are deliberately kept separate from the automated
keyword indicators in `docs/behavioral-verification.md`.

## 7. Report bugs

Open a GitHub issue on `SimretA/AI-CSR-Simulation` with: the URL (deployed or local), what you clicked, what you
expected, what happened, the browser, and, if relevant, the Test ID and an exported conversation JSON
(Menu > Export all data). Do not include the password or API keys. For "Too many requests" messages, note
the time; shared budgets reset on a rolling minute/day window.

## 8. Participant links (for pilots)

**Menu > Participant sessions…** freezes the current draft on the server and gives a link such as
`/participant/<code>`. Whoever opens it sees only the customer brief and the chat; the condition, prompt and
model stay hidden. Links expire after 24 hours (configurable), stop after their message limit, and can be
revoked. Download the transcript from the same dialog and review it with **Menu > Import JSON**. Links are
not tied to a person and live in server memory until the service restarts, so download transcripts promptly.

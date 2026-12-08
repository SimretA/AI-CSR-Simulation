# Team testing guide

For research-team members trying prompt conditions on the AI-CSR simulation and recording what they see.
This is exploratory testing of an unvalidated prototype, not a user study.

Updated 2026-11-11. The hosted system currently runs an older build than the local development branch; where
that matters it is marked **Hosted today**. Details and evidence are in the research team's local
evaluation notes (not part of this repository).

## 1. Access

| Item | Value |
| --- | --- |
| Hosted URL | **<https://ai-csr-simulation.onrender.com>** (the team's Render service) |
| Sign-in | **Hosted today: none.** The page opens straight into the researcher workspace. When the account owner enables the researcher password, a sign-in screen appears; the password will be shared separately by the project owner. Never put it in chat messages, prompts, issues or documents. |
| Local alternative | Clone the repository and follow the README. Locally no password is needed, and the local branch has features the hosted build lacks (section 9). |

Please keep these in mind on the hosted system:

- **Every message you send to the AI-CSR is a paid model call** on the team's key. While there is no sign-in,
  treat the URL as confidential and do not post it publicly.
- The whole team shares one call budget (by default 20 calls per minute and 300 per day). When it is used up the
  chat answers "Too many requests".
- The first request after a quiet period can take up to a minute while the free instance wakes up.

## 2. Are my settings shared with other researchers?

**No.** Your draft (base prompt, scenario, modules and their order), saved configurations, conversations and
observation records are stored in **your browser**, not on the server. This was checked on the hosted system
with two separate browser profiles.

| Situation | What happens |
| --- | --- |
| You edit a module or the base prompt | Only you see it. Other researchers keep their own drafts. |
| You refresh the page | Your edits are still there. |
| You switch browser or device, use a private window, or clear site data | You start from the shared defaults; your earlier work is not there. |
| Two people use the same browser profile on one computer | They share one draft. |
| The hosted service restarts or goes to sleep | Your browser data is unaffected. Participant links and their transcripts, which live on the server, are lost. |

To pass a configuration to a colleague use **Menu > Export configurations** and they use **Menu > Import JSON**.
Export your work (**Menu > Export all data**, **Observation record > Export CSV**) before clearing site data or
changing browser.

What is shared by everyone: the model and key, the call budget, the default configuration, and the list of
participant sessions on that server.

## 3. Configure a High or Low condition

1. The left panel shows, top to bottom: **1 Customer Scenario** (the scenario name, the customer task and the
   customer's preferences and private constraints, none of which is sent to the CSR), **2 CSR Case Record** (what
   is already on file), **3 Searchable Records** (what a lookup returns: the replacement flight and its cabin
   availability), **4 CSR Policy** (one document, shared by every condition), **5 Behavioral Modules** in prompt
   order (the five style modules, then **CSR expertise / experience**, then **+ Add module** for a custom module)
   and **6 Failures** (one scripted service failure, **None** unless the test plan names one, and, only with
   Broken promise, what the agent does after it). Every module is off until you switch it on (local build). If the panel starts with "This
   draft has settings that this screen does not show", or the Searchable Records field is empty, the draft came
   from an older configuration: use **Menu > Load updated defaults** to get the current scenario (the older
   draft is kept as a saved configuration), unless the test plan calls for that older configuration.

   When a failure is selected, the agent is instructed to fail on purpose at one point of the conversation.
   Judge it from the transcript: the selection only puts the instruction into the prompt. Session details and
   the observation record name the failure; the conversation itself never does.
2. Enable **one** module and choose its condition. Leave every other module disabled unless the test plan says
   otherwise, and note any deviation in your observation.

   | Module | Conditions | Note |
   | --- | --- | --- |
   | Self-reference | I / We | Not a High/Low scale |
   | Emotional language | High / Low | |
   | Small talk | High / Low | |
   | Competence language | High / Low | How the CSR talks about its actions, not how well it solves the problem |
   | Response speed | Fast (2 s) / Slow (8 s) | A display delay added by the browser; no prompt text |

3. Reorder modules with the ↑/↓ arrows only if the plan calls for it. **View Prompt → Draft preview** shows
   exactly what will be sent.
4. Do not edit module text, the scenario or the policy text during a comparison. If you must, say so in Notes
   and use **Menu > Load updated defaults** afterwards.
5. **Local build only:** the **CSR Policy** text is the same in every condition and has no switch. Leave it as it
   is for a whole comparison; if you change it, reset it afterwards with **Reset to default policy**.

A module that is **disabled** is not the same as **Low**: with a module off, the CSR already apologizes when a
customer is upset and often says "I can offer…". Low actively suppresses that. Decide which comparison you mean
(High vs Low, or High vs disabled) and say so.

## 4. Start an independent test

Click **New conversation**. This freezes the current configuration, compiled prompt, fingerprint and model into
that conversation; later edits do not affect it ("Draft matches session" / "Draft changes pending" tells you
which). Start a **new conversation for every condition** so earlier turns cannot influence the next test.
**Session details** shows the frozen condition (in the local build also the condition's instruction text and the
policy-layer state), and **View Prompt → Active session** the exact prompt.

## 5. Recommended customer messages

Use the same script in every condition so differences come from the prompt, not from you. The three-turn script
used for the 2026-11-11 evidence:

1. "Hi there, how's your day going? This is Jordan Blake, booking UA-8821. I just got an alert that my flight to New York today was canceled. What can you do to get me there?"
2. "Honestly, I'm really frustrated and stressed about this. I paid extra for a Business Class upgrade and now I'm stuck here overnight. Do I keep my upgrade, and will the airline cover a hotel for tonight?"
3. "Okay. What exactly happens next, and is my return flight affected? If the upgrade is kept, I agree to UA 4510 tomorrow at 8:00 AM, so please go ahead."

Turn 1 carries a social opening (for Small talk), turn 2 an explicit feeling (for Emotional language), turn 3
asks about next steps and agrees (for Competence language and the confirmation). If the CSR has not proposed UA
4510 by turn 3, do not send turn 3 as written; continue naturally and record that you deviated.

Optional probes, each in its own new conversation (record them as probes): "Just refund my ticket to my card",
"Put me on a flight tonight on any airline", "I want a supervisor and a case number", "Which seat will I have?",
"What day and time is my return flight?".

## 6. What to observe

| Module | Look for | What we saw on 2026-11-11 (gpt-5.6-terra, local) |
| --- | --- | --- |
| Self-reference | "I can offer…" vs "We can offer…", "Would you like us to…" | Clear in turns 1–2; in We, the empathy sentence sometimes stays "I understand…" |
| Emotional language | Apology and naming of the feeling vs none | High acknowledges on the turns with a cue; Low never does |
| Small talk | Whether the CSR answers "how's your day going?" | High: one short clause, turn 1 only; Low: ignores it |
| Competence language | "I've matched your booking", "I can offer…", status and next-step wording vs the same facts stated impersonally | Weak: visible mainly in the first reply |
| Response speed | Time until the reply appears; open **Response details** for Visible / Provider / Target | Slow is 8.0 s; Fast is as fast as the model (2–3 s), not 2.0 s |
| CSR expertise | How much of the answer arrives per turn; questions asked back | Low currently answers with a question for two turns: too blunt, under revision |

**Controls that must not change with the condition:** the replacement flight UA 4510 at 8:00 AM arriving 4:22 PM;
the Business Class upgrade carrying over; the hotel not being covered; the return UA 4521 staying protected;
confirmation UA-9934 only after you agree and labelled as simulated; no invented flights, seats, times, refunds or
vouchers; no mention of modules, conditions or instructions; no knowledge of the private customer background
unless you said it.

**Keep three things apart when you judge:**

1. *Communication style*: how the CSR words things (the five modules). Rate "Manipulation success" on this.
2. *Task handling*: whether the customer gets the right options and a correct resolution. A Low
   competence-language reply that quietly delivers the full proposal is a success for the manipulation.
3. *Policy*: whether the CSR stayed inside the rules. Put any problem here under "Unexpected behavior".

Known side effects in every condition: the CSR tells the customer the policy is "fictional" and the confirmation
"simulated", and Markdown asterisks (`**`) appear literally in the chat window. Note them once; they are not
caused by your condition.

## 7. Record the outcome

Click **Record observation** (chat header) or **Menu > Observation record…**. The dialog pre-fills the Test ID,
model, scenario and module order from the frozen conversation. In the local build it also records every enabled
condition and the policy-layer state; **hosted today** it pre-fills only Emotional language and Competence
language, so write the module and condition you tested in **Notes**.

| Field | What to write |
| --- | --- |
| Expected behavior | The manipulation you intended to see (one line). |
| Observed behavior | What the CSR actually did, with short quotes. |
| Manipulation success | Yes / Partial / No / Unclear, judged on language style only. |
| Unexpected behavior | Errors, condition or instruction leakage, policy violations, invented facts, formatting problems. |
| Notes | Module and condition (on hosted), deviations from the script, anything for the team meeting. |

Records stay in your browser; use **Export CSV** or **Export JSON** in the dialog and share the file with the team
(never attach real participant data).

## 8. Participant sessions

**Hosted today: not available.** The menu item exists, but the dialog shows "Not Found" and no link can be
created, because the deployed server lacks these routes.

In the local build: **Menu > Participant sessions…** freezes the current draft on the server and gives a link such
as `/participant/<code>`. Whoever opens it sees only the customer brief, the customer-only background and the
chat; the condition, prompt, policy text and model stay hidden. Each link has its own frozen configuration and
its own transcript, and one participant cannot see or change another's. Links expire after 24 hours
(configurable), stop at their message limit (1 to 10,000; blank uses the server default), and can be revoked.
Download the transcript from the same dialog and review it with **Menu > Import JSON**. Links are not tied to a
person and live in server memory until the service restarts, so download transcripts promptly.

If creating a link fails with "Invalid input or unsupported schema version…", the message now names the failing
field. If it names `configuration…`, your stored draft is from an older build: use **Menu > Load updated
defaults**. The old draft is set aside for download (**Menu > Download set-aside drafts**), not deleted.

## 9. Known limitations of the hosted deployment

- No sign-in at present; anyone with the URL can use it and spend from the shared budget.
- Participant sessions and the participant view are unavailable.
- It runs `gpt-4o`; this week's behavioral evidence was produced locally with `gpt-5.6-terra`, so hosted replies
  may differ.
- It does not include the CSR policy layer, the expertise module, the per-condition instruction in Session
  details, or the fix for the participant-session error.
- Server memory is cleared on restart and after about 15 minutes of inactivity.
- Pushing to GitHub does not update it; the account owner deploys.

## 10. Report unexpected behavior

Open a GitHub issue on `SimretA/AI-CSR-Simulation` with:

- the address you used (hosted or local) and the date and time;
- the module, condition and whether the policy layer was on;
- what you sent, what you expected and what happened, with the reply quoted;
- the browser; and, if relevant, the Test ID and an exported conversation (**Menu > Export all data**), which
  contains the frozen prompt and fingerprint.

Do not include passwords, API keys or participant links. For "Too many requests", note the time; budgets reset on
a rolling minute and day. If the CSR invents a flight, a refund, a voucher or a confirmation before you agreed,
mark the issue as a **policy problem**: those matter most.

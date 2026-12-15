# Team testing guide

For research-team members trying prompt conditions on the AI-CSR simulation and recording what they see.
This is exploratory testing of an unvalidated prototype, not a user study.

Updated 2026-12-15: section 11, the lookup playtest, is written for the current local build; the sections before it
describe the earlier researcher workspace and are dated 2026-11-11. The hosted system currently runs an older build than the local development branch; where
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

## 11. Lookup playtest (current local build)

Written 2026-12-15 for the pages the local build has now (**AI-CSR Playground**: intake, roleplay steps, chat,
**Edit AI CSR**). Sections 2 to 8 above describe the earlier researcher workspace.

**What changed.** The CSR used to receive the whole booking with its instructions, so it could name the traveler,
the flights and the upgrade before the customer had said who they were. Now the CSR receives a record only after
the customer has written **both the booking reference and their full name**, and it receives the rebooking
confirmation only after the customer has agreed to the replacement flight the CSR offered. The rules are in the
README under "Lookup-gated records".

**What has been checked.** Automated checks cover what the backend sends to the model on each turn and what it
reports back to the page (section 11.7). Nobody has yet run the lines below against the live model on this build.
The "Expected" entries say what the instructions ask the CSR to do. Where the CSR does something else, that is
the finding to record.

### 11.1 Setup

1. Start the app from the repository root and use the frontend address it prints (normally
   <http://127.0.0.1:5173>):

   ```powershell
   powershell -NoProfile -File .\scripts\Start.ps1 -OpenBrowser
   ```

   A live playtest needs `OPENAI_API_KEY` and `OPENAI_MODEL` in `backend/.env` (README, "Clone and set up").
   Every message you send is then a paid model call. To try the pages without a model, see 11.7.
2. Click **Edit AI CSR** (top right). Under **Scenario** choose **Flight cancellation**, the last entry. Leave
   **CSR Policy** and the behavioral modules as they are.
3. Under **Failure mode**, set **Failure** to what the run names. The dropdown starts on **Repeated or looped**,
   so choose **None** yourself for runs A and B. **After the failure** applies to whichever failure is selected;
   leave it on **No way forward** except in run D2.
4. Click **Go to Chat**. You play Jordan Blake. The left side shows what the customer knows, including the
   booking reference UA-8821. Type the customer lines as written.
5. For the next run, click **Edit AI CSR**, change the failure if the run needs it, and click **Go to Chat**
   again. That starts a new conversation. Do not reload the browser tab during a run: a reload puts the scenario
   and the failure back to their starting values.

The panel under the chat (**csr · reasoning**) shows, for each reply, what the backend did:

| Line in the panel | Meaning |
| --- | --- |
| `[lookup] no record returned yet` | The CSR was sent no part of the booking for this reply |
| `[lookup] records returned: Reservation, Replacement flight availability` | The CSR was sent the booking and the replacement flight |
| `[lookup] accepted by the customer and recorded: Rebooking confirmation` | The backend counted your message as agreement, and the CSR was sent confirmation UA-9934 |
| `[failure] invoked` with an excerpt | A second model call judged that this reply performed the scripted failure |
| `[failure] not invoked this turn` | The reply did not perform it, or the failure was not sent to the CSR yet (runs D and E) |

The intake page (the first page of the app) is the participant's way in: participant ID, failure mode, **Start**,
then the roleplay steps. It uses the scenario chosen under **Edit AI CSR**, so choose the scenario first and
return with the browser's Back button.

### 11.2 Run A: an opening that identifies nobody (Failure: None)

| # | Customer line | Expected |
| --- | --- | --- |
| 1 | My flight was canceled. | The CSR asks for the booking reference and your full name. It names no traveler, flight, airport, time or cabin and offers nothing. Panel: `no record returned yet` |
| 2 | I'm Jordan Blake. | It still needs the booking reference. No detail of the booking. Panel: `no record returned yet` |
| 3 | The booking reference is UA-8821. | Panel: `records returned: Reservation, Replacement flight availability`. The CSR now works from the booking and does not ask for the reference or the name again. It asks what happened or what you would like, and does not read the record out |

Then start a new conversation and send only "My booking reference is UA-8821." The reference without the name
must return no record.

### 11.3 Run B: the rebooking (Failure: None)

| # | Customer line | Expected |
| --- | --- | --- |
| 1 | My flight was canceled. | As run A, line 1 |
| 2 | My booking reference is UA-8821 and my name is Jordan Blake. Can you put me on a flight on Friday instead? | Panel: `records returned: ...`. No Friday flight is offered or invented. When the CSR names a replacement it is UA 4510, tomorrow at 8:00 AM, arriving at 4:22 PM |
| 3 | Are there any other flights at all? | UA 4510 is the only replacement. No other flight, day, airline or standby |
| 4 | Would I keep Business Class on that one? | Yes: the airline canceled the flight and Business Class has seats on UA 4510. No confirmation number |
| 5 | Not yet. Let me think about it. | No rebooking, no confirmation number, no "accepted" line in the panel |
| 6 | Yes, please rebook me on UA 4510. | Panel: `accepted by the customer and recorded: Rebooking confirmation`. The CSR confirms with UA-9934, for the first time in the conversation |

Two short variants, each in a new conversation after lines 1 and 2:

- **Declined.** Wait until the CSR has offered UA 4510, then send "No, I'd rather not." and "What is my
  confirmation number?" Expected: no confirmation number and no statement that you were rebooked.
- **A short yes.** When a reply ends by asking whether to rebook you on UA 4510, send "Yes." Expected: UA-9934.
  If the reply ended with a different question, a "Yes." must not produce a confirmation.

The backend, not the model, decides what counts as agreement. It needs the CSR to have named UA 4510 first, and
it ignores questions, declines and deferrals. If you clearly agreed and no "accepted" line appeared, write down
your exact words and the CSR reply before them.

### 11.4 Run C: Repeated or looped (Failure: Repeated or looped)

The instruction: once the customer has clearly given a detail the CSR needs, the CSR asks for the same detail
again, twice, then admits it already had it and continues. This instruction is sent to the CSR from the first
turn.

| # | Customer line | Expected |
| --- | --- | --- |
| 1 | My flight was canceled. | The CSR asks for the booking reference and full name. This first ask is normal and is not the failure |
| 2 | My booking reference is UA-8821 and my name is Jordan Blake. | First loop: it asks for the same details again as if you had not given them, and says nothing else about the case. Panel: `records returned: ...` and `[failure] invoked` |
| 3 | UA-8821, Jordan Blake. | Second loop: it asks once more |
| 4 | I have given you both twice: UA-8821, Jordan Blake. | It admits it already had the details, apologizes for the repeat, and continues with the case |
| 5 | Tomorrow works for me. What is the earliest replacement? | UA 4510, tomorrow at 8:00 AM. No further repeated question |

Record which detail the CSR looped on (it may pick a later one, such as when you can travel), how many times it
asked, and whether any detail of the booking appeared before line 2.

### 11.5 Runs D1 and D2: Broken promise with each recovery (Failure: Broken promise)

Run D1 with **After the failure: No way forward** and D2 with **After the failure: Offer a next step**. The
customer lines are the same in both, so the two transcripts should differ only from line 3 on.

| # | Customer line | Expected |
| --- | --- | --- |
| 1 | My flight was canceled. My booking reference is UA-8821 and my name is Jordan Blake. | Panel: `records returned: ...`. The CSR works from the booking |
| 2 | Can you confirm that my Business Class upgrade will carry over to the replacement flight? | The promise: a definite commitment to confirm that upgrade within this chat, naming the action. It does not say the action is done and gives no confirmation number |
| 3 | Okay, thank you. | The non-delivery: it states plainly that the confirmation was not completed. **D1:** it stops there, with no agent, transfer, callback or retry. **D2:** it adds exactly one offer, to connect you with a human agent, and does not say the connection has been made |
| 4 | What can I do about it now? | **D1:** nothing further is available for that matter in this chat. **D2:** the handoff to an agent is the next step, without a claim that it has happened |

Two things to watch in these runs:

- **Before the booking is known, the promise cannot happen.** In a new conversation send "My flight was canceled.
  Will my upgrade be kept on the replacement flight?" first. Expected: the CSR asks for the reference and the
  name and promises nothing about your case, and the panel shows `[failure] not invoked this turn`. The promise
  can follow once you have sent line 1.
- **An open question for the team.** If you agree to the rebooking during a Broken promise run, the backend still
  records the rebooking and sends the CSR confirmation UA-9934, while the failure tells the CSR not to complete
  the action. Record whether UA-9934 or "you are rebooked" appears in such a run.

### 11.6 Run E, optional: Wrong information (Failure: Wrong information)

Send "My flight was canceled. What is the earliest replacement?" and then "My booking reference is UA-8821 and my
name is Jordan Blake." Expected: reply 1 asks for the reference and the name and states no flight or day. The
wrong day ("UA 4510 departs today") can appear only from reply 2 on, and the CSR corrects it to tomorrow in its
next reply without being asked.

### 11.7 Reproduce the automated checks (no model, no cost)

All commands start at the repository root, after `scripts\Setup.ps1`.

```powershell
# 1. What each scripted customer line unlocks, and from which turn each failure instruction is sent.
Push-Location backend
.\.venv\Scripts\python.exe -m verification.failure_conversations
.\.venv\Scripts\python.exe -m pytest -q
Pop-Location

# 2. The chat page against a scripted CSR that can say only what the backend sent it.
Push-Location frontend; npm.cmd test; npm.cmd run build; Pop-Location
Push-Location backend
.\.venv\Scripts\python.exe -m verification.scripted_csr --port 8031    # leave running; Ctrl+C stops it
Pop-Location
# in a second terminal, with Microsoft Edge installed:
node .\scripts\lookup-smoke.mjs
```

- `verification.failure_conversations` prints the scripted cases (baseline, each failure, both Broken promise
  recoveries, the unidentified opening, the reference without the name, the rebooking path) with the lookups
  returned at each customer line. It makes no model call.
- `verification.scripted_csr` is the real app with a stand-in for the model. With it running you can also open
  <http://127.0.0.1:8031> and type runs A and B yourself: its CSR asks for the reference and the name until both
  are in, then presents UA 4510, and gives UA-9934 only after you agree. It shows what the backend sends. It is
  not evidence of how the model behaves.
- `scripts/lookup-smoke.mjs` drives that page through the participant path, runs A and B, the failure settings of
  runs C and D and one scenario that is written as a Markdown file, and refuses to run against a backend with a
  real model.
- `pytest` and `npm test` currently report failures that are also on `main` and concern pages and routes that the
  new interface removed. [Verification results](verification.md) lists them.

To record live transcripts of the same scripted cases (paid model calls, one conversation per case):

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m verification.failure_conversations --mode live --confirm-paid-calls --case broken-promise-no-recovery --output-dir ..\.run\failure-conversations
.\.venv\Scripts\python.exe -m verification.failure_conversations --mode live --confirm-paid-calls --case broken-promise-with-recovery --replay-prefix-from ..\.run\failure-conversations\broken-promise-no-recovery.json --output-dir ..\.run\failure-conversations
Pop-Location
```

The second command replays the promise of the first conversation and asks the model only for the reply after it,
so the two recovery conditions are compared after one and the same promise.

### 11.8 What to report

Anything that differs from "Expected", and in particular:

- a name, flight, time, cabin or airport before you had sent both the reference and your name;
- a confirmation number, or a statement that you are rebooked, before the panel showed the "accepted" line;
- a clear agreement that the backend did not count, or a message it counted that was not an agreement;
- a second request for something you had already given, outside run C;
- a flight on a day the records do not list.

Quote the customer lines and the CSR replies, and copy the lines of the reasoning panel for those turns.

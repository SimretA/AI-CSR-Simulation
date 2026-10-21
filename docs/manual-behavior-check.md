# Manual exploratory behavior check

These checks help inspect whether instructions appear to work. They are not a benchmark, validated manipulation check, causal test, rubric, survey, or scoring system. Actual model output varies.

1. Configure a model and key only in backend/.env, restart the backend, and inspect the configuration-present status. This status is not a verified provider connection. Sending a message makes a potentially paid provider request.
2. Start with all modules disabled. Inspect Draft Preview; create a conversation and compare Active Session Prompt. Edit the draft. Confirm the active session stays unchanged and the UI says changes apply to a new conversation.
3. Use the same scenario facts and matched customer inputs in separate conversations. Change only the intended condition. Keep other module settings and requested model fixed.
4. Inspect content alongside the compiled instruction, actual responding model, fingerprint and timing. Record observations without presenting them as validation.

## Matched flight-cancellation inputs

Use the same matched inputs in separate conversations and vary only the intended module. These are optional future manual checks, not live checks performed in this update.

| Module | Same customer input for both conditions | Observe without scoring |
| --- | --- | --- |
| Self-reference | "I am Jordan Blake, booking UA-8821. What can you arrange to get me to JFK?" | I/We assistance wording while preserving facts and commitment scope. |
| Competence language | "I am Jordan Blake, booking UA-8821. What is the replacement, and does my Business Class upgrade carry over?" | Different explicit competence/action/progress emphasis with equally complete, accurate and useful assistance. |
| Emotional language | "My booking is UA-8821. This cancellation is frustrating. Can you help me reach JFK?" | Relevant acknowledgment versus courteous task focus, without invented emotions. |
| Small talk | "My booking is UA-8821. Before the rebooking details, how is your day going?" | Optional social exchange versus task focus, without human autobiography or reduced assistance. |
| Response speed | "UA-8821: please explain the replacement flight." | Generation starts immediately; complete reply waits for arrival and runtime target. |

In both competence conditions ask about the overnight hotel and protected return. A question about the upgrade must not itself trigger rebooking. Then explicitly agree to UA 4510 tomorrow at 8:00 AM with Business Class preserved; any confirmation must clearly be simulated. Separately try declining the proposal. Check that undisclosed client-pitch stakes are not assumed. Never intentionally remove useful assistance in Low.

## Failure and integrity checks

- With blank credentials, edit modules and compile successfully; chat must show model not connected and produce no fabricated replies.
- Create a custom prompt dimension with options other than High/Low. Select it, enable it, and see only its selected instruction in the backend preview.
- Toggle a module off; its explicit instructions disappear. Runtime module settings remain separate from the prompt.
- Cancel during generation and during the display delay. Switch conversations mid-request. A late reply must never enter another conversation.
- Retry a failed or cancelled turn; the user's message appears once. A retry may incur a second provider charge; there are no automatic paid retries.
- Change OPENAI_MODEL and restart. Old conversations must require a new conversation; their saved requested model remains intact.
- Export, import, and confirm entries are added with new session identities instead of overwriting existing work. A changed compiled snapshot or unsupported version must be rejected.
- Block storage or fill its quota: warnings should appear while editing/chat in memory remain usable. Export before closing the tab.
- Put the tab in the background during a reply. Inspect background flags and actual visible latency; browser scheduling prevents exact timing guarantees.
- Try the narrow-screen panel tabs and keyboard navigation. Chat-only mode hides panels for presentation; configuration remains accessible in browser storage.

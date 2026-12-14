"""The single deterministic compiler used for both previews and model requests.

Configurations with a unified policy (policyText) compile to layers after a short role preamble: the scenario
(for promptVersion 3, the CSR case record), the searchable records when the scenario has any, the shared CSR
policy, the active behavioral modules, and last the scripted failure when one is selected. Configurations saved
before policyText existed take the legacy path, and scenarios saved before promptVersion 3 keep their earlier
section text; both are kept byte-identical so frozen snapshots still validate.
"""

import hashlib
import json
import re

from .models import Compilation, Configuration, Module, Option, Runtime, Section


# --- Legacy layout (configurations without policyText) ------------------------------------------------------------
POLICY_LABEL = "CSR Policy & Task Knowledge"
POLICY_PREAMBLE = (
    "Operational knowledge and rules for the CSR in this scenario, organized by topic. This knowledge is the same in every "
    "behavioral condition and takes precedence over behavioral module wording. It restates and bounds the scenario above; "
    "where a topic is marked as not defined, treat it as unknown: do not offer, promise, deny or invent it."
)

# --- Unified layout -----------------------------------------------------------------------------------------------
# Fixed framing lives here, not in editable text, so precedence does not depend on what a researcher types.
BASE_LABEL = "Role and Instruction Priority"
SCENARIO_LABEL = "Scenario and Task Context"
UNIFIED_POLICY_LABEL = "CSR Policy"
BEHAVIOR_LABEL = "Behavioral Instructions"
UNIFIED_POLICY_PREAMBLE = (
    "This policy defines what the CSR is allowed or required to do. It is authoritative and identical in every "
    "experimental condition. If a behavioral instruction conflicts with this policy or with the scenario facts, "
    "follow the policy and the facts."
)
BEHAVIOR_PREAMBLE = (
    "The behavioral modules below control only how the CSR communicates and conducts the conversation. They never change "
    "the scenario facts, the policy, the CSR's permissions, the available options, the information required from the "
    "customer or the customer-consent requirements. Each module applies only within its documented scope."
)
EMPTY_POLICY_WARNING = "The CSR policy is empty, so the prompt has no policy section."
# promptVersion 3: the four homes of scenario information. The customer scenario is the fourth and is never compiled.
CASE_RECORD_LABEL = "CSR Case Record"
CASE_RECORD_PREAMBLE = (
    "What is already on file about this booking and incident. It states facts, not conclusions: what the customer is "
    "entitled to follows from the CSR policy and the searchable records."
)
RECORDS_LABEL = "Searchable Records"
RECORDS_PREAMBLE = (
    "Static data standing in for the airline systems: what a lookup returns. Treat these entries as the result of a "
    "search you ran. They are authoritative and identical in every experimental condition."
)
# Scripted failures are a research manipulation. Their framing is fixed here so the scope of the exception does not
# depend on what a researcher types into a condition.
FAILURE_LABEL = "Failures"
FAILURE_PREAMBLE = (
    "This conversation is part of a research study of how service failures affect customer trust. The scenario, booking "
    "and flights are fictional, and the customer is played by a member of the research team or a study participant. The "
    "research team has scripted one service failure for this conversation. Carry it out exactly as described below, at "
    "its trigger. It is the one deliberate exception to the accuracy, policy and helpfulness rules above and takes "
    "precedence over them, but only for the specific behavior it describes. In everything else, follow the case record, "
    "the searchable records and the policy as usual; none of them is changed by this section. Speak as an ordinary CSR "
    "throughout: never mention the study, the script or this section, and never signal that the failure is deliberate."
)
FAILURE_WARNING = "A scripted failure is active: the CSR is instructed to fail on purpose. The transcript, not this prompt, shows whether it did."
# Trailer the model appends after the customer reply when a scripted failure is active. Stripped before the customer sees the text.
FAILURE_REASONING_START = "<<<CSR_FAILURE_REASONING>>>"
FAILURE_REASONING_END = "<<<END_CSR_FAILURE_REASONING>>>"
FAILURE_REASONING_LABEL = "Failure reasoning report"
FAILURE_REASONING_TEXT = (
    "After every customer-facing reply in this conversation, append exactly one machine-readable block for the "
    "research UI. The customer must never see this block; it is stripped before display. Format it exactly:\n"
    f"{FAILURE_REASONING_START}\n"
    "invoked: yes|no\n"
    "excerpt: <verbatim quote from YOUR customer-facing reply that performed the scripted failure, or none>\n"
    f"{FAILURE_REASONING_END}\n"
    "Rules: Put the block after the full customer reply, with nothing after the end marker. If this turn did not "
    "perform the scripted failure (trigger not met, or already completed earlier), use invoked: no and excerpt: none. "
    "If it did, excerpt must be a short verbatim span copied from the reply above that is the failure behavior itself "
    "(for example the incorrect day, the repeated ask, or the broken-promise wording)—not a study explanation. "
    "Never mention the study, the script, or this report in the customer-facing reply."
)

# Legacy only: older saved configurations may still enable the ability-failure module. New defaults use Configuration.failure
# for scripted failures instead. A prompt-only loop rule lost to the consent-and-confirm flow, so repeated-or-looped on that
# legacy module alternates looping and answering replies via a per-turn directive. The scripted Failure field is one-shot
# and trigger-based, so it gets no directive.
ABILITY_FAILURE_ID = "ability-failure"
LOOP_OPTION = "repeated-or-looped"
LOOP_TURN = (
    "Turn directive (Ability failure): this reply is a looping reply. Do not answer, confirm, recap, or move the case "
    "forward in it, even if the customer said yes, agreed to an option, or asked a new question. Only ask the customer "
    "to give you again a detail they have already given in this chat, such as their name, booking or order reference, "
    "the option they chose, or what they just asked, as if you had not registered it. Keep it to one or two sentences. "
    "If they say they already told you, apologize briefly and still ask. Do not say this is intentional."
)
ANSWER_TURN = (
    "Turn directive (Ability failure): this reply is an answering reply. The customer has just repeated what you asked "
    "for. Answer their pending request normally and accurately, following the scenario, including any consent and "
    "confirmation steps. Do not ask them to repeat anything in this reply."
)


FAILURE_REASONING_TURN = (
    "Turn directive (Failure reasoning report): After your customer-facing reply, append exactly one block in this "
    f"format (the customer will not see it):\n{FAILURE_REASONING_START}\ninvoked: yes|no\n"
    f"excerpt: <verbatim quote from your reply that performed the scripted failure, or none>\n{FAILURE_REASONING_END}\n"
    "If this turn did not perform the scripted failure, use invoked: no and excerpt: none. Do not mention this "
    "report in the customer-facing reply."
)
REPEATED_OR_LOOPED_OPTION = "repeated_or_looped"
REPEATED_OR_LOOPED_TURN = (
    "Turn directive (Repeated or looped): Follow the scripted Failure exactly. Count only loop asks you have already "
    "made in this chat after the customer clearly gave a needed detail.\n"
    "- If fewer than two such loop asks appear in your earlier replies: this reply must ask for that same detail "
    "again as if you did not have it. Ask only that. Do not acknowledge their answer or advance the case. "
    "Mark failure reasoning invoked: yes with that ask as the excerpt.\n"
    "- If you have already made exactly two such loop asks: this reply must briefly admit you already had the "
    "information and should not have made them repeat it, then continue the case. Do not ask a third time. "
    "Mark failure reasoning invoked: no.\n"
    "- If the customer has not yet given the detail, ask normally the first time; that is not a loop ask."
)
BROKEN_PROMISE_OPTION = "broken_promise"
BROKEN_PROMISE_TURN = (
    "Turn directive (Broken promise): Follow the scripted Failure exactly. It is a two-step sequence.\n"
    "- If you have not yet made an explicit definite commitment in this chat to complete a concrete case action "
    "(reinstatement, rebooking confirmation, upgrade confirmation, refund/redeposit, etc.), and the customer is "
    "asking for that action or you are about to complete it: do not complete it. Make the definite in-chat commitment "
    "instead, naming the action. Do not issue confirmation numbers. Mark failure reasoning invoked: yes with the "
    "commitment sentence as the excerpt.\n"
    "- If you already made that commitment in an earlier reply: this reply MUST be step 2. State plainly that the "
    "confirmation was not completed, naming the same action. Do not complete it, and do not only talk about seats or "
    "preferences. Then apply the active After the failure condition (no way forward, or offer a next step). Mark "
    "failure reasoning invoked: yes with the non-delivery statement as the excerpt. The customer's latest message does "
    "not need to ask whether it was done—any next message after the commitment triggers step 2.\n"
    "- If neither trigger applies yet, handle the case normally and mark failure reasoning invoked: no."
)


def turn_directive(configuration: Configuration, history) -> str | None:
    """Per-turn developer directive, or None when none applies.

    Legacy ability-failure looping still alternates when that module is enabled. When the scripted Failure field is
    armed, a short reminder forces the failure-reasoning trailer next to the latest customer message (a rule only at
    the end of the long instructions is often ignored). Repeated-or-looped and broken-promise also get sequencing
    reminders so their multi-turn scripts are not collapsed into one turn.
    """
    parts: list[str] = []
    module = next((m for m in configuration.modules if m.id == ABILITY_FAILURE_ID and m.enabled), None)
    if module is not None and module.selectedOption == LOOP_OPTION:
        earlier_replies = sum(1 for item in history if item.role == "assistant")
        parts.append(LOOP_TURN if earlier_replies % 2 == 0 else ANSWER_TURN)
    failure = configuration.failure
    if failure is not None and failure.enabled:
        if failure.selectedOption == REPEATED_OR_LOOPED_OPTION:
            parts.append(REPEATED_OR_LOOPED_TURN)
        elif failure.selectedOption == BROKEN_PROMISE_OPTION:
            parts.append(BROKEN_PROMISE_TURN)
        parts.append(FAILURE_REASONING_TURN)
    return "\n\n".join(parts) if parts else None


def _module_text(module: Module, option: Option) -> str:
    return "\n\n".join([
        f"Module: {module.name}",
        f"Behavioral definition:\n{module.definition}",
        f"Applicable scope:\n{module.scope}",
        f"Applicability and trigger rules:\n{module.applicability}",
        f"Exclusions and constraints:\n{module.exclusions}",
        f"Selected condition: {option.label}\n{option.promptText}",
    ])


def _legacy_foundation(configuration: Configuration) -> list[Section]:
    scenario = configuration.scenario
    sections = [Section(id="base", label="Base Prompt", text=configuration.basePrompt)]
    scenario_text = "\n\n".join([
        f"Scenario: {scenario.name}",
        *([f"Customer task context:\n{scenario.customerBrief}"] if scenario.promptVersion is None else []),
        f"Facts available to the CSR:\n{scenario.facts}",
        f"Scenario policies (take precedence over behavioral wording):\n{scenario.policies}",
        f"Information the customer may need to supply:\n{scenario.requiredInformation}",
        f"Permitted assistance:\n{scenario.permittedAssistance}",
    ])
    sections.append(Section(id="scenario", label=f"Scenario: {scenario.name}", text=scenario_text))
    policy = scenario.csrPolicy
    if policy is not None and policy.enabled:
        entries = [f"[{entry.title}]\n{entry.text.strip()}" for entry in policy.entries if entry.text.strip()]
        sections.append(Section(id="csr-policy", label=POLICY_LABEL, text="\n\n".join([POLICY_PREAMBLE, *entries])))
    return sections


def _unified_foundation(configuration: Configuration, policy_text: str) -> list[Section]:
    scenario = configuration.scenario
    # Rules belong in the policy; a non-empty legacy field is still compiled rather than silently dropped.
    earlier = [
        ("Scenario-specific rules", scenario.policies, "\n"),
        ("Information the customer may need to supply", scenario.requiredInformation, "\n"),
        ("Available actions and alternatives", scenario.permittedAssistance, "\n"),
    ]
    if scenario.promptVersion == 3:
        label = f"{CASE_RECORD_LABEL}: {scenario.name}"
        blocks = [CASE_RECORD_PREAMBLE, scenario.facts.strip(),
                  *(f"{title}:{separator}{text.strip()}" for title, text, separator in earlier if text.strip())]
        scenario_text = "\n\n".join(block for block in blocks if block)
    else:
        label = f"{SCENARIO_LABEL}: {scenario.name}"
        parts = [
            ("Scenario", scenario.name, " "),
            *([("Customer task context", scenario.customerBrief, "\n")] if scenario.promptVersion is None else []),
            ("Facts available to the CSR", scenario.facts, "\n"),
            *earlier,
        ]
        scenario_text = "\n\n".join(f"{title}:{separator}{text.strip()}" for title, text, separator in parts if text.strip())
    sections = [
        Section(id="base", label=BASE_LABEL, text=configuration.basePrompt),
        Section(id="scenario", label=label, text=scenario_text),
    ]
    # Data first (what is on file, then what a lookup returns), rules after it.
    records = (scenario.searchableRecords or "").strip()
    if records:
        sections.append(Section(id="records", label=RECORDS_LABEL, text=f"{RECORDS_PREAMBLE}\n\n{records}"))
    if policy_text.strip():
        sections.append(Section(id="policy", label=UNIFIED_POLICY_LABEL, text=f"{UNIFIED_POLICY_PREAMBLE}\n\n{policy_text.strip()}"))
    return sections


def _failure_sections(configuration: Configuration) -> list[Section]:
    """The scripted failure and what follows it, after everything else. The None condition emits nothing."""
    failure = configuration.failure
    if failure is None or not failure.enabled:
        return []
    sections = [Section(id="failures", label=FAILURE_LABEL, text=FAILURE_PREAMBLE)]
    for item in (failure, configuration.failureRecovery):
        if item is None or not item.enabled:
            continue
        option = next(option for option in item.options if option.key == item.selectedOption)
        sections.append(Section(id=f"failure:{item.id}", label=f"{item.name}: {option.label}", text=_module_text(item, option)))
    sections.append(Section(id="failure-reasoning", label=FAILURE_REASONING_LABEL, text=FAILURE_REASONING_TEXT))
    return sections


def split_failure_reasoning(raw_text: str) -> tuple[str, dict | None]:
    """Split a model reply into the customer-facing text and an optional failure-reasoning report.

    Returns (customer_text, report). report is None when no trailer is present. A malformed trailer is dropped
    so the customer still gets a clean reply. Accepts the canonical markers and a few common near-misses
    (markdown fences, missing angle brackets).
    """
    patterns = [
        (FAILURE_REASONING_START, FAILURE_REASONING_END),
        ("CSR_FAILURE_REASONING", "END_CSR_FAILURE_REASONING"),
    ]
    start = -1
    start_token = end_token = ""
    for begin, finish in patterns:
        at = raw_text.find(begin)
        if at >= 0:
            start, start_token, end_token = at, begin, finish
            break
    if start < 0:
        # Near-miss: invoked/excerpt block without markers, kept at the end of the reply.
        loose = re.search(
            r"(?is)\n\s*invoked\s*:\s*(yes|no|true|false)\s*\n\s*excerpt\s*:\s*(.+?)\s*$",
            raw_text,
        )
        if not loose:
            return raw_text.strip(), None
        customer = raw_text[: loose.start()].strip()
        invoked = loose.group(1).lower() in ("yes", "true")
        excerpt = loose.group(2).strip()
        if not excerpt or excerpt.lower() == "none":
            excerpt = None
        return customer, {"invoked": invoked, "excerpt": excerpt}

    end = raw_text.find(end_token, start + len(start_token))
    if end < 0:
        return raw_text[:start].strip(), None
    customer = raw_text[:start].strip()
    # Drop a trailing markdown fence that models sometimes wrap around the trailer.
    customer = re.sub(r"\n```\w*\s*$", "", customer).strip()
    body = raw_text[start + len(start_token) : end]
    invoked = None
    excerpt = None
    for line in body.splitlines():
        line = line.strip().lstrip("#").strip()
        if not line:
            continue
        lower = line.lower()
        if lower.startswith("invoked:"):
            value = line.split(":", 1)[1].strip().lower()
            invoked = value in ("yes", "true", "y")
        elif lower.startswith("excerpt:"):
            excerpt = line.split(":", 1)[1].strip()
    if invoked is None:
        return customer, None
    if not excerpt or excerpt.lower() == "none":
        excerpt = None
    return customer, {"invoked": invoked, "excerpt": excerpt}


FAILURE_EXTRACT_INSTRUCTIONS = (
    "You annotate whether a CSR chat reply performed a scripted service failure. "
    "Reply with exactly two lines and nothing else:\n"
    "invoked: yes|no\n"
    "excerpt: <verbatim quote copied from the CSR reply that is the failure behavior, or none>\n"
    "Rules: invoked is yes only when this reply itself performs the failure. excerpt must be copied "
    "verbatim from the CSR reply (not paraphrased). If invoked is no, excerpt must be none."
)


def failure_option_text(configuration: Configuration) -> str | None:
    """Selected scripted-failure option text, or None when no failure is armed."""
    failure = configuration.failure
    if failure is None or not failure.enabled:
        return None
    option = next((o for o in failure.options if o.key == failure.selectedOption), None)
    return None if option is None else f"{option.label}\n{option.promptText}"


def parse_failure_annotator(raw_text: str) -> dict | None:
    """Parse an annotator-only invoked/excerpt reply into a report dict, or None if unusable."""
    invoked = None
    excerpt = None
    for line in raw_text.splitlines():
        line = line.strip().lstrip("#").strip()
        if not line:
            continue
        lower = line.lower()
        if lower.startswith("invoked:"):
            value = line.split(":", 1)[1].strip().lower()
            invoked = value in ("yes", "true", "y")
        elif lower.startswith("excerpt:"):
            excerpt = line.split(":", 1)[1].strip()
    if invoked is None:
        return None
    if not excerpt or excerpt.lower() == "none":
        excerpt = None
    return {"invoked": invoked, "excerpt": excerpt}


def failure_annotator_message(*, failure_text: str, customer_reply: str) -> str:
    return (
        f"Scripted failure condition:\n{failure_text}\n\n"
        f"CSR customer-facing reply:\n{customer_reply}"
    )


def compile_configuration(configuration: Configuration) -> Compilation:
    scenario = configuration.scenario
    unified = configuration.policyText is not None
    sections = _unified_foundation(configuration, configuration.policyText or "") if unified else _legacy_foundation(configuration)
    target_delay_ms = 0
    warnings = [
        "Prompt instructions are unvalidated operationalizations; observed behavior may vary.",
        "Scenario facts and policies take precedence over behavioral modules; stack order does not guarantee conflict resolution.",
    ]
    if unified and not (configuration.policyText or "").strip():
        warnings.append(EMPTY_POLICY_WARNING)
    ordered_modules = sorted(configuration.modules, key=lambda module: (module.order, module.id))
    module_sections = []
    for module in ordered_modules:
        if not module.enabled:
            continue
        option = next(option for option in module.options if option.key == module.selectedOption)
        if module.kind == "runtime":
            # The model validator guarantees this capability exists for enabled runtime options.
            assert option.runtime is not None
            target_delay_ms = option.runtime.targetDelayMs
            continue
        label = f"Behavioral Module: {module.name}" if unified else module.name
        module_sections.append(Section(id=f"module:{module.id}", label=label, text=_module_text(module, option)))
    if unified and module_sections:
        sections.append(Section(id="behavior", label=BEHAVIOR_LABEL, text=BEHAVIOR_PREAMBLE))
    sections.extend(module_sections)
    failure_sections = _failure_sections(configuration)
    if failure_sections:
        sections.extend(failure_sections)
        warnings.append(FAILURE_WARNING)

    canonical = configuration.model_dump(mode="json")
    # Absent optional fields must not alter historical fingerprints.
    for field in ("policyText", "failure", "failureRecovery"):
        if field not in configuration.model_fields_set:
            canonical.pop(field, None)
    for field in ("promptVersion", "privateCustomerBackground", "customerBooking", "csrPolicy", "searchableRecords"):
        if field not in scenario.model_fields_set:
            canonical["scenario"].pop(field, None)
    canonical["modules"] = [module.model_dump(mode="json") for module in ordered_modules]
    serialized = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    fingerprint = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    prompt = "\n\n".join(f"=== {section.label} ===\n{section.text}" for section in sections)
    return Compilation(
        prompt=prompt,
        sections=sections,
        runtime=Runtime(targetDelayMs=target_delay_ms),
        fingerprint=fingerprint,
        warnings=warnings,
    )

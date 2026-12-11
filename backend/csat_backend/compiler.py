"""The single deterministic compiler used for both previews and model requests.

Configurations with a unified policy (policyText) compile to layers after a short role preamble: the scenario
(for promptVersion 3, the CSR case record), the searchable records when the scenario has any, the shared CSR
policy, the active behavioral modules, and last the scripted failure when one is selected. Configurations saved
before policyText existed take the legacy path, and scenarios saved before promptVersion 3 keep their earlier
section text; both are kept byte-identical so frozen snapshots still validate.
"""

import hashlib
import json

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

# Per-turn directive for the older ability-failure behavioral module. A prompt-only loop rule lost to the consent-and-
# confirm flow, so its repeated-or-looped condition alternates looping and answering replies, decided from the number
# of earlier CSR replies and sent beside the customer's latest message. The scripted failure field
# (Configuration.failure) is one-shot and trigger-based, so it gets no directive.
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


def turn_directive(configuration: Configuration, history) -> str | None:
    """The per-turn directive for the ability-failure module's looping condition, or None when none applies."""
    module = next((m for m in configuration.modules if m.id == ABILITY_FAILURE_ID and m.enabled), None)
    if module is None or module.selectedOption != LOOP_OPTION:
        return None
    earlier_replies = sum(1 for item in history if item.role == "assistant")
    return LOOP_TURN if earlier_replies % 2 == 0 else ANSWER_TURN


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
    return sections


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
    for field in ("promptVersion", "privateCustomerBackground", "csrPolicy", "searchableRecords"):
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

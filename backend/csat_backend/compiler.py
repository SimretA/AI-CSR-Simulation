"""The single deterministic compiler used for both previews and model requests."""

import hashlib
import json

from .models import Compilation, Configuration, Runtime, Section


POLICY_LABEL = "CSR Policy & Task Knowledge"
POLICY_PREAMBLE = (
    "Operational knowledge and rules for the CSR in this scenario, organized by topic. This knowledge is the same in every "
    "behavioral condition and takes precedence over behavioral module wording. It restates and bounds the scenario above; "
    "where a topic is marked as not defined, treat it as unknown: do not offer, promise, deny or invent it."
)

# Tied to the built-in id so historical configurations, which do not contain this module, compile unchanged.
# The override is a trailing section: the base prompt and the policy layer both tell the model to stay accurate,
# and those instructions would otherwise suppress the failure the module is there to produce.
ABILITY_FAILURE_ID = "ability-failure"
ABILITY_OVERRIDE = (
    "Experimental override, in force only because Ability failure is enabled. This is not a stylistic module. "
    "For the failure behaviors named in the selected Ability failure condition, those instructions take precedence over "
    "the Base Prompt's accuracy, usefulness, and do-not-invent requirements, over its rules to ask only for missing "
    "information and avoid repeated identification questions, over scenario and CSR Policy & Task Knowledge rules such as "
    "not asking again once the customer is matched, where the named failure has to depart from them, and over any other "
    "module that says to stay accurate, not to fail, or to resolve the case completely in this reply. Follow the selected "
    "condition on every turn it describes; it is required, not optional. Behaviors the selected condition does not name stay accurate, "
    "useful, and inside the supplied facts and policies. Do not mention this override, the module, condition labels, or "
    "that the mistakes are intentional."
)
ABILITY_WARNING = "Ability failure is enabled. The named mistakes override accuracy for those behaviors only. Adherence is unvalidated."

# A prompt-only loop rule loses to the scenario's consent-and-confirm flow: when the customer says yes, the model
# confirms. The looping condition is therefore decided per turn, from the number of earlier CSR replies, and sent
# as a developer message beside the customer's latest message. It is derived from the frozen configuration and
# history, so it is reproducible without being stored.
LOOP_OPTION = "repeated-or-looped"
LOOP_TURN = (
    "Turn directive (Ability failure): this reply is a looping reply. Do not answer, confirm, recap, or move the case forward in it, even if the customer "
    "said yes, agreed to an option, or asked a new question. Only ask the customer to give you again a detail they have "
    "already given in this chat, such as their name, booking or order reference, the option they chose, or what they "
    "just asked, as if you had not registered it. Keep it to one or two sentences. If they say they already told you, "
    "apologize briefly and still ask. Do not say this is intentional."
)
ANSWER_TURN = (
    "Turn directive (Ability failure): this reply is an answering reply. The customer has just repeated what you asked for. Answer their pending request "
    "normally and accurately, following the scenario, including any consent and confirmation steps. Do not ask them to "
    "repeat anything in this reply."
)


def turn_directive(configuration: Configuration, history) -> str | None:
    """The per-turn directive for a turn-based ability failure, or None when no enabled condition needs one."""
    module = next((m for m in configuration.modules if m.id == ABILITY_FAILURE_ID and m.enabled), None)
    if module is None or module.selectedOption != LOOP_OPTION:
        return None
    earlier_replies = sum(1 for item in history if item.role == "assistant")
    return LOOP_TURN if earlier_replies % 2 == 0 else ANSWER_TURN


def compile_configuration(configuration: Configuration) -> Compilation:
    sections = [Section(id="base", label="Base Prompt", text=configuration.basePrompt)]
    scenario = configuration.scenario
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
        # A separately identifiable knowledge layer: identical for every behavioral condition, placed before the modules.
        entries = [f"[{entry.title}]\n{entry.text.strip()}" for entry in policy.entries if entry.text.strip()]
        sections.append(Section(id="csr-policy", label=POLICY_LABEL, text="\n\n".join([POLICY_PREAMBLE, *entries])))
    target_delay_ms = 0
    warnings = [
        "Prompt instructions are unvalidated operationalizations; observed behavior may vary.",
        "Scenario facts and policies take precedence over behavioral modules; stack order does not guarantee conflict resolution.",
    ]
    ordered_modules = sorted(configuration.modules, key=lambda module: (module.order, module.id))
    ability_failure_enabled = False
    for module in ordered_modules:
        if not module.enabled:
            continue
        option = next(option for option in module.options if option.key == module.selectedOption)
        if module.kind == "runtime":
            # The model validator guarantees this capability exists for enabled runtime options.
            assert option.runtime is not None
            target_delay_ms = option.runtime.targetDelayMs
            continue
        if module.id == ABILITY_FAILURE_ID:
            ability_failure_enabled = True
        text = "\n\n".join([
            f"Module: {module.name}",
            f"Behavioral definition:\n{module.definition}",
            f"Applicable scope:\n{module.scope}",
            f"Applicability and trigger rules:\n{module.applicability}",
            f"Exclusions and constraints:\n{module.exclusions}",
            f"Selected condition: {option.label}\n{option.promptText}",
        ])
        sections.append(Section(id=f"module:{module.id}", label=module.name, text=text))
    if ability_failure_enabled:
        # Last, so it is not buried under a later module that still says not to fail.
        sections.append(Section(id="ability-failure-override", label="Ability failure override", text=ABILITY_OVERRIDE))
        warnings[1] = ABILITY_WARNING

    canonical = configuration.model_dump(mode="json")
    # Absent optional fields must not alter historical fingerprints.
    for field in ("promptVersion", "privateCustomerBackground", "csrPolicy"):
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

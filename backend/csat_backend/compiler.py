"""The single deterministic compiler used for both previews and model requests.

Configurations with a unified policy (policyText) compile to three layers after a short role preamble:
scenario and task context, the shared CSR policy, then the active behavioral modules. Configurations saved
before policyText existed take the legacy path, which is kept byte-identical so frozen snapshots still validate.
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
    parts = [
        ("Scenario", scenario.name, " "),
        *([("Customer task context", scenario.customerBrief, "\n")] if scenario.promptVersion is None else []),
        ("Facts available to the CSR", scenario.facts, "\n"),
        # Rules belong in the policy; a non-empty legacy field is still compiled rather than silently dropped.
        ("Scenario-specific rules", scenario.policies, "\n"),
        ("Information the customer may need to supply", scenario.requiredInformation, "\n"),
        ("Available actions and alternatives", scenario.permittedAssistance, "\n"),
    ]
    scenario_text = "\n\n".join(f"{title}:{separator}{text.strip()}" for title, text, separator in parts if text.strip())
    sections = [
        Section(id="base", label=BASE_LABEL, text=configuration.basePrompt),
        Section(id="scenario", label=f"{SCENARIO_LABEL}: {scenario.name}", text=scenario_text),
    ]
    if policy_text.strip():
        sections.append(Section(id="policy", label=UNIFIED_POLICY_LABEL, text=f"{UNIFIED_POLICY_PREAMBLE}\n\n{policy_text.strip()}"))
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

    canonical = configuration.model_dump(mode="json")
    # Absent optional fields must not alter historical fingerprints.
    if "policyText" not in configuration.model_fields_set:
        canonical.pop("policyText", None)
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

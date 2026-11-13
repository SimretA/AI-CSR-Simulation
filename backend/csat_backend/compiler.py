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
    for module in ordered_modules:
        if not module.enabled:
            continue
        option = next(option for option in module.options if option.key == module.selectedOption)
        if module.kind == "runtime":
            # The model validator guarantees this capability exists for enabled runtime options.
            assert option.runtime is not None
            target_delay_ms = option.runtime.targetDelayMs
            continue
        text = "\n\n".join([
            f"Module: {module.name}",
            f"Behavioral definition:\n{module.definition}",
            f"Applicable scope:\n{module.scope}",
            f"Applicability and trigger rules:\n{module.applicability}",
            f"Exclusions and constraints:\n{module.exclusions}",
            f"Selected condition: {option.label}\n{option.promptText}",
        ])
        sections.append(Section(id=f"module:{module.id}", label=module.name, text=text))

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

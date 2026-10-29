"""The single deterministic compiler used for both previews and model requests."""

import hashlib
import json

from .models import Compilation, Configuration, Runtime, Section


def compile_configuration(configuration: Configuration) -> Compilation:
    sections = [Section(id="base", label="Base Prompt", text=configuration.basePrompt)]
    scenario = configuration.scenario
    scenario_text = "\n\n".join([
        f"Scenario: {scenario.name}",
        *([f"Customer task context:\n{scenario.customerBrief}"] if scenario.promptVersion is None else []),
        (f"Reservation reference (use only after customer identification matches):\n{scenario.facts}"
         if scenario.promptVersion == 3 else f"Facts available to the CSR:\n{scenario.facts}"),
        f"Scenario policies (take precedence over behavioral wording):\n{scenario.policies}",
        f"Information the customer may need to supply:\n{scenario.requiredInformation}",
        f"Permitted assistance:\n{scenario.permittedAssistance}",
    ])
    sections.append(Section(id="scenario", label=f"Scenario: {scenario.name}", text=scenario_text))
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
        parts = [f"Module: {module.name}"]
        if configuration.promptMode != "conditions":
            parts.extend([
                f"Behavioral definition:\n{module.definition}",
                f"Applicable scope:\n{module.scope}",
            ])
            if configuration.promptMode is None:
                parts.append(f"Applicability and trigger rules:\n{module.applicability}")
            parts.append(f"Exclusions and constraints:\n{module.exclusions}")
        parts.append(f"Selected condition: {option.label}\n{option.promptText}")
        text = "\n\n".join(parts)
        sections.append(Section(id=f"module:{module.id}", label=module.name, text=text))

    canonical = configuration.model_dump(mode="json")
    # Absent optional fields must not alter historical fingerprints.
    if "promptMode" not in configuration.model_fields_set:
        canonical.pop("promptMode", None)
    for field in ("promptVersion", "privateCustomerBackground"):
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

import copy
import pytest
from pydantic import ValidationError
from csat_backend.compiler import compile_configuration
from csat_backend.models import Configuration


def compile_raw(raw):
    return compile_configuration(Configuration.model_validate(raw))


def test_custom_module_compiles_generically_without_evidence(configuration):
    result = compile_raw(configuration)
    assert result.sections[-1].id == "module:custom-clarity"
    for text in ["Custom clarity", "Use clear language.", "Service explanation", "When explaining setup", "Use short everyday words.", "Do not alter facts."]:
        assert text in result.prompt
    for text in ["UNSELECTED SECRET", "SECRET SOURCE", "SECRET EVIDENCE", "SECRET RESEARCHER CHECKLIST"]:
        assert text not in result.prompt
    assert result.sections[0].id == "base"
    assert result.sections[1].id == "scenario"


def test_disabled_modules_and_runtime_never_enter_language_prompt(configuration, runtime_module):
    configuration["modules"][0]["enabled"] = False
    configuration["modules"].append(runtime_module)
    result = compile_raw(configuration)
    assert "Custom clarity" not in result.prompt
    assert "Delay" not in result.prompt
    assert result.runtime.targetDelayMs == 8000
    assert len(result.sections) == 2
    runtime_module["enabled"] = False
    assert compile_raw(configuration).runtime.targetDelayMs == 0


def test_order_and_fingerprint_are_stable(configuration):
    other = copy.deepcopy(configuration["modules"][0])
    other.update(id="aaa", name="First", order=0)
    configuration["modules"].append(other)
    first = compile_raw(configuration)
    configuration["modules"].reverse()
    second = compile_raw(configuration)
    assert first.prompt == second.prompt
    assert first.fingerprint == second.fingerprint
    assert first.sections[2].id == "module:aaa"
    reordered_keys = {key: configuration[key] for key in reversed(configuration)}
    assert compile_raw(reordered_keys).fingerprint == first.fingerprint
    configuration["modules"][0]["evidence"]["limitations"] = "Changed provenance"
    assert compile_raw(configuration).fingerprint != first.fingerprint


@pytest.mark.parametrize("mutation", [
    lambda c: c.update(schemaVersion=2),
    lambda c: c.update(unexpected="secret"),
    lambda c: c.update(revision=True),
    lambda c: c["modules"].append(copy.deepcopy(c["modules"][0])),
    lambda c: c["modules"][0].update(selectedOption="missing"),
    lambda c: c["modules"][0]["options"].append(copy.deepcopy(c["modules"][0]["options"][0])),
    lambda c: c["modules"][0]["options"][0].update(promptText=" "),
])
def test_invalid_configurations_rejected(configuration, mutation):
    mutation(configuration)
    with pytest.raises(ValidationError):
        Configuration.model_validate(configuration)


def test_runtime_ranges_and_ambiguous_capability_rejected(configuration, runtime_module):
    configuration["modules"].append(runtime_module)
    runtime_module["options"][0]["runtime"]["targetDelayMs"] = 60001
    with pytest.raises(ValidationError):
        Configuration.model_validate(configuration)
    runtime_module["options"][0]["runtime"]["targetDelayMs"] = 100
    duplicate = copy.deepcopy(runtime_module)
    duplicate["id"] = "another-delay"
    configuration["modules"].append(duplicate)
    with pytest.raises(ValidationError):
        Configuration.model_validate(configuration)


def test_module_order_field_controls_prompt_assembly_with_base_prompt_first(configuration):
    """Reordering modules changes the assembled prompt; the base prompt and scenario always lead."""
    competence = copy.deepcopy(configuration["modules"][0])
    competence.update(id="competence", name="Competence language", order=0)
    competence["options"][0]["promptText"] = "COMPETENCE INSTRUCTION"
    emotional = copy.deepcopy(configuration["modules"][0])
    emotional.update(id="emotional", name="Emotional language", order=1)
    emotional["options"][0]["promptText"] = "EMOTIONAL INSTRUCTION"
    configuration["modules"] = [competence, emotional]
    before = compile_raw(configuration)
    assert [section.id for section in before.sections] == ["base", "scenario", "module:competence", "module:emotional"]
    assert before.prompt.index("COMPETENCE INSTRUCTION") < before.prompt.index("EMOTIONAL INSTRUCTION")
    # Move emotional language above competence language, exactly as the editor's up arrow does.
    competence["order"], emotional["order"] = 1, 0
    after = compile_raw(configuration)
    assert [section.id for section in after.sections] == ["base", "scenario", "module:emotional", "module:competence"]
    assert after.prompt.index("EMOTIONAL INSTRUCTION") < after.prompt.index("COMPETENCE INSTRUCTION")
    assert after.prompt.startswith("=== Base Prompt ===\n" + configuration["basePrompt"])
    assert after.sections[0].text == configuration["basePrompt"]
    assert after.fingerprint != before.fingerprint
    # Module content is untouched by reordering: the sections differ only in position.
    assert sorted(section.text for section in after.sections) == sorted(section.text for section in before.sections)


# --- Unified CSR policy (policyText) ------------------------------------------------------------------------------

POLICY = "# Test Policy\n\n## General Rules\n\n- POLICY SENTINEL: confirm before changing anything."


def test_unified_policy_compiles_as_scenario_policy_then_behavior(configuration):
    legacy = compile_raw(configuration)
    configuration["policyText"] = POLICY
    result = compile_raw(configuration)
    assert [section.id for section in result.sections] == ["base", "scenario", "policy", "behavior", "module:custom-clarity"]
    assert [section.label for section in result.sections] == ["Role and Instruction Priority", "Scenario and Task Context: Fictional setup", "CSR Policy",
                                                              "Behavioral Instructions", "Behavioral Module: Custom clarity"]
    policy = result.sections[2].text
    # The policy text is used verbatim, once, under fixed framing that gives it precedence over behavioral wording.
    assert policy.endswith(POLICY) and result.prompt.count("POLICY SENTINEL") == 1
    assert "identical in every experimental condition" in policy and "follow the policy and the facts" in policy
    assert "They never change the scenario facts, the policy, the CSR's permissions" in result.sections[3].text
    positions = [result.prompt.index(f"=== {section.label} ===") for section in result.sections]
    assert positions == sorted(positions)
    # Scenario facts stay in the scenario layer; researcher-only material stays out.
    for text in ["The status light is blue.", "Ask for the light color.", "Explain setup.", "Do not claim completed actions.", "Connect a device."]:
        assert text in result.sections[1].text
    assert "SECRET RESEARCHER CHECKLIST" not in result.prompt
    assert result.fingerprint != legacy.fingerprint


def test_unified_scenario_layer_is_the_case_record_followed_by_any_earlier_fields(configuration):
    """Pinned text: frozen conversations are re-validated against this layout, so it must not drift."""
    configuration["policyText"] = POLICY
    scenario = configuration["scenario"]
    scenario.update(promptVersion=2, privateCustomerBackground="PRIVATE BACKGROUND", facts="## Device\n\n- The status light is blue.")
    assert compile_raw(configuration).sections[1].text == (
        "Scenario: Fictional setup\n\nFacts available to the CSR:\n## Device\n\n- The status light is blue.\n\n"
        "Scenario-specific rules:\nDo not claim completed actions.\n\nInformation the customer may need to supply:\nAsk for the light color.\n\n"
        "Available actions and alternatives:\nExplain setup.")
    # A consolidated scenario leaves the earlier fields empty: the CSR receives the case record and nothing else.
    scenario.update(policies="", requiredInformation=" ", permittedAssistance="")
    result = compile_raw(configuration)
    assert result.sections[1].text == "Scenario: Fictional setup\n\nFacts available to the CSR:\n## Device\n\n- The status light is blue."
    for hidden in ["Connect a device.", "PRIVATE BACKGROUND", "SECRET RESEARCHER CHECKLIST"]:  # customer task, private background, resolution criteria
        assert hidden not in result.prompt


def test_unified_policy_and_scenario_are_identical_across_conditions(configuration):
    configuration["policyText"] = POLICY
    configuration["modules"][0]["options"][1]["promptText"] = "Use precise technical terms."
    plain = compile_raw(configuration)
    configuration["modules"][0]["selectedOption"] = "technical"
    technical = compile_raw(configuration)
    assert plain.fingerprint != technical.fingerprint
    for index in range(4):  # role preamble, scenario, policy, behavioral framing
        assert plain.sections[index] == technical.sections[index]
    assert plain.sections[4].text != technical.sections[4].text
    # With no behavioral module enabled the prompt is the shared layers only.
    configuration["modules"][0]["enabled"] = False
    neutral = compile_raw(configuration)
    assert [section.id for section in neutral.sections] == ["base", "scenario", "policy"] and neutral.sections == plain.sections[:3]


def test_empty_policy_is_flagged_and_mixed_policy_formats_are_rejected(configuration):
    configuration["policyText"] = "  \n"
    empty = compile_raw(configuration)
    assert [section.id for section in empty.sections] == ["base", "scenario", "behavior", "module:custom-clarity"]
    assert any("policy is empty" in warning for warning in empty.warnings)
    configuration["policyText"] = POLICY
    assert not any("policy is empty" in warning for warning in compile_raw(configuration).warnings)
    configuration["scenario"]["policies"] = ""
    assert "Scenario-specific rules" not in compile_raw(configuration).prompt  # blank scenario fields are omitted
    configuration["scenario"]["csrPolicy"] = {"version": 1, "enabled": False, "entries": []}
    with pytest.raises(ValidationError):
        Configuration.model_validate(configuration)
    del configuration["scenario"]["csrPolicy"]
    configuration["policyText"] = 5
    with pytest.raises(ValidationError):
        Configuration.model_validate(configuration)


def test_configurations_saved_before_the_unified_policy_compile_exactly_as_before(configuration):
    """No policyText: the earlier layout, labels and optional topic-by-topic layer are preserved for saved work and frozen snapshots."""
    assert "policyText" not in Configuration.model_validate(configuration).model_fields_set
    plain = compile_raw(configuration)
    assert [section.label for section in plain.sections] == ["Base Prompt", "Scenario: Fictional setup", "Custom clarity"]
    assert "Scenario policies (take precedence over behavioral wording):\nDo not claim completed actions." in plain.prompt
    configuration["scenario"]["csrPolicy"] = {"version": 1, "enabled": True, "entries": [{"id": "refunds", "title": "Refund eligibility", "text": "Not defined."}]}
    layered = compile_raw(configuration)
    assert [section.id for section in layered.sections] == ["base", "scenario", "csr-policy", "module:custom-clarity"]
    assert layered.sections[2].label == "CSR Policy & Task Knowledge" and layered.sections[2].text.endswith("[Refund eligibility]\nNot defined.")
    assert [section for section in layered.sections if section.id != "csr-policy"] == plain.sections
    configuration["scenario"]["csrPolicy"]["enabled"] = False
    assert compile_raw(configuration).prompt == plain.prompt

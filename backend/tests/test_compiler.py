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

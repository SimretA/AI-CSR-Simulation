import copy
import pytest


@pytest.fixture
def configuration():
    return {
        "schemaVersion": 1, "id": "config-test", "name": "Research fixture",
        "revision": 1, "basePrompt": "Act as a respectful CSR. Follow scenario policies.",
        "scenario": {
            "id": "scenario-test", "name": "Fictional setup", "customerBrief": "Connect a device.",
            "facts": "The status light is blue.", "policies": "Do not claim completed actions.",
            "requiredInformation": "Ask for the light color.", "permittedAssistance": "Explain setup.",
            "researcherChecklist": "SECRET RESEARCHER CHECKLIST",
        },
        "modules": [
            {
                "id": "custom-clarity", "name": "Custom clarity", "definition": "Use clear language.",
                "scope": "Service explanation", "exclusions": "Do not alter facts.",
                "applicability": "When explaining setup", "kind": "prompt", "enabled": True,
                "order": 0, "selectedOption": "plain", "revision": 1,
                "options": [
                    {"key": "plain", "label": "Plain", "promptText": "Use short everyday words."},
                    {"key": "technical", "label": "Technical", "promptText": "UNSELECTED SECRET"},
                ],
                "evidence": {
                    "sources": [{"title": "SECRET SOURCE", "location": "page 1", "verification": "supplied-unverified"}],
                    "originalDefinition": "SECRET EVIDENCE", "originalMeasurement": "Not measured",
                    "adaptation": "Author designed", "limitations": "Unvalidated", "examplesAuthorCreated": True,
                    "localVerification": "pending", "behavioralValidation": "not-validated",
                },
            }
        ],
    }


@pytest.fixture
def lookup_gated(configuration):
    """Turns the fixture above, in place, into the one format the chat route sends to a model: a single policy document
    and lookup-gated records. The earlier format is still compiled and previewed; the chat route refuses it."""
    scenario = configuration["scenario"]
    configuration["policyText"] = scenario["policies"]
    scenario.update(promptVersion=4, facts="## Device\nMatch: always\n\nThe status light is blue.", policies="",
                    requiredInformation="", permittedAssistance="")
    return configuration


@pytest.fixture
def runtime_module(configuration):
    module = copy.deepcopy(configuration["modules"][0])
    module.update(id="custom-delay", name="Delay", kind="runtime", order=1, selectedOption="pilot")
    module["options"] = [{"key": "pilot", "label": "Pilot", "runtime": {"targetDelayMs": 8000}}]
    return module

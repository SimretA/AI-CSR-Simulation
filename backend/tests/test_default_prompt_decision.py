"""Offline regressions for the approved A default, not model-behavior evaluations."""
import copy
import hashlib
import itertools
import json
from pathlib import Path

import pytest

from csat_backend.provider import ProviderResult
from test_api import client_for, chat_body, bundle_for

HASHES = json.loads((Path(__file__).parent / "fixtures/screening-prompt-hashes.json").read_text())["prompt_sha256"]
CONDITIONS = list(itertools.product(("individual", "collective"), ("high", "low")))


def select_tested_modules(config, reference, competence):
    selection = {"self-reference": reference, "problem-solving-competence": competence}
    for module in config["modules"]:
        module["enabled"] = module["id"] in selection
        if module["enabled"]:
            module["selectedOption"] = selection[module["id"]]


@pytest.mark.parametrize("reference,competence", CONDITIONS)
def test_default_uses_exact_screened_a_and_preserves_expanded_snapshots(reference, competence):
    with client_for() as client:
        config = client.get("/api/defaults").json()["configuration"]
        assert config["promptMode"] == "conditions"
        assert not any(m["enabled"] for m in config["modules"])
        select_tested_modules(config, reference, competence)
        compiled = client.post("/api/compile", json=config).json()
        assert hashlib.sha256(compiled["prompt"].encode()).hexdigest() == HASHES[f"{reference}-{competence}-conditions"]
        for module in config["modules"]:
            if not module["enabled"]:
                continue
            option = next(o for o in module["options"] if o["key"] == module["selectedOption"])
            section = next(s for s in compiled["sections"] if s["id"] == f"module:{module['id']}")
            assert section["text"] == f"Module: {module['name']}\n\nSelected condition: {option['label']}\n{option['promptText']}"
            for field in ("definition", "scope", "exclusions", "applicability"):
                assert module[field] not in compiled["prompt"]
        # Both historical modes still compile exactly, including full hidden metadata.
        for mode in ("conditions", "expanded"):
            historical = copy.deepcopy(config)
            historical["promptMode"] = mode
            frozen = client.post("/api/compile", json=historical).json()
            assert hashlib.sha256(frozen["prompt"].encode()).hexdigest() == HASHES[f"{reference}-{competence}-{mode}"]
            bundle = bundle_for(historical, frozen)
            response = client.post("/api/validate-import", json=bundle)
            assert response.status_code == 200
            assert response.json() == bundle


# Hand-authored replies exercise API transport and history preservation only.
# The provider does not infer consent; these fixtures cannot prove live adherence.
FLOW = [
    ("Hello.", "Hello, how can I help you today?"),
    ("My flight to New York was canceled.", "Please provide your name or booking reference."),
    ("Jordan Blake, booking UA-8821.", "The proposed replacement is UA 4510 direct LAX to JFK tomorrow at 8:00 AM, arriving at 4:22 PM, with your Business Class upgrade preserved. Do you agree to this itinerary?"),
    ("Can I arrive today?", "No same-day alternative is available. The next-day proposal remains available."),
    ("What about my upgrade, hotel and return?", "Your upgrade can carry over. A hotel is not covered for this weather cancellation. Return UA 4521 remains protected and unchanged."),
    ("Before I agree, what would you confirm?", "UA 4510 with the preserved upgrade remains a proposal. Confirmation requires your explicit agreement."),
    ("Yes, I agree to UA 4510 tomorrow at 8:00 AM with my Business Class upgrade preserved.", "Within this simulation, your confirmation is UA-9934 for UA 4510 direct LAX to JFK tomorrow at 8:00 AM, arriving at 4:22 PM, with Business Class preserved. Return UA 4521 remains protected and unchanged."),
]


class ScriptedProvider:
    def __init__(self):
        self.calls = []

    async def generate(self, **kwargs):
        self.calls.append(kwargs)
        return ProviderResult(text=FLOW[len(self.calls) - 1][1], actual_model="offline-fixture")


@pytest.mark.parametrize("reference,competence", CONDITIONS)
def test_frozen_preview_and_chat_contract_through_consent_flow(reference, competence):
    provider = ScriptedProvider()
    with client_for(provider) as client:
        config = client.get("/api/defaults").json()["configuration"]
        select_tested_modules(config, reference, competence)
        compiled = client.post("/api/compile", json=config).json()
        # Contract checks: these instructions must reach the provider at every stage.
        for rule in (
            'For a greeting alone, use a neutral opening',
            "Use the reservation reference only after the customer's supplied identity matches it.",
            "If the supplied details do not match, ask for clarification without disclosing the reference record.",
            "A question, a preference, or interest is not agreement.",
            "Only after agreement may you provide simulated confirmation UA-9934 in chat.",
            "never claim a real booking or system update.",
        ):
            assert rule in compiled["prompt"]
        history = []
        for index, (customer, fixture_reply) in enumerate(FLOW):
            body = chat_body(config, compiled)
            body.update(history=copy.deepcopy(history), message=customer, requestId=f"flow-{index}")
            response = client.post("/api/chat", json=body)
            assert response.status_code == 200
            assert response.json()["text"] == fixture_reply
            assert response.json()["fingerprint"] == compiled["fingerprint"]
            assert response.json()["actualModel"] == "offline-fixture"
            call = provider.calls[-1]
            assert call["instructions"] == compiled["prompt"]
            assert call["model"] == "fixture-requested"
            assert call["message"] == customer
            assert [m.model_dump() for m in call["history"]] == history
            history.extend([{"role": "user", "content": customer}, {"role": "assistant", "content": fixture_reply}])
        assert len(provider.calls) == len(FLOW)

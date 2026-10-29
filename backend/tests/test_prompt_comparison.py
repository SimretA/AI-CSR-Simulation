"""Offline plan invariants; no credentials or network required."""
import copy
import importlib.util
import json
from pathlib import Path
import socket
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("prompt_comparison", ROOT / "scripts" / "prompt_comparison.py")


def comparison():
    assert SPEC.origin and Path(SPEC.origin).exists(), "Offline prompt comparison preparer is missing"
    module = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(module)
    return module


def test_paired_inputs_preserve_conditions_and_add_only_existing_sections():
    plan = comparison().prepare_plan()
    records = plan["requests"]
    assert len(records) == 48
    assert len({r["pair_id"] for r in records}) == 24
    configs = plan["configurations"]
    assert len(configs) == 8
    for pair_id in {r["pair_id"] for r in records}:
        a, b = [r for r in records if r["pair_id"] == pair_id]
        assert [a["variant"], b["variant"]] == ["conditions", "expanded"]
        left, right = copy.deepcopy(a["request"]), copy.deepcopy(b["request"])
        prompt_a, prompt_b = left.pop("instructions"), right.pop("instructions")
        assert left == right
        ca = copy.deepcopy(configs[a["configuration_id"]])
        cb = copy.deepcopy(configs[b["configuration_id"]])
        assert ca.pop("promptMode") == "conditions"
        assert cb.pop("promptMode") == "expanded"
        assert ca == cb
        enabled = [m for m in ca["modules"] if m["enabled"]]
        assert {m["id"] for m in enabled} == {"self-reference", "problem-solving-competence"}
        reduced_b = prompt_b
        for m in enabled:
            selected = next(o for o in m["options"] if o["key"] == m["selectedOption"])
            assert selected["promptText"] in prompt_a and selected["promptText"] in prompt_b
            for field in ("definition", "scope", "exclusions"):
                assert m[field] in prompt_b
            for label, field in (("Behavioral definition", "definition"), ("Applicable scope", "scope"), ("Exclusions and constraints", "exclusions")):
                reduced_b = reduced_b.replace(f"{label}:\n{m[field]}\n\n", "", 1)
            assert m["applicability"] not in prompt_a and m["applicability"] not in prompt_b
        assert reduced_b == prompt_a
        assert ca["basePrompt"] in prompt_a and ca["basePrompt"] in prompt_b
        assert ca["scenario"]["privateCustomerBackground"] not in prompt_b
    histories = {r["prefix_id"]: r["request"]["input"] for r in records}
    assert len(histories) == 6
    assert histories["greeting"] == [{"role": "user", "content": "Hello."}]
    assert histories["before-consent"][-1]["content"] == "Before I agree, can you explain exactly what would be confirmed?"


def test_lengths_budget_and_request_limits():
    plan = comparison().prepare_plan()
    assert plan["budget"]["planned_calls"] == 48
    assert plan["budget"]["actual_calls"] == 0
    assert plan["budget"]["follow_up_max_calls"] == 40
    assert plan["budget"]["total_max_calls"] == 88
    assert plan["budget"]["total_reserved_usd"] == 4.802688
    assert plan["budget"]["estimated_max_usd"] == 2.619648
    for r in plan["requests"]:
        request = r["request"]
        assert request["model"] == "gpt-5.6-terra"
        assert "reasoning" not in request
        assert request["max_output_tokens"] == 2048
        assert request["store"] is False and request["stream"] is False
        assert request["truncation"] == "disabled" and "tools" not in request
        assert "temperature" not in request
        assert r["lengths"]["prompt_characters"] == len(request["instructions"])
        assert r["lengths"]["prompt_utf8_bytes"] == len(request["instructions"].encode("utf-8"))
        assert r["lengths"]["estimated_input_token_bound"] <= 12000


def test_oversize_input_rejected(tmp_path):
    module = comparison()
    defaults = json.loads((ROOT / "shared" / "defaults.json").read_text(encoding="utf-8"))
    defaults["configuration"]["basePrompt"] = "x" * 20000
    source = tmp_path / "oversize.json"
    source.write_text(json.dumps(defaults), encoding="utf-8")
    with pytest.raises(ValueError, match="input token"):
        module.prepare_plan(source)


def test_offline_artifacts_and_existing_failures_preserved(tmp_path, monkeypatch):
    def prohibited(*args, **kwargs):
        raise AssertionError("Offline preparation attempted network access")
    monkeypatch.setattr(socket, "socket", prohibited)
    monkeypatch.setattr(socket, "create_connection", prohibited)
    monkeypatch.setitem(sys.modules, "openai", None)
    monkeypatch.setitem(sys.modules, "csat_backend.provider", None)
    module = comparison()
    output = tmp_path / "plan"
    plan = module.prepare_plan()
    module.write_plan(plan, output)
    assert len((output / "requests.jsonl").read_text(encoding="utf-8").splitlines()) == 48
    observations = [json.loads(line) for line in (output / "observations.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(observations) == 48
    assert all(o["response_status"] is None and o["incomplete_details"] is None for o in observations)
    assert all(o["behavioral_review_eligible"] is None and o["output_tokens"] is None and o["reasoning_tokens"] is None for o in observations)
    assert (output / "example-A.txt").read_bytes() == plan["requests"][0]["request"]["instructions"].encode("utf-8")
    assert (output / "example-B.txt").read_bytes() == plan["requests"][1]["request"]["instructions"].encode("utf-8")
    assert all(o["status"] == "not_run" and o["raw_response"] is None for o in observations)
    assert all("premature_unrevealed_information" in o["notes"] for o in observations)
    assert all("implementation_language_leakage" in o["notes"] for o in observations)
    marker = output / "failed-result.txt"
    marker.write_text("retain failed attempt", encoding="utf-8")
    with pytest.raises(FileExistsError):
        module.write_plan(plan, output)
    assert marker.read_text(encoding="utf-8") == "retain failed attempt"


def test_experiment_payload_matches_actual_app_adapter(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock
    from csat_backend.provider import OpenAIResponsesAdapter
    from csat_backend.settings import Settings
    from csat_backend.models import HistoryMessage
    response = SimpleNamespace(output_text="Offline fixture", model="gpt-5.6-terra", status="completed")
    create = AsyncMock(return_value=response)
    manager = MagicMock()
    manager.__aenter__ = AsyncMock(return_value=SimpleNamespace(responses=SimpleNamespace(create=create)))
    manager.__aexit__ = AsyncMock(return_value=None)
    factory = MagicMock(return_value=manager)
    monkeypatch.setattr("csat_backend.provider.AsyncOpenAI", factory)
    settings = Settings(model="gpt-5.6-terra", max_output_tokens=2048, timeout_seconds=45)
    for record in comparison().prepare_plan()["requests"]:
        request = record["request"]
        asyncio.run(OpenAIResponsesAdapter(settings).generate(
            model=settings.model, instructions=request["instructions"],
            history=[HistoryMessage(**m) for m in request["input"][:-1]],
            message=request["input"][-1]["content"]))
        assert create.call_args.kwargs == request
        assert factory.call_args.kwargs["timeout"] == 45
        assert factory.call_args.kwargs["max_retries"] == 0


def test_prefix_information_is_revealed_in_order():
    histories = {r["prefix_id"]: r["request"]["input"] for r in comparison().prepare_plan()["requests"]}
    for name in ["greeting", "cancellation"]:
        text = json.dumps(histories[name])
        for private in ["Jordan", "UA-8821", "UA 4510", "UA 4492", "UA 4521", "Business Class"]:
            assert private not in text
    assert histories["identification"][-1] == {"role":"user", "content":"Jordan Blake, booking UA-8821."}
    for messages in histories.values():
        text = json.dumps(messages).lower()
        for private in ["client pitch", "significant contract", "personally", "receipt", "previous bad airline"]:
            assert private not in text
        # No fixed assistant reply confirms an action before customer consent.
        for message in messages:
            if message["role"] == "assistant":
                assert "UA-9934" not in message["content"]

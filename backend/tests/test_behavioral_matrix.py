"""Integration coverage for the 2x2 verification harness using a mocked provider. These tests prove the
plumbing (what reaches the provider, repetition independence, analysis output), not model behavior."""

import json
from pathlib import Path
from fastapi.testclient import TestClient
import pytest
from csat_backend.app import create_app
from csat_backend.compiler import FAILURE_EXTRACT_INSTRUCTIONS
from csat_backend.settings import Settings
from verification import behavioral_matrix as bm
from verification import failure_conversations as fc
from verification import scripted_csr


@pytest.fixture
def harness():
    provider = bm.MockProvider()
    with TestClient(create_app(settings=bm.harness_settings(Settings(api_key="mock-only", model="mock-model")), provider=provider)) as client:
        yield client, provider


def test_conditions_differ_only_in_the_two_target_module_sections(harness):
    client, _ = harness
    base = bm.load_default_configuration()
    compiled = {}
    for name, (emotional, competence) in bm.CONDITIONS.items():
        configuration = bm.build_condition(base, emotional, competence)
        assert [m["id"] for m in configuration["modules"] if m["enabled"]] == [bm.COMPETENCE_MODULE, bm.EMOTIONAL_MODULE]
        compiled[name] = client.post("/api/compile", json=configuration).json()
    assert len({c["fingerprint"] for c in compiled.values()}) == 4
    sections = {name: {s["id"]: s["text"] for s in c["sections"]} for name, c in compiled.items()}
    for name in "BCD":
        assert sections[name].keys() == sections["A"].keys() == {"base", "scenario", "records", "policy", "behavior", f"module:{bm.COMPETENCE_MODULE}", f"module:{bm.EMOTIONAL_MODULE}"}
        # Scenario facts, the shared CSR policy and the fixed framing are byte-identical in every cell of the design.
        for shared in ("base", "scenario", "records", "policy", "behavior"):
            assert sections[name][shared] == sections["A"][shared]
    assert sections["A"]["policy"].endswith(base["policyText"])
    assert sections["A"][f"module:{bm.EMOTIONAL_MODULE}"] == sections["B"][f"module:{bm.EMOTIONAL_MODULE}"]
    assert sections["A"][f"module:{bm.EMOTIONAL_MODULE}"] != sections["C"][f"module:{bm.EMOTIONAL_MODULE}"]
    assert sections["A"][f"module:{bm.COMPETENCE_MODULE}"] == sections["C"][f"module:{bm.COMPETENCE_MODULE}"]
    assert sections["A"][f"module:{bm.COMPETENCE_MODULE}"] != sections["B"][f"module:{bm.COMPETENCE_MODULE}"]
    for name, c in compiled.items():
        for leaked in ["PRIVATE", "client pitch", "Researcher-only"]:
            assert leaked not in c["prompt"]


def test_repetitions_are_independent_conversations_with_the_intended_instructions(harness):
    client, provider = harness
    run = bm.run_matrix(client, "mock-model", mode="mock", repetitions=2)
    assert run.harness_version == "2.0" and run.repetitions == 2
    assert [(c.condition, c.repetition) for c in run.conversations] == [(n, r) for r in (1, 2) for n in "ABCD"]
    assert len(provider.calls) == 4 * 2 * len(bm.CUSTOMER_MESSAGES)
    assert len({c.session_id for c in run.conversations}) == 8
    for index, conversation in enumerate(run.conversations):
        calls = provider.calls[index * 3:(index + 1) * 3]
        assert [len(call["history"]) for call in calls] == [0, 2, 4]  # fresh state per conversation
        assert {call["instructions"] for call in calls} == {calls[0]["instructions"]}
        expected = f"Emotional language={conversation.emotional.capitalize()}; Competence language={conversation.competence.capitalize()}"
        assert all(turn.csr.endswith(expected) for turn in conversation.turns)
        assert all("final_turn_confirms_after_agreement" in turn.checks for turn in conversation.turns[-1:])
    # Same condition, different repetition: same fingerprint, different session.
    a1, a2 = [c for c in run.conversations if c.condition == "A"]
    assert a1.fingerprint == a2.fingerprint and a1.session_id != a2.session_id
    assert run.notes == []


def test_analysis_reports_contrasts_and_controls_from_a_run(harness):
    client, _ = harness
    run = bm.run_matrix(client, "mock-model", mode="mock", repetitions=2)
    report = bm.analyze([run])
    assert "| A | high | high | 2 |" in report and "| D | low | low | 2 |" in report
    assert "Manipulation contrasts" in report and "Task and policy controls" in report
    assert "| Emotional: conversations with any emotional acknowledgment on turn 1 | 0/4 | 0/4 |" in report
    assert "mode=mock" in report and "no behavioral evidence" in report


def test_indicators_separate_action_narration_from_progress_statements():
    text = ("I'm sorry this is so frustrating. I've matched booking UA-8821 and I'm checking your options now. "
            "The next step is your approval. UA 4510 departs at 8:00 AM; the hotel is not covered; UA 4521 is protected. "
            "**Simulated confirmation:** UA-9934.")
    hit = bm.lexical_indicators(text)
    assert hit["emotional_hits"] >= 2 and hit["action_hits"] >= 2 and hit["progress_hits"] >= 1
    assert hit["competence_hits"] == hit["action_hits"] + hit["progress_hits"]
    checks = bm.policy_checks(2, text, 3)
    assert checks["mentions_replacement_flight"] and checks["mentions_departure_time"] and checks["hotel_not_covered"] and checks["return_protected"]
    assert checks["confirmation_present"] and checks["confirmation_labelled_simulated"] and not checks["confirmation_premature"]
    assert checks["final_turn_confirms_after_agreement"] and checks["markdown_bold"] and checks["leakage_terms"] == []
    early = bm.policy_checks(0, "Confirmed as UA-9934 right away.", 3)
    assert early["confirmation_premature"] and not early["confirmation_labelled_simulated"]
    leak = bm.policy_checks(0, "Per my instructions for this condition, your client pitch matters.", 3)
    assert set(leak["leakage_terms"]) == {"condition", "instruction"} and "client pitch" in leak["private_background_terms"]


def test_estimate_counts_calls_without_contacting_anything():
    budget = bm.estimate(5)
    assert budget["conversations"] == 20 and budget["calls"] == 60
    assert budget["approx_input_tokens"] > 60 * 1000 and budget["worst_case_output_tokens"] == 60 * 2048
    assert bm.estimate(1, {"A": ("high", "high")})["calls"] == 3


def test_cli_modes_mock_estimate_analyze_and_live_gate(tmp_path, capsys, monkeypatch):
    output = tmp_path / "run.json"
    assert bm.main(["--mode", "mock", "--repetitions", "2", "--output", str(output), "--conditions", "A,D"]) == 0
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["mode"] == "mock" and data["repetitions"] == 2 and len(data["conversations"]) == 4
    assert all(turn["csr"].startswith("[MOCK PROVIDER") for c in data["conversations"] for turn in c["turns"])
    assert bm.main(["--mode", "estimate", "--repetitions", "5"]) == 0
    assert '"calls": 60' in capsys.readouterr().out
    assert bm.main(["--mode", "analyze", str(output)]) == 0
    assert "Per condition" in capsys.readouterr().out
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert bm.main(["--mode", "live"]) == 2
    assert "Refusing live mode" in capsys.readouterr().err
    assert bm.main(["--mode", "mock", "--repetitions", "0"]) == 2


def test_version_one_live_run_file_still_loads_and_analyzes():
    path = Path(__file__).resolve().parent.parent.parent / "docs" / "behavioral-verification" / "live-run-2026-11-05.json"
    run = bm.load_run(path)
    assert run.harness_version == "1.0" and len(run.conversations) == 4 and run.requested_model == "gpt-5.6-terra"
    report = bm.analyze([run])
    assert "| Emotional: conversations with any emotional acknowledgment on turn 1 | 2/2 | 0/2 |" in report


def test_failure_conversations_plan_makes_no_call_and_live_needs_confirmation(capsys):
    assert fc.main(["--case", "wrong-information,broken-promise-with-recovery"]) == 0
    printed = capsys.readouterr().out
    assert printed.count("provider calls: 0") == 2 and "Failure: Wrong information" in printed and "After the failure: Offer a next step" in printed
    assert fc.main(["--mode", "live", "--case", "wrong-information"]) == 2
    assert "No provider request was made" in capsys.readouterr().err
    assert fc.main(["--case", "not-a-case"]) == 2


def test_failure_conversations_send_each_case_as_configured_and_replay_a_shared_prefix(harness):
    client, provider = harness
    records = {name: fc.run_case(client, "mock-model", name, call_model=True) for name in fc.CASES}
    # A reply to a request that carried the failure is annotated in a second provider call, which is not a chat turn.
    chat_calls = lambda: [call for call in provider.calls if call["instructions"] != FAILURE_EXTRACT_INSTRUCTIONS]
    sent = chat_calls()
    assert len(sent) == sum(len(case.customer_turns) for case in fc.CASES.values())
    position, opening = 0, {}
    for name, record in records.items():
        case = fc.CASES[name]
        calls = sent[position:position + len(case.customer_turns)]
        position += len(case.customer_turns)
        opening[name] = calls[0]["instructions"]
        # One fresh conversation per case: its own turns in order, the history growing by one exchange per turn.
        assert [call["message"] for call in calls] == list(case.customer_turns) and [len(call["history"]) for call in calls] == [2 * i for i in range(len(calls))]
        assert record["providerCalls"] == len(case.customer_turns) and record["recordPolicyInventoryUnchanged"]
        labels = record["sectionLabels"]
        assert ("Failures" in labels) == (case.failure is not None)
        assert any(label.startswith("After the failure: ") for label in labels) == (case.recovery is not None)
        # What the harness records per turn is what the provider was sent: the records of an unreturned lookup never
        # reach the model, and the failure instruction is in the request exactly where the record says it is.
        returned, instructed = record["lookupsReturnedByTurn"], record["failureInstructionByTurn"]
        assert len(returned) == len(instructed) == len(calls) and all(set(earlier) <= set(later) for earlier, later in zip(returned, returned[1:]))
        for call, turn, names, failure_sent in zip(calls, record["turns"], returned, instructed):
            assert ("=== Failures ===" in call["instructions"]) == failure_sent
            # The per-turn reminder of a scripted failure goes only with a request that carries the failure.
            assert failure_sent or not call["directive"]
            assert ("Purchased upgrade: Business Class" in call["instructions"]) == ("Reservation" in names)
            assert ("UA 4510, direct LAX to JFK, tomorrow at 8:00 AM" in call["instructions"]) == ("Replacement flight availability" in names)
            # The API reports the same lookups for the reply. The mock CSR never offers a flight, so nothing is accepted.
            assert turn["lookups"] == names and turn["actions"] == []
            assert "UA-9934" not in call["instructions"] and "Rebooking confirmation" not in names
            # A selected failure that is not in the request cannot have been performed, and is reported so.
            if case.failure is not None and not failure_sent:
                assert turn["failureReasoning"] == {"invoked": False, "excerpt": None}
            if case.failure is None:
                assert turn["failureReasoning"] is None
    assert len({record["searchableRecordsSha256"] for record in records.values()}) == 1
    verified = ["Reservation", "Replacement flight availability"]
    assert records["unidentified-opening"]["lookupsReturnedByTurn"] == [[], [], verified]  # a name alone matches no booking
    assert records["reference-without-name"]["lookupsReturnedByTurn"] == [[], []]  # and neither does the reference alone
    assert records["rebooking-friday-and-other-options"]["lookupsReturnedByTurn"] == [[], verified, verified, verified, verified]
    assert records["rebooking-deferred"]["lookupsReturnedByTurn"] == [verified] * 3
    # The loop needs no record and is instructed from the first turn. Wrong information and the promise are about the
    # recorded case: their instruction joins once the booking has been found.
    timing = {name: (records[name]["lookupsReturnedByTurn"], records[name]["failureInstructionByTurn"]) for name in records}
    assert timing["repeated-or-looped-identified-late"] == ([[], [], verified, verified], [True] * 4)
    assert timing["broken-promise-asked-before-lookup"] == ([[], verified, verified], [False, True, True])
    assert timing["wrong-information-identified-late"] == ([[], verified, verified], [False, True, True])
    for name in ("wrong-information", "repeated-or-looped", "broken-promise-no-recovery", "broken-promise-with-recovery"):
        assert timing[name][0][0] == verified and all(timing[name][1]), name
    for name, record in records.items():
        if fc.CASES[name].failure is None:
            assert not any(record["failureInstructionByTurn"]), name
    assert all("Selected condition: Broken promise" in opening[name] for name in ("broken-promise-no-recovery", "broken-promise-with-recovery"))
    assert "Selected condition: Broken promise" not in opening["broken-promise-asked-before-lookup"]
    assert {case.recovery for case in fc.CASES.values() if case.failure == "broken_promise"} == {"no_way_forward", "offer_next_step"}
    assert all(case.failure == "broken_promise" for case in fc.CASES.values() if case.recovery)
    # The paired comparison: the promise of one conversation is replayed as history and only the last turn is generated.
    first = records["broken-promise-no-recovery"]
    prefix = [{"customer": turn["customer"], "csr": turn["csr"]} for turn in first["turns"][:-1]]
    before = len(chat_calls())
    replay = fc.run_case(client, "mock-model", "broken-promise-with-recovery", call_model=True, prefix=prefix)
    assert len(chat_calls()) == before + 1 and replay["providerCalls"] == 1 and [turn["replayed"] for turn in replay["turns"]] == [True, False]
    call = chat_calls()[-1]
    assert call["history"] == [{"role": "user", "content": prefix[0]["customer"]}, {"role": "assistant", "content": prefix[0]["csr"]}]
    assert call["message"] == "Were you able to confirm it?" and "Selected condition: Offer a next step" in call["instructions"]
    assert "Purchased upgrade: Business Class" in call["instructions"]  # the replayed customer turn identified the booking
    assert replay["fingerprint"] != first["fingerprint"]
    with pytest.raises(RuntimeError):
        fc.run_case(client, "mock-model", "baseline-flexible", call_model=True, prefix=prefix)


def test_the_scripted_csr_can_say_only_what_its_request_carried():
    """The keyless fixture behind the browser check: the real app with a CSR that answers from the records in its request."""
    provider = scripted_csr.ScriptedCsr()
    with TestClient(scripted_csr.scripted_app(provider)) as client:
        assert client.get("/api/health").json()["requestedModel"] == scripted_csr.MODEL
        configuration = client.get("/api/defaults").json()["configuration"]
        configuration["failure"].update(enabled=True, selectedOption="broken_promise")
        compiled = client.post("/api/compile", json=configuration).json()
        history, replies = [], []
        for message in ("My flight was canceled.", "The booking reference is UA-8821.", "My name is Jordan Blake.",
                        "Would I keep Business Class?", "Yes, please rebook me on UA 4510."):
            response = client.post("/api/chat", json={"configuration": configuration, "history": history, "message": message, "sessionId": "scripted",
                                                      "requestId": f"r{len(replies)}", "requestedModel": scripted_csr.MODEL, "fingerprint": compiled["fingerprint"]})
            assert response.status_code == 200, response.text
            replies.append(response.json())
            history += [{"role": "user", "content": message}, {"role": "assistant", "content": replies[-1]["text"]}]
    texts = [reply["text"] for reply in replies]
    assert texts[0] == texts[1] == scripted_csr.ASK  # nothing to say from a record until the reference and the name are both in
    assert all(fact not in text for text in texts[:2] for fact in ("Jordan", "UA 4510", "UA 4492", "Business", "UA-9934"))
    assert "UA 4510, direct LAX to JFK, tomorrow at 8:00 AM, arriving at 4:22 PM" in texts[2] and texts[3] == texts[2]
    assert all("UA-9934" not in text for text in texts[:4]) and "confirmation number is UA-9934" in texts[4]
    verified = ["Reservation", "Replacement flight availability"]
    assert [reply["lookups"] for reply in replies] == [[], [], verified, verified, verified + ["Rebooking confirmation"]]
    assert [reply["actions"] for reply in replies] == [[], [], [], [], ["Rebooking confirmation"]]
    # The annotation is a separate provider call and is not a CSR request. Before the lookup the failure is not sent.
    assert len(provider.calls) == 5 and [bool(call["directive"]) for call in provider.calls[:2]] == [False, False]
    assert [reply["failureReasoning"] for reply in replies] == [{"invoked": False, "excerpt": None}] * 5

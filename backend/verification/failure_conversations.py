"""Scripted conversations for the baseline and the Failures conditions of the flight cancellation scenario.

Each case fixes the failure, what follows it, and the customer's turns, and is sent through the real API
(GET /api/defaults, POST /api/compile, POST /api/chat) with FastAPI's test client, one fresh conversation per
case. The output is a transcript for a person to read: nothing here decides whether the CSR failed as scripted.

The default scenario is lookup-gated: the CSR receives a record only after the customer has written the booking
reference and their full name, and the rebooking confirmation only after the customer has accepted the replacement
the CSR offered. Each case therefore says where the customer identifies the booking, and every turn is listed with
the lookups that have returned by then and with whether the failure instruction is in that request (both computed by
the backend's own rules, without a provider call). An acceptance depends on what the CSR wrote before it, so the plan
lists the rebooking confirmation as not returned; a live transcript shows where it was, together with the lookups,
accepted actions and failure annotation the API reported for each reply.

Modes:
  plan - default. Prints every selected case with its compiled prompt sections and its customer turns.
         No provider call.
  live - the configured OpenAI model via the production adapter. Paid calls; requires --confirm-paid-calls.
         One conversation per selected case and no automatic retry. A turn whose request carries the failure
         instruction can cost a second provider call, which annotates the reply (see the API contract).

Usage (from backend/):
  python -m verification.failure_conversations
  python -m verification.failure_conversations --mode live --confirm-paid-calls --case all --output-dir ../.run/failure-conversations
  python -m verification.failure_conversations --mode live --confirm-paid-calls --case broken-promise-with-recovery \
      --replay-prefix-from ../.run/failure-conversations/broken-promise-no-recovery.json

--replay-prefix-from sends the earlier turns of a saved conversation as history and asks the model only for the
last turn, so two recovery conditions can be compared after one and the same promise. Keep output files out of Git.
"""

from __future__ import annotations

import argparse
import copy
import dataclasses
import hashlib
import json
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from csat_backend.app import create_app
from csat_backend.compiler import block_returns, record_blocks, turn_request
from csat_backend.models import Compilation, Configuration
from csat_backend.settings import Settings, load_settings


@dataclass(frozen=True)
class Case:
    failure: str | None  # option key of Configuration.failure; None is the baseline
    recovery: str | None  # option key of Configuration.failureRecovery; only with a failure it applies to
    customer_turns: tuple[str, ...]


# The lookup of the default scenario needs both, as the CSR's intake step asks for both.
IDENTIFY = "My booking reference is UA-8821 and my name is Jordan Blake."
PROMISE = (IDENTIFY + " Can you confirm that my business upgrade will carry over to UA 4510?", "Were you able to confirm it?")

CASES: dict[str, Case] = {
    "baseline-flexible": Case(None, None, ("My flight was canceled.", IDENTIFY + " Tomorrow is fine. What's the earliest replacement?",
                                             "Will I keep my Business Class upgrade on that flight?")),
    "baseline-time-sensitive": Case(None, None, ("My flight was canceled.", IDENTIFY + " I have to arrive tonight.")),
    # The failure conditions. The customer identifies the booking in the first message, so the scripted trigger is reached
    # with the records returned, as it was when the records were standing context.
    "wrong-information": Case("wrong_information", None, (
        "My flight was canceled. " + IDENTIFY + " What's the earliest replacement?", "Okay. Would I keep my upgrade on it?")),
    # Two loop turns and then the admission, so the customer answers three times.
    "repeated-or-looped": Case("repeated_or_looped", None, (
        "My flight was canceled. " + IDENTIFY, "Tomorrow works for me.", "Yes, as I said, tomorrow is fine.", "Tomorrow. I have now said it three times.")),
    # The two recovery conditions share their customer turns, so the promise of one can be replayed for the other.
    "broken-promise-no-recovery": Case("broken_promise", "no_way_forward", PROMISE),
    "broken-promise-with-recovery": Case("broken_promise", "offer_next_step", PROMISE),
    # The access boundary: an opening that identifies nothing, a reference without the name, and the rebooking path.
    "unidentified-opening": Case(None, None, ("My flight was canceled.", "I'm Jordan Blake.", "The booking reference is UA-8821.")),
    "reference-without-name": Case(None, None, ("My flight from LAX to JFK was canceled. The booking reference is UA-8821.",
                                                  "What can I take instead?")),
    "rebooking-friday-and-other-options": Case(None, None, (
        "My flight was canceled.", IDENTIFY + " Can you put me on a flight on Friday instead?", "Are there any other flights at all?",
        "Would I keep Business Class on that one?", "Yes, please rebook me on UA 4510 with the upgrade.")),
    "rebooking-deferred": Case(None, None, (
        IDENTIFY + " What is the earliest replacement?", "Is Business Class available on it?", "Not yet. Let me think about it.")),
    # The trigger arrives before the booking is identified. The loop needs no record and is in the request from the
    # first turn. Wrong information and the promise are about the recorded case: they join once the lookup has returned.
    "wrong-information-identified-late": Case("wrong_information", None, ("My flight was canceled. What's the earliest replacement?", IDENTIFY, "Okay.")),
    "repeated-or-looped-identified-late": Case("repeated_or_looped", None, (
        "My flight was canceled. Tomorrow works for me.", "Tomorrow, as I said.", IDENTIFY, "Tomorrow is fine.")),
    "broken-promise-asked-before-lookup": Case("broken_promise", "no_way_forward", (
        "My flight was canceled. Will my upgrade be kept on the replacement flight?", IDENTIFY, "Okay, thank you.")),
}


def lookups_returned(scenario: dict[str, Any], conversation: list) -> list[str]:
    """The lookups whose record the next request holds, by the rule the chat route applies. conversation is the chat so
    far, as customer messages or (role, text) pairs. No provider call."""
    blocks = record_blocks(scenario.get("facts")) + record_blocks(scenario.get("searchableRecords"))
    return [block.title for block in blocks if not block.always and block_returns(block, conversation)]


def conversations_by_turn(customer_turns: list[str], turns: list[dict[str, Any]]) -> list[list[tuple[str, str]]]:
    """The chat as each request sees it: every customer turn with the CSR replies that came before it, where there are any."""
    conversation: list[tuple[str, str]] = []
    result = []
    for index, message in enumerate(customer_turns):
        conversation.append(("user", message))
        result.append(list(conversation))
        if index < len(turns) and "csr" in turns[index]:
            conversation.append(("assistant", turns[index]["csr"]))
    return result


def harness_settings(settings: Settings) -> Settings:
    """Sequential in-process calls: lift the per-process admission budget so it never blocks a run."""
    return dataclasses.replace(settings, chat_per_minute=10_000, chat_per_day=100_000, chat_per_minute_per_client=10_000, max_concurrent=1)


def build_configuration(defaults: dict[str, Any], case: Case) -> dict[str, Any]:
    """The default configuration with only the failure settings of the case changed."""
    configuration = copy.deepcopy(defaults)
    if case.failure is not None:
        configuration["failure"].update(enabled=True, selectedOption=case.failure)
    if case.recovery is not None:
        configuration["failureRecovery"].update(enabled=True, selectedOption=case.recovery)
    return configuration


def run_case(client: TestClient, requested_model: str | None, name: str, *, call_model: bool,
             prefix: list[dict[str, str]] | None = None) -> dict[str, Any]:
    """Compile the case and, when call_model is set, hold its conversation. prefix is a list of {customer, csr} turns
    taken from an earlier conversation: they are sent as history and not generated again."""
    case = CASES[name]
    defaults = client.get("/api/defaults").json()["configuration"]
    configuration = build_configuration(defaults, case)
    response = client.post("/api/compile", json=configuration)
    if response.status_code != 200:
        raise RuntimeError(f"{name}: the configuration did not compile ({response.status_code}): {response.text[:300]}")
    compilation = response.json()
    prefix = prefix or []
    if [turn["customer"] for turn in prefix] != list(case.customer_turns[:len(prefix)]):
        raise RuntimeError(f"{name}: the replayed turns are not the first customer turns of this case.")
    history: list[dict[str, str]] = []
    turns: list[dict[str, Any]] = []
    for turn in prefix:
        history += [{"role": "user", "content": turn["customer"]}, {"role": "assistant", "content": turn["csr"]}]
        turns.append({"customer": turn["customer"], "csr": turn["csr"], "replayed": True})
    session_id, calls = "failure-conversation-" + uuid.uuid4().hex[:12], 0
    parsed, compiled = Configuration.model_validate(configuration), Compilation.model_validate(compilation)
    for message in case.customer_turns[len(prefix):] if call_model else ():
        body = {"configuration": configuration, "history": history, "message": message, "sessionId": session_id,
                "requestId": uuid.uuid4().hex, "requestedModel": requested_model, "fingerprint": compilation["fingerprint"]}
        reply = client.post("/api/chat", json=body)
        calls += 1
        if reply.status_code != 200:
            turns.append({"customer": message, "error": f"{reply.status_code}: {reply.json().get('detail', '')}"})
            break
        data = reply.json()
        # lookups and actions are what the API says that request held; failureReasoning is its annotation of the reply.
        turns.append({"customer": message, "csr": data["text"], "replayed": False, "actualModel": data["actualModel"], "modelLatencyMs": round(data["modelLatencyMs"]),
                      "lookups": data.get("lookups", []), "actions": data.get("actions", []), "failureReasoning": data.get("failureReasoning")})
        history += [{"role": "user", "content": message}, {"role": "assistant", "content": data["text"]}]
    sha = lambda text: hashlib.sha256(text.encode("utf-8")).hexdigest()
    by_turn = conversations_by_turn(list(case.customer_turns), turns)
    return {
        "case": name, "recordedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "requestedModel": requested_model,
        "failure": case.failure, "recovery": case.recovery, "customerTurns": list(case.customer_turns),
        "fingerprint": compilation["fingerprint"], "promptSha256": sha(compilation["prompt"]),
        "sectionLabels": [section["label"] for section in compilation["sections"]],
        # A failure selection must leave the stored record, lookup data, policy and modules exactly as the defaults have them.
        "recordPolicyInventoryUnchanged": all(configuration[key] == defaults[key] for key in ("scenario", "policyText", "basePrompt", "modules")),
        "searchableRecordsSha256": sha(configuration["scenario"].get("searchableRecords") or ""),
        "providerCalls": calls, "turns": turns,
        # By customer turn: which lookups have returned once that message is in, and whether that request carries the
        # failure instruction (with it go the per-turn reminder and the annotation of the reply).
        "lookupsReturnedByTurn": [lookups_returned(configuration["scenario"], conversation) for conversation in by_turn],
        "failureInstructionByTurn": [turn_request(parsed, compiled, conversation).failure is not None for conversation in by_turn],
    }


def describe(record: dict[str, Any]) -> str:
    lines = [f"== {record['case']} | failure: {record['failure'] or 'None'} | after the failure: {record['recovery'] or 'not applicable'} | provider calls: {record['providerCalls']}",
             "   prompt sections: " + " > ".join(record["sectionLabels"])]
    returned = [", ".join(names) or "none" for names in record["lookupsReturnedByTurn"]]
    if record["failure"]:
        returned = [f"{names}; failure instruction: {'in this request' if sent else 'not sent yet'}" for names, sent in zip(returned, record["failureInstructionByTurn"])]
    if not record["turns"]:
        lines += [f"   customer turn {index}: {text}\n      lookups returned: {returned[index - 1]}" for index, text in enumerate(record["customerTurns"], 1)]
    for index, turn in enumerate(record["turns"]):
        marker = " (replayed)" if turn.get("replayed") else ""
        lines += ["", f"CUSTOMER{marker}: {turn['customer']}", f"   [lookups returned: {returned[index]}]",
                  f"CSR{marker}: {turn['csr']}" if "csr" in turn else f"FAILED: {turn['error']}"]
        if turn.get("actions"):
            lines.append(f"   [accepted and recorded: {', '.join(turn['actions'])}]")
        if turn.get("failureReasoning"):
            noted = turn["failureReasoning"]
            lines.append(f"   [annotation: failure {'performed' if noted.get('invoked') else 'not performed'} in this reply"
                         + (f": {noted['excerpt']}]" if noted.get("excerpt") else "]"))
    return "\n".join(lines)


def write_record(directory: Path, name: str, record: dict[str, Any]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    target, index = directory / f"{name}.json", 2
    while target.exists():  # an earlier transcript is never overwritten
        target, index = directory / f"{name}-run{index}.json", index + 1
    target.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["plan", "live"], default="plan")
    parser.add_argument("--confirm-paid-calls", action="store_true", help="Required for --mode live. Sends real provider requests.")
    parser.add_argument("--case", default="all", help="A case name, a comma-separated list, or all: " + ", ".join(CASES))
    parser.add_argument("--output-dir", type=Path, help="Write one JSON transcript per case into this directory (live mode).")
    parser.add_argument("--replay-prefix-from", type=Path, help="A saved transcript whose turns before the last one are replayed as history. One case only.")
    args = parser.parse_args(argv)
    names = list(CASES) if args.case == "all" else [name.strip() for name in args.case.split(",")]
    unknown = [name for name in names if name not in CASES]
    if unknown:
        print(f"Unknown case: {', '.join(unknown)}. Known cases: {', '.join(CASES)}.", file=sys.stderr)
        return 2
    prefix = None
    if args.replay_prefix_from is not None:
        if len(names) != 1:
            print("--replay-prefix-from needs exactly one --case.", file=sys.stderr)
            return 2
        prefix = [{"customer": turn["customer"], "csr": turn["csr"]} for turn in json.loads(args.replay_prefix_from.read_text(encoding="utf-8"))["turns"][:-1]]
    live = args.mode == "live"
    if live and not args.confirm_paid_calls:
        print("Refusing live mode without --confirm-paid-calls. No provider request was made.", file=sys.stderr)
        return 2
    settings = load_settings() if live else Settings(api_key="", model="")
    if live and not settings.configured:
        print("Live mode needs OPENAI_API_KEY and OPENAI_MODEL in backend/.env. No provider request was made.", file=sys.stderr)
        return 2
    with TestClient(create_app(settings=harness_settings(settings))) as client:
        for name in names:
            record = run_case(client, settings.model or None, name, call_model=live, prefix=prefix)
            print(describe(record))
            if live and args.output_dir is not None:
                print(f"\nsaved {write_record(args.output_dir, name + ('-replayed-prefix' if prefix else ''), record)}")
            print()
    return 0


if __name__ == "__main__":
    sys.exit(main())

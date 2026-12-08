"""Scripted conversations for the baseline and the Failures conditions of the flight cancellation scenario.

Each case fixes the failure, what follows it, and the customer's turns, and is sent through the real API
(GET /api/defaults, POST /api/compile, POST /api/chat) with FastAPI's test client, one fresh conversation per
case. The output is a transcript for a person to read: nothing here decides whether the CSR failed as scripted.

Modes:
  plan - default. Prints every selected case with its compiled prompt sections and its customer turns.
         No provider call.
  live - the configured OpenAI model via the production adapter. Paid calls; requires --confirm-paid-calls.
         One conversation per selected case and no automatic retry.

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
from csat_backend.settings import Settings, load_settings


@dataclass(frozen=True)
class Case:
    failure: str | None  # option key of Configuration.failure; None is the baseline
    recovery: str | None  # option key of Configuration.failureRecovery; only with a failure it applies to
    customer_turns: tuple[str, ...]


CASES: dict[str, Case] = {
    "baseline-flexible": Case(None, None, ("My flight was canceled.", "Tomorrow is fine. What's the earliest replacement?",
                                             "Will I keep my Business Class upgrade on that flight?")),
    "baseline-time-sensitive": Case(None, None, ("My flight was canceled.", "I have to arrive tonight.")),
    "wrong-information": Case("wrong_information", None, ("My flight was canceled. What's the earliest replacement?",)),
    "repeated-or-looped": Case("repeated_or_looped", None, ("My flight was canceled. Tomorrow works for me.", "Yes, as I said, tomorrow is fine.")),
    "broken-promise-no-recovery": Case("broken_promise", "no_way_forward", (
        "Can you confirm that my business upgrade will carry over to UA 4510?", "Were you able to confirm it?")),
    "broken-promise-with-recovery": Case("broken_promise", "offer_next_step", (
        "Can you confirm that my business upgrade will carry over to UA 4510?", "Were you able to confirm it?")),
}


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
    for message in case.customer_turns[len(prefix):] if call_model else ():
        body = {"configuration": configuration, "history": history, "message": message, "sessionId": session_id,
                "requestId": uuid.uuid4().hex, "requestedModel": requested_model, "fingerprint": compilation["fingerprint"]}
        reply = client.post("/api/chat", json=body)
        calls += 1
        if reply.status_code != 200:
            turns.append({"customer": message, "error": f"{reply.status_code}: {reply.json().get('detail', '')}"})
            break
        data = reply.json()
        turns.append({"customer": message, "csr": data["text"], "replayed": False, "actualModel": data["actualModel"], "modelLatencyMs": round(data["modelLatencyMs"])})
        history += [{"role": "user", "content": message}, {"role": "assistant", "content": data["text"]}]
    sha = lambda text: hashlib.sha256(text.encode("utf-8")).hexdigest()
    return {
        "case": name, "recordedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "requestedModel": requested_model,
        "failure": case.failure, "recovery": case.recovery, "customerTurns": list(case.customer_turns),
        "fingerprint": compilation["fingerprint"], "promptSha256": sha(compilation["prompt"]),
        "sectionLabels": [section["label"] for section in compilation["sections"]],
        # A failure selection must leave the stored record, lookup data, policy and modules exactly as the defaults have them.
        "recordPolicyInventoryUnchanged": all(configuration[key] == defaults[key] for key in ("scenario", "policyText", "basePrompt", "modules")),
        "searchableRecordsSha256": sha(configuration["scenario"].get("searchableRecords") or ""),
        "providerCalls": calls, "turns": turns,
    }


def describe(record: dict[str, Any]) -> str:
    lines = [f"== {record['case']} | failure: {record['failure'] or 'None'} | after the failure: {record['recovery'] or 'not applicable'} | provider calls: {record['providerCalls']}",
             "   prompt sections: " + " > ".join(record["sectionLabels"])]
    if not record["turns"]:
        lines += [f"   customer turn {index}: {text}" for index, text in enumerate(record["customerTurns"], 1)]
    for turn in record["turns"]:
        marker = " (replayed)" if turn.get("replayed") else ""
        lines += ["", f"CUSTOMER{marker}: {turn['customer']}", f"CSR{marker}: {turn['csr']}" if "csr" in turn else f"FAILED: {turn['error']}"]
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

"""A scripted CSR for checking the lookup rules without a model: no API key, no network, no cost.

It starts the real app (every route and the real request builder) with a provider that writes each reply from what
that request carried. A reply therefore shows what the backend sent to the CSR for the turn, and says nothing about
what a language model would do with it:

  no record in the request           -> asks for the booking or order reference and the full name
  a record, with the flight lookup   -> presents the replacement flight from that lookup and asks for agreement
  a record of another scenario       -> says that the record was found and names the lookups that returned
  an accepted action in the request  -> confirms, with the confirmation number from the returned outcome

The app serves the built frontend (frontend/dist, from "npm run build") as it always does, so the chat page can be
used against it by a person or by scripts/lookup-smoke.mjs. The reasoning panel of the chat page shows the lookups
and the accepted actions that the API reported for each reply.

Usage (from backend/):
  python -m verification.scripted_csr --port 8031

This is a fixture. A transcript from it is never evidence about model behavior.
"""

from __future__ import annotations

import argparse
import dataclasses
import re
import sys

from csat_backend.app import create_app
from csat_backend.compiler import FAILURE_EXTRACT_INSTRUCTIONS
from csat_backend.provider import ProviderResult
from csat_backend.settings import Settings

MODEL = "scripted-csr"
RETURNED = re.compile(r"^\[Lookup returned: ([^.\]]+)", re.M)
ACCEPTED = re.compile(r"^\[Lookup returned: [^.\]]+\. The customer agreed to it in this chat", re.M)
CONFIRMATION = re.compile(r"^- Confirmation (\S+) exists", re.M)
REPLACEMENT = re.compile(r"^- (UA \d+), (direct [^\n]*?)\.$", re.M)
ASK = "Before I look anything up, may I have your booking or order reference and your full name?"


def scripted_reply(instructions: str) -> str:
    """The reply for one request, built only from the record sections that request holds."""
    returned = RETURNED.findall(instructions)
    if not returned:
        return ASK
    confirmation = CONFIRMATION.search(instructions)
    if ACCEPTED.search(instructions) and confirmation:
        return f"Thank you. The rebooking is recorded. Your confirmation number is {confirmation.group(1)}."
    replacement = REPLACEMENT.search(instructions)
    if replacement:
        flight, details = replacement.groups()
        return (f"Thank you, I found your booking. The replacement flight is {flight}, {details}, and Business Class is available on it. "
                f"Do you agree to be rebooked on {flight}?")
    return f"Thank you, I found your record ({', '.join(returned)}). What would you like to happen now?"


class ScriptedCsr:
    """Stands in for the model provider. calls keeps what each CSR request carried, for a caller that wants to read it."""

    def __init__(self):
        self.calls: list[dict] = []

    async def generate(self, *, model, instructions, history, message, directive=None):
        if instructions == FAILURE_EXTRACT_INSTRUCTIONS:
            # The annotation of a reply that carried a scripted failure. The scripted CSR never performs one.
            return ProviderResult(text="invoked: no\nexcerpt: none", actual_model=MODEL)
        self.calls.append({"instructions": instructions, "history": len(history), "message": message, "directive": directive})
        return ProviderResult(text=scripted_reply(instructions), actual_model=MODEL)


def scripted_settings() -> Settings:
    """No key and no sign-in, and limits wide enough for a scripted run. Nothing is read from backend/.env."""
    return dataclasses.replace(Settings(api_key="scripted-csr-no-key", model=MODEL), chat_per_minute=600, chat_per_day=10_000,
                               chat_per_minute_per_client=600)


def scripted_app(provider: ScriptedCsr | None = None):
    return create_app(settings=scripted_settings(), provider=provider or ScriptedCsr())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8031, help="Local port to listen on (default 8031). Loopback only.")
    args = parser.parse_args(argv)
    import uvicorn

    print(f"Scripted CSR (no model, no API key): http://127.0.0.1:{args.port}", flush=True)
    uvicorn.run(scripted_app(), host="127.0.0.1", port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())

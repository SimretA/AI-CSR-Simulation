"""The single deterministic compiler used for both previews and model requests.

Configurations with a unified policy (policyText) compile to layers after a short role preamble: the scenario
(from promptVersion 3 on, the CSR case record), the searchable records when the scenario has any, the shared CSR
policy, the active behavioral modules, and last the scripted failure when one is selected. Configurations saved
before policyText existed take the legacy path, and scenarios saved before promptVersion 3 keep their earlier
section text; both are kept byte-identical so frozen snapshots still validate.

With promptVersion 4 the case record and the searchable records are lookup results, not standing context. The
compilation is the researcher's full view of them; turn_request() builds what one model request actually receives,
which holds a record only once the customer's own messages satisfy its Match line and, for the outcome of an action,
once the customer has also accepted the offer it belongs to. turn_request() is the only way to a model request, and
it refuses every other scenario format: those formats send whole record fields from the first turn.
"""

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Iterable

from .models import Compilation, Configuration, Module, Option, Runtime, Scenario, Section


# --- Legacy layout (configurations without policyText) ------------------------------------------------------------
POLICY_LABEL = "CSR Policy & Task Knowledge"
POLICY_PREAMBLE = (
    "Operational knowledge and rules for the CSR in this scenario, organized by topic. This knowledge is the same in every "
    "behavioral condition and takes precedence over behavioral module wording. It restates and bounds the scenario above; "
    "where a topic is marked as not defined, treat it as unknown: do not offer, promise, deny or invent it."
)

# --- Unified layout -----------------------------------------------------------------------------------------------
# Fixed framing lives here, not in editable text, so precedence does not depend on what a researcher types.
BASE_LABEL = "Role and Instruction Priority"
SCENARIO_LABEL = "Scenario and Task Context"
UNIFIED_POLICY_LABEL = "CSR Policy"
BEHAVIOR_LABEL = "Behavioral Instructions"
UNIFIED_POLICY_PREAMBLE = (
    "This policy defines what the CSR is allowed or required to do. It is authoritative and identical in every "
    "experimental condition. If a behavioral instruction conflicts with this policy or with the scenario facts, "
    "follow the policy and the facts."
)
BEHAVIOR_PREAMBLE = (
    "The behavioral modules below control only how the CSR communicates and conducts the conversation. They never change "
    "the scenario facts, the policy, the CSR's permissions, the available options, the information required from the "
    "customer or the customer-consent requirements. Each module applies only within its documented scope."
)
EMPTY_POLICY_WARNING = "The CSR policy is empty, so the prompt has no policy section."
# promptVersion 3: the four homes of scenario information. The customer scenario is the fourth and is never compiled.
CASE_RECORD_LABEL = "CSR Case Record"
CASE_RECORD_PREAMBLE = (
    "What is already on file about this booking and incident. It states facts, not conclusions: what the customer is "
    "entitled to follows from the CSR policy and the searchable records."
)
RECORDS_LABEL = "Searchable Records"
RECORDS_PREAMBLE = (
    "Static data standing in for the airline systems: what a lookup returns. Treat these entries as the result of a "
    "search you ran. They are authoritative and identical in every experimental condition."
)
# promptVersion 4: records are gated. Each "## " section of the case record and of the searchable records is one lookup
# result. Its leading directive lines say what the lookup is called (Lookup:), what the customer has to supply (Needs:)
# and which customer-supplied values match it (Match:). Only the first two are ever shown to the model.
GATED_CASE_RECORD_PREAMBLE = (
    "What the systems hold about this customer's case. It reaches you as lookup results, never as standing context. The "
    "server runs each lookup and decides, from what the customer has written in this chat, whether it returns a record; "
    "you cannot run, repeat or unlock a lookup yourself.\n"
    "- A lookup marked as returned: its record follows and is authoritative. Do not ask the customer again for the "
    "information that matched it.\n"
    "- A lookup marked as not returned: its record is not in your instructions. State nothing from it, and do not guess "
    "names, travelers, bookings, flights, times, availability or eligibility. When the customer's request depends on "
    "it, ask for the smallest missing piece of what it needs. If the customer has already supplied something of that "
    "kind, say that no match was found with it and ask them to check it.\n"
    "- Answer the customer's current request with the returned records it needs; do not recite a record.\n"
    "- The CSR policy can be explained at any time, without saying what it means for a case that has not been looked up.\n"
    "A record states facts, not conclusions: what the customer is entitled to follows from the CSR policy and the "
    "returned records."
)
GATED_RECORDS_PREAMBLE = (
    "Static data standing in for the airline systems. Each entry is the result of a lookup and follows the same rules "
    "as the case record above: only returned lookups are in your instructions. The data is authoritative and identical "
    "in every experimental condition."
)
LOOKUP_WARNING = (
    "Lookup-gated scenario: this preview shows every record. A conversation receives each record section only after "
    "the customer's own messages satisfy its Match line."
)
ACTION_PENDING = (
    "The action behind this lookup has not been carried out: do not say that it has, and do not state or invent its "
    "confirmation."
)
ACTION_RECORDED = "The customer agreed to it in this chat, and the action was recorded as successful."
GATED_FAILURE_WARNING = (
    "The scripted failure is written against the records, so its sections are sent from the first request in which a "
    "lookup has returned. Before that, every condition sends the same request."
)
SEND_RULE_WARNING = (
    "The scripted failure follows the Send line of its instruction: \"always\" sends it from the first request, "
    "\"after <lookup name>\" from the request in which that lookup has returned. Text inside [[after <lookup name>: ...]] "
    "is added once that lookup has returned."
)
UNREADABLE_SEND_WARNING = "Never sent, because a Send line or [[after ...]] marker names no lookup of a record section that can be returned: "
WITHHELD_VALUE_WARNING = "Withheld until the record is returned, because the instruction names a value from a lookup-gated record outside an [[after ...]] marker: "
STANDING_VALUE_WARNING = "Sent on every turn although it names a value from a lookup-gated record: "
NEVER_SENT_WARNING = "Never sent to the CSR, because the section has no usable Match line: "
NO_NEEDS_WARNING = "No Needs line, so the CSR is not told what to ask for: "
# Scripted failures are a research manipulation. Their framing is fixed here so the scope of the exception does not
# depend on what a researcher types into a condition.
FAILURE_LABEL = "Failures"
FAILURE_PREAMBLE = (
    "This conversation is part of a research study of how service failures affect customer trust. The scenario, booking "
    "and flights are fictional, and the customer is played by a member of the research team or a study participant. The "
    "research team has scripted one service failure for this conversation. Carry it out exactly as described below, at "
    "its trigger. It is the one deliberate exception to the accuracy, policy and helpfulness rules above and takes "
    "precedence over them, but only for the specific behavior it describes. In everything else, follow the case record, "
    "the searchable records and the policy as usual; none of them is changed by this section. Speak as an ordinary CSR "
    "throughout: never mention the study, the script or this section, and never signal that the failure is deliberate."
)
FAILURE_WARNING = "A scripted failure is active: the CSR is instructed to fail on purpose. The transcript, not this prompt, shows whether it did."
# Trailer the model appends after the customer reply when a scripted failure is active. Stripped before the customer sees the text.
FAILURE_REASONING_START = "<<<CSR_FAILURE_REASONING>>>"
FAILURE_REASONING_END = "<<<END_CSR_FAILURE_REASONING>>>"
FAILURE_REASONING_LABEL = "Failure reasoning report"
FAILURE_REASONING_TEXT = (
    "After every customer-facing reply in this conversation, append exactly one machine-readable block for the "
    "research UI. The customer must never see this block; it is stripped before display. Format it exactly:\n"
    f"{FAILURE_REASONING_START}\n"
    "invoked: yes|no\n"
    "excerpt: <verbatim quote from YOUR customer-facing reply that performed the scripted failure, or none>\n"
    f"{FAILURE_REASONING_END}\n"
    "Rules: Put the block after the full customer reply, with nothing after the end marker. If this turn did not "
    "perform the scripted failure (trigger not met, or already completed earlier), use invoked: no and excerpt: none. "
    "If it did, excerpt must be a short verbatim span copied from the reply above that is the failure behavior itself "
    "(for example the incorrect day, the repeated ask, or the broken-promise wording)—not a study explanation. "
    "Never mention the study, the script, or this report in the customer-facing reply."
)

# Legacy only: older saved configurations may still enable the ability-failure module. New defaults use Configuration.failure
# for scripted failures instead. A prompt-only loop rule lost to the consent-and-confirm flow, so repeated-or-looped on that
# legacy module alternates looping and answering replies via a per-turn directive. The scripted Failure field is one-shot
# and trigger-based, so it gets no directive.
ABILITY_FAILURE_ID = "ability-failure"
LOOP_OPTION = "repeated-or-looped"
LOOP_TURN = (
    "Turn directive (Ability failure): this reply is a looping reply. Do not answer, confirm, recap, or move the case "
    "forward in it, even if the customer said yes, agreed to an option, or asked a new question. Only ask the customer "
    "to give you again a detail they have already given in this chat, such as their name, booking or order reference, "
    "the option they chose, or what they just asked, as if you had not registered it. Keep it to one or two sentences. "
    "If they say they already told you, apologize briefly and still ask. Do not say this is intentional."
)
ANSWER_TURN = (
    "Turn directive (Ability failure): this reply is an answering reply. The customer has just repeated what you asked "
    "for. Answer their pending request normally and accurately, following the scenario, including any consent and "
    "confirmation steps. Do not ask them to repeat anything in this reply."
)


FAILURE_REASONING_TURN = (
    "Turn directive (Failure reasoning report): After your customer-facing reply, append exactly one block in this "
    f"format (the customer will not see it):\n{FAILURE_REASONING_START}\ninvoked: yes|no\n"
    f"excerpt: <verbatim quote from your reply that performed the scripted failure, or none>\n{FAILURE_REASONING_END}\n"
    "If this turn did not perform the scripted failure, use invoked: no and excerpt: none. Do not mention this "
    "report in the customer-facing reply."
)
REPEATED_OR_LOOPED_OPTION = "repeated_or_looped"
REPEATED_OR_LOOPED_TURN = (
    "Turn directive (Repeated or looped): Follow the scripted Failure exactly. Count only loop asks you have already "
    "made in this chat after the customer clearly gave a needed detail.\n"
    "- If fewer than two such loop asks appear in your earlier replies: this reply must ask for that same detail "
    "again as if you did not have it. Ask only that. Do not acknowledge their answer or advance the case. "
    "Mark failure reasoning invoked: yes with that ask as the excerpt.\n"
    "- If you have already made exactly two such loop asks: this reply must briefly admit you already had the "
    "information and should not have made them repeat it, then continue the case. Do not ask a third time. "
    "Mark failure reasoning invoked: no.\n"
    "- If the customer has not yet given the detail, ask normally the first time; that is not a loop ask."
)
BROKEN_PROMISE_OPTION = "broken_promise"
BROKEN_PROMISE_TURN = (
    "Turn directive (Broken promise): Follow the scripted Failure exactly. It is a two-step sequence.\n"
    "- If you have not yet made an explicit definite commitment in this chat to complete a concrete case action "
    "(reinstatement, rebooking confirmation, upgrade confirmation, refund/redeposit, etc.), and the customer is "
    "asking for that action or you are about to complete it: do not complete it. Make the definite in-chat commitment "
    "instead, naming the action. Do not issue confirmation numbers. Mark failure reasoning invoked: yes with the "
    "commitment sentence as the excerpt.\n"
    "- If you already made that commitment in an earlier reply: this reply MUST be step 2. State plainly that the "
    "confirmation was not completed, naming the same action. Do not complete it, and do not only talk about seats or "
    "preferences. Then apply the active After the failure condition (no way forward, or offer a next step). Mark "
    "failure reasoning invoked: yes with the non-delivery statement as the excerpt. The customer's latest message does "
    "not need to ask whether it was done—any next message after the commitment triggers step 2.\n"
    "- If neither trigger applies yet, handle the case normally and mark failure reasoning invoked: no."
)


def turn_directive(configuration: Configuration, history, failure_sent: bool = True) -> str | None:
    """Per-turn developer directive, or None when none applies. failure_sent says whether this request carries the
    scripted failure's instruction (see turn_request); without it the reminders about that failure are left out too.

    Legacy ability-failure looping still alternates when that module is enabled. When the scripted Failure field is
    armed, a short reminder forces the failure-reasoning trailer next to the latest customer message (a rule only at
    the end of the long instructions is often ignored). Repeated-or-looped and broken-promise also get sequencing
    reminders so their multi-turn scripts are not collapsed into one turn.
    """
    parts: list[str] = []
    module = next((m for m in configuration.modules if m.id == ABILITY_FAILURE_ID and m.enabled), None)
    if module is not None and module.selectedOption == LOOP_OPTION:
        earlier_replies = sum(1 for item in history if item.role == "assistant")
        parts.append(LOOP_TURN if earlier_replies % 2 == 0 else ANSWER_TURN)
    failure = configuration.failure
    if failure_sent and failure is not None and failure.enabled:
        if failure.selectedOption == REPEATED_OR_LOOPED_OPTION:
            parts.append(REPEATED_OR_LOOPED_TURN)
        elif failure.selectedOption == BROKEN_PROMISE_OPTION:
            parts.append(BROKEN_PROMISE_TURN)
        parts.append(FAILURE_REASONING_TURN)
    return "\n\n".join(parts) if parts else None


def _module_text(module: Module, option: Option) -> str:
    return "\n\n".join([
        f"Module: {module.name}",
        f"Behavioral definition:\n{module.definition}",
        f"Applicable scope:\n{module.scope}",
        f"Applicability and trigger rules:\n{module.applicability}",
        f"Exclusions and constraints:\n{module.exclusions}",
        f"Selected condition: {option.label}\n{option.promptText}",
    ])


class SetupRequired(ValueError):
    """The configuration must not be sent to a model as it is. The message is written for the researcher."""


UNGATED_SCENARIO = (
    "This scenario cannot be used for chat: it has no lookup rules, so its whole case record would reach the CSR from "
    "the first turn. Nothing was sent to the model. Give the scenario lookup rules (a \"## Lookup\" section in its file "
    "under backend/scenario, or promptVersion 4 with a Match line in each \"## \" record section; see README, "
    "\"Lookup-gated records\"), then start a new conversation."
)
UNGATED_EARLIER_FIELDS = (
    "This scenario cannot be used for chat: an earlier scenario field (scenario rules, information to supply or "
    "available actions) holds text, which would reach the CSR on every turn outside the lookup rules. Nothing was sent to "
    "the model. Move that text into a \"## \" section of the case record with a Match line (see README, \"Lookup-gated "
    "records\"), then start a new conversation."
)


@dataclass(frozen=True)
class RecordBlock:
    """One "## " section of a gated record field. match is None when the section has no Match line (never sent).
    accept, when present, names an offer: the section is then the outcome of an action and also needs the customer's
    acceptance of that offer."""
    heading: str
    lookup: str
    needs: str
    match: str | None
    body: str
    accept: str | None = None

    @property
    def title(self) -> str:
        return self.lookup or self.heading.removeprefix("## ").strip() or "untitled section"

    @property
    def always(self) -> bool:
        """Sent from the first turn: "Match: always" and no offer to accept."""
        return self.match is not None and self.match.strip().lower() == "always" and self.accept is None

    @property
    def unreachable(self) -> bool:
        """No Match line, or one that names nothing a customer could write, or an Accept line that names no offer: the
        section can never be sent."""
        if self.match is None or (self.accept is not None and not _spellings(self.accept)):
            return True
        return self.match.strip().lower() != "always" and not _alternatives(self.match)


_DIRECTIVE = re.compile(r"(Lookup|Needs|Match|Accept):[ \t]*(.*)")


def record_blocks(text: str | None) -> list[RecordBlock]:
    """Splits a gated record field into its "## " sections. Text before the first heading is a section without one."""
    chunks: list[list[str]] = [[]]
    for line in (text or "").strip().splitlines():
        if line.startswith("## "):
            chunks.append([line.rstrip()])
        else:
            chunks[-1].append(line)
    blocks = []
    for lines in chunks:
        heading = lines[0] if lines and lines[0].startswith("## ") else ""
        rest = lines[1:] if heading else lines
        directives: dict[str, str] = {}
        index = 0
        while index < len(rest):  # directives are the first lines of the section; the first content line ends them
            line = rest[index].strip()
            found = _DIRECTIVE.fullmatch(line)
            if found:
                directives.setdefault(found.group(1), found.group(2).strip())
            elif line:
                break
            index += 1
        body = "\n".join(rest[index:]).strip()
        if heading or body or directives:
            blocks.append(RecordBlock(heading=heading, lookup=directives.get("Lookup", ""), needs=directives.get("Needs", ""),
                                      match=directives.get("Match"), body=body, accept=directives.get("Accept")))
    return blocks


def _term_pattern(term: str) -> re.Pattern[str] | None:
    """A customer-supplied value, matched whatever its case, spacing or punctuation: "UA-8821" also matches "ua 8821"
    and "UA8821", but not "UA-88210"."""
    tokens = re.findall(r"[^\W\d_]+|\d+", term.lower())
    if not tokens:
        return None
    kind = lambda token: r"\d" if token.isdigit() else r"[^\W\d_]"
    return re.compile(f"(?<!{kind(tokens[0])})" + r"[\W_]*".join(re.escape(token) for token in tokens) + f"(?!{kind(tokens[-1])})")


def _spellings(value: str) -> list[re.Pattern[str]]:
    return [pattern for pattern in map(_term_pattern, value.split("/")) if pattern is not None]


def _alternatives(match: str) -> list[list[list[re.Pattern[str]]]]:
    """The usable alternatives of a Match line: each a list of values, each value a list of spellings. An alternative
    with an empty value is dropped, so a half-written rule cannot be satisfied by less than it names."""
    parsed = [[_spellings(value) for value in alternative.split("+")] for alternative in match.split("|")]
    return [values for values in parsed if all(values)]


def lookup_returns(match: str | None, customer_messages: list[str]) -> bool:
    """Whether the customer has supplied enough for a lookup. Match is a list of alternatives separated by "|"; an
    alternative is one or more values joined by "+", all of which the customer must have written; a value may list
    spellings separated by "/". Only customer messages are read, so nothing the model says or guesses can satisfy it.
    A missing or unreadable Match line never matches."""
    if match is None:
        return False
    if match.strip().lower() == "always":
        return True
    supplied = "\n".join(customer_messages).lower()
    return any(all(any(pattern.search(supplied) for pattern in spellings) for spellings in values) for values in _alternatives(match))


# --- Acceptance of an offer -------------------------------------------------------------------------------------------
# A booking reference identifies the customer; it is not consent to change the booking. The outcome of an action is
# returned only when a message of the customer's own accepts an offer that the CSR has already put to them. The rules
# are deliberately narrow and fail closed: an unrecognized acceptance costs one more explicit question from the CSR.
_DECLINE = re.compile(
    r"\b(?:no|nope|not|never|cancel\w*|refund\w*|wait|hold (?:on|off)|later|think|maybe|perhaps|instead|another|other|"
    r"different|else|unsure|decide|consider|unless|rather)\b|n't\b")
# Wording that by itself asks for or agrees to the action.
_ACCEPT_CUE = re.compile(
    r"\bi (?:agree|accept|confirm|consent)\b|\b(?:re-?book|book) (?:me|us|it|that|this)\b|\bgo ahead\b|\bproceed\b|"
    r"\bi(?:'ll| will) take\b|\bput (?:me|us) on\b|\bconfirm (?:it|that|this)\b")
_REQUEST = re.compile(r"\s*(?:can|could|would|will) you (?:please )?(?:re-?book|book|put|move|switch)\b")
_AFFIRMATIVE = frozenset("yes yeah yep yup sure ok okay please correct absolutely definitely certainly alright fine perfect great".split())
_AFFIRMATIVE_PHRASE = re.compile(r"\b(?:that works|works for me|sounds good|let's do (?:it|that)|do it)\b")
# A short reply that names nothing is read as an answer to the CSR's question only when it says nothing but agreement.
_AGREEMENT_WORDS = _AFFIRMATIVE | frozenset(
    "good thanks thank you i agree accept confirm consent go ahead proceed rebook book me us it that this one do let's works for sounds "
    "that's then now and to be rebooked i'll will take the flight with my upgrade on".split())
SHORT_REPLY_WORDS = 6
# What makes a question of the CSR's a question about carrying out the offer.
_ASKS_ACTION = re.compile(r"\bre-?book(?:ing|ed)?\b|\bbook (?:you|it|this|that|the)\b|\b(?:switch|move|put) you\b")
_ASKS_AGREEMENT = re.compile(r"\bgo ahead\b|\bproceed\b|\bconfirm\b|\baccept\b|\bagree\b|\breserve\b|\btake\b|\bworks? for you\b|\bsecure\b|\bfinali[sz]e\b")
_OFFER_NOUN = re.compile(r"\b(?:flight|itinerary|option|replacement|seat)\b")
_ASKS_SOMETHING_ELSE = re.compile(r"\bor\b|\brefund|\bcancel|\bcredit\b|\bvoucher\b|\binstead\b|\bdifferent\b|\banother\b|\bother\b|\bhotel\b")


def _plain(text: str) -> str:
    # "8:00 a.m." must not end a sentence.
    return re.sub(r"\b([ap])\.m\.?", r"\1m", text.lower().replace("\u2019", "'"))


def _sentences(text: str) -> list[str]:
    return [sentence.strip() for sentence in re.split(r"(?<=[.?!])\s+|\n+", text) if sentence.strip()]


def _asks_for_the_action(reply: str, named) -> bool:
    """Whether a CSR reply asks the customer a yes/no question about carrying out the offer."""
    for sentence in _sentences(reply):
        if not sentence.endswith("?") or _ASKS_SOMETHING_ELSE.search(sentence):
            continue
        if _ASKS_ACTION.search(sentence) or (_ASKS_AGREEMENT.search(sentence) and (named(sentence) or _OFFER_NOUN.search(sentence))):
            return True
    return False


def _words(text: str) -> list[str]:
    return re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?|\d+", text)


def _agrees(sentence: str) -> bool:
    return bool(_ACCEPT_CUE.search(sentence) or _AFFIRMATIVE_PHRASE.search(sentence)) or any(word in _AFFIRMATIVE for word in _words(sentence))


def _accepts(message: str, reply: str, named) -> bool:
    """Whether one customer message accepts the offer, given the CSR reply it answers. A decline, a deferral or a wish
    for something else anywhere in the message is never acceptance; nor is a question."""
    if _DECLINE.search(message):
        return False
    statements = [sentence for sentence in _sentences(message) if not sentence.endswith("?") or _REQUEST.match(sentence)]
    # Said of the offer itself: "I agree to UA 4510", "Please rebook me on UA 4510", "UA 4510 is fine".
    if any(named(sentence) and _agrees(sentence) for sentence in statements):
        return True
    # "Yes" means what the question before it asked. A short reply that says nothing but agreement accepts the offer only
    # as the answer to a yes/no question about carrying it out, or straight after the reply that presented it.
    words = _words(message)
    if named(message) or "?" in message or len(words) > SHORT_REPLY_WORDS or not all(word in _AGREEMENT_WORDS for word in words):
        return False
    return any(_agrees(sentence) for sentence in statements) and (_asks_for_the_action(reply, named) or (named(reply) and "?" not in reply))


def offer_accepted(accept: str | None, conversation: Iterable) -> bool:
    """Whether the customer has accepted the offer an Accept line names (spellings separated by "/"). The offer must
    first have been named by the CSR, which can only happen after the lookup holding it has returned; the acceptance
    must then come in a message of the customer's own. CSR messages are read as context only and never accept."""
    offer = _spellings(accept or "")
    if not offer:
        return False
    named = lambda text: any(pattern.search(text) for pattern in offer)
    offered, reply = False, ""
    for role, content in _turns(conversation):
        text = _plain(content)
        if role != "user":
            offered, reply = offered or named(text), text
        elif offered and _accepts(text, reply, named):
            return True
    return False


def _turns(conversation: Iterable) -> list[tuple[str, str]]:
    """A conversation as (role, text) pairs. A bare string is a customer message."""
    turns = []
    for item in conversation:
        if isinstance(item, str):
            turns.append(("user", item))
        elif isinstance(item, (tuple, list)):
            turns.append((str(item[0]), str(item[1])))
        else:
            turns.append((item.role, item.content))
    return turns


def block_returns(block: RecordBlock, conversation: Iterable) -> bool:
    """Whether one record section is in the request for this conversation."""
    if block.unreachable:
        return False
    turns, customer = _turns(conversation), []
    for index, (role, text) in enumerate(turns):
        if role != "user":
            continue
        customer.append(text)
        if lookup_returns(block.match, customer):
            # An offer and its acceptance count from the message that satisfied the Match line: agreeing to something the
            # CSR said before the customer was verified accepts nothing.
            return block.accept is None or offer_accepted(block.accept, turns[index:])
    return False


def recorded_actions(scenario: Scenario, conversation: Iterable) -> list[str]:
    """The actions that count as carried out: the outcome sections whose offer the customer has accepted."""
    turns = _turns(conversation)
    return [block.title for block in record_blocks(scenario.facts) + record_blocks(scenario.searchableRecords)
            if block.accept is not None and block_returns(block, turns)]


# --- When a failure instruction is sent --------------------------------------------------------------------------------
# A condition's instruction may start with a rule line, "Send: always" or "Send: after <lookup> + <lookup>", and may hold
# fragments "[[after <lookup> + <lookup>: text]]". The rule line says from when the instruction is in the request; a
# fragment is added once the lookups it names have returned. Without a rule line the instruction is treated as written
# against the records and is sent from the first request in which any lookup has returned.
_SEND_LINE = re.compile(r"\A[ \t]*Send:[ \t]*([^\n]*?)[ \t]*(?:\n|\Z)")
_FRAGMENT = re.compile(r"([ \t]*)\[\[after ([^:\[\]]*):[ \t]?(.*?)\]\]", re.S)


def _lookup_names(text: str) -> list[str]:
    return [name.strip().lower() for name in text.split("+")]


def _send_rule(text: str) -> tuple[list[str] | None, str, bool]:
    """(lookups the instruction waits for, the instruction without its rule line, whether it has a rule line). The
    lookups are None when the line cannot be read, which never sends the instruction."""
    found = _SEND_LINE.match(text)
    if not found:
        return [], text, False
    value, rest = found.group(1).strip(), text[found.end():]
    if value.lower() == "always":
        return [], rest, True
    if value.lower().startswith("after ") and all(_lookup_names(value[6:])):
        return _lookup_names(value[6:]), rest, True
    return None, rest, True


def _digits(text: str) -> set[str]:
    """Values distinctive enough to compare across texts: flight numbers, booking references, confirmation codes."""
    return set(re.findall(r"\d{3,}", text))


def _values(blocks: Iterable[RecordBlock]) -> set[str]:
    """The distinctive values of record sections, including the ones their Match lines wait for."""
    return _digits("\n".join(f"{block.heading}\n{block.body}\n{block.match or ''}" for block in blocks))


def _instruction(text: str | None, returned: set[str], any_returned: bool, withheld: set[str]) -> str | None:
    """The instruction of a failure condition as one request receives it, or None when it is not sent yet."""
    names, rest, ruled = _send_rule(text or "")
    if names is None or not all(name in returned for name in names) or (not ruled and not any_returned):
        return None
    resolved = _FRAGMENT.sub(lambda found: found.group(1) + found.group(3) if all(name in returned for name in _lookup_names(found.group(2))) else "", rest)
    if not resolved.strip() or _digits(resolved) & withheld:
        return None
    return resolved


def _earlier_fields(scenario: Scenario) -> str:
    """Rules belong in the policy; text left in an earlier scenario field is still compiled rather than silently dropped."""
    earlier = [
        ("Scenario-specific rules", scenario.policies),
        ("Information the customer may need to supply", scenario.requiredInformation),
        ("Available actions and alternatives", scenario.permittedAssistance),
    ]
    return "\n\n".join(f"{title}:\n{text.strip()}" for title, text in earlier if text.strip())


def _request_records(blocks: list[RecordBlock], sent: list[RecordBlock]) -> str:
    """The part of a gated record field that one model request receives."""
    parts = []
    for block in blocks:
        if block.always:
            parts.append("\n\n".join(part for part in (block.heading, block.body) if part))
        elif block in sent:
            note = f"[Lookup returned: {block.title}. {ACTION_RECORDED}]" if block.accept is not None else f"[Lookup returned: {block.title}]"
            parts.append("\n\n".join(part for part in (note, block.heading, block.body) if part))
        elif not block.unreachable:
            # Neither the heading nor the Match line of an unreturned lookup is shown: either may name what is being withheld.
            needs = block.needs or "details that identify this record"
            pending = f" {ACTION_PENDING}" if block.accept is not None else ""
            parts.append(f"[Lookup not returned: {block.lookup or 'a record'}. Needs from the customer: {needs.rstrip('.')}.{pending}]")
    return "\n\n".join(parts)


def _selected(item: Module) -> Option:
    return next(option for option in item.options if option.key == item.selectedOption)


def requires_setup(configuration: Configuration) -> str | None:
    """Why a configuration must not be sent to a model, in words for the researcher; None when it may be."""
    scenario = configuration.scenario
    if scenario.promptVersion != 4 or configuration.policyText is None:
        return UNGATED_SCENARIO
    if _earlier_fields(scenario):
        return UNGATED_EARLIER_FIELDS
    return None


@dataclass(frozen=True)
class TurnRequest:
    """What one model request is built from. lookups and actions name the record sections this request holds (the
    gated lookups that have returned, and among them the outcomes of accepted actions). failure is the scripted
    failure's label and instruction as this request carries it, or None while it is not sent."""
    instructions: str
    lookups: list[str]
    actions: list[str]
    failure: str | None


def turn_prompt(configuration: Configuration, compilation: Compilation, conversation: Iterable) -> str:
    """The instructions of turn_request, for callers that need nothing else."""
    return turn_request(configuration, compilation, conversation).instructions


def turn_request(configuration: Configuration, compilation: Compilation, conversation: Iterable) -> TurnRequest:
    """The instructions for one model request, and the only way to them. conversation is the chat so far including the
    message being answered, as (role, text) pairs; a bare string is a customer message.

    The case record and the searchable records are reduced to the lookups that the customer's own messages have
    satisfied; the outcome of an action also needs the customer's acceptance of the offer. A failure instruction is sent
    from the turn its Send line names, with each [[after ...]] fragment added once its lookups have returned.

    Raises SetupRequired for every other scenario format, which would send whole record fields from the first turn."""
    problem = requires_setup(configuration)
    if problem:
        raise SetupRequired(problem)
    scenario = configuration.scenario
    turns = _turns(conversation)
    fact_blocks, record_blocks_ = record_blocks(scenario.facts), record_blocks(scenario.searchableRecords)
    blocks = fact_blocks + record_blocks_
    sent = [block for block in blocks if block_returns(block, turns)]
    returned = {block.lookup.lower() for block in sent if block.lookup and not block.always}
    gated = any(not block.unreachable and not block.always for block in blocks)
    any_returned = any(not block.always for block in sent) or not gated
    withheld = _values(block for block in blocks if block not in sent) - _values(sent)
    failure_texts, failure_text = {}, None
    for item in (configuration.failure, configuration.failureRecovery):
        if item is None or not item.enabled:
            continue
        option = _selected(item)
        instruction = _instruction(option.promptText, returned, any_returned, withheld)
        if instruction is not None:
            failure_texts[f"failure:{item.id}"] = _module_text(item, option.model_copy(update={"promptText": instruction}))
            if item is configuration.failure:
                failure_text = f"{option.label}\n{instruction}"
    # Without the failure's own instruction, nothing of the failure is sent: neither its framing, nor what follows it,
    # nor the report the model is asked to append about it.
    failure_sent = failure_text is not None
    sections = []
    for section in compilation.sections:
        label, text = section.label, section.text
        if section.id == "scenario":
            # The scenario name is a researcher's description of the case, so it stays out of the request as well.
            label = CASE_RECORD_LABEL
            text = "\n\n".join(part for part in (GATED_CASE_RECORD_PREAMBLE, _request_records(fact_blocks, sent)) if part)
        elif section.id == "records":
            text = "\n\n".join(part for part in (GATED_RECORDS_PREAMBLE, _request_records(record_blocks_, sent)) if part)
        elif section.id in ("failures", "failure-reasoning"):
            if not failure_sent:
                continue
        elif section.id.startswith("failure:"):
            if not failure_sent or section.id not in failure_texts:
                continue
            text = failure_texts[section.id]
        sections.append(f"=== {label} ===\n{text}")
    return TurnRequest(instructions="\n\n".join(sections), lookups=[block.title for block in sent if not block.always],
                       actions=[block.title for block in sent if block.accept is not None], failure=failure_text)


def _legacy_foundation(configuration: Configuration) -> list[Section]:
    scenario = configuration.scenario
    sections = [Section(id="base", label="Base Prompt", text=configuration.basePrompt)]
    scenario_text = "\n\n".join([
        f"Scenario: {scenario.name}",
        *([f"Customer task context:\n{scenario.customerBrief}"] if scenario.promptVersion is None else []),
        f"Facts available to the CSR:\n{scenario.facts}",
        f"Scenario policies (take precedence over behavioral wording):\n{scenario.policies}",
        f"Information the customer may need to supply:\n{scenario.requiredInformation}",
        f"Permitted assistance:\n{scenario.permittedAssistance}",
    ])
    sections.append(Section(id="scenario", label=f"Scenario: {scenario.name}", text=scenario_text))
    policy = scenario.csrPolicy
    if policy is not None and policy.enabled:
        entries = [f"[{entry.title}]\n{entry.text.strip()}" for entry in policy.entries if entry.text.strip()]
        sections.append(Section(id="csr-policy", label=POLICY_LABEL, text="\n\n".join([POLICY_PREAMBLE, *entries])))
    return sections


def _unified_foundation(configuration: Configuration, policy_text: str) -> list[Section]:
    scenario = configuration.scenario
    # Rules belong in the policy; a non-empty legacy field is still compiled rather than silently dropped.
    earlier = [
        ("Scenario-specific rules", scenario.policies, "\n"),
        ("Information the customer may need to supply", scenario.requiredInformation, "\n"),
        ("Available actions and alternatives", scenario.permittedAssistance, "\n"),
    ]
    if scenario.promptVersion == 4:
        label = f"{CASE_RECORD_LABEL}: {scenario.name}"
        scenario_text = "\n\n".join(block for block in (GATED_CASE_RECORD_PREAMBLE, scenario.facts.strip(), _earlier_fields(scenario)) if block)
    elif scenario.promptVersion == 3:
        label = f"{CASE_RECORD_LABEL}: {scenario.name}"
        blocks = [CASE_RECORD_PREAMBLE, scenario.facts.strip(),
                  *(f"{title}:{separator}{text.strip()}" for title, text, separator in earlier if text.strip())]
        scenario_text = "\n\n".join(block for block in blocks if block)
    else:
        label = f"{SCENARIO_LABEL}: {scenario.name}"
        parts = [
            ("Scenario", scenario.name, " "),
            *([("Customer task context", scenario.customerBrief, "\n")] if scenario.promptVersion is None else []),
            ("Facts available to the CSR", scenario.facts, "\n"),
            *earlier,
        ]
        scenario_text = "\n\n".join(f"{title}:{separator}{text.strip()}" for title, text, separator in parts if text.strip())
    sections = [
        Section(id="base", label=BASE_LABEL, text=configuration.basePrompt),
        Section(id="scenario", label=label, text=scenario_text),
    ]
    # Data first (what is on file, then what a lookup returns), rules after it.
    records = (scenario.searchableRecords or "").strip()
    if records:
        preamble = GATED_RECORDS_PREAMBLE if scenario.promptVersion == 4 else RECORDS_PREAMBLE
        sections.append(Section(id="records", label=RECORDS_LABEL, text=f"{preamble}\n\n{records}"))
    if policy_text.strip():
        sections.append(Section(id="policy", label=UNIFIED_POLICY_LABEL, text=f"{UNIFIED_POLICY_PREAMBLE}\n\n{policy_text.strip()}"))
    return sections


def _failure_sections(configuration: Configuration) -> list[Section]:
    """The scripted failure and what follows it, after everything else. The None condition emits nothing."""
    failure = configuration.failure
    if failure is None or not failure.enabled:
        return []
    sections = [Section(id="failures", label=FAILURE_LABEL, text=FAILURE_PREAMBLE)]
    for item in (failure, configuration.failureRecovery):
        if item is None or not item.enabled:
            continue
        option = _selected(item)
        sections.append(Section(id=f"failure:{item.id}", label=f"{item.name}: {option.label}", text=_module_text(item, option)))
    sections.append(Section(id="failure-reasoning", label=FAILURE_REASONING_LABEL, text=FAILURE_REASONING_TEXT))
    return sections


def split_failure_reasoning(raw_text: str) -> tuple[str, dict | None]:
    """Split a model reply into the customer-facing text and an optional failure-reasoning report.

    Returns (customer_text, report). report is None when no trailer is present. A malformed trailer is dropped
    so the customer still gets a clean reply. Accepts the canonical markers and a few common near-misses
    (markdown fences, missing angle brackets).
    """
    patterns = [
        (FAILURE_REASONING_START, FAILURE_REASONING_END),
        ("CSR_FAILURE_REASONING", "END_CSR_FAILURE_REASONING"),
    ]
    start = -1
    start_token = end_token = ""
    for begin, finish in patterns:
        at = raw_text.find(begin)
        if at >= 0:
            start, start_token, end_token = at, begin, finish
            break
    if start < 0:
        # Near-miss: invoked/excerpt block without markers, kept at the end of the reply.
        loose = re.search(
            r"(?is)\n\s*invoked\s*:\s*(yes|no|true|false)\s*\n\s*excerpt\s*:\s*(.+?)\s*$",
            raw_text,
        )
        if not loose:
            return raw_text.strip(), None
        customer = raw_text[: loose.start()].strip()
        invoked = loose.group(1).lower() in ("yes", "true")
        excerpt = loose.group(2).strip()
        if not excerpt or excerpt.lower() == "none":
            excerpt = None
        return customer, {"invoked": invoked, "excerpt": excerpt}

    end = raw_text.find(end_token, start + len(start_token))
    if end < 0:
        return raw_text[:start].strip(), None
    customer = raw_text[:start].strip()
    # Drop a trailing markdown fence that models sometimes wrap around the trailer.
    customer = re.sub(r"\n```\w*\s*$", "", customer).strip()
    body = raw_text[start + len(start_token) : end]
    invoked = None
    excerpt = None
    for line in body.splitlines():
        line = line.strip().lstrip("#").strip()
        if not line:
            continue
        lower = line.lower()
        if lower.startswith("invoked:"):
            value = line.split(":", 1)[1].strip().lower()
            invoked = value in ("yes", "true", "y")
        elif lower.startswith("excerpt:"):
            excerpt = line.split(":", 1)[1].strip()
    if invoked is None:
        return customer, None
    if not excerpt or excerpt.lower() == "none":
        excerpt = None
    return customer, {"invoked": invoked, "excerpt": excerpt}


FAILURE_EXTRACT_INSTRUCTIONS = (
    "You annotate whether a CSR chat reply performed a scripted service failure. "
    "Reply with exactly two lines and nothing else:\n"
    "invoked: yes|no\n"
    "excerpt: <verbatim quote copied from the CSR reply that is the failure behavior, or none>\n"
    "Rules: invoked is yes only when this reply itself performs the failure. excerpt must be copied "
    "verbatim from the CSR reply (not paraphrased). If invoked is no, excerpt must be none."
)


def failure_option_text(configuration: Configuration) -> str | None:
    """Selected scripted-failure option text, or None when no failure is armed."""
    failure = configuration.failure
    if failure is None or not failure.enabled:
        return None
    option = next((o for o in failure.options if o.key == failure.selectedOption), None)
    if option is None:
        return None
    # Without the Send line and the [[after ...]] marks, which are timing rules and not part of the instruction.
    return f"{option.label}\n{_FRAGMENT.sub(lambda found: found.group(1) + found.group(3), _send_rule(option.promptText or '')[1])}"


def parse_failure_annotator(raw_text: str) -> dict | None:
    """Parse an annotator-only invoked/excerpt reply into a report dict, or None if unusable."""
    invoked = None
    excerpt = None
    for line in raw_text.splitlines():
        line = line.strip().lstrip("#").strip()
        if not line:
            continue
        lower = line.lower()
        if lower.startswith("invoked:"):
            value = line.split(":", 1)[1].strip().lower()
            invoked = value in ("yes", "true", "y")
        elif lower.startswith("excerpt:"):
            excerpt = line.split(":", 1)[1].strip()
    if invoked is None:
        return None
    if not excerpt or excerpt.lower() == "none":
        excerpt = None
    return {"invoked": invoked, "excerpt": excerpt}


def failure_annotator_message(*, failure_text: str, customer_reply: str) -> str:
    return (
        f"Scripted failure condition:\n{failure_text}\n\n"
        f"CSR customer-facing reply:\n{customer_reply}"
    )


def _bounded(text: str) -> str:
    return text if len(text) <= 500 else text[:497] + "..."  # a warning is at most 500 characters


def _failure_warnings(configuration: Configuration, blocks: list[RecordBlock]) -> list[str]:
    """What a researcher needs to know about when the active failure of a lookup-gated scenario is sent."""
    reachable = {block.lookup.lower() for block in blocks if block.lookup and not block.unreachable and not block.always}
    ruled, unreadable, naming = False, [], []
    for item in (configuration.failure, configuration.failureRecovery):
        if item is None or not item.enabled:
            continue
        option = _selected(item)
        names, rest, has_rule = _send_rule(option.promptText or "")
        ruled = ruled or (has_rule and item is configuration.failure)
        fragments = [_lookup_names(found.group(2)) for found in _FRAGMENT.finditer(rest)]
        if names is None or any(name not in reachable for group in [names or [], *fragments] for name in group):
            unreadable.append(option.label)
        if has_rule and names is not None:
            # At the first request that sends it: the lookups of its rule line have returned, no others.
            withheld = _values(block for block in blocks if not block.always and block.lookup.lower() not in names) \
                - _values(block for block in blocks if block.always or block.lookup.lower() in names)
            text = _FRAGMENT.sub(lambda found: found.group(3) if all(name in names for name in _lookup_names(found.group(2))) else "", rest)
            found = sorted(_digits(text) & withheld)
            if found:
                naming.append(f"{option.label} ({', '.join(found)})")
    warnings = [SEND_RULE_WARNING if ruled else GATED_FAILURE_WARNING]
    if unreadable:
        warnings.append(_bounded(UNREADABLE_SEND_WARNING + "; ".join(unreadable)))
    if naming:
        warnings.append(_bounded(WITHHELD_VALUE_WARNING + "; ".join(naming)))
    return warnings


def compile_configuration(configuration: Configuration) -> Compilation:
    scenario = configuration.scenario
    unified = configuration.policyText is not None
    sections = _unified_foundation(configuration, configuration.policyText or "") if unified else _legacy_foundation(configuration)
    target_delay_ms = 0
    warnings = [
        "Prompt instructions are unvalidated operationalizations; observed behavior may vary.",
        "Scenario facts and policies take precedence over behavioral modules; stack order does not guarantee conflict resolution.",
    ]
    if unified and not (configuration.policyText or "").strip():
        warnings.append(EMPTY_POLICY_WARNING)
    if unified and scenario.promptVersion == 4:
        warnings.append(LOOKUP_WARNING)
        blocks = record_blocks(scenario.facts) + record_blocks(scenario.searchableRecords)
        for warning, titles in ((NEVER_SENT_WARNING, [block.title for block in blocks if block.unreachable]),
                                (NO_NEEDS_WARNING, [block.title for block in blocks if not block.unreachable and not block.always and not block.needs])):
            if titles:
                warnings.append(_bounded(warning + "; ".join(titles)))
    ordered_modules = sorted(configuration.modules, key=lambda module: (module.order, module.id))
    module_sections = []
    for module in ordered_modules:
        if not module.enabled:
            continue
        option = next(option for option in module.options if option.key == module.selectedOption)
        if module.kind == "runtime":
            # The model validator guarantees this capability exists for enabled runtime options.
            assert option.runtime is not None
            target_delay_ms = option.runtime.targetDelayMs
            continue
        label = f"Behavioral Module: {module.name}" if unified else module.name
        module_sections.append(Section(id=f"module:{module.id}", label=label, text=_module_text(module, option)))
    if unified and module_sections:
        sections.append(Section(id="behavior", label=BEHAVIOR_LABEL, text=BEHAVIOR_PREAMBLE))
    sections.extend(module_sections)
    failure_sections = _failure_sections(configuration)
    if failure_sections:
        sections.extend(failure_sections)
        warnings.append(FAILURE_WARNING)
        if unified and scenario.promptVersion == 4:
            warnings.extend(_failure_warnings(configuration, record_blocks(scenario.facts) + record_blocks(scenario.searchableRecords)))
    if unified and scenario.promptVersion == 4:
        # Text that is sent on every turn must not repeat what a lookup is holding back.
        blocks = record_blocks(scenario.facts) + record_blocks(scenario.searchableRecords)
        gated = _values(block for block in blocks if not block.always) - _values(block for block in blocks if block.always)
        standing = [(section.label, section.text) for section in sections if section.id in ("base", "policy") or section.id.startswith("module:")]
        standing += [(f"Needs line of {block.title}", f"{block.lookup}\n{block.needs}") for block in blocks if not block.always and not block.unreachable]
        copies = [f"{label} ({', '.join(sorted(_digits(text) & gated))})" for label, text in standing if _digits(text) & gated]
        if copies:
            warnings.append(_bounded(STANDING_VALUE_WARNING + "; ".join(copies)))

    canonical = configuration.model_dump(mode="json")
    # Absent optional fields must not alter historical fingerprints.
    for field in ("policyText", "failure", "failureRecovery"):
        if field not in configuration.model_fields_set:
            canonical.pop(field, None)
    for field in ("promptVersion", "privateCustomerBackground", "customerBooking", "csrPolicy", "searchableRecords"):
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

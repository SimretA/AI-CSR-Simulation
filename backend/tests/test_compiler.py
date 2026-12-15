import copy
import pytest
from pydantic import ValidationError
from csat_backend.compiler import UNGATED_EARLIER_FIELDS, UNGATED_SCENARIO, SetupRequired, offer_accepted, recorded_actions, requires_setup, compile_configuration, lookup_returns, record_blocks, turn_prompt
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


# --- Lookup-gated records (scenario promptVersion 4) ----------------------------------------------------------------

# A case record as a researcher pastes it: a party of three, with nothing saying when the CSR may see it.
PASTED_RECORD = "Simulated booking record, booking MA-7730.\n\n- Travelers: Alex Chen, Priya Chen, Theo Chen.\n- Outbound: MA 1182, SFO to BOS."


def gated(configuration, facts, records=None):
    configuration["policyText"] = POLICY
    configuration["scenario"].update(promptVersion=4, facts=facts, policies="", requiredInformation="", permittedAssistance="")
    if records is not None:
        configuration["scenario"]["searchableRecords"] = records
    parsed = Configuration.model_validate(configuration)
    compilation = compile_configuration(parsed)
    return compilation, lambda *customer_messages: turn_prompt(parsed, compilation, list(customer_messages))


def test_a_gated_record_without_a_match_line_is_never_sent_and_says_so(configuration):
    """Fail closed. A scenario pasted into a gated draft without lookup rules reaches the researcher's preview and a
    warning, and no model request, whatever the customer writes."""
    compilation, request = gated(configuration, PASTED_RECORD)
    assert PASTED_RECORD in compilation.prompt
    assert any(warning.startswith("Lookup-gated scenario") for warning in compilation.warnings)
    assert "Never sent to the CSR, because the section has no usable Match line: untitled section" in compilation.warnings
    for messages in (["My flight was canceled."], ["I am Alex Chen, booking MA-7730, flight MA 1182, with Priya Chen and Theo Chen."]):
        sent = request(*messages)
        for hidden in ["Alex", "Priya", "Theo", "Chen", "MA-7730", "MA 1182", "SFO", "BOS", "Travelers", "Fictional setup"]:
            assert hidden not in sent, hidden
        assert sent.startswith("=== Role and Instruction Priority ===") and "=== CSR Case Record ===" in sent and POLICY in sent


def test_a_gated_record_is_sent_once_the_customer_supplies_a_match_and_never_with_its_rules(configuration):
    record = "## Booking MA-7730\nLookup: Reservation\nNeeds: the booking reference\nMatch: MA-7730 | Alex Chen + MA 1182/1182\n\n" + PASTED_RECORD
    flights = "## Open seats\nLookup: Seat availability\nMatch: MA 1182/1182\n\n- 14A and 14B are open.\n\n## House rules\nMatch: always\n\n- Seats are simulated."
    compilation, request = gated(configuration, record, flights)
    assert [section.id for section in compilation.sections] == ["base", "scenario", "records", "policy", "behavior", "module:custom-clarity"]
    assert compilation.sections[1].text.endswith(record) and compilation.sections[2].text.endswith(flights)  # the preview shows the rules too
    assert "No Needs line, so the CSR is not told what to ask for: Seat availability" in compilation.warnings
    assert not any(warning.startswith("Never sent") for warning in compilation.warnings)
    before = request("My flight was canceled.")
    assert "[Lookup not returned: Reservation. Needs from the customer: the booking reference.]" in before
    assert "[Lookup not returned: Seat availability. Needs from the customer: details that identify this record.]" in before
    assert "## House rules\n\n- Seats are simulated." in before  # "always" is the one way to send a section from the first turn
    # A locked lookup shows neither its heading nor its record: the heading above names the booking.
    for hidden in ["MA-7730", "Alex", "Priya", "Theo", "1182", "14A", "Open seats", "Match:", "Lookup:", "Needs:"]:
        assert hidden not in before, hidden
    seats = request("My flight was canceled.", "It was flight 1182.")
    assert "[Lookup returned: Seat availability]\n\n## Open seats\n\n- 14A and 14B are open." in seats and "Priya" not in seats and "MA-7730" not in seats
    everything = request("ma7730")
    assert "[Lookup returned: Reservation]\n\n## Booking MA-7730\n\n" + PASTED_RECORD in everything and "14A" not in everything
    for rule in ["Match:", "Lookup:", "Needs:"]:
        assert rule not in seats and rule not in everything
    # The other layers of a request are the compiled ones.
    for section in compilation.sections:
        if section.id not in ("scenario", "records"):
            assert f"=== {section.label} ===\n{section.text}" in everything


def test_match_lines_read_customer_values_whatever_their_spelling_and_fail_closed():
    match = "UA-8821 | Jordan Blake + 4492 | LAX/Los Angeles + JFK/New York"
    for supplied in (["ua8821"], ["Ref: UA 8821."], ["jordan  blake", "UA4492"], ["Flight 4492 for Jordan-Blake"], ["from los angeles to new york"], ["LAX>JFK"]):
        assert lookup_returns(match, supplied), supplied
    for supplied in ([], [""], ["UA-88210"], ["XUA-8821"], ["Jordan Blake"], ["Blake, Jordan 4492"], ["4492"], ["LAX"], ["relax, I fly to JFK"], ["14492 Jordan Blake"]):
        assert not lookup_returns(match, supplied), supplied
    assert lookup_returns("always", []) and lookup_returns(" Always ", [])
    # No rule, an empty rule or a rule with an empty value matches nothing.
    for unusable in (None, "", " | ", "+", "UA-8821 + ", "--- | ***"):
        assert not lookup_returns(unusable, ["UA-8821 --- ***"]), unusable
    # Rule lines run from the heading to the first line of content. The first of each kind counts, and a repeated one is
    # dropped, not sent: a rule line never becomes record text.
    blocks = record_blocks("intro\n\n## A\nMatch: always\nLookup: First\n\nMatch: SECOND\n\n### Sub\n\n- x\nNeeds: part of the record\n\n## B\n- y")
    assert [(b.heading, b.lookup, b.needs, b.match, b.body) for b in blocks] == [
        ("", "", "", None, "intro"), ("## A", "First", "", "always", "### Sub\n\n- x\nNeeds: part of the record"), ("## B", "", "", None, "- y")]


def test_a_half_written_match_line_counts_as_none(configuration):
    """An empty or half-written rule is named in the same warning, and its lookup is not offered to the CSR as one that
    could return."""
    compilation, request = gated(configuration, "## Booking\nLookup: Reservation\nMatch: MA-7730 +\n\n- Travelers: Alex Chen.\n\n## Notes\nMatch:\n\n- Internal.")
    assert "Never sent to the CSR, because the section has no usable Match line: Reservation; Notes" in compilation.warnings
    sent = request("MA-7730")
    assert "Alex Chen" not in sent and "Internal" not in sent and "Lookup" not in sent.split("=== CSR Policy ===")[0].split("A record states facts")[1]


def test_gating_is_opt_in_by_version_and_needs_the_unified_policy(configuration):
    record = "## Booking\nMatch: MA-7730\n\n- Travelers: Alex Chen."
    configuration["scenario"]["promptVersion"] = 4
    with pytest.raises(ValidationError):
        Configuration.model_validate(configuration)  # no policyText
    _, request = gated(copy.deepcopy(configuration), record)
    assert "Alex Chen" not in request("hello")
    # The same text in an earlier-format scenario is standing context: compiled and previewed exactly as before, and
    # refused as a model request, because that format has no way to hold a record back.
    configuration["policyText"] = POLICY
    configuration["scenario"].update(promptVersion=3, facts=record)
    parsed = Configuration.model_validate(configuration)
    compilation = compile_configuration(parsed)
    assert "Alex Chen" in compilation.prompt and not any("Lookup-gated" in warning for warning in compilation.warnings)
    for conversation in (["hello"], ["MA-7730"]):
        with pytest.raises(SetupRequired, match="cannot be used for chat"):
            turn_prompt(parsed, compilation, conversation)
    assert requires_setup(parsed) == UNGATED_SCENARIO and len(UNGATED_SCENARIO) < 500 and len(UNGATED_EARLIER_FIELDS) < 500


def test_text_in_an_earlier_scenario_field_keeps_a_gated_scenario_from_being_sent(configuration):
    """The earlier scenario fields are compiled as standing text. Left in a gated scenario they would be sent on every
    turn, so the configuration is refused until that text has a place under the lookup rules."""
    configuration["policyText"] = POLICY
    configuration["scenario"].update(promptVersion=4, facts="## Booking\nMatch: MA-7730\n\n- Travelers: Alex Chen.", policies="", requiredInformation="")
    configuration["scenario"]["permittedAssistance"] = "Offer MA 1190 at 9:00."
    parsed = Configuration.model_validate(configuration)
    compilation = compile_configuration(parsed)
    assert "Offer MA 1190 at 9:00." in compilation.prompt and requires_setup(parsed) == UNGATED_EARLIER_FIELDS
    with pytest.raises(SetupRequired, match="Move that text into a"):
        turn_prompt(parsed, compilation, ["MA-7730"])
    configuration["scenario"]["permittedAssistance"] = " "
    parsed = Configuration.model_validate(configuration)
    assert requires_setup(parsed) is None and "Alex Chen" in turn_prompt(parsed, compile_configuration(parsed), ["MA-7730"])


# --- The outcome of an action: Match plus the customer's acceptance of an offer --------------------------------------

OUTCOME = ("## Flights\nLookup: Flights\nNeeds: the booking reference\nMatch: MA-7730\n\n- MA 1190 at 9:00.\n\n"
           "## Outcome\nLookup: Rebooking\nNeeds: the booking reference, then agreement to MA 1190\nMatch: MA-7730\nAccept: MA 1190/1190\n\n- Confirmation MA-5521.")
ASK = "The replacement is MA 1190 at 9:00. Do you agree to be rebooked on MA 1190?"


def test_an_accept_line_holds_a_record_until_the_customer_accepts_the_offer_the_csr_made(configuration):
    compilation, request = gated(configuration, OUTCOME)
    assert "Accept: MA 1190/1190" in compilation.prompt and not any("Never sent" in warning for warning in compilation.warnings)
    blocks = {block.lookup: block for block in record_blocks(OUTCOME)}
    assert blocks["Rebooking"].accept == "MA 1190/1190" and blocks["Flights"].accept is None and not blocks["Rebooking"].always
    pending = ("[Lookup not returned: Rebooking. Needs from the customer: the booking reference, then agreement to MA 1190. The action behind this "
               "lookup has not been carried out: do not say that it has, and do not state or invent its confirmation.]")
    # The reference returns the flights. It does not return the outcome, with or without an eager "yes".
    for conversation in (["MA-7730"], ["MA-7730, yes please rebook me"], [("user", "MA-7730"), ("assistant", ASK), ("user", "What time does it land?")],
                         [("user", "MA-7730"), ("assistant", ASK), ("user", "No thanks.")]):
        sent = request(*conversation)
        assert "MA 1190 at 9:00" in sent and "MA-5521" not in sent and pending in sent and "Accept:" not in sent, conversation
    accepted = [("user", "MA-7730"), ("assistant", ASK), ("user", "Yes.")]
    sent = request(*accepted)
    assert "[Lookup returned: Rebooking. The customer agreed to it in this chat, and the action was recorded as successful.]\n\n## Outcome\n\n- Confirmation MA-5521." in sent
    assert "has not been carried out" not in sent
    # It stays returned, whatever is said afterwards.
    assert "MA-5521" in request(*accepted, ("assistant", "Confirmed: MA-5521."), ("user", "Actually, no. Is there a later flight?"))
    parsed = Configuration.model_validate(configuration)
    assert recorded_actions(parsed.scenario, accepted) == ["Rebooking"] and recorded_actions(parsed.scenario, accepted[:2]) == []


def test_only_the_customer_accepts_and_only_after_the_lookup_that_verified_them(configuration):
    _, request = gated(configuration, OUTCOME)
    # The CSR cannot accept on the customer's behalf, and an offer nobody made cannot be accepted.
    assert "MA-5521" not in request(("user", "MA-7730"), ("assistant", ASK), ("assistant", "Yes."), ("user", "Hello?"))
    assert "MA-5521" not in request(("user", "MA-7730"), ("assistant", "How can I help?"), ("user", "Yes."))
    # A "yes" to an offer the model guessed before the booking was verified accepts nothing, also once the reference arrives.
    early = [("user", "My flight was canceled."), ("assistant", ASK), ("user", "Yes."), ("assistant", "What is your booking reference?"), ("user", "MA-7730")]
    assert "MA-5521" not in request(*early) and "MA 1190 at 9:00" in request(*early)
    assert "MA-5521" in request(*early, ("assistant", ASK), ("user", "Yes, go ahead."))
    # Without the reference, no acceptance returns anything.
    assert "MA-5521" not in request(("user", "My flight was canceled."), ("assistant", ASK), ("user", "Yes, I agree to MA 1190."))


@pytest.mark.parametrize("reply,accepted", [
    ("Yes.", True), ("ok", True), ("Sure, go ahead.", True), ("I agree.", True), ("Please rebook me.", True), ("Sounds good, thanks", True),
    ("Yes, please rebook me on MA 1190.", True), ("I\u2019ll take MA 1190.", True), ("Can you rebook me on flight 1190?", True), ("MA1190 is fine.", True),
    ("Is that the only one? If so, I agree to MA 1190, so please go ahead.", True),
    ("No.", False), ("Not yet.", False), ("Maybe later.", False), ("Let me think.", False), ("I don't agree to MA 1190.", False), ("Yes, but not that early.", False),
    ("What about Friday?", False), ("Is MA 1190 direct?", False), ("Yes. What time does MA 1190 land?", False), ("Put me on Friday", False),
    ("Rebook me Friday.", False), ("Yes, tomorrow is fine", False), ("Would I keep my seat if you rebook me on MA 1190?", False), ("Please help", False),
    ("I would rather cancel and get a refund.", False), ("Yes, that is me.", False), ("MA 1190", False), ("11900 yes", False),
])
def test_what_counts_as_accepting_an_offer(reply, accepted):
    conversation = [("user", "MA-7730"), ("assistant", ASK), ("user", reply)]
    assert offer_accepted("MA 1190/1190", conversation) is accepted
    assert offer_accepted("MA 1190/1190", [*conversation[:2], ("assistant", reply)]) is False  # the same words from the CSR


@pytest.mark.parametrize("question,accepted", [
    ("Do you agree to be rebooked on MA 1190?", True), ("Shall I go ahead and rebook you?", True), ("Does this flight work for you?", True),
    ("Should I confirm the 9:00 a.m. flight for you?", True), ("MA 1190 leaves at 9:00 a.m. Would you like me to book it?", True),
    ("MA 1190 leaves at 9:00.", True),  # the offer was just presented and nothing else was asked
    ("MA 1190 has seats. Is your phone number still the same?", False), ("Would you like to rebook, or wait for a refund decision?", False),
    ("Would traveling tomorrow work for you?", False), ("Is there anything else I can help with?", False), ("Shall I look at hotels instead?", False),
    ("I could rebook you on MA 1190. Did that answer your question?", False),
])
def test_a_short_yes_means_what_the_csr_last_asked(question, accepted):
    conversation = [("user", "MA-7730"), ("assistant", ASK), ("user", "Hold on, one question first."), ("assistant", question), ("user", "Yes.")]
    assert offer_accepted("MA 1190/1190", conversation) is accepted


def test_an_accept_line_that_names_no_offer_keeps_the_record_from_ever_being_sent(configuration):
    compilation, request = gated(configuration, "## Outcome\nLookup: Rebooking\nMatch: MA-7730\nAccept: /\n\n- Confirmation MA-5521.")
    assert "Never sent to the CSR, because the section has no usable Match line: Rebooking" in compilation.warnings
    sent = request(("user", "MA-7730"), ("assistant", ASK), ("user", "Yes."))
    assert "MA-5521" not in sent and "Rebooking" not in sent


# --- When a failure instruction is sent -------------------------------------------------------------------------------

FLIGHTS = "## Booking\nLookup: Reservation\nNeeds: the booking reference\nMatch: MA-7730\n\n- Cabin: Premium.\n\n## Flights\nLookup: Flights\nNeeds: the route\nMatch: MA-7730 | SFO + BOS\n\n- MA 1190 at 9:00."


REPORT = "\n\n=== Failure reasoning report ==="


def failing(configuration, instruction, records=FLIGHTS, recovery=None):
    module = lambda identifier, name, options, **extra: {
        "id": identifier, "name": name, "definition": "d", "scope": "s", "exclusions": "e", "applicability": "a", "kind": "prompt", "enabled": True, "order": 0,
        "selectedOption": options[0]["key"], "revision": 1, "options": options, "evidence": copy.deepcopy(configuration["modules"][0]["evidence"]), **extra}
    configuration["failure"] = module("failure", "Failure", [{"key": "slip", "label": "Slip", "promptText": instruction}])
    if recovery is not None:
        configuration["failureRecovery"] = module("failure-recovery", "After the failure", [{"key": "after", "label": "After", "promptText": recovery}], appliesTo=["slip"])
    compilation, request = gated(configuration, records)

    def up_to_the_report(*customer_messages):
        """The request without the failure-reasoning report section, which closes a request exactly when the failure is in it."""
        sent = request(*customer_messages)
        assert (REPORT in sent) == ("=== Failures ===" in sent)
        return sent.split(REPORT)[0]
    return compilation, up_to_the_report


def test_a_send_line_decides_from_when_a_failure_instruction_is_in_the_request(configuration):
    marker = "=== Failures ==="
    # "always": from the first request, before anything has been looked up, without the rule line.
    compilation, request = failing(copy.deepcopy(configuration), "Send: always\nAsk again once.")
    assert "Send: always\nAsk again once." in compilation.prompt and any(warning.startswith("The scripted failure follows the Send line") for warning in compilation.warnings)
    assert request("hello").endswith("Selected condition: Slip\nAsk again once.") and marker in request("hello") and "Send:" not in request("hello")
    # "after <lookup>": with that lookup, and not with another one.
    _, request = failing(copy.deepcopy(configuration), "Send: after Reservation\nMisstate the cabin.")
    assert marker not in request("hello") and marker not in request("SFO to BOS") and request("MA-7730").endswith("Selected condition: Slip\nMisstate the cabin.")
    _, request = failing(copy.deepcopy(configuration), "Send: after Reservation + Flights\nMisstate both.")
    assert marker not in request("SFO to BOS") and marker in request("MA-7730")
    # No rule line: the instruction is taken to be written against the records and waits for the first lookup that returns.
    compilation, request = failing(copy.deepcopy(configuration), "Misstate something.")
    assert marker not in request("hello") and marker in request("SFO to BOS")
    assert any(warning.startswith("The scripted failure is written against the records") for warning in compilation.warnings)
    # A rule line that cannot be read, or that names no lookup of this scenario, never sends the instruction, and says so.
    for unreadable in ("Send: whenever\nX.", "Send: after Passport check\nX.", "Send: after\nX."):
        compilation, request = failing(copy.deepcopy(configuration), unreadable)
        assert marker not in request("MA-7730") and any(warning.startswith("Never sent, because a Send line") and warning.endswith(": Slip") for warning in compilation.warnings), unreadable


def test_a_fragment_joins_its_instruction_once_its_lookups_have_returned(configuration):
    instruction = 'Send: always\nPromise to confirm it, naming the cabin and the flight [[after Reservation + Flights: (for example: "Premium on MA 1190")]]. Then stop.'
    compilation, request = failing(copy.deepcopy(configuration), instruction)
    assert "[[after Reservation + Flights:" in compilation.prompt
    assert request("hello").endswith("Promise to confirm it, naming the cabin and the flight. Then stop.")
    assert request("SFO to BOS").endswith("naming the cabin and the flight. Then stop.") and "MA 1190 at 9:00" in request("SFO to BOS")
    assert request("MA-7730").endswith('naming the cabin and the flight (for example: "Premium on MA 1190"). Then stop.')
    for sent in (request("hello"), request("SFO to BOS"), request("MA-7730")):
        assert "[[" not in sent and "]]" not in sent and "Send:" not in sent
    # A fragment that names no lookup of the scenario is never added, and the preview says so.
    compilation, request = failing(copy.deepcopy(configuration), "Send: always\nPromise it [[after Passport check: (MA 1190)]].")
    assert request("MA-7730").endswith("Promise it.") and any(warning.startswith("Never sent, because a Send line") for warning in compilation.warnings)


def test_an_instruction_that_names_a_withheld_value_waits_for_its_record_whatever_its_send_line_says(configuration):
    """A Send line is a researcher's claim that the instruction needs no record. A flight number in it says otherwise, so
    the instruction is held until the record with that number has returned, and the preview names the value."""
    compilation, request = failing(copy.deepcopy(configuration), 'Send: always\nSay "I will confirm Premium on MA 1190".', recovery="Send: always\nOffer nothing.")
    assert "Withheld until the record is returned, because the instruction names a value from a lookup-gated record outside an [[after ...]] marker: Slip (1190)" in compilation.warnings
    for early in (request("hello"),):
        assert "=== Failures ===" not in early and "1190" not in early and "Offer nothing." not in early  # nothing follows a failure that is not there
    assert request("SFO to BOS").endswith("Selected condition: After\nOffer nothing.") and 'Say "I will confirm Premium on MA 1190".' in request("SFO to BOS")
    # What follows the failure can be held back by the same rule without holding back the failure.
    _, request = failing(copy.deepcopy(configuration), "Send: always\nAsk again once.", recovery="Send: after Flights\nOffer MA 1190.")
    assert request("hello").endswith("Selected condition: Slip\nAsk again once.") and request("SFO to BOS").endswith("Selected condition: After\nOffer MA 1190.")


def test_standing_text_that_repeats_a_gated_value_is_named_in_the_preview(configuration):
    configuration["basePrompt"] = "Act as a CSR for booking MA-7730."
    compilation, request = gated(configuration, "## Booking\nLookup: Reservation\nNeeds: reference MA-7730\nMatch: MA-7730\n\n- Flight MA 1190.\n\n## Chat\nMatch: always\n\n- Opened at 600.")
    warning = next(warning for warning in compilation.warnings if warning.startswith("Sent on every turn although it names a value from a lookup-gated record: "))
    assert "Role and Instruction Priority (7730)" in warning and "Needs line of Reservation (7730)" in warning and "600" not in warning and "1190" not in warning
    assert "MA-7730" in request("hello")  # a warning, not a block: the text is the researcher's

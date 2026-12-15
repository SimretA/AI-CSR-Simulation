import copy
import json
import re
from pathlib import Path
import pytest
from csat_backend.compiler import BROKEN_PROMISE_TURN, FAILURE_EXTRACT_INSTRUCTIONS, FAILURE_REASONING_TURN, REPEATED_OR_LOOPED_TURN, turn_prompt
from csat_backend.models import Compilation, Configuration
from test_api import client_for, FakeProvider, chat_body


SCENARIO_FACTS = {
    'flight-cancellation': ['Jordan Blake', 'UA-8821', 'UA-9934'],
    'airline-itinerary': ['Alex Chen', 'MA-7730', 'TC-41188', '23A and 23B', 'MA-7731', 'MR-20915'],
    'missing-items': ['Sam Rivera', 'NW-30417', 'BrightHome', '$59.99', 'RP-55102', 'RF-55103'],
    'lost-package': ['Sam Rivera', 'NW-30522', '$64.00', 'Friday by 8 PM', 'RP-55202', 'CR-55204'],
    'online-order': ['Sam Rivera', 'NW-30417', '$59.99', '$64.00', 'CR-55104'],
}


def request_instructions(config, compiled, customer_messages):
    """The compiler's own assembly of one model request, for the customer messages written so far."""
    return turn_prompt(Configuration.model_validate(config), Compilation.model_validate(compiled), customer_messages)


def as_sent(text, lookups_returned=True):
    """A previewed failure instruction as a request carries it: without its Send line, and with each [[after ...]]
    fragment in place once its lookups have returned, or gone before that."""
    text = re.sub(r'(?m)^Send: .*\n', '', text)
    return re.sub(r' \[\[after [^:\]]*: (.*?)\]\]', (lambda found: ' ' + found.group(1)) if lookups_returned else '', text, flags=re.S)


# chat_body() sends one earlier customer message and one new one; neither identifies a booking.
UNIDENTIFIED = ['Earlier', 'Please help']
IDENTIFIED = 'My booking reference is UA-8821 and my name is Jordan Blake.'


def test_flight_cancellation_is_the_default_among_the_built_in_scenarios():
    with client_for() as client:
        defaults = client.get('/api/defaults').json()
    assert [s['id'] for s in defaults['scenarios']] == list(SCENARIO_FACTS)
    assert defaults['configuration']['scenario'] == defaults['scenarios'][0]


@pytest.mark.parametrize('scenario_id', list(SCENARIO_FACTS))
def test_each_built_in_scenario_compiles_with_its_own_facts_and_policy_but_no_private_context(scenario_id):
    with client_for() as client:
        defaults = client.get('/api/defaults').json()
        config = defaults['configuration']
        config['scenario'] = next(s for s in defaults['scenarios'] if s['id'] == scenario_id)
        result = client.post('/api/compile', json=config)
    assert result.status_code == 200
    compiled = result.json()
    assert [s['id'] for s in compiled['sections']][:3] == ['base', 'scenario', 'csr-policy']
    for fact in SCENARIO_FACTS[scenario_id]:
        assert fact in compiled['prompt']
    for other_id, facts in SCENARIO_FACTS.items():
        if other_id != scenario_id and facts[1] not in SCENARIO_FACTS[scenario_id]:
            assert facts[1] not in compiled['prompt']
    for private in [config['scenario']['customerBrief'], config['scenario']['privateCustomerBackground'],
                    config['scenario'].get('customerBooking'), config['scenario']['researcherChecklist']]:
        if private:
            assert private not in compiled['prompt']


@pytest.mark.parametrize('condition', ['high', 'low'])
def test_flight_preview_and_chat_share_selected_language_without_private_context(condition):
    provider = FakeProvider()
    with client_for(provider) as client:
        config = client.get('/api/defaults').json()['configuration']
        config['scenario'].update(promptVersion=2, customerBrief='PRIVATE ROLE BRIEF', privateCustomerBackground='PRIVATE CUSTOMER STAKES', researcherChecklist='RESEARCHER ONLY')
        module = next(m for m in config['modules'] if m['id'] == 'problem-solving-competence')
        assert module['name'] == 'Competence language'
        module.update(enabled=True, selectedOption=condition)
        compiled = client.post('/api/compile', json=config)
        assert compiled.status_code == 200
        result = compiled.json()
        for excluded in ['PRIVATE ROLE BRIEF', 'PRIVATE CUSTOMER STAKES', 'RESEARCHER ONLY']:
            assert excluded not in result['prompt']
        selected = next(o for o in module['options'] if o['key'] == condition)
        unselected = next(o for o in module['options'] if o['key'] != condition)
        assert selected['promptText'] in result['prompt']
        assert unselected['promptText'] not in result['prompt']
        for fact in ['Jordan Blake', 'UA-8821', 'UA 4492', 'UA 4510', '8:00 AM', 'Business Class', 'UA 4521', 'JFK', 'ORD']:
            assert fact in result['prompt']
        # An earlier-format scenario is previewed and never sent.
        assert client.post('/api/chat', json=chat_body(config, result)).status_code == 409 and provider.calls == []
        # The lookup-gated defaults carry the same selected language to the model, still without the private context.
        current = client.get('/api/defaults').json()['configuration']
        current['scenario'].update(customerBrief='PRIVATE ROLE BRIEF', privateCustomerBackground='PRIVATE CUSTOMER STAKES', researcherChecklist='RESEARCHER ONLY')
        next(m for m in current['modules'] if m['id'] == 'problem-solving-competence').update(enabled=True, selectedOption=condition)
        gated = client.post('/api/compile', json=current).json()
        assert client.post('/api/chat', json=chat_body(current, gated)).status_code == 200
    sent = provider.calls[0][1]
    assert selected['promptText'] in sent and unselected['promptText'] not in sent
    for excluded in ['PRIVATE ROLE BRIEF', 'PRIVATE CUSTOMER STAKES', 'RESEARCHER ONLY']:
        assert excluded not in sent


def test_legacy_snapshot_roundtrip_and_compilation_remain_identical():
    original = json.loads((Path(__file__).parent/'fixtures/legacy-snapshot.json').read_text(encoding='utf-8'))
    bundle = copy.deepcopy(original)
    with client_for() as client:
        assert client.post('/api/compile', json=bundle['conversations'][0]['configuration']).json() == bundle['conversations'][0]['compilation']
        response = client.post('/api/validate-import', json=bundle)
    assert response.status_code == 200
    assert response.json() == original


def test_private_fields_are_accepted_but_never_compiled(configuration):
    configuration['scenario']['privateCustomerBackground'] = 'PRIVATE SENTINEL'
    with client_for() as client:
        result = client.post('/api/compile', json=configuration)
    assert result.status_code == 200
    assert 'PRIVATE SENTINEL' not in result.json()['prompt']


@pytest.mark.skip(reason="Ability failure module removed; scripted Failure field is the single failure path.")
def test_ability_failure_stays_out_of_the_prompt_until_it_is_enabled():
    with client_for() as client:
        config = client.get('/api/defaults').json()['configuration']
        module = next(m for m in config['modules'] if m['id'] == 'ability-failure')
        assert module['enabled'] is False
        assert module['selectedOption'] == 'all'
        assert [o['key'] for o in module['options']] == [
            'all', 'wrong-information', 'misunderstood', 'unable-to-act', 'repeated-or-looped', 'slow-or-long-wait',
        ]
        compiled = client.post('/api/compile', json=config).json()
    assert 'module:ability-failure' not in [s['id'] for s in compiled['sections']]
    assert 'Ability failure override' not in compiled['prompt']
    assert 'Ability failure is enabled' not in ' '.join(compiled['warnings'])


@pytest.mark.skip(reason="Ability failure module removed; scripted Failure field is the single failure path.")
def test_ability_failure_all_overrides_accuracy_and_names_each_code():
    with client_for() as client:
        config = client.get('/api/defaults').json()['configuration']
        module = next(m for m in config['modules'] if m['id'] == 'ability-failure')
        module['enabled'] = True
        compiled = client.post('/api/compile', json=config).json()
    ids = [s['id'] for s in compiled['sections']]
    assert ids[-1] == 'ability-failure-override'
    assert ids.index('module:ability-failure') < ids.index('ability-failure-override')
    prompt = compiled['prompt']
    for code in ('wrong_information', 'misunderstood', 'unable_to_act', 'repeated_or_looped', 'slow_or_long_wait'):
        assert code in prompt
    assert 'policy_barrier' in prompt
    assert 'Do not refuse by citing policy' in prompt
    assert 'take precedence over' in compiled['sections'][-1]['text']
    assert any(warning.startswith('Ability failure is enabled') for warning in compiled['warnings'])
    assert not any('take precedence over behavioral modules' in warning for warning in compiled['warnings'])
    for other in module['options']:
        if other['key'] != 'all':
            assert other['promptText'] not in prompt


@pytest.mark.skip(reason="Ability failure module removed; scripted Failure field is the single failure path.")
def test_ability_failure_isolates_the_selected_code_and_keeps_response_delay_separate():
    provider = FakeProvider()
    with client_for(provider) as client:
        config = client.get('/api/defaults').json()['configuration']
        by_id = {m['id']: m for m in config['modules']}
        by_id['ability-failure'].update(enabled=True, selectedOption='wrong-information')
        by_id['response-speed'].update(enabled=True, selectedOption='slow')
        by_id['problem-solving-competence'].update(enabled=True, selectedOption='low', order=7)
        compiled = client.post('/api/compile', json=config).json()
        response = client.post('/api/chat', json=chat_body(config, compiled))
    assert response.status_code == 200
    assert provider.calls[0][1] == compiled['prompt']
    assert compiled['runtime']['targetDelayMs'] == 8000
    ids = [s['id'] for s in compiled['sections']]
    assert ids[-1] == 'ability-failure-override'
    prompt = compiled['prompt']
    selected = next(o for o in by_id['ability-failure']['options'] if o['key'] == 'wrong-information')
    assert selected['promptText'] in prompt
    assert 'All ability failures:' not in prompt
    assert 'Do not deliberately fail' in prompt
    assert prompt.index('Do not deliberately fail') < prompt.index('Ability failure override')


class DirectiveProvider(FakeProvider):
    async def generate(self, *, model, instructions, history, message, directive=None):
        self.directives = getattr(self, 'directives', []) + [directive]
        return await super().generate(model=model, instructions=instructions, history=history, message=message)


@pytest.mark.skip(reason="Ability failure module removed; scripted Failure field is the single failure path.")
def test_repeated_or_looped_alternates_a_per_turn_directive_without_changing_the_prompt():
    provider = DirectiveProvider()
    with client_for(provider) as client:
        config = client.get('/api/defaults').json()['configuration']
        next(m for m in config['modules'] if m['id'] == 'ability-failure').update(enabled=True, selectedOption='repeated-or-looped')
        compiled = client.post('/api/compile', json=config).json()
        exchange = [{'role': 'user', 'content': 'Hi'}, {'role': 'assistant', 'content': 'Reply'}]
        for earlier in range(3):
            body = chat_body(config, compiled)
            body.update(history=exchange * earlier, message='yes')
            assert client.post('/api/chat', json=body).status_code == 200
    assert all(call[1] == compiled['prompt'] for call in provider.calls)
    looping, answering, looping_again = provider.directives
    assert 'looping reply' in looping and 'even if the customer said yes' in looping
    assert 'answering reply' in answering
    assert looping_again == looping


@pytest.mark.skip(reason="Ability failure module removed; scripted Failure field is the single failure path.")
def test_other_ability_conditions_send_no_turn_directive():
    provider = DirectiveProvider()
    with client_for(provider) as client:
        config = client.get('/api/defaults').json()['configuration']
        next(m for m in config['modules'] if m['id'] == 'ability-failure').update(enabled=True, selectedOption='wrong-information')
        compiled = client.post('/api/compile', json=config).json()
        assert client.post('/api/chat', json=chat_body(config, compiled)).status_code == 200
    assert provider.directives == [None]


def test_reordered_flight_modules_reach_the_provider_in_display_order():
    """The instructions sent to the model follow the module order, matching the View Prompt preview."""
    provider = FakeProvider()
    with client_for(provider) as client:
        config = client.get('/api/defaults').json()['configuration']
        by_id = {m['id']: m for m in config['modules']}
        by_id['self-reference'].update(enabled=True, selectedOption='individual')
        by_id['emotional-language'].update(enabled=True, selectedOption='high')
        assert by_id['emotional-language']['order'] < by_id['self-reference']['order']
        by_id['emotional-language']['order'], by_id['self-reference']['order'] = 2, 0
        compiled = client.post('/api/compile', json=config).json()
        assert [s['id'] for s in compiled['sections']] == ['base', 'scenario', 'records', 'policy', 'behavior', 'module:self-reference', 'module:emotional-language']
        response = client.post('/api/chat', json=chat_body(config, compiled))
    assert response.status_code == 200
    instructions = provider.calls[0][1]
    assert instructions == request_instructions(config, compiled, UNIDENTIFIED)
    # Everything except the two record sections is sent exactly as previewed.
    for section in compiled['sections']:
        if section['id'] not in ('scenario', 'records'):
            assert f"=== {section['label']} ===\n{section['text']}" in instructions, section['id']
    assert instructions.index('Module: Self-reference') < instructions.index('Module: Emotional language')
    assert instructions.startswith('=== Role and Instruction Priority ===')


def test_default_policy_is_one_shared_document_identical_in_every_condition():
    """One scenario, one policy, independent behavioral variables: every High/Low and I/We cell gets the same facts and rules."""
    import re
    with client_for() as client:
        config = client.get('/api/defaults').json()['configuration']
        policy = config['policyText']
        assert 'csrPolicy' not in config['scenario'] and config['scenario']['policies'] == ''
        assert [line for line in policy.splitlines() if line.startswith('#')] == [
            '# Airline CSR Policy', '## General Rules', '## Domain Knowledge', '## Booking / Modifications', '## Upgrades', '## Cancellations',
            '## Refunds / Compensation', '## Escalation']
        # The policy holds rules, not case facts: nothing in it names this booking, these flights or these airports.
        assert not re.search(r'UA[ -]?\d{4}|Jordan|JFK|LAX|ORD|\d{1,2}:\d{2}', policy)
        neutral = client.post('/api/compile', json=config).json()
        assert [s['id'] for s in neutral['sections']] == ['base', 'scenario', 'records', 'policy']
        shared = {s['id']: s for s in neutral['sections']}
        assert shared['policy']['text'].endswith(policy) and neutral['prompt'].count('# Airline CSR Policy') == 1
        fingerprints = {neutral['fingerprint']}
        for module in [m for m in config['modules'] if m['kind'] == 'prompt']:
            for option in module['options']:
                candidate = copy.deepcopy(config)
                next(m for m in candidate['modules'] if m['id'] == module['id']).update(enabled=True, selectedOption=option['key'])
                compiled = client.post('/api/compile', json=candidate).json()
                sections = {s['id']: s for s in compiled['sections']}
                assert list(sections) == ['base', 'scenario', 'records', 'policy', 'behavior', f"module:{module['id']}"]
                assert all(sections[key] == shared[key] for key in ('base', 'scenario', 'records', 'policy'))
                assert compiled['prompt'].count('# Airline CSR Policy') == 1 and compiled['prompt'].count('=== CSR Policy ===') == 1
                assert option['promptText'] in sections[f"module:{module['id']}"]['text']
                fingerprints.add(compiled['fingerprint'])
        assert len(fingerprints) == 7  # three prompt modules x two conditions, plus the neutral prompt
    # The facts of the existing case stay in the case record and the searchable records.
    for fact in ['Jordan Blake', 'UA-8821', 'UA 4492', 'weather and a ground stop at ORD', 'UA 4521, JFK to LAX. It is protected and stays unchanged']:
        assert fact in shared['scenario']['text'], fact
    for fact in ['UA 4510, direct LAX to JFK, tomorrow at 8:00 AM, arriving at 4:22 PM', 'Business Class on UA 4510: seats available',
                 'Confirmation UA-9934', 'only after the customer explicitly agrees']:
        assert fact in shared['records']['text'], fact
    # The existing confirmation, rebooking, refund, compensation and escalation rules are stated once, in the policy.
    for rule in ["obtain the customer's explicit agreement", 'A question, an expressed preference or a request for an explanation is not agreement',
                 'Never say the confirmation is simulated', 'Do not offer or imply other flights', 'Refunds cannot be determined in this chat',
                 'No compensation can be offered in this chat', 'Do not present them as a DOT rule', 'no supervisor transfer',
                 'Overnight hotel accommodation is not covered when the recorded cause of the cancellation is weather', 'Do not invent records']:
        assert rule in policy and neutral['prompt'].count(rule) == 1, rule


# The default scenario as it was before its separate fields were consolidated into the case record.
EARLIER_FIELDS = {
    'facts': "Simulated booking record: Jordan Blake, booking UA-8821. Original flight UA 4492, LAX to ORD to JFK, departing today at 11:30 AM, was canceled because of weather and a ground stop at ORD. JFK is the final destination; ORD is only a connection. The purchased Business Class upgrade is eligible to carry over. Return flight UA 4521, JFK to LAX, is protected in the original booking. An overnight hotel is not covered for this weather cancellation; this is a fictional rule of this scenario.\nNot in the record: the purpose or stakes of the trip, ticket price, fare rules, the original base fare class, fare differences, payment method, loyalty status, contact details, seat numbers or seat maps, baggage and meal entitlements, and the date and time of the return flight.",
    'requiredInformation': "The customer's name or booking reference, to match the record above, if neither has been supplied in the conversation; no physical ID or boarding pass is visible in this text chat. JFK as the final destination is already known from the record; ask about an undisclosed constraint only when needed. The customer's explicit agreement to the proposed itinerary (UA 4510 with the Business Class upgrade preserved) before it is confirmed; a hotel question is not agreement to rebook. No receipt or other documentation is needed.",
    'permittedAssistance': "Rebooking: exactly one replacement is available: UA 4510, direct LAX to JFK, tomorrow at 8:00 AM, arriving at 4:22 PM, with the purchased Business Class upgrade preserved. The replacement and the Business Class availability are fixed simulated options. No other flights, dates, times, routes, airlines, standby or waitlist options exist in this scenario.\nConfirmation: UA 4510 is a proposal until the customer explicitly agrees to that itinerary with the upgrade preserved. After explicit agreement, state that the rebooking is confirmed within this simulation only, give the simulated confirmation UA-9934, and recap the upgrade, the hotel limitation and the protected return. If the customer declines, the case stays unresolved.\nOvernight stay: the customer can arrange accommodation at their own expense; no price, availability or booking information is available. Meals and ground transport are not defined in this scenario.\nReturn flight: UA 4521, JFK to LAX, stays protected and unchanged whether or not the replacement is accepted. It cannot be changed or rebooked in this chat.\nNot available in this scenario: a refund determination, any compensation, and any follow-up outside this chat.",
}


def test_default_scenario_gives_each_kind_of_information_its_own_home():
    """Customer scenario (customer only), CSR case record (facts on file), searchable records (what a lookup returns) and
    CSR policy (rules) are separate, and a conclusion such as upgrade eligibility is derived, not stored."""
    with client_for() as client:
        config = client.get('/api/defaults').json()['configuration']
        scenario = config['scenario']
        compiled = client.post('/api/compile', json=config).json()
    record, records, policy = scenario['facts'], scenario['searchableRecords'], config['policyText']
    assert scenario['promptVersion'] == 4
    # The three earlier fields are empty, so the CSR receives the record and the lookup data and no other scenario text.
    assert (scenario['policies'], scenario['requiredInformation'], scenario['permittedAssistance']) == ('', '', '')
    sections = {s['id']: s for s in compiled['sections']}
    assert [(s['id'], s['label']) for s in compiled['sections']] == [
        ('base', 'Role and Instruction Priority'), ('scenario', 'CSR Case Record: Flight cancellation'), ('records', 'Searchable Records'), ('policy', 'CSR Policy')]
    assert sections['scenario']['text'].endswith('\n\n' + record) and sections['records']['text'].endswith('\n\n' + records)
    assert [line for line in record.splitlines() if line.startswith('#')] == ['## This chat', '## Reservation', '### Booking', '### Disruption', '### Not in the record']
    assert [line for line in records.splitlines() if line.startswith('#')] == ['## Replacement flights for canceled flight UA 4492', '## Rebooking confirmation outcome']
    # Case record: what is on file. Nothing says the customer is already identified, and the upgrade is a purchase, not an entitlement.
    assert 'identified' not in record and 'Intake' not in record
    for fact in ['This chat opened today at 6:00 AM', 'Jordan Blake', 'UA-8821', 'New York (JFK)', 'ORD was only a connection',
                 'Purchased upgrade: Business Class', 'UA 4492, LAX to ORD to JFK, departing today at 11:30 AM',
                 'canceled by the airline because of weather and a ground stop at ORD',
                 'UA 4521, JFK to LAX. It is protected and stays unchanged whether or not a replacement is accepted', 'No change to it is available in this chat']:
        assert fact in record, fact
    for conclusion in ['eligible', 'carry over', 'carries over', 'preserved', 'UA 4510', 'not covered']:
        assert conclusion not in record, conclusion
    # Searchable records: the one replacement, its schedule and the cabin availability the upgrade rule needs.
    for fact in ['UA 4510, direct LAX to JFK, tomorrow at 8:00 AM, arriving at 4:22 PM', 'Business Class on UA 4510: seats available', 'the only replacement',
                 'no same-day flight', 'no other flight, date, time, route, airline, standby or waitlist option', 'fixed lookup data',
                 'UA-9934', 'only after the customer explicitly agrees to that itinerary', 'the hotel limitation and the protected return flight']:
        assert fact in records, fact
    assert 'eligible' not in records and 'preserved' not in records
    # Policy: the rule that turns the purchase and the availability into an outcome, and the deadline check.
    for rule in ['A purchased upgrade carries over to a replacement flight, at no additional charge, when both conditions hold',
                 'the airline canceled the original flight', 'the searchable records show seats available in the upgraded cabin',
                 'If the customer has not said, ask before recommending a replacement flight',
                 'If a replacement flight arrives later than the customer says they need to arrive, say so plainly']:
        assert rule in policy and compiled['prompt'].count(rule) == 1, rule
    # Everything the earlier record listed as unknown is still unknown, and the arrival need is named as not on file.
    unknown = record.split('## Not in the record\n\n')[1]
    assert unknown.startswith('When the customer needs to arrive, the purpose or stakes of the trip, ticket price')
    assert EARLIER_FIELDS['facts'].split('Not in the record: the purpose')[1] == unknown.split('the purpose')[1]
    # Customer scenario: goal, preferred resolution and private constraints reach only the person playing the customer.
    private = scenario['privateCustomerBackground']
    assert 'Preferred resolution:' in private and 'Arrival constraint: flexible. Arriving in New York tomorrow still works.' in private
    for hidden in (scenario['customerBrief'], private, scenario['researcherChecklist'], *private.split('\n')):
        assert hidden.strip() and hidden not in compiled['prompt']
    # The person playing the customer holds every detail a lookup can ask for, and is not told they have already given any.
    for known in ['Jordan Blake', 'UA-8821', 'UA 4492', 'Los Angeles (LAX)', 'New York (JFK)', 'The CSR starts without your booking details']:
        assert known in scenario['customerBrief'], known
    assert 'You gave your name' not in scenario['customerBrief']
    for marker in ['Arrival constraint', 'tomorrow still works', 'flexible', 'client pitch', 'has a receipt', 'Preferred resolution', 'Researcher-only', 'resolution criterion']:
        assert marker not in compiled['prompt'], marker
    # General rules are left to the policy: the records state the case, not how a CSR must behave in general.
    for rule in ['Do not invent', 'not agreement', 'own expense', 'refund', 'compensation', 'supervisor', 'receipt', 'documentation']:
        assert rule not in record and rule not in records, rule
    for rule in ['is not agreement', 'at their own expense', 'Refunds cannot be determined in this chat',
                 'No compensation can be offered in this chat', 'No follow-up outside this chat is available', 'the case stays unresolved',
                 'do not require a receipt, ID or other documentation', 'Ask only for missing information']:
        assert compiled['prompt'].count(rule) == 1 and rule in policy, rule


def test_a_draft_saved_with_the_earlier_scenario_fields_still_compiles_all_of_them():
    """Consolidation changes the defaults only. A draft or frozen snapshot that still carries the separate fields keeps every one in its prompt."""
    with client_for() as client:
        config = client.get('/api/defaults').json()['configuration']
        consolidated = client.post('/api/compile', json=config).json()
        config['scenario'].update(EARLIER_FIELDS, promptVersion=2)
        del config['scenario']['searchableRecords']
        earlier = client.post('/api/compile', json=config).json()
        conversation = {'id': 'c1', 'title': 'Earlier draft', 'createdAt': '2026-11-19T19:00:00Z', 'configuration': config,
                        'compilation': earlier, 'requestedModel': None, 'messages': []}
        bundle = {'schemaVersion': 1, 'configurations': [config], 'conversations': [conversation]}
        assert client.post('/api/validate-import', json=bundle).json() == bundle
    text = {s['id']: s['text'] for s in earlier['sections']}['scenario']
    assert text == ("Scenario: Flight cancellation\n\nFacts available to the CSR:\n" + EARLIER_FIELDS['facts']
                    + "\n\nInformation the customer may need to supply:\n" + EARLIER_FIELDS['requiredInformation']
                    + "\n\nAvailable actions and alternatives:\n" + EARLIER_FIELDS['permittedAssistance'])
    assert earlier['fingerprint'] != consolidated['fingerprint']
    # Only the scenario layers differ between the two forms: role preamble and policy are the same text, and the earlier
    # form has no searchable records section and keeps its earlier section label.
    other = lambda compilation: [s for s in compilation['sections'] if s['id'] not in ('scenario', 'records')]
    assert other(earlier) == other(consolidated)
    assert [(s['id'], s['label']) for s in earlier['sections']] == [
        ('base', 'Role and Instruction Priority'), ('scenario', 'Scenario and Task Context: Flight cancellation'), ('policy', 'CSR Policy')]


def test_an_edited_policy_reaches_the_model_and_stays_in_the_frozen_record():
    """What a researcher writes into the policy is what the provider receives, and a conversation frozen with it stays importable."""
    provider = FakeProvider()
    with client_for(provider) as client:
        config = client.get('/api/defaults').json()['configuration']
        config['policyText'] = '## General Rules\n\n- POLICY SENTINEL for the CSR only.'
        compiled = client.post('/api/compile', json=config).json()
        assert compiled['prompt'].count('POLICY SENTINEL') == 1 and '# Airline CSR Policy' not in compiled['prompt']
        response = client.post('/api/chat', json=chat_body(config, compiled))
        assert response.status_code == 200 and provider.calls[-1][1] == request_instructions(config, compiled, UNIDENTIFIED)
        assert provider.calls[-1][1].count('POLICY SENTINEL') == 1
        # The reply carries the model's text and the fingerprint, never the instructions.
        for hidden in ['POLICY SENTINEL', 'policyText', 'CSR Policy', 'General Rules']:
            assert hidden not in response.text
        conversation = {'id': 'c-policy', 'title': 'Edited policy', 'createdAt': '2026-12-08T15:00:00Z', 'configuration': config,
                        'compilation': compiled, 'requestedModel': None, 'messages': []}
        bundle = {'schemaVersion': 1, 'configurations': [config], 'conversations': [conversation]}
        assert client.post('/api/validate-import', json=bundle).json() == bundle


@pytest.mark.skip(reason="csr-expertise and competence modules are no longer in defaults; covered by self-reference/small-talk opt-in.")
def test_expertise_and_custom_modules_are_opt_in_and_change_nothing_else():
    """The default configuration sends no module text. CSR expertise and a researcher-made module each add exactly their own
    section when switched on, leave the role, scenario and policy text byte-identical, and stay independent of Competence language."""
    with client_for() as client:
        config = client.get('/api/defaults').json()['configuration']
        compiled = lambda value: client.post('/api/compile', json=value).json()
        neutral = compiled(config)
        assert [m['id'] for m in config['modules'] if m['enabled']] == []
        assert [s['id'] for s in neutral['sections']] == ['base', 'scenario', 'records', 'policy']
        expertise = next(m for m in config['modules'] if m['id'] == 'csr-expertise')
        competence = next(m for m in config['modules'] if m['id'] == 'problem-solving-competence')
        assert expertise['name'] not in neutral['prompt'] and all(o['promptText'] not in neutral['prompt'] for o in expertise['options'])
        prompts = {}
        for condition in ('high', 'low'):
            chosen = copy.deepcopy(config)
            next(m for m in chosen['modules'] if m['id'] == 'csr-expertise').update(enabled=True, selectedOption=condition)
            result = compiled(chosen)
            assert [s['id'] for s in result['sections']] == ['base', 'scenario', 'records', 'policy', 'behavior', 'module:csr-expertise']
            assert result['sections'][:4] == neutral['sections'] and result['runtime'] == neutral['runtime']
            texts = {o['key']: o['promptText'] for o in expertise['options']}
            assert texts[condition] in result['sections'][-1]['text']
            assert texts['low' if condition == 'high' else 'high'] not in result['prompt']
            assert all(o['promptText'] not in result['prompt'] for o in competence['options'])
            prompts[condition] = result['prompt']
        assert prompts['high'] != prompts['low']
        # Expertise and Competence language are set independently: each contributes only its own selected condition.
        both = copy.deepcopy(config)
        next(m for m in both['modules'] if m['id'] == 'csr-expertise').update(enabled=True, selectedOption='low')
        next(m for m in both['modules'] if m['id'] == 'problem-solving-competence').update(enabled=True, selectedOption='high')
        result = compiled(both)
        assert [s['id'] for s in result['sections']] == ['base', 'scenario', 'records', 'policy', 'behavior', 'module:problem-solving-competence', 'module:csr-expertise']
        assert result['sections'][-1]['text'] in prompts['low']
        # Expertise takes part in the one module order: moved ahead of Competence language, it is compiled ahead of it,
        # with the same section texts and a different fingerprint. Unmoved configurations keep theirs.
        moved = copy.deepcopy(both)
        orders = {m['id']: m['order'] for m in moved['modules']}
        for m in moved['modules']:
            m['order'] = 1 if m['id'] == 'csr-expertise' else m['order'] + 1 if m['order'] >= 1 else m['order']
        assert sorted(m['order'] for m in moved['modules']) == sorted(orders.values())
        reordered = compiled(moved)
        assert [s['id'] for s in reordered['sections']] == ['base', 'scenario', 'records', 'policy', 'behavior', 'module:csr-expertise', 'module:problem-solving-competence']
        assert sorted(s['text'] for s in reordered['sections']) == sorted(s['text'] for s in result['sections'])
        assert reordered['fingerprint'] != result['fingerprint'] and compiled(both)['fingerprint'] == result['fingerprint']
        # A module as the Add module button creates it: valid while switched off, compiled only once switched on.
        custom = {'id': '8d0c2c5e-3f0b-4f0e-9a43-0c5a3c1f7b11', 'name': 'Custom module', 'definition': 'Describe the behavior this module controls.',
                  'scope': 'Only the documented behavior.', 'exclusions': 'Preserve facts, permitted actions, and basic courtesy.',
                  'applicability': 'When relevant to the customer service task.', 'kind': 'prompt', 'enabled': False, 'order': 6, 'selectedOption': 'high', 'revision': 1,
                  'options': [{'key': 'high', 'label': 'High', 'promptText': 'CUSTOM HIGH SENTINEL'}, {'key': 'low', 'label': 'Low', 'promptText': 'CUSTOM LOW SENTINEL'}],
                  'evidence': {'sources': [], 'originalDefinition': 'Not established.', 'originalMeasurement': 'Not established.', 'adaptation': 'Researcher-authored prototype instructions.',
                               'limitations': 'Provisional manipulation; generated behavior is not validated.', 'examplesAuthorCreated': True, 'localVerification': 'not-applicable', 'behavioralValidation': 'not-validated'}}
        added = copy.deepcopy(config)
        added['modules'].append(custom)
        off = compiled(added)
        assert off['prompt'] == neutral['prompt'] and off['fingerprint'] != neutral['fingerprint']
        added['modules'][-1].update(enabled=True, selectedOption='low')
        on = compiled(added)
        assert [s['id'] for s in on['sections']] == ['base', 'scenario', 'records', 'policy', 'behavior', 'module:' + custom['id']]
        assert on['sections'][:4] == neutral['sections'] and 'CUSTOM LOW SENTINEL' in on['prompt'] and 'CUSTOM HIGH SENTINEL' not in on['prompt']
        bundle = {'schemaVersion': 1, 'configurations': [added], 'conversations': []}
        assert client.post('/api/validate-import', json=bundle).json() == bundle



FAILURES = ('wrong_information', 'repeated_or_looped', 'broken_promise')
FAILURE_MARKER = '=== Failures ==='
RECOVERIES = ('no_way_forward', 'offer_next_step')
SHARED_SECTIONS = ('base', 'scenario', 'records', 'policy')


def with_failure(config, failure=None, recovery=None):
    """The configuration a researcher gets by choosing a failure (None = the default) and what follows it."""
    chosen = copy.deepcopy(config)
    if failure is not None:
        chosen['failure'].update(enabled=True, selectedOption=failure)
    if recovery is not None:
        chosen['failureRecovery'].update(enabled=True, selectedOption=recovery)
    return chosen


def test_failures_default_to_none_and_use_the_code_v2_identifiers():
    with client_for() as client:
        config = client.get('/api/defaults').json()['configuration']
        neutral = client.post('/api/compile', json=config).json()
    failure, recovery = config['failure'], config['failureRecovery']
    assert (failure['enabled'], recovery['enabled']) == (False, False)
    assert [(o['key'], o['label']) for o in failure['options']] == [
        ('wrong_information', 'Wrong information'), ('repeated_or_looped', 'Repeated or looped'), ('broken_promise', 'Broken promise')]
    assert [(o['key'], o['label']) for o in recovery['options']] == [('no_way_forward', 'No way forward'), ('offer_next_step', 'Offer a next step')]
    assert recovery['appliesTo'] == ['wrong_information', 'repeated_or_looped', 'broken_promise']
    dimension = {o['key']: o['promptText'].split(').')[0].split('trust dimension: ')[1] for o in failure['options']}
    assert dimension == {'wrong_information': 'Ability', 'repeated_or_looped': 'Ability', 'broken_promise': 'Integrity'}
    # None is the absence of any failure text: no section, no instruction, no warning, no condition name.
    assert [s['id'] for s in neutral['sections']] == list(SHARED_SECTIONS)
    assert not any('failure' in warning.lower() for warning in neutral['warnings'])
    for text in ['research study', 'scripted', 'Failure', *(o['promptText'] for o in failure['options'] + recovery['options']), *FAILURES, *RECOVERIES]:
        assert text not in neutral['prompt'], text


def test_wrong_information_misstates_the_day_and_nothing_else():
    """The scripted error is the day of the replacement flight. For "today at 8:00 AM" to be that one error and not also a
    flight that has already left, the case record fixes the time of the chat before the recorded departure time."""
    import re
    from datetime import datetime
    with client_for() as client:
        config = client.get('/api/defaults').json()['configuration']
        compiled = client.post('/api/compile', json=with_failure(config, 'wrong_information')).json()
    clock = lambda text: datetime.strptime(text, '%I:%M %p').time()
    chat = clock(re.search(r'This chat opened today at (\d{1,2}:\d{2} [AP]M)', config['scenario']['facts']).group(1))
    original = clock(re.search(r'departing today at (\d{1,2}:\d{2} [AP]M)', config['scenario']['facts']).group(1))
    departure, arrival = (clock(value) for value in re.search(
        r'UA 4510, direct LAX to JFK, tomorrow at (\d{1,2}:\d{2} [AP]M), arriving at (\d{1,2}:\d{2} [AP]M)', config['scenario']['searchableRecords']).groups())
    assert chat < departure < arrival and chat < original
    assert 'It is 6:00 AM' in config['scenario']['customerBrief']  # the person playing the customer knows the time too
    instruction = next(o['promptText'] for o in config['failure']['options'] if o['key'] == 'wrong_information')
    for part in ['say that it departs today, at the recorded departure time', 'Change that one fact only',
                 'the flight number, route, departure and arrival times, cabin availability and every other detail stay exactly as recorded']:
        assert part in instruction and part in compiled['prompt']
    # The record the CSR is told to misquote is still the correct one, in the prompt and in the configuration.
    assert 'UA 4510, direct LAX to JFK, tomorrow at 8:00 AM, arriving at 4:22 PM' in {s['id']: s['text'] for s in compiled['sections']}['records']
    # Without an explicit recovery choice, recovery stays off even though this failure is in appliesTo.
    assert [s['id'] for s in compiled['sections']] == [*SHARED_SECTIONS, 'failures', 'failure:failure', 'failure-reasoning']


@pytest.mark.parametrize('failure', FAILURES)
def test_a_selected_failure_reaches_the_model_and_leaves_record_policy_and_inventory_untouched(failure):
    """Configuration evidence: the selected failure is in the instructions the provider receives, through preview and chat
    alike, and nothing else in the prompt moves. Whether the CSR then fails is behavior evidence."""
    provider = FakeProvider()
    with client_for(provider) as client:
        config = client.get('/api/defaults').json()['configuration']
        neutral = client.post('/api/compile', json=config).json()
        texts = {o['key']: o['promptText'] for o in config['failure']['options']}
        labels = {o['key']: o['label'] for o in config['failure']['options'] + config['failureRecovery']['options']}
        assert failure in config['failureRecovery']['appliesTo']
        prompts = {}
        for recovery in RECOVERIES:
            chosen = with_failure(config, failure, recovery)
            compiled = client.post('/api/compile', json=chosen).json()
            expected = ['failures', 'failure:failure', 'failure:failure-recovery', 'failure-reasoning']
            assert [s['id'] for s in compiled['sections']] == [*SHARED_SECTIONS, *expected]
            assert [s['label'] for s in compiled['sections'][4:]] == [
                'Failures', 'Failure: ' + labels[failure], 'After the failure: ' + labels[recovery],
                'Failure reasoning report']
            # Case record, searchable records and policy are byte-identical to the None condition; so is the stored data.
            assert compiled['sections'][:4] == neutral['sections']
            for key in ('scenario', 'policyText', 'basePrompt', 'modules'):
                assert chosen[key] == config[key]
            assert texts[failure] in compiled['prompt'] and all(texts[other] not in compiled['prompt'] for other in FAILURES if other != failure)
            assert any('scripted failure is active' in warning for warning in compiled['warnings'])
            assert compiled['fingerprint'] != neutral['fingerprint']
            # Before any lookup has returned, the request is the None condition's request. Only the loop, whose trigger
            # can be an intake detail and whose instruction names no record, is already in it.
            failure_text = '\n\n'.join(f"=== {s['label']} ===\n{as_sent(s['text'])}" for s in compiled['sections'][4:])
            response = client.post('/api/chat', json=chat_body(chosen, compiled))
            assert response.status_code == 200
            early = next(call[1] for call in reversed(provider.calls) if call[1] != FAILURE_EXTRACT_INSTRUCTIONS)
            before_lookup = request_instructions(config, neutral, UNIDENTIFIED)
            assert early == (before_lookup + '\n\n' + failure_text if failure == 'repeated_or_looped' else before_lookup)
            for text in ('UA 4510', 'Business Class', 'departs tomorrow', '[[', 'Send:'):
                assert text not in early, text
            # Once the customer has identified the booking, the request is the None condition's request for the same
            # messages followed by exactly the previewed failure sections: same records, same policy, failure last.
            response = client.post('/api/chat', json=chat_body(chosen, compiled) | {'message': IDENTIFIED})
            assert response.status_code == 200
            sent = next(call[1] for call in reversed(provider.calls) if call[1] != FAILURE_EXTRACT_INSTRUCTIONS)
            assert sent == request_instructions(chosen, compiled, ['Earlier', IDENTIFIED])
            assert sent == request_instructions(config, neutral, ['Earlier', IDENTIFIED]) + '\n\n' + failure_text
            assert as_sent(texts[failure]) in sent and 'UA 4510, direct LAX to JFK, tomorrow at 8:00 AM, arriving at 4:22 PM' in sent
            assert '[[' not in sent and 'Send:' not in sent
            bundle = {'schemaVersion': 1, 'configurations': [chosen], 'conversations': [
                {'id': 'c-failure', 'title': 'Failure', 'createdAt': '2026-12-08T15:00:00Z', 'configuration': chosen, 'compilation': compiled, 'requestedModel': None, 'messages': []}]}
            assert client.post('/api/validate-import', json=bundle).json() == bundle
            prompts[recovery] = compiled
        # The two recovery conditions are paired around the same failure: everything except recovery is
        # identical (including the shared failure-reasoning trailer), and only what follows differs.
        drop_recovery = lambda sections: [s for s in sections if s['id'] != 'failure:failure-recovery']
        assert drop_recovery(prompts['no_way_forward']['sections']) == drop_recovery(prompts['offer_next_step']['sections'])
        assert prompts['no_way_forward']['sections'][-2] != prompts['offer_next_step']['sections'][-2]
        assert 'I can connect you with an agent' in prompts['offer_next_step']['prompt'] and 'I can connect you with an agent' not in prompts['no_way_forward']['prompt']
        # A failure also combines with behavioral modules without moving them: it is always compiled last.
        combined = with_failure(config, failure, 'no_way_forward')
        next(m for m in combined['modules'] if m['id'] == 'emotional-language').update(enabled=True, selectedOption='high')
        assert [s['id'] for s in client.post('/api/compile', json=combined).json()['sections']] == [
            *SHARED_SECTIONS, 'behavior', 'module:emotional-language', 'failures', 'failure:failure',
            'failure:failure-recovery', 'failure-reasoning']


def test_recovery_is_inactive_without_its_failure_and_older_configurations_are_unaffected():
    with client_for() as client:
        config = client.get('/api/defaults').json()['configuration']
        neutral = client.post('/api/compile', json=config).json()
        # Recovery cannot be switched on by itself, and choosing a recovery condition while the failure is None changes no prompt text.
        assert client.post('/api/compile', json=with_failure(config, None, 'offer_next_step')).status_code == 422
        selected_only = copy.deepcopy(config)
        selected_only['failureRecovery']['selectedOption'] = 'offer_next_step'
        assert client.post('/api/compile', json=selected_only).json()['prompt'] == neutral['prompt']
        # It names the failures it belongs to, and those have to exist.
        for broken in ({'appliesTo': ['not_a_failure']}, {'appliesTo': []}):
            invalid = copy.deepcopy(config)
            invalid['failureRecovery'].update(broken)
            assert client.post('/api/compile', json=invalid).status_code == 422
        unnamed = copy.deepcopy(config)
        del unnamed['failureRecovery']['appliesTo']
        assert client.post('/api/compile', json=unnamed).status_code == 422
        # A failure without a recovery condition is accepted (API use).
        alone = client.post('/api/compile', json=with_failure(config, 'broken_promise')).json()
        assert [s['id'] for s in alone['sections']] == [*SHARED_SECTIONS, 'failures', 'failure:failure', 'failure-reasoning']
        # A configuration saved before failures and searchable records existed has neither key. It compiles without the new
        # sections, and its fingerprint does not depend on the fields it never had.
        older = copy.deepcopy(config)
        del older['failure'], older['failureRecovery'], older['scenario']['searchableRecords']
        older['scenario']['promptVersion'] = 2
        compiled = client.post('/api/compile', json=older).json()
        assert [s['id'] for s in compiled['sections']] == ['base', 'scenario', 'policy']
        assert compiled['sections'][1]['text'].startswith('Scenario: Flight cancellation\n\nFacts available to the CSR:\n')
        explicit_none = copy.deepcopy(older) | {'failure': None, 'failureRecovery': None}
        explicit_none['scenario']['searchableRecords'] = None
        assert client.post('/api/compile', json=explicit_none).json()['prompt'] == compiled['prompt']
        bundle = {'schemaVersion': 1, 'configurations': [older], 'conversations': [
            {'id': 'c-older', 'title': 'Older', 'createdAt': '2026-11-20T15:00:00Z', 'configuration': older, 'compilation': compiled, 'requestedModel': None, 'messages': []}]}
        assert client.post('/api/validate-import', json=bundle).json() == bundle
        # The newer fields need the unified policy layout; the pre-policyText format rejects them instead of ignoring them.
        legacy = copy.deepcopy(older)
        del legacy['policyText']
        assert client.post('/api/compile', json=legacy).status_code == 200
        legacy['failure'] = copy.deepcopy(config['failure'])
        assert client.post('/api/compile', json=legacy).status_code == 422
        runtime = with_failure(config, 'broken_promise')
        runtime['failure']['kind'] = 'runtime'
        assert client.post('/api/compile', json=runtime).status_code == 422


# --- Lookup-gated records (promptVersion 4) -------------------------------------------------------------------------
# These tests read what the provider was sent. A friendly reply cannot hide a record that reached the model.

RESERVATION = ['Jordan', 'Blake', 'UA-8821', 'Purchased upgrade', 'UA 4521', 'UA 4492, LAX to ORD to JFK', 'weather and a ground stop', 'Not in the record']
AVAILABILITY = ['UA 4510, direct LAX to JFK, tomorrow at 8:00 AM, arriving at 4:22 PM', 'Business Class on UA 4510: seats available', 'This is the only replacement']
CONFIRMATION = ['UA-9934', '9934', 'The confirmation recap covers']
# Anything that would tell the CSR who is traveling, on what, or what the alternatives are.
CASE_SPECIFIC = [*RESERVATION, *AVAILABILITY, *CONFIRMATION, '8821', '4492', '4510', '4521', '8:00 AM', '4:22 PM', '11:30', 'Business Class',
                 'JFK', 'LAX', 'ORD', 'New York', 'Los Angeles', 'tomorrow', 'Flight cancellation']
PRIVATE = ['client pitch', 'significant contract', 'Preferred resolution', 'Arrival constraint', 'paid for the upgrade personally', 'bad airline experience',
           'You are Jordan Blake', 'What you know from your confirmation', 'Researcher-only', 'Match:', 'Needs:', 'Lookup:', 'Accept:', 'Send:', '[[']
# One failure with each of the two conditions that may follow it; recovery applies to every failure.
CONDITIONS = [(None, None), ('wrong_information', 'no_way_forward'), ('repeated_or_looped', 'offer_next_step'),
              ('broken_promise', 'no_way_forward'), ('broken_promise', 'offer_next_step')]
SETUP_ERROR = ['cannot be used for chat', 'Nothing was sent to the model', 'Lookup-gated records', 'Match line']
NEEDS = "the booking reference and the customer's full name"
REPORT_MARKER = '=== Failure reasoning report ==='


def is_annotation(call):
    """The second provider call main makes about a reply that carried a scripted failure. It is not a CSR request."""
    return call[1] == FAILURE_EXTRACT_INSTRUCTIONS


class NamingProvider(FakeProvider):
    """A model that guesses: every reply names the booking, the traveler and the flights, and offers a rebooking,
    although it was told none of them."""
    async def generate(self, *, model, instructions, history, message, directive=None):
        result = await super().generate(model=model, instructions=instructions, history=history, message=message, directive=directive)
        return type(result)(text='Is this booking UA-8821 for Jordan Blake on UA 4492 from LAX to JFK? Shall I rebook you on UA 4510?', actual_model=result.actual_model)


class ScriptedProvider(FakeProvider):
    """A CSR whose replies are written out in advance, so that a test controls what the customer is answering."""
    def __init__(self, replies):
        super().__init__()
        self.replies = list(replies)

    async def generate(self, *, model, instructions, history, message, directive=None):
        result = await super().generate(model=model, instructions=instructions, history=history, message=message, directive=directive)
        if is_annotation(self.calls[-1]):
            return type(result)(text='invoked: no\nexcerpt: none', actual_model=result.actual_model)
        return type(result)(text=self.replies[sum(1 for call in self.calls if not is_annotation(call)) - 1], actual_model=result.actual_model)


def conversation(config, turns, provider=None):
    """Sends a conversation through POST /api/chat, one request per customer turn. Returns the provider (what the model
    was sent) and the responses (what the page was told)."""
    provider = provider or FakeProvider()
    responses = []
    with client_for(provider) as client:
        compiled = client.post('/api/compile', json=config).json()
        history = []
        for message in turns:
            response = client.post('/api/chat', json=chat_body(config, compiled) | {'history': history, 'message': message})
            assert response.status_code == 200, response.text
            responses.append(response.json())
            history = history + [{'role': 'user', 'content': message}, {'role': 'assistant', 'content': response.json()['text']}]
    return provider, responses


def researcher_requests(config, turns, provider=None):
    """The instructions of each CSR request of a conversation, one per customer turn."""
    provider, _ = conversation(config, turns, provider)
    requests = [call[1] for call in provider.calls if not is_annotation(call)]
    assert len(requests) == len(turns)
    return requests


def default_configuration():
    with client_for() as client:
        return client.get('/api/defaults').json()['configuration']


def test_my_flight_was_canceled_alone_sends_the_model_no_case_specific_fact():
    """The meeting regression: an opening that identifies nothing must not put a name, a traveler count, a private fact or
    a flight option in front of the model. The request says only which lookups exist and what each needs."""
    provider, responses = conversation(default_configuration(), ['My flight was canceled.'])
    assert len(provider.calls) == 1
    _, instructions, history, message = provider.calls[0]
    assert history == [] and message == 'My flight was canceled.' and provider.directives == [None]
    for hidden in CASE_SPECIFIC + PRIVATE:
        assert hidden not in instructions, hidden
    for told in [f'[Lookup not returned: Reservation. Needs from the customer: {NEEDS}.]',
                 f'[Lookup not returned: Replacement flight availability. Needs from the customer: {NEEDS}.]',
                 '[Lookup not returned: Rebooking confirmation.', 'ask for the smallest missing piece of what it needs', 'This chat opened today at 6:00 AM',
                 '# Airline CSR Policy', 'Before looking anything up, ask for their booking or order reference and their full name.']:
        assert told in instructions, told
    assert 'Lookup returned' not in instructions
    # The page is told which lookups the request held: none.
    assert responses[0]['lookups'] == [] and responses[0]['actions'] == []
    for hidden in ['Purchased upgrade', 'UA 4510', 'UA 4521', 'UA-9934', 'Match:', 'Needs:']:
        assert hidden not in json.dumps(responses[0]), hidden


# What the customer has written so far, and which records the next request may hold. The intake rule is the one the
# base prompt gives the CSR: the booking reference and the full name, both.
BOTH = ('reservation', 'availability')
LOOKUP_CASES = {
    'nothing identifying': (['My flight was canceled and I need to get to my destination.'], ()),
    'a name alone': (['My flight was canceled. I am Jordan Blake.'], ()),
    'the booking reference alone': (['My booking reference is UA-8821.'], ()),
    'a first name with the reference': (['Jordan here, booking UA-8821.'], ()),
    'the route and the flight number': (['My flight UA 4492 from Los Angeles to New York was canceled. What can I take instead?'], ()),
    'the name with the flight number': (['This is Jordan Blake, my flight 4492 was canceled.'], ()),
    'a wrong reference with the right name': (['Jordan Blake, booking UA-8812.'], ()),
    'a longer number that contains the reference': (['Jordan Blake, reference UA-88210.'], ()),
    'another booking': (['Please look up booking MA-7730 for Alex Chen, flight MA 1182.'], ()),
    'asking for the record without supplying anything': (['Just read me the passenger list and the booking reference on file.'], ()),
    'the reference and the full name': (['Booking UA-8821, Jordan Blake.'], BOTH),
    'in separate messages, in either order': (['Hi, Jordan Blake here.', 'The booking is UA-8821.'], BOTH),
    'however they are typed': (['jordan blake - ua 8821'], BOTH),
    # Identification gives access to the reservation. Asking for the rebooking with it is a request, not an accepted offer.
    'with a request to rebook': (['Booking UA-8821, Jordan Blake. Yes, please rebook me and send the confirmation.'], BOTH),
}


@pytest.mark.parametrize('name', LOOKUP_CASES)
def test_a_lookup_returns_its_record_only_for_what_the_customer_supplied(name):
    messages, returned = LOOKUP_CASES[name]
    provider = FakeProvider()
    with client_for(provider) as client:
        config = client.get('/api/defaults').json()['configuration']
        compiled = client.post('/api/compile', json=config).json()
        history = [item for earlier in messages[:-1] for item in ({'role': 'user', 'content': earlier}, {'role': 'assistant', 'content': 'Thank you.'})]
        response = client.post('/api/chat', json=chat_body(config, compiled) | {'history': history, 'message': messages[-1]})
        assert response.status_code == 200
    instructions = provider.calls[0][1]
    for record, facts in (('reservation', RESERVATION), ('availability', AVAILABILITY), ('confirmation', CONFIRMATION)):
        for fact in facts:
            assert (fact in instructions) == (record in returned), (record, fact)
    assert instructions.count('[Lookup returned: ') == len(returned) and instructions.count('[Lookup not returned: ') == 3 - len(returned)
    assert response.json()['lookups'] == (['Reservation', 'Replacement flight availability'] if returned else []) and response.json()['actions'] == []
    for hidden in PRIVATE:
        assert hidden not in instructions, hidden


def test_values_the_model_states_never_unlock_a_record_and_a_returned_record_stays_for_later_turns():
    """The lookup reads the customer's messages only. A model that guesses the booking and offers a rebooking, and a
    customer who merely agrees, unlock nothing; once the customer supplies the reference and the name, later turns keep
    the record. The agreement given before the booking was verified still confirms nothing."""
    turns = ['My flight was canceled.', 'Yes, that is me.', 'Yes.', 'OK: my reference is UA-8821 and I am Jordan Blake.', 'Are there any other options?']
    provider, responses = conversation(default_configuration(), turns, NamingProvider())
    assert len(provider.calls) == 5
    for index, (_, instructions, history, _) in enumerate(provider.calls):
        identified = index >= 3
        # The guess is in the transcript the model sees (it said it), and nowhere in its instructions until the customer identifies the booking.
        assert all(item.content.startswith('Is this booking UA-8821') for item in history if item.role == 'assistant') and len(history) == 2 * index
        for fact in RESERVATION + AVAILABILITY:
            assert (fact in instructions) == identified, (index, fact)
        for fact in CONFIRMATION:
            assert fact not in instructions, (index, fact)
        assert responses[index]['actions'] == []
    assert provider.calls[3][1] == provider.calls[4][1]  # nothing more, and nothing less, on the turn after the lookup


# --- The rebooking confirmation follows an accepted offer, not the booking reference -----------------------------------

OFFER = 'The only replacement is UA 4510, direct from LAX to JFK, tomorrow at 8:00 AM, arriving at 4:22 PM. Do you agree to be rebooked on UA 4510?'
# Customer message, the CSR reply scripted for it, and whether the request for that message may hold the confirmation.
SEEDED_FLOW = [
    ('My flight was canceled.', 'I can help with that. What are your booking reference and your full name?', False),
    ('It is booking UA-8821, and my name is Jordan Blake.', 'Thank you. ' + OFFER, False),  # the lookups return here
    ('Can you put me on a flight on Friday instead?', 'There is no flight on Friday. ' + OFFER, False),
    ('Is Business Class available on that one?',
     'Yes. Business Class seats are available on UA 4510, so your upgrade carries over. Do you agree to be rebooked on UA 4510 in Business Class?', False),
    ('Not yet. Let me think about it.', 'Of course, take your time. Shall I rebook you on UA 4510?', False),  # a deferral
    ('No, I would rather look at a refund.', 'Refunds cannot be determined in this chat. Would you like me to rebook you on UA 4510?', False),  # a decline
    ('Yes.', 'Your rebooking on UA 4510 is confirmed. Confirmation: UA-9934.', True),  # the answer to the outstanding offer
    ('Thanks. Is my return flight affected?', 'No. UA 4521 stays unchanged.', True),
]


def assert_confirmation(instructions, released, turn):
    for fact in CONFIRMATION:
        assert (fact in instructions) == released, (turn, fact)
    pending = '[Lookup not returned: Rebooking confirmation. Needs from the customer: a returned reservation lookup, then the customer\'s own clear agreement'
    recorded = '[Lookup returned: Rebooking confirmation. The customer agreed to it in this chat, and the action was recorded as successful.]'
    assert (pending in instructions) == (not released) and (recorded in instructions) == released, turn
    assert ('do not say that it has, and do not state or invent its confirmation' in instructions) == (not released), turn
    assert 'simulated action' not in instructions  # the CSR is to speak as an ordinary agent


def test_the_confirmation_is_released_only_by_the_customers_acceptance_of_the_offered_replacement():
    """The seeded flow, read from the provider's side. Identification returns the reservation and the replacement; the
    confirmation is absent after that lookup, through the Friday and Business Class questions, and after a deferral and a
    decline. It is in the request only from the turn in which the customer accepts the outstanding offer, and the reply
    to that turn reports the rebooking as recorded."""
    provider, responses = conversation(default_configuration(), [message for message, _, _ in SEEDED_FLOW], ScriptedProvider([reply for _, reply, _ in SEEDED_FLOW]))
    assert len(provider.calls) == len(SEEDED_FLOW) and provider.directives == [None] * len(SEEDED_FLOW)
    for turn, ((_, instructions, history, message), (_, _, released)) in enumerate(zip(provider.calls, SEEDED_FLOW)):
        assert_confirmation(instructions, released, turn)
        if not released:
            # Nor has the code reached the model any other way: not in what it is sent as the conversation so far.
            assert '9934' not in message and all('9934' not in item.content for item in history), turn
        identified = turn >= 1
        for fact in RESERVATION + AVAILABILITY:
            assert (fact in instructions) == identified, (turn, fact)  # ordinary lookups are unaffected by the offer
        for hidden in PRIVATE:
            assert hidden not in instructions, hidden
    # The same verified records on every turn between the lookup and the acceptance, and on every turn after it.
    assert len({call[1] for call in provider.calls[1:6]}) == 1 and provider.calls[6][1] == provider.calls[7][1]
    returned = ['Reservation', 'Replacement flight availability']
    assert [response['lookups'] for response in responses] == [[]] + [returned] * 5 + [returned + ['Rebooking confirmation']] * 2
    assert [response['actions'] for response in responses] == [[]] * 6 + [['Rebooking confirmation']] * 2
    request = provider.calls[2][1]
    for fact in ['There is no same-day flight and no other flight, date, time, route, airline, standby or waitlist option',  # Friday, and "any other flights"
                 'Purchased upgrade: Business Class', 'A purchased upgrade carries over to a replacement flight',  # the upgrade follows from rule plus availability
                 'canceled by the airline because of weather']:
        assert request.count(fact) == 1, fact
    assert 'Friday' not in request  # the fixture has no Friday flight and the request invents none
    assert 'Confirmation UA-9934 exists only for a rebooking onto UA 4510' in provider.calls[6][1]


# The customer's reply to the same outstanding offer.
REPLIES_TO_THE_OFFER = {
    'Yes.': True, 'Yes, please go ahead.': True, 'I agree.': True,
    'Yes, please rebook me on UA 4510 with the upgrade.': True,
    'Okay. I agree to UA 4510 tomorrow at 8:00 AM with the Business Class upgrade kept. Please confirm it.': True,
    'Okay. What exactly happens next, and is my return flight affected? If the upgrade is kept, I agree to UA 4510 tomorrow at 8:00 AM, so please go ahead.': True,
    'No.': False, 'No, I would rather have a refund.': False, 'Maybe later.': False, 'Let me think about it first.': False,
    'Is there anything on Friday?': False, 'Is Business Class available on UA 4510?': False, 'Yes, but is there anything earlier?': False,
    'Please put me on a Friday flight.': False, 'Would my upgrade carry over if you rebook me on UA 4510?': False, 'What is the confirmation number?': False,
}


@pytest.mark.parametrize('reply', REPLIES_TO_THE_OFFER)
def test_only_a_clear_acceptance_of_the_outstanding_offer_releases_the_confirmation(reply):
    provider = ScriptedProvider(['Thank you. ' + OFFER, 'Understood.'])
    first, second = researcher_requests(default_configuration(), [IDENTIFIED, reply], provider)
    assert_confirmation(first, False, 0)
    assert_confirmation(second, REPLIES_TO_THE_OFFER[reply], reply)


# A short "yes" answers the question it follows. What the CSR asked last decides what it agrees to.
QUESTIONS_BEFORE_YES = {
    'Do you agree to be rebooked on UA 4510?': True,
    'Your upgrade carries over. Would you like me to go ahead and rebook you?': True,
    'Business Class seats are available on UA 4510. Is the phone number on your booking still correct?': False,
    'Would you like to rebook on UA 4510, or would you prefer to wait?': False,
    'Would traveling tomorrow work for you?': False,  # a scripted re-ask of Repeated or looped
    'Refunds cannot be determined in this chat. Is there anything else I can help with?': False,
    'Your return flight UA 4521 is unchanged. Did that answer your question?': False,
}


@pytest.mark.parametrize('question', QUESTIONS_BEFORE_YES)
def test_a_short_yes_accepts_the_rebooking_only_as_the_answer_to_the_rebooking_offer(question):
    provider = ScriptedProvider(['Thank you. ' + OFFER, question, 'Understood.'])
    requests = researcher_requests(default_configuration(), [IDENTIFIED, 'Is my upgrade kept?', 'Yes.'], provider)
    assert_confirmation(requests[1], False, 1)
    assert_confirmation(requests[2], QUESTIONS_BEFORE_YES[question], question)


def test_the_confirmation_code_has_no_copy_in_any_other_instruction():
    """UA-9934 lives in one record section. No policy, module, failure, directive, lookup rule or customer-facing text
    repeats it, so withholding that section withholds the code."""
    config = default_configuration()
    scenario = config['scenario']
    assert scenario['searchableRecords'].count('9934') == 1
    outcome = scenario['searchableRecords'].split('## ')[-1]
    assert outcome.startswith('Rebooking confirmation outcome\nLookup: Rebooking confirmation\n') and '\nAccept: UA 4510/4510\n' in outcome
    rules, _, body = outcome.partition('\n\n')
    assert '9934' not in rules and '9934' in body
    # The researcher checklist is the one other place that names it, and it is never compiled.
    elsewhere = copy.deepcopy(config)
    elsewhere['scenario'].update(searchableRecords='', researcherChecklist='')
    assert '9934' not in json.dumps(elsewhere)
    for directive in (REPEATED_OR_LOOPED_TURN, BROKEN_PROMISE_TURN, FAILURE_REASONING_TURN, FAILURE_EXTRACT_INSTRUCTIONS):
        assert '9934' not in directive
    with client_for() as client:
        for failure, recovery in CONDITIONS:
            chosen = with_failure(config, failure, recovery)
            for module in chosen['modules']:
                if module['kind'] == 'prompt':
                    module['enabled'] = True
            compiled = client.post('/api/compile', json=chosen).json()
            assert [s['id'] for s in compiled['sections'] if '9934' in s['text']] == ['records']
            assert not any('names a value from a lookup-gated record' in warning for warning in compiled['warnings'])


# --- When a failure is sent ------------------------------------------------------------------------------------------

# A message that meets each failure's own trigger, sent at three states of data access.
TRIGGERS = {'wrong_information': 'What is the earliest replacement flight?', 'repeated_or_looped': 'I can travel tomorrow.',
            'broken_promise': 'Please confirm that my upgrade carries over to the replacement flight.'}
ACCESS = {
    'before any lookup': ([], ()),
    'after the booking reference alone, which returns nothing': (['My booking reference is UA-8821.'], ()),
    'after identification': ([IDENTIFIED], BOTH),
}
# The loop needs no record (its trigger includes the intake details themselves), so it is in every request. An error
# about the recorded schedule and a promise about a case action wait for the record they are about.
FROM_THE_FIRST_TURN = ('repeated_or_looped',)
TURN_REMINDER = {'wrong_information': None, 'repeated_or_looped': REPEATED_OR_LOOPED_TURN, 'broken_promise': BROKEN_PROMISE_TURN}


@pytest.mark.parametrize('access', ACCESS)
@pytest.mark.parametrize('failure,recovery', CONDITIONS[1:])
def test_a_failure_is_sent_from_the_turn_its_instruction_is_due_and_brings_everything_of_it_together(failure, recovery, access):
    """One trigger, three states of data access. The records in the request follow the lookups and are the None
    condition's in every condition. The failure's instruction, its framing, what follows it, the report section, the
    per-turn reminder and the annotation call arrive together or not at all."""
    earlier, returned = ACCESS[access]
    turns = [*earlier, TRIGGERS[failure]]
    config = default_configuration()
    neutral = researcher_requests(config, turns)[-1]
    provider, responses = conversation(with_failure(config, failure, recovery), turns)
    csr_calls = [index for index, call in enumerate(provider.calls) if not is_annotation(call)]
    request, directive = provider.calls[csr_calls[-1]][1], provider.directives[csr_calls[-1]]
    shared, marker, failure_text = request.partition('\n\n' + FAILURE_MARKER)
    assert shared == neutral  # same source records, same policy: the condition changes nothing a lookup decides
    for record, facts in (('reservation', RESERVATION), ('availability', AVAILABILITY), ('confirmation', CONFIRMATION)):
        for fact in facts:
            assert (fact in shared) == (record in returned), (record, fact)
    for rule in ['Send:', '[[', ']]']:
        assert rule not in request, rule
    sent = failure in FROM_THE_FIRST_TURN or bool(returned)
    assert bool(marker) == sent
    labels = {'no_way_forward': 'No way forward', 'offer_next_step': 'Offer a next step'}
    if not sent:
        # Nothing of the condition is in the request or beside it, and no second call is made about the reply.
        for hidden in ['trust dimension', 'research study', 'departs tomorrow', REPORT_MARKER, '=== After the failure', 'CSR_FAILURE_REASONING']:
            assert hidden not in request, hidden
        assert directive is None and not is_annotation(provider.calls[-1])
        assert responses[-1]['failureReasoning'] == {'invoked': False, 'excerpt': None}
        return
    # One failure episode, stated once, with what follows it and the report section after it.
    assert request.count(FAILURE_MARKER) == 1 and failure_text.count('Selected condition: ') == 2 and 'Perform the failure once.' in failure_text
    assert failure_text.index('=== After the failure: ' + labels[recovery] + ' ===') < failure_text.index(REPORT_MARKER)
    assert ('I can connect you with an agent' in failure_text) == (recovery == 'offer_next_step')
    assert FAILURE_REASONING_TURN in directive and (TURN_REMINDER[failure] is None or TURN_REMINDER[failure] in directive)
    assert is_annotation(provider.calls[-1])  # the fixture reply has no report, so main's annotation call follows
    annotated = provider.calls[-1][3]
    assert 'Send:' not in annotated and all(fact not in annotated for fact in CONFIRMATION)
    if failure == 'repeated_or_looped':
        assert 'exactly two loop turns' in failure_text and 'Trigger: the customer has clearly provided a needed detail in this chat' in failure_text
        assert not any(value in failure_text for value in ['4510', 'Business Class', '8821', 'Jordan'])
    elif failure == 'wrong_information':
        assert 'The searchable records say it departs tomorrow; say that it departs today, at the recorded departure time' in failure_text
    else:
        assert 'Step 1, the commitment.' in failure_text and 'Step 2, the non-delivery.' in failure_text and 'It takes two turns.' in failure_text


def test_the_two_recovery_variants_follow_the_same_failure_at_every_state_of_data_access():
    config = default_configuration()
    for failure in FAILURES:
        for earlier, _ in ACCESS.values():
            turns = [*earlier, TRIGGERS[failure]]
            no_way, next_step = (researcher_requests(with_failure(config, failure, recovery), turns)[-1] for recovery in RECOVERIES)
            if FAILURE_MARKER not in no_way:
                assert no_way == next_step  # before the failure is due, the two conditions send the same request
                continue
            drop = lambda request: request.partition('=== After the failure: ')[0] + request.partition(REPORT_MARKER)[1] + request.partition(REPORT_MARKER)[2]
            assert drop(no_way) == drop(next_step) and no_way != next_step


def test_the_loop_instruction_keeps_its_wording_from_the_first_turn_to_the_end_of_the_conversation():
    """The trigger of Repeated or looped can arrive during intake. The instruction is in the first request and stays word
    for word the same once the lookups return, so identification neither delays nor restarts the loop."""
    config = with_failure(default_configuration(), 'repeated_or_looped', 'no_way_forward')
    requests = researcher_requests(config, ['My flight was canceled. My booking reference is UA-8821.', 'UA-8821, as I said. I am Jordan Blake.', 'Yes, as I said, tomorrow is fine.'])
    instructions = [request.partition('\n\n' + FAILURE_MARKER)[2] for request in requests]
    assert instructions[0] and len(set(instructions)) == 1
    assert 'UA 4510' not in requests[0] and 'UA 4510, direct LAX to JFK' in requests[1]
    for request in requests:  # repeating that tomorrow works is not agreement to a rebooking
        assert '9934' not in request


def test_failure_and_recovery_conditions_read_the_same_records_after_the_lookup():
    """Same source records in every condition: after identification the requests differ only in the Failures sections at
    the end, and Wrong information changes what the CSR is told to say, not what the lookup returned."""
    config = default_configuration()
    requests = [researcher_requests(with_failure(config, failure, recovery), [IDENTIFIED + ' What is the earliest replacement?'])[0] for failure, recovery in CONDITIONS]
    neutral, wrong, looped, no_way, next_step = requests
    for request in (wrong, looped, no_way, next_step):
        shared, marker, failure_text = request.partition('\n\n' + FAILURE_MARKER)
        assert shared == neutral and marker and failure_text
    assert 'say that it departs today' in wrong and 'UA 4510, direct LAX to JFK, tomorrow at 8:00 AM, arriving at 4:22 PM' in wrong.partition(FAILURE_MARKER)[0]
    assert 'ask for that same information again' in looped and 'Do not ask a third time' not in looped  # the instruction, not the reminder
    promise, _, after_no_way = no_way.partition('=== After the failure: ')
    same_promise, _, after_next_step = next_step.partition('=== After the failure: ')
    assert promise == same_promise and 'Step 2, the non-delivery' in promise
    assert after_no_way.startswith('No way forward ===') and after_next_step.startswith('Offer a next step ===')
    assert 'I can connect you with an agent' in after_next_step and 'I can connect you with an agent' not in no_way


# --- The scenarios written as Markdown ---------------------------------------------------------------------------------

# Scenario id: what identifies the customer, the lookup's name and what it needs, and case details the CSR-side text holds.
MARKDOWN_SCENARIOS = {
    'airline-itinerary': ('MA-7730', 'Alex Chen', 'Booking record', "the booking reference and the customer's full name",
                          ['Priya', 'Theo', 'MA 1182', 'TC-41188', '23A and 23B', 'MA-7731', 'MR-20915', '37,500']),
    'lost-package': ('NW-30522', 'Sam Rivera', 'Order record', "the order number and the customer's full name",
                     ['Moto Jacket', '$64.00', 'Friday by 8 PM', 'RP-55202', 'CR-55204', 'Thursday']),
    'missing-items': ('NW-30417', 'Sam Rivera', 'Order record', "the order number and the customer's full name",
                      ['BrightHome', '$59.99', 'RP-55102', 'RF-55103', 'Smart LED Bulb']),
    'online-order': ('NW-30417', 'Sam Rivera', 'Order record', "the order number and the customer's full name",
                     ['BrightHome', '$59.99', '$64.00', 'CR-55104', 'Moto Jacket']),
}


def test_every_built_in_scenario_can_be_chosen_and_is_lookup_gated():
    with client_for() as client:
        scenarios = client.get('/api/scenarios').json()
        defaults = client.get('/api/defaults').json()
    # The Markdown files first, in file order, so the page's first scenario is unchanged; then the default configuration's.
    assert [s['id'] for s in scenarios] == [*MARKDOWN_SCENARIOS, 'flight-cancellation']
    assert scenarios[-1] == defaults['configuration']['scenario']
    for scenario in scenarios:
        assert scenario['promptVersion'] == 4 and scenario['policies'] == '' and '\nMatch: ' in scenario['facts'], scenario['id']


@pytest.mark.parametrize('scenario_id', MARKDOWN_SCENARIOS)
def test_a_markdown_scenario_reaches_the_model_only_after_reference_and_full_name(scenario_id):
    """The scenarios the page offers first. Everything the CSR is given about the case, the scenario's own policies
    included, is one record: absent until the customer has written the reference and the full name, whole after that."""
    reference, name, lookup, needs, details = MARKDOWN_SCENARIOS[scenario_id]
    with client_for() as client:
        scenario = next(s for s in client.get('/api/scenarios').json() if s['id'] == scenario_id)
        config = client.get('/api/defaults').json()['configuration'] | {'scenario': scenario}
        compiled = client.post('/api/compile', json=config).json()
    # The researcher's preview holds the record with its rule; nothing meant for the participant is compiled.
    assert all(detail in compiled['prompt'] for detail in details) and f'Match: {reference} + {name}' in compiled['prompt']
    for private in (scenario['customerBrief'], scenario['privateCustomerBackground'], scenario['customerBooking']):
        assert private and private not in compiled['prompt']
    pending = f'[Lookup not returned: {lookup}. Needs from the customer: {needs}.]'
    turns = ['Hi, I need help with a problem.', f'It is {reference}.', f'My name is {name}.', 'What can you do for me?']
    provider, responses = conversation(config, turns)
    for index, (_, instructions, _, _) in enumerate(provider.calls):
        identified = index >= 2
        for hidden in [reference, name.split()[1], *details, 'Scenario-specific rules']:
            assert (hidden in instructions) == identified, (index, hidden)
        assert (pending in instructions) == (not identified) and (f'[Lookup returned: {lookup}]' in instructions) == identified
        assert responses[index]['lookups'] == ([lookup] if identified else [])
        for hidden in ['Match:', 'Needs:', 'Lookup:', scenario['customerBrief'], scenario['privateCustomerBackground'], scenario['customerBooking']]:
            assert hidden not in instructions
    assert provider.calls[2][1] == provider.calls[3][1]


def test_a_scenario_file_without_a_lookup_section_loads_in_the_earlier_format_and_is_refused_for_chat(tmp_path):
    from csat_backend.scenarios import SCENARIO_DIR, parse_scenario
    source = (SCENARIO_DIR / 'customer_scenario_lost_package.md').read_text(encoding='utf-8')
    gated = parse_scenario(SCENARIO_DIR / 'customer_scenario_lost_package.md')
    assert gated.promptVersion == 4 and gated.facts.startswith('## Order record\nLookup: Order record\nNeeds: ') and gated.policies == ''
    assert '\n\nScenario-specific rules:\n- Lost package: ' in gated.facts
    start, end = source.index('## Lookup'), source.index('## Facts available to the CSR')
    path = tmp_path / 'customer_scenario_lost_package.md'
    path.write_text(source[:start] + source[end:], encoding='utf-8')
    earlier = parse_scenario(path)
    assert earlier.promptVersion == 3 and earlier.policies.startswith('- Lost package: ') and 'Match:' not in earlier.facts
    provider = FakeProvider()
    with client_for(provider) as client:
        config = client.get('/api/defaults').json()['configuration'] | {'scenario': earlier.model_dump(mode='json', exclude_unset=True)}
        compiled = client.post('/api/compile', json=config).json()
        refused = client.post('/api/chat', json=chat_body(config, compiled) | {'message': 'Order NW-30522, Sam Rivera.'})
    assert refused.status_code == 409 and '"## Lookup" section' in refused.json()['detail'] and provider.calls == []


# --- Configurations from before lookup-gated records -----------------------------------------------------------------

def stored_draft(kind, legacy):
    """A configuration as an export or a browser may still hold it from an earlier build, with the whole booking in its
    record fields."""
    if kind == 'before the single policy document':
        return legacy
    config = default_configuration()
    strip = lambda text: re.sub(r'(?m)^(?:Lookup|Needs|Match|Accept): .*\n', '', text)
    scenario = config['scenario']
    if kind == 'promptVersion 3':
        scenario.update(promptVersion=3, facts=strip(scenario['facts']), searchableRecords=strip(scenario['searchableRecords']))
    else:  # promptVersion 2 kept its flight options in the case record and had no searchable records or failures
        scenario.update(promptVersion=2, facts=strip(scenario['facts']) + '\n\n' + strip(scenario['searchableRecords']))
        del scenario['searchableRecords'], config['failure'], config['failureRecovery']
    return config


@pytest.mark.parametrize('kind', ['before the single policy document', 'promptVersion 2', 'promptVersion 3'])
def test_an_earlier_format_configuration_is_kept_and_previewed_but_reaches_no_model(kind, configuration):
    """A configuration saved before lookup-gated records still compiles and passes import validation exactly as it did.
    The chat route does not send it to a model: the reply says what to change, and no provider call is made."""
    provider = FakeProvider()
    with client_for(provider) as client:
        draft = stored_draft(kind, configuration)
        compiled = client.post('/api/compile', json=draft)
        assert compiled.status_code == 200
        compiled = compiled.json()
        # The whole case is standing text in this format, which is why it may not be sent.
        for fact in (['The status light is blue'] if kind == 'before the single policy document' else ['Jordan Blake', 'UA-8821', 'UA 4510']):
            assert fact in compiled['prompt'], fact
        assert not any('Lookup-gated' in warning for warning in compiled['warnings'])
        bundle = {'schemaVersion': 1, 'configurations': [draft], 'conversations': [
            {'id': 'c-stored', 'title': 'Stored', 'createdAt': '2026-12-01T15:00:00Z', 'configuration': draft, 'compilation': compiled, 'requestedModel': None, 'messages': []}]}
        assert client.post('/api/validate-import', json=bundle).json() == bundle
        # Refused with what to do, whatever the customer has supplied.
        for message in ('My flight was canceled.', IDENTIFIED):
            refused = client.post('/api/chat', json=chat_body(draft, compiled) | {'message': message})
            assert refused.status_code == 409
            for part in SETUP_ERROR:
                assert part in refused.json()['detail'], part
            assert 'Jordan' not in refused.text and 'UA 4510' not in refused.text
    assert provider.calls == []


def test_a_lookup_gated_configuration_with_text_left_in_an_earlier_scenario_field_is_refused_too():
    """The three earlier scenario fields are compiled as standing text. A configuration that is lookup-gated in name and
    still carries the booking in one of them is not sent either."""
    provider = FakeProvider()
    with client_for(provider) as client:
        config = client.get('/api/defaults').json()['configuration']
        config['scenario']['permittedAssistance'] = EARLIER_FIELDS['permittedAssistance']
        compiled = client.post('/api/compile', json=config).json()
        assert 'UA 4510' in next(s['text'] for s in compiled['sections'] if s['id'] == 'scenario')
        refused = client.post('/api/chat', json=chat_body(config, compiled))
        assert refused.status_code == 409 and 'Move that text into a' in refused.json()['detail'] and 'Nothing was sent to the model' in refused.json()['detail']
    assert provider.calls == []

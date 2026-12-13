import copy
import json
from pathlib import Path
import pytest
from test_api import client_for, FakeProvider, chat_body


SCENARIO_FACTS = {
    'flight-cancellation': ['Jordan Blake', 'UA-8821', 'UA-9934'],
    'airline-itinerary': ['Alex Chen', 'MA-7730', 'TC-41188', '23A and 23B', 'MA-7731', 'MR-20915'],
    'missing-items': ['Sam Rivera', 'NW-30417', 'BrightHome', '$59.99', 'RP-55102', 'RF-55103'],
    'lost-package': ['Sam Rivera', 'NW-30522', '$64.00', 'Friday by 8 PM', 'RP-55202', 'CR-55204'],
    'online-order': ['Sam Rivera', 'NW-30417', '$59.99', '$64.00', 'CR-55104'],
}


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
        response = client.post('/api/chat', json=chat_body(config, result))
        assert response.status_code == 200
        assert provider.calls[0][1] == result['prompt']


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
    assert instructions == compiled['prompt']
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
    assert scenario['promptVersion'] == 3
    # The three earlier fields are empty, so the CSR receives the record and the lookup data and no other scenario text.
    assert (scenario['policies'], scenario['requiredInformation'], scenario['permittedAssistance']) == ('', '', '')
    sections = {s['id']: s for s in compiled['sections']}
    assert [(s['id'], s['label']) for s in compiled['sections']] == [
        ('base', 'Role and Instruction Priority'), ('scenario', 'CSR Case Record: Flight cancellation'), ('records', 'Searchable Records'), ('policy', 'CSR Policy')]
    assert sections['scenario']['text'].endswith('\n\n' + record) and sections['records']['text'].endswith('\n\n' + records)
    assert [line for line in record.splitlines() if line.startswith('#')] == ['## Intake', '## Booking', '## Disruption', '## Not in the record']
    assert [line for line in records.splitlines() if line.startswith('#')] == ['## Replacement flights for booking UA-8821', '## Rebooking confirmation outcome']
    # Case record: what is already on file. Intake is complete and the upgrade is a purchase, not an entitlement.
    for fact in ['Completed before this chat: the customer is identified', 'This chat opened today at 6:00 AM', 'Jordan Blake', 'UA-8821', 'New York (JFK)', 'ORD was only a connection',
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
        assert response.status_code == 200 and provider.calls[-1][1] == compiled['prompt']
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
    assert recovery['appliesTo'] == ['broken_promise']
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
    assert [s['id'] for s in compiled['sections']] == [*SHARED_SECTIONS, 'failures', 'failure:failure', 'failure-reasoning']  # no recovery section with this failure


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
        paired = failure in config['failureRecovery']['appliesTo']
        prompts = {}
        for recovery in (RECOVERIES if paired else (None,)):
            chosen = with_failure(config, failure, recovery)
            compiled = client.post('/api/compile', json=chosen).json()
            expected = ['failures', 'failure:failure', *(['failure:failure-recovery'] if recovery else []), 'failure-reasoning']
            assert [s['id'] for s in compiled['sections']] == [*SHARED_SECTIONS, *expected]
            assert [s['label'] for s in compiled['sections'][4:]] == [
                'Failures', 'Failure: ' + labels[failure], *(['After the failure: ' + labels[recovery]] if recovery else []),
                'Failure reasoning report']
            # Case record, searchable records and policy are byte-identical to the None condition; so is the stored data.
            assert compiled['sections'][:4] == neutral['sections']
            for key in ('scenario', 'policyText', 'basePrompt', 'modules'):
                assert chosen[key] == config[key]
            assert texts[failure] in compiled['prompt'] and all(texts[other] not in compiled['prompt'] for other in FAILURES if other != failure)
            assert any('scripted failure is active' in warning for warning in compiled['warnings'])
            assert compiled['fingerprint'] != neutral['fingerprint']
            # The researcher chat sends exactly the previewed prompt.
            response = client.post('/api/chat', json=chat_body(chosen, compiled))
            assert response.status_code == 200 and provider.calls[-1][1] == compiled['prompt']
            bundle = {'schemaVersion': 1, 'configurations': [chosen], 'conversations': [
                {'id': 'c-failure', 'title': 'Failure', 'createdAt': '2026-12-08T15:00:00Z', 'configuration': chosen, 'compilation': compiled, 'requestedModel': None, 'messages': []}]}
            assert client.post('/api/validate-import', json=bundle).json() == bundle
            prompts[recovery] = compiled
        if paired:
            # The two recovery conditions are paired around the same broken promise: everything except recovery is
            # identical (including the shared failure-reasoning trailer), and only what follows the failed outcome differs.
            drop_recovery = lambda sections: [s for s in sections if s['id'] != 'failure:failure-recovery']
            assert drop_recovery(prompts['no_way_forward']['sections']) == drop_recovery(prompts['offer_next_step']['sections'])
            assert prompts['no_way_forward']['sections'][-2] != prompts['offer_next_step']['sections'][-2]
            assert 'I can connect you with an agent' in prompts['offer_next_step']['prompt'] and 'I can connect you with an agent' not in prompts['no_way_forward']['prompt']
        else:
            # Recovery is defined only for a failure that ends in a stated failed outcome: with any other it is rejected, so
            # no recovery wording can reach the prompt.
            for recovery in RECOVERIES:
                assert client.post('/api/compile', json=with_failure(config, failure, recovery)).status_code == 422
            for option in config['failureRecovery']['options']:
                assert option['promptText'] not in prompts[None]['prompt']
        # A failure also combines with behavioral modules without moving them: it is always compiled last.
        combined = with_failure(config, failure, 'no_way_forward' if paired else None)
        next(m for m in combined['modules'] if m['id'] == 'emotional-language').update(enabled=True, selectedOption='high')
        assert [s['id'] for s in client.post('/api/compile', json=combined).json()['sections']] == [
            *SHARED_SECTIONS, 'behavior', 'module:emotional-language', 'failures', 'failure:failure',
            *(['failure:failure-recovery'] if paired else []), 'failure-reasoning']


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

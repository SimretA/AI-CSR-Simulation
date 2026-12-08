import copy
import json
from pathlib import Path
import pytest
from test_api import client_for, FakeProvider, chat_body


def test_only_flight_cancellation_is_offered():
    with client_for() as client:
        defaults = client.get('/api/defaults').json()
    assert [s['id'] for s in defaults['scenarios']] == ['flight-cancellation']
    assert defaults['configuration']['scenario'] == defaults['scenarios'][0]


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


def test_reordered_flight_modules_reach_the_provider_in_display_order():
    """The instructions sent to the model follow the module order, matching the View Prompt preview."""
    provider = FakeProvider()
    with client_for(provider) as client:
        config = client.get('/api/defaults').json()['configuration']
        by_id = {m['id']: m for m in config['modules']}
        by_id['problem-solving-competence'].update(enabled=True, selectedOption='high')
        by_id['emotional-language'].update(enabled=True, selectedOption='high')
        assert by_id['problem-solving-competence']['order'] < by_id['emotional-language']['order']
        by_id['emotional-language']['order'], by_id['problem-solving-competence']['order'] = 0, 2
        by_id['self-reference']['order'] = 1
        compiled = client.post('/api/compile', json=config).json()
        assert [s['id'] for s in compiled['sections']] == ['base', 'scenario', 'policy', 'behavior', 'module:emotional-language', 'module:problem-solving-competence']
        response = client.post('/api/chat', json=chat_body(config, compiled))
    assert response.status_code == 200
    instructions = provider.calls[0][1]
    assert instructions == compiled['prompt']
    assert instructions.index('Module: Emotional language') < instructions.index('Module: Competence language')
    assert instructions.startswith('=== Role and Instruction Priority ===')


def test_default_policy_is_one_shared_document_identical_in_every_condition():
    """One scenario, one policy, independent behavioral variables: every High/Low and I/We cell gets the same facts and rules."""
    import re
    with client_for() as client:
        config = client.get('/api/defaults').json()['configuration']
        policy = config['policyText']
        assert 'csrPolicy' not in config['scenario'] and config['scenario']['policies'] == ''
        assert [line for line in policy.splitlines() if line.startswith('#')] == [
            '# Airline CSR Policy', '## General Rules', '## Domain Knowledge', '## Booking / Modifications', '## Cancellations',
            '## Refunds / Compensation', '## Escalation']
        # The policy holds rules, not case facts: nothing in it names this booking, these flights or these airports.
        assert not re.search(r'UA[ -]?\d{4}|Jordan|JFK|LAX|ORD|\d{1,2}:\d{2}', policy)
        neutral = client.post('/api/compile', json=config).json()
        assert [s['id'] for s in neutral['sections']] == ['base', 'scenario', 'policy']
        shared = {s['id']: s for s in neutral['sections']}
        assert shared['policy']['text'].endswith(policy) and neutral['prompt'].count('# Airline CSR Policy') == 1
        fingerprints = {neutral['fingerprint']}
        for module in [m for m in config['modules'] if m['kind'] == 'prompt']:
            for option in module['options']:
                candidate = copy.deepcopy(config)
                next(m for m in candidate['modules'] if m['id'] == module['id']).update(enabled=True, selectedOption=option['key'])
                compiled = client.post('/api/compile', json=candidate).json()
                sections = {s['id']: s for s in compiled['sections']}
                assert list(sections) == ['base', 'scenario', 'policy', 'behavior', f"module:{module['id']}"]
                assert all(sections[key] == shared[key] for key in ('base', 'scenario', 'policy'))
                assert compiled['prompt'].count('# Airline CSR Policy') == 1 and compiled['prompt'].count('=== CSR Policy ===') == 1
                assert option['promptText'] in sections[f"module:{module['id']}"]['text']
                fingerprints.add(compiled['fingerprint'])
        assert len(fingerprints) == 11  # five prompt modules x two conditions, plus the neutral prompt
    scenario = shared['scenario']['text']
    # The facts of the existing case stay in the scenario layer.
    for fact in ['Jordan Blake', 'UA-8821', 'UA 4492', 'weather and a ground stop at ORD', 'UA 4510, direct LAX to JFK, tomorrow at 8:00 AM, arriving at 4:22 PM',
                 'Business Class upgrade preserved', 'Overnight hotel: not covered', 'UA 4521, JFK to LAX, is protected and stays unchanged', 'Confirmation UA-9934',
                 'only after the customer explicitly agrees']:
        assert fact in scenario, fact
    # The existing confirmation and task-handling rules are stated once, in the policy.
    for rule in ["obtain the customer's explicit agreement", 'A question, an expressed preference or a request for an explanation is not agreement',
                 'clearly labeled as simulated', 'Do not offer or imply other flights', 'Refunds cannot be determined in this chat',
                 'No compensation can be offered in this chat', 'Do not present them as a DOT rule', 'no supervisor transfer',
                 'do not ask again once matched', 'Do not invent records']:
        assert rule in policy and neutral['prompt'].count(rule) == 1, rule


# The default scenario as it was before its separate fields were consolidated into the case record.
EARLIER_FIELDS = {
    'facts': "Simulated booking record: Jordan Blake, booking UA-8821. Original flight UA 4492, LAX to ORD to JFK, departing today at 11:30 AM, was canceled because of weather and a ground stop at ORD. JFK is the final destination; ORD is only a connection. The purchased Business Class upgrade is eligible to carry over. Return flight UA 4521, JFK to LAX, is protected in the original booking. An overnight hotel is not covered for this weather cancellation; this is a fictional rule of this scenario.\nNot in the record: the purpose or stakes of the trip, ticket price, fare rules, the original base fare class, fare differences, payment method, loyalty status, contact details, seat numbers or seat maps, baggage and meal entitlements, and the date and time of the return flight.",
    'requiredInformation': "The customer's name or booking reference, to match the record above, if neither has been supplied in the conversation; no physical ID or boarding pass is visible in this text chat. JFK as the final destination is already known from the record; ask about an undisclosed constraint only when needed. The customer's explicit agreement to the proposed itinerary (UA 4510 with the Business Class upgrade preserved) before it is confirmed; a hotel question is not agreement to rebook. No receipt or other documentation is needed.",
    'permittedAssistance': "Rebooking: exactly one replacement is available: UA 4510, direct LAX to JFK, tomorrow at 8:00 AM, arriving at 4:22 PM, with the purchased Business Class upgrade preserved. The replacement and the Business Class availability are fixed simulated options. No other flights, dates, times, routes, airlines, standby or waitlist options exist in this scenario.\nConfirmation: UA 4510 is a proposal until the customer explicitly agrees to that itinerary with the upgrade preserved. After explicit agreement, state that the rebooking is confirmed within this simulation only, give the simulated confirmation UA-9934, and recap the upgrade, the hotel limitation and the protected return. If the customer declines, the case stays unresolved.\nOvernight stay: the customer can arrange accommodation at their own expense; no price, availability or booking information is available. Meals and ground transport are not defined in this scenario.\nReturn flight: UA 4521, JFK to LAX, stays protected and unchanged whether or not the replacement is accepted. It cannot be changed or rebooked in this chat.\nNot available in this scenario: a refund determination, any compensation, and any follow-up outside this chat.",
}


def test_default_scenario_is_a_customer_task_and_one_case_record():
    """The scenario layer is the case record alone: case facts, the one available option and its simulated outcome."""
    with client_for() as client:
        config = client.get('/api/defaults').json()['configuration']
        scenario = config['scenario']
        compiled = client.post('/api/compile', json=config).json()
    record = scenario['facts']
    # The three earlier fields are empty, so the CSR receives the name and the record and nothing else.
    assert (scenario['policies'], scenario['requiredInformation'], scenario['permittedAssistance']) == ('', '', '')
    sections = {s['id']: s['text'] for s in compiled['sections']}
    assert sections['scenario'] == f"Scenario: Flight cancellation\n\nFacts available to the CSR:\n{record}"
    assert [line for line in record.splitlines() if line.startswith('#')] == [
        '## Booking', '## Disruption', '## Available option', '## Simulated outcome', '## Unchanged or not covered', '## Not in the record']
    # No fact of the existing case is lost.
    for fact in ['Jordan Blake', 'UA-8821', 'New York (JFK)', 'ORD was only a connection', 'UA 4492, LAX to ORD to JFK, departing today at 11:30 AM',
                 'canceled because of weather and a ground stop at ORD', 'UA 4510, direct LAX to JFK, tomorrow at 8:00 AM, arriving at 4:22 PM',
                 'purchased Business Class upgrade preserved', 'eligible to carry over', 'the only replacement', 'no same-day flight',
                 'no other flight, date, time, route, airline, standby or waitlist option', 'fixed simulated options',
                 'UA-9934', 'only after the customer explicitly agrees to that itinerary', 'recap covers the upgrade, the hotel limitation and the protected return flight',
                 'UA 4521, JFK to LAX, is protected and stays unchanged whether or not the replacement is accepted', 'No change to it is available in this chat',
                 'Overnight hotel: not covered for this weather cancellation', 'fictional rule of this scenario', 'Meals and ground transport: not defined']:
        assert fact in record, fact
    # Everything the earlier record listed as unknown is still listed as unknown.
    assert EARLIER_FIELDS['facts'].split('Not in the record: ')[1] == record.split('## Not in the record\n\n')[1][0].lower() + record.split('## Not in the record\n\n')[1][1:]
    # Customer-only and researcher-only text never reaches the CSR.
    for hidden in (scenario['customerBrief'], scenario['privateCustomerBackground'], scenario['researcherChecklist']):
        assert hidden.strip() and hidden not in compiled['prompt']
    for marker in ['client pitch', 'has a receipt', 'Researcher-only', 'resolution criterion']:
        assert marker not in compiled['prompt']
    # General rules are left to the policy: the record states the case, not how a CSR must behave in general.
    for rule in ['Do not invent', 'not agreement', 'do not ask again', 'own expense', 'refund', 'compensation', 'supervisor', 'receipt', 'documentation']:
        assert rule not in record, rule
    for rule in ['is not agreement', 'do not ask again once matched', 'at their own expense', 'Refunds cannot be determined in this chat',
                 'No compensation can be offered in this chat', 'No follow-up outside this chat is available', 'the case stays unresolved',
                 'do not require a receipt, ID or other documentation', 'Ask only for missing information']:
        assert compiled['prompt'].count(rule) == 1 and rule in config['policyText'], rule


def test_a_draft_saved_with_the_earlier_scenario_fields_still_compiles_all_of_them():
    """Consolidation changes the defaults only. A draft or frozen snapshot that still carries the separate fields keeps every one in its prompt."""
    with client_for() as client:
        config = client.get('/api/defaults').json()['configuration']
        consolidated = client.post('/api/compile', json=config).json()
        config['scenario'].update(EARLIER_FIELDS)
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
    # Only the scenario layer differs between the two forms: role preamble and policy are the same text.
    other = lambda compilation: [s for s in compilation['sections'] if s['id'] != 'scenario']
    assert other(earlier) == other(consolidated)


def test_policy_reaches_the_model_but_never_the_participant():
    provider = FakeProvider()
    with client_for(provider) as client:
        config = client.get('/api/defaults').json()['configuration']
        config['policyText'] = '## General Rules\n\n- POLICY SENTINEL for the CSR only.'
        compiled = client.post('/api/compile', json=config).json()
        summary = client.post('/api/participant-sessions', json={'configuration': config, 'label': 'P-policy'}).json()
        token = summary['url'].rsplit('/', 1)[1]
        view = client.get(f'/api/participant/{token}')
        reply = client.post(f'/api/participant/{token}/chat', json={'message': 'Hello'})
        assert reply.status_code == 200 and provider.calls[-1][1] == compiled['prompt'] and 'POLICY SENTINEL' in compiled['prompt']
        for body in (view.text, reply.text):
            for hidden in ['POLICY SENTINEL', 'policyText', 'CSR Policy', 'General Rules', compiled['fingerprint']]:
                assert hidden not in body
        # The researcher's frozen record keeps the policy exactly as created, and its export still passes import validation.
        detail = client.get(f"/api/participant-sessions/{summary['id']}").json()
        assert detail['conversation']['configuration']['policyText'] == config['policyText']
        bundle = {'schemaVersion': 1, 'configurations': [config], 'conversations': [detail['conversation']]}
        assert client.post('/api/validate-import', json=bundle).json() == bundle


def test_expertise_and_custom_modules_are_opt_in_and_change_nothing_else():
    """The default configuration sends no module text. CSR expertise and a researcher-made module each add exactly their own
    section when switched on, leave the role, scenario and policy text byte-identical, and stay independent of Competence language."""
    with client_for() as client:
        config = client.get('/api/defaults').json()['configuration']
        compiled = lambda value: client.post('/api/compile', json=value).json()
        neutral = compiled(config)
        assert [m['id'] for m in config['modules'] if m['enabled']] == []
        assert [s['id'] for s in neutral['sections']] == ['base', 'scenario', 'policy']
        expertise = next(m for m in config['modules'] if m['id'] == 'csr-expertise')
        competence = next(m for m in config['modules'] if m['id'] == 'problem-solving-competence')
        assert expertise['name'] not in neutral['prompt'] and all(o['promptText'] not in neutral['prompt'] for o in expertise['options'])
        prompts = {}
        for condition in ('high', 'low'):
            chosen = copy.deepcopy(config)
            next(m for m in chosen['modules'] if m['id'] == 'csr-expertise').update(enabled=True, selectedOption=condition)
            result = compiled(chosen)
            assert [s['id'] for s in result['sections']] == ['base', 'scenario', 'policy', 'behavior', 'module:csr-expertise']
            assert result['sections'][:3] == neutral['sections'] and result['runtime'] == neutral['runtime']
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
        assert [s['id'] for s in result['sections']] == ['base', 'scenario', 'policy', 'behavior', 'module:problem-solving-competence', 'module:csr-expertise']
        assert result['sections'][-1]['text'] in prompts['low']
        # Expertise takes part in the one module order: moved ahead of Competence language, it is compiled ahead of it,
        # with the same section texts and a different fingerprint. Unmoved configurations keep theirs.
        moved = copy.deepcopy(both)
        orders = {m['id']: m['order'] for m in moved['modules']}
        for m in moved['modules']:
            m['order'] = 1 if m['id'] == 'csr-expertise' else m['order'] + 1 if m['order'] >= 1 else m['order']
        assert sorted(m['order'] for m in moved['modules']) == sorted(orders.values())
        reordered = compiled(moved)
        assert [s['id'] for s in reordered['sections']] == ['base', 'scenario', 'policy', 'behavior', 'module:csr-expertise', 'module:problem-solving-competence']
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
        assert [s['id'] for s in on['sections']] == ['base', 'scenario', 'policy', 'behavior', 'module:' + custom['id']]
        assert on['sections'][:3] == neutral['sections'] and 'CUSTOM LOW SENTINEL' in on['prompt'] and 'CUSTOM HIGH SENTINEL' not in on['prompt']
        bundle = {'schemaVersion': 1, 'configurations': [added], 'conversations': []}
        assert client.post('/api/validate-import', json=bundle).json() == bundle

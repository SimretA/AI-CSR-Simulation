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
    for private in [config['scenario']['customerBrief'], config['scenario']['privateCustomerBackground'], config['scenario']['researcherChecklist']]:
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
        by_id['problem-solving-competence'].update(enabled=True, selectedOption='high')
        by_id['emotional-language'].update(enabled=True, selectedOption='high')
        assert by_id['problem-solving-competence']['order'] < by_id['emotional-language']['order']
        by_id['emotional-language']['order'], by_id['problem-solving-competence']['order'] = 0, 2
        by_id['self-reference']['order'] = 1
        compiled = client.post('/api/compile', json=config).json()
        assert [s['id'] for s in compiled['sections']] == ['base', 'scenario', 'csr-policy', 'module:emotional-language', 'module:problem-solving-competence']
        response = client.post('/api/chat', json=chat_body(config, compiled))
    assert response.status_code == 200
    instructions = provider.calls[0][1]
    assert instructions == compiled['prompt']
    assert instructions.index('Module: Emotional language') < instructions.index('Module: Competence language')
    assert instructions.startswith('=== Base Prompt ===')

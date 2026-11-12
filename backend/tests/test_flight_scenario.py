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
        assert [s['id'] for s in compiled['sections']] == ['base', 'scenario', 'csr-policy', 'module:emotional-language', 'module:problem-solving-competence']
        response = client.post('/api/chat', json=chat_body(config, compiled))
    assert response.status_code == 200
    instructions = provider.calls[0][1]
    assert instructions == compiled['prompt']
    assert instructions.index('Module: Emotional language') < instructions.index('Module: Competence language')
    assert instructions.startswith('=== Base Prompt ===')

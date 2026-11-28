import json
from pathlib import Path
from types import SimpleNamespace
import pytest
import sys
from src.config.settings import settings
sys.path.insert(0, str(settings.templates_dir / '_tools/explainer-kit/tools'))
import check_storyboard as checker

@pytest.fixture
def catalog(tmp_path, monkeypatch):
    kit = tmp_path / 'explainer-kit'
    kit.mkdir()
    path = tmp_path / 'design-definitions/rough/catalog.json'
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({'entries': [
        {'id': 'rough.codeReview', 'name': 'rough.codeReview', 'data': {'domain_specific': True}},
        {'id': 'rough.flow', 'name': 'rough.flow', 'data': {'domain_specific': True, 'domain_requirements': {'nodes':'labels'}}},
        {'id': 'rough.example', 'name': 'rough.flow', 'data': {'domain_specific': True}},
        {'id': 'rough.icon', 'name': 'rough.icon', 'data': {}}
    ]}))
    monkeypatch.setattr(checker, 'KIT', kit)


def beat(name, at='la frase exacta', reason='Esta pieza muestra el proceso descrito en el guion'):
    return {'use': name, 'b': {'at': at, 'domain_reason': reason}}


def test_only_explicitly_approved_anchored_shared_components_count(catalog):
    rows = [beat('rough.codeReview'), beat('rough.flow'), beat('rough.icon')]
    cfg = {'design': 'rough', 'assistant_shared_domain_components': True}
    assert checker.shared_domain_components(cfg, rows) == {'rough.codeReview'}
    assert checker.shared_domain_components(cfg, [beat('rough.codeReview', at='')]) == set()
    assert checker.shared_domain_components(cfg, [beat('rough.codeReview', reason='genérico')]) == set()
    generic = beat('rough.flow')
    assert checker.shared_domain_components(cfg, [generic]) == set()
    generic['b']['params'] = {'nodes': [{'label':'Entrada'}, {'label':'Salida'}]}
    assert checker.shared_domain_components(cfg, [generic]) == {'rough.flow'}


def test_existing_flows_do_not_change(catalog):
    rows = [beat('rough.codeReview')]
    assert checker.shared_domain_components({'design': 'rough'}, rows) == set()
    assert checker.shared_domain_components({'design': 'binary', 'assistant_shared_domain_components': True}, rows) == set()

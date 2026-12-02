from types import SimpleNamespace

import pytest
from src.core.explainer.designs import KitDesign
from src.core.explainer import production_templates
from src.presentation.api.routers import explainer

@pytest.fixture
def design():
    return KitDesign('titanes', 'TITANES', '', category_path='node_politics')

def video(root, ident, *, demo, ready, category='node_economy'):
    return SimpleNamespace(video_id=ident, path=root / category / ident,
                           design='titanes', category_path=category,
                           demo=demo, ready=ready)

def test_registered_principal_demo_is_used_even_if_not_ready(tmp_path, monkeypatch, design):
    principal = video(tmp_path, 'titanes-ibm', demo=True, ready=False,
                      category='nodepolitics')
    episode = video(tmp_path, 'creeper-1971', demo=False, ready=True)
    monkeypatch.setattr(explainer, 'TEMPLATES_DIR', tmp_path)
    monkeypatch.setattr(explainer, 'get_video', lambda ident: None)
    monkeypatch.setattr(explainer, 'list_videos', lambda: [episode, principal])
    monkeypatch.setattr(production_templates, 'shared_demo',
                        lambda root, ident: principal.path if ident == principal.video_id else None)
    assert explainer._design_demo(design) is principal

def test_unregistered_demo_is_not_used_instead_of_ready_video(tmp_path, monkeypatch, design):
    unregistered = video(tmp_path, 'unregistered', demo=True, ready=False)
    episode = video(tmp_path, 'creeper-1971', demo=False, ready=True)
    monkeypatch.setattr(explainer, 'TEMPLATES_DIR', tmp_path)
    monkeypatch.setattr(explainer, 'get_video', lambda ident: None)
    monkeypatch.setattr(explainer, 'list_videos', lambda: [unregistered, episode])
    monkeypatch.setattr(production_templates, 'shared_demo', lambda root, ident: None)
    assert explainer._design_demo(design) is episode

def test_legacy_named_demo_keeps_precedence(monkeypatch, design):
    legacy = object()
    monkeypatch.setattr(explainer, 'get_video', lambda ident: legacy)
    monkeypatch.setattr(explainer, 'list_videos', lambda: pytest.fail('unnecessary scan'))
    assert explainer._design_demo(design) is legacy


def test_supplied_catalog_is_reused_without_rescanning(tmp_path, monkeypatch, design):
    episode = video(tmp_path, 'creeper-1971', demo=False, ready=True)
    monkeypatch.setattr(explainer, 'get_video', lambda ident: None)
    monkeypatch.setattr(explainer, 'list_videos', lambda: pytest.fail('unnecessary scan'))
    assert explainer._design_demo(design, catalog=[episode]) is episode


def test_shared_design_groups_reuse_one_catalog_and_one_response(monkeypatch, design):
    import asyncio
    calls = []
    catalog = []
    nodes = {
        'node_politics': SimpleNamespace(display_name='NodePolitics', shared_designs=[]),
        'node_economy': SimpleNamespace(display_name='NodeEconomy', shared_designs=['titanes']),
    }
    monkeypatch.setattr(explainer, 'list_designs', lambda: [design])
    monkeypatch.setattr(explainer, 'list_categories', lambda: nodes)
    def read_catalog():
        calls.append('catalog')
        return catalog
    def make_response(item, *, catalog):
        calls.append(('response', item.design_id, catalog))
        return explainer.DesignResponse(design_id=item.design_id, name=item.name, tagline=item.tagline)
    monkeypatch.setattr(explainer, 'list_videos', read_catalog)
    monkeypatch.setattr(explainer, '_design_response', make_response)
    groups = asyncio.run(explainer.list_design_groups(first='node_economy'))
    assert [g.category_path for g in groups] == ['node_economy', 'node_politics']
    assert [[d.design_id for d in g.designs] for g in groups] == [['titanes'], ['titanes']]
    assert calls == ['catalog', ('response', 'titanes', catalog)]

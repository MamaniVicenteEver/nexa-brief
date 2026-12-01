from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from src.presentation.api.routers import agente, explainer


class FakeEditions:
    def __init__(self):
        self.row = {'locale': 'en-US', 'status': 'missing', 'job_id': None, 'resumable': False}
        self.action = 'create'
        self.reconcile = AsyncMock()
        self.submit = AsyncMock(side_effect=self._submit)
        self.resume = AsyncMock()

    async def _submit(self, video, locale, **kwargs):
        self.action = 'wait'
        self.row.update(status='generating', job_id='private-uuid')

    async def preflight(self, video, locale):
        return {'ready': True, 'next_action': self.action, 'issues': [{'message': '/private/path'}]}

    def list(self, video):
        return {'locales': [self.row]}

    def get_job(self, job_id):
        return {'status': 'running', 'stage': 'voice', 'percent': 38, 'error': '/private/path'}


@pytest.mark.asyncio
async def test_prepare_is_scoped_idempotent_and_does_not_expose_paths(monkeypatch):
    from types import SimpleNamespace
    from src.adapters.agent import factory
    monkeypatch.setattr(factory, 'get_agent', lambda name: SimpleNamespace(available=lambda: True))
    editions = FakeEditions()
    monkeypatch.setattr(agente, '_own', lambda _: {'agente_stage': 'listo', 'video_id': 'private-video'})
    monkeypatch.setattr(explainer, 'get_edition_service', lambda: editions)
    first = await agente.prepare_localization('job', 'en')
    second = await agente.prepare_localization('job', 'en-US')
    assert first['next_action'] == second['next_action'] == 'wait'
    assert first['stage'] == 'voice' and first['percent'] == 38
    assert 'private' not in str(first)
    editions.submit.assert_awaited_once_with('private-video', 'en-US', require_codex=True)


@pytest.mark.asyncio
async def test_unsupported_language_and_unfinished_original_are_rejected(monkeypatch):
    monkeypatch.setattr(agente, '_own', lambda _: {'agente_stage': 'guion', 'video_id': 'video'})
    with pytest.raises(HTTPException) as exc:
        await agente.localization_status('job', 'en-US')
    assert exc.value.status_code == 409
    with pytest.raises(HTTPException) as exc:
        await agente.localization_status('job', 'es-419')
    assert exc.value.status_code == 422


def test_packaged_localization_and_legacy_fallback(tmp_path):
    import json
    from src.core.agent.registry import localization_dir
    templates = tmp_path / 'src' / 'templates'
    package = templates.parent / 'designs/nodetech/example'
    package.mkdir(parents=True)
    (package / 'design.json').write_text(json.dumps({'id': 'rough', 'localization_dir': 'localization'}))
    assert localization_dir(templates, 'rough') == package / 'localization'
    assert localization_dir(templates, 'legacy') == templates / '_tools/design-definitions/legacy'
    with pytest.raises(ValueError):
        localization_dir(templates, '../escape')
    (package / 'design.json').write_text(json.dumps({'id': 'rough', 'localization_dir': '../escape'}))
    with pytest.raises(ValueError):
        localization_dir(templates, 'rough')


@pytest.mark.asyncio
async def test_resume_reuses_existing_localization_job(monkeypatch):
    from types import SimpleNamespace
    from src.adapters.agent import factory
    monkeypatch.setattr(factory, 'get_agent', lambda name: SimpleNamespace(available=lambda: True))
    editions = FakeEditions()
    editions.action = 'resume'
    editions.row.update(status='failed', job_id='saved-checkpoint', resumable=True)
    async def resume(job_id, **kwargs):
        editions.action = 'wait'
        editions.row.update(status='generating')
    editions.resume = AsyncMock(side_effect=resume)
    monkeypatch.setattr(agente, '_own', lambda _: {'agente_stage': 'listo', 'video_id': 'video'})
    monkeypatch.setattr(explainer, 'get_edition_service', lambda: editions)
    result = await agente.prepare_localization('job', 'en-US')
    assert result['next_action'] == 'wait'
    editions.resume.assert_awaited_once_with('saved-checkpoint', require_codex=True)
    editions.submit.assert_not_awaited()


def test_requested_codex_never_falls_back(monkeypatch):
    from src.adapters.agent import factory
    from src.core.explainer.editions.agent import EditionAgent
    from src.core.ports.agent_port import AgentIsolationUnavailableError
    def unavailable(name):
        assert name == 'codex'
        raise AgentIsolationUnavailableError('unverified')
    monkeypatch.setattr(factory, 'get_agent', unavailable)
    with pytest.raises(AgentIsolationUnavailableError):
        EditionAgent()._runner({'reasoning_effort': 'high', 'fallback': {'provider': 'claude'},
                                'fallback_policy': 'codex_unavailable_or_quota'}, require_codex=True)


@pytest.mark.asyncio
async def test_mcp_will_not_start_when_codex_is_unavailable(monkeypatch):
    from src.adapters.agent import factory
    from src.core.ports.agent_port import AgentIsolationUnavailableError
    def unavailable(name):
        raise AgentIsolationUnavailableError('unverified')
    monkeypatch.setattr(factory, 'get_agent', unavailable)
    editions = FakeEditions()
    monkeypatch.setattr(agente, '_own', lambda _: {'agente_stage': 'listo', 'video_id': 'video'})
    monkeypatch.setattr(explainer, 'get_edition_service', lambda: editions)
    status = await agente.localization_status('job', 'en-US')
    assert status['codex_ready'] is False and status['preflight_ready'] is False
    with pytest.raises(HTTPException) as exc:
        await agente.prepare_localization('job', 'en-US')
    assert exc.value.status_code == 409
    editions.submit.assert_not_awaited()

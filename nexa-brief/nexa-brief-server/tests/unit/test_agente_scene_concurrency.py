import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from src.core.agente import flow


@pytest.mark.asyncio
async def test_only_one_scene_submission_can_start_review(monkeypatch):
    record = {'production_id': 'scene-concurrency-test', 'agente_stage': 'escenas', 'agente_wait': 'input'}
    producer = SimpleNamespace(get=lambda _: dict(record))
    async def deliver(_producer, _rec, plan):
        await asyncio.sleep(0.02)
        record['agente_wait'] = 'running'
        return plan
    handler = AsyncMock(side_effect=deliver)
    monkeypatch.setattr(flow, 'adapter', lambda _rec: SimpleNamespace(deliver_scene=handler))
    result = await asyncio.gather(flow.deliver_scene(producer, dict(record), {'id': 1}),
                                  flow.deliver_scene(producer, dict(record), {'id': 2}), return_exceptions=True)
    assert sum(isinstance(item, flow.StageError) for item in result) == 1
    assert handler.await_count == 1


@pytest.mark.asyncio
async def test_script_submissions_cannot_replace_script_after_audio_started(monkeypatch):
    record = {'production_id': 'script-concurrency-test', 'agente_stage': 'guion', 'agente_wait': 'input'}
    producer = SimpleNamespace(get=lambda _: dict(record))
    async def deliver(_producer, _rec, segments, publication):
        await asyncio.sleep(0.02)
        record.update(agente_stage='medios', agente_audio='running')
        return segments
    handler = AsyncMock(side_effect=deliver)
    monkeypatch.setattr(flow, 'adapter', lambda _rec: SimpleNamespace(deliver_script=handler))
    result = await asyncio.gather(flow.deliver_script(producer, dict(record), ['first'], {}),
                                  flow.deliver_script(producer, dict(record), ['second'], {}), return_exceptions=True)
    assert sum(isinstance(item, flow.StageError) for item in result) == 1
    assert handler.await_count == 1

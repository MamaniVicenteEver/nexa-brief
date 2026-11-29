import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
import pytest
from src.core.agente import flow
from src.core.explainer import runtime
from src.core import task_ownership

class Producer:
    def __init__(self):
        self.rec = {'production_id':'p','video_id':'v','design':'rough','agente_stage':'medios',
                    'agente_wait':'input','agente_audio':'ready','state':'incomplete'}
    def get(self, pid): return dict(self.rec)
    async def _update(self, pid, **patch): self.rec.update(patch)

@pytest.fixture
def ownership(monkeypatch):
    @asynccontextmanager
    async def lock(name): yield
    monkeypatch.setattr(runtime, 'named_lock', lock)
    monkeypatch.setattr(task_ownership, 'start_owned_task', lambda kind, pid, factory: asyncio.create_task(factory()))
    monkeypatch.setattr(task_ownership, 'task_is_owned', lambda kind, pid: True)


def test_media_runs_in_background_and_reports_completion(monkeypatch, ownership):
    producer = Producer()
    async def scenario():
        gate = asyncio.Event()
        async def deliver(producer, rec, images, clips, *, finalize):
            assert finalize is False
            await gate.wait()
            return {'etapa':'escenas','guardadas':['foto-1'], 'clips_guardados':['clip-1'],
                    'total_imagenes':4, 'total_clips':2, 'rechazadas':[]}
        monkeypatch.setattr(flow, 'deliver_media', deliver)
        start = await flow.start_media(producer, producer.get('p'), [{'id':'foto-1'}], [{'id':'clip-1'}])
        task = flow._MEDIA_TASKS['p']
        assert start['estado'] == 'processing'
        assert flow.public_status(producer.rec)['estado'] == 'processing'
        with pytest.raises(flow.StageError):
            await flow.start_media(producer, producer.get('p'), [{'id':'foto-2'}], [])
        gate.set(); await task
        assert producer.rec['agente_stage'] == 'escenas' and producer.rec['agente_wait'] == 'input'
        assert flow.public_status(producer.rec)['resultado_medios']['clips_guardados'] == ['clip-1']
    asyncio.run(scenario())


def test_media_waits_for_narration(ownership):
    producer = Producer(); producer.rec['agente_audio']='running'
    with pytest.raises(flow.StageError):
        asyncio.run(flow.start_media(producer, producer.get('p'), [{'id':'foto-1'}], []))
    assert producer.rec['agente_wait'] == 'input'


def test_interrupted_media_can_be_delivered_again(monkeypatch, ownership):
    producer = Producer(); producer.rec.update(agente_media='running',agente_wait='running')
    monkeypatch.setattr(task_ownership, 'task_is_owned', lambda kind, pid:False)
    rec = asyncio.run(flow.recover_media(producer, producer.get('p')))
    assert rec['agente_media'] == 'interrupted' and rec['agente_stage'] == 'medios'
    assert rec['agente_wait'] == 'input' and 'submit the remaining media again' in rec['agente_msg']


def test_media_error_returns_input_without_marking_video_ready(monkeypatch, ownership):
    producer = Producer()
    async def scenario():
        async def reject(*args, **kwargs):
            raise flow.StageError([{'campo':'clips[0]', 'problema':'no se pudo preparar'}])
        monkeypatch.setattr(flow, 'deliver_media', reject)
        await flow.start_media(producer, producer.get('p'), [], [{'id':'clip-1'}])
        await flow._MEDIA_TASKS['p']
        assert producer.rec['state'] == 'incomplete' and producer.rec['agente_wait'] == 'input'
        assert producer.rec['agente_media_resultado']['rechazadas'][0]['campo'] == 'clips[0]'
    asyncio.run(scenario())


def test_ownership_is_reserved_before_publishing_running_state(monkeypatch):
    producer = Producer()
    owned = {'value':False}
    @asynccontextmanager
    async def lock(name): yield
    monkeypatch.setattr(runtime, 'named_lock', lock)
    monkeypatch.setattr(task_ownership, 'task_is_owned', lambda kind,pid:owned['value'])
    def start(kind,pid,factory):
        owned['value']=True
        return asyncio.create_task(factory())
    monkeypatch.setattr(task_ownership, 'start_owned_task', start)
    original = producer._update
    async def update(pid, **fields):
        if fields.get('agente_media') == 'running':
            assert owned['value']
        await original(pid, **fields)
    producer._update = update
    async def scenario():
        gate = asyncio.Event()
        async def deliver(*args, **kwargs):
            await gate.wait()
            return {'etapa':'medios','guardadas':[],'clips_guardados':[],'rechazadas':[]}
        monkeypatch.setattr(flow, 'deliver_media', deliver)
        await flow.start_media(producer, producer.get('p'), [{'id':'foto-1'}], [])
        task = flow._MEDIA_TASKS['p']
        gate.set(); await task
    asyncio.run(scenario())


def test_cancelled_image_write_cannot_overwrite_the_final_file(tmp_path, monkeypatch):
    dest = tmp_path / 'foto.jpg'; dest.write_bytes(b'original')
    async def scenario():
        entered, finish = asyncio.Event(), asyncio.Event()
        async def fake_thread(func, data, path):
            entered.set(); await finish.wait(); path.write_bytes(b'nueva')
        monkeypatch.setattr(flow.asyncio, 'to_thread', fake_thread)
        task = asyncio.create_task(flow._save_image_atomically(b'data', dest))
        await entered.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError): await task
        assert dest.read_bytes() == b'original'
        finish.set()
        await asyncio.sleep(0); await asyncio.sleep(0)
        assert dest.read_bytes() == b'original'
        assert sorted(p.name for p in tmp_path.iterdir()) == ['foto.jpg']
    asyncio.run(scenario())


def test_audio_is_owned_before_running_state_and_recoverable(monkeypatch, ownership):
    producer = Producer(); producer.rec.update(agente_stage='guion',agente_audio='none')
    async def scenario():
        gate = asyncio.Event()
        async def audio(*args): await gate.wait()
        monkeypatch.setattr(flow, '_audio', audio)
        await flow.start_audio(producer, producer.get('p'))
        task = flow._TASKS['p']
        assert producer.rec['agente_audio'] == 'running'
        assert (await flow.recover_audio(producer, producer.get('p')))['agente_audio'] == 'running'
        gate.set(); await task
        monkeypatch.setattr(task_ownership, 'task_is_owned', lambda *args:False)
        recovered = await flow.recover_audio(producer, producer.get('p'))
        assert recovered['agente_audio'] == 'failed' and recovered['state'] == 'failed'
        assert flow.public_status(recovered)['siguiente'] == 'reintentar_trabajo'
    asyncio.run(scenario())


def test_post_processing_is_recoverable_after_restart(monkeypatch, ownership):
    from src.core.agente import review
    producer = Producer()
    async def scenario():
        gate = asyncio.Event()
        async def inspect(*args): await gate.wait()
        monkeypatch.setattr(review, 'review_production', inspect)
        await flow.launch_owned_post(producer, 'p', 'revision', agente_post='running',
                                     agente_post_kind='revision', agente_wait='running', state='incomplete')
        task = flow._POST_TASKS['p']
        assert (await flow.recover_post(producer, producer.get('p')))['agente_post'] == 'running'
        gate.set(); await task
        monkeypatch.setattr(task_ownership, 'task_is_owned', lambda *args:False)
        rec = await flow.recover_post(producer, producer.get('p'))
        assert rec['agente_post'] == 'failed' and rec['state'] == 'failed'
        assert flow.public_status(rec)['siguiente'] == 'reintentar_trabajo'
    asyncio.run(scenario())


def test_concurrent_publication_cannot_overwrite_winning_package(tmp_path, monkeypatch):
    from src.core.agente import publication
    producer = Producer(); producer.rec.update(agente_stage='publicacion', agente_wait='input')
    saved=[]
    lock=asyncio.Lock()
    @asynccontextmanager
    async def admission(name):
        async with lock: yield
    monkeypatch.setattr(runtime, 'named_lock', admission)
    monkeypatch.setattr(task_ownership, 'task_is_owned', lambda *args: False)
    monkeypatch.setattr(publication, 'PublicationInput', SimpleNamespace(model_validate=lambda body: body))
    monkeypatch.setattr(publication, 'build_package_data', lambda payload, **kw: payload)
    monkeypatch.setattr(publication, 'validate_package', lambda root, data, **kw: (data, []))
    monkeypatch.setattr(publication, 'save_package', lambda root, package, strategies: saved.append(package))
    async def launch(producer, pid, kind, **patch):
        await asyncio.sleep(0)
        await producer._update(pid, **patch)
    monkeypatch.setattr(flow, 'launch_owned_post', launch)
    async def submit(body):
        return await publication.deliver(producer, producer.get('p'), tmp_path, body, category='node_tech',
            design_id='rough', segment_starts={}, duration=10, research=[], licenses=[], strategies=object())
    async def scenario(): return await asyncio.gather(submit({'id':1}), submit({'id':2}), return_exceptions=True)
    results=asyncio.run(scenario())
    assert saved == [{'id':1}]
    assert sum(isinstance(x, flow.StageError) for x in results) == 1

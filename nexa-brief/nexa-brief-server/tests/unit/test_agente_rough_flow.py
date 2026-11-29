import asyncio
import io
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from PIL import Image
from src.core.agente import flow, clip_media
from src.core.agente.designs import rough, atlas_neon

class Producer:
    def __init__(self, base, rec): self.base, self.rec = base, rec
    def _root(self, rec): return self.base
    def get(self, pid): return dict(self.rec)
    async def _update(self, pid, **fields): self.rec.update(fields)


@pytest.mark.parametrize(("design", "adapter"), [("rough", rough), ("atlas", atlas_neon)])
def test_research_script_media_and_scene_handoff(tmp_path, monkeypatch, design, adapter):
    root = tmp_path / 'video'
    assets = root / 'assets'
    assets.mkdir(parents=True)
    (assets / 'script.json').write_text(json.dumps({'title':'Tema', 'design':'rough', 'target_minutes':2,
                                                    'format':'short_preparation', 'segments':[]}))
    (assets / 'config.json').write_text(json.dumps({'configs':[{'design':'rough'}]}))
    (assets / 'storyboard.json').write_text(json.dumps({'beats':[]}))
    (assets / 'lyrics.json').write_text(json.dumps({'metadata':{'duration':120}, 'segments':[]}))
    (root / 'manifest.json').write_text(json.dumps({'status':'en progreso'}))
    rec = {'production_id':'p','video_id':'video','design':'rough', 'target_minutes':2,
           'short_test':True, 'narrative_id':None, 'topic':'Tema', 'agente_audio':'ready',
           'agente_stage':'investigacion', 'agente_wait':'input'}
    producer = Producer(tmp_path, rec)
    monkeypatch.setattr(flow, 'adapter', lambda rec: adapter)
    async def start_audio(producer, rec):
        await producer._update('p', agente_stage='medios')
        return {'etapa':'medios'}
    monkeypatch.setattr(flow, 'start_audio', start_audio)
    sources = [{'titulo':f'Fuente {i}', 'url':f'https://example.org/{i}'} for i in range(1,4)]
    research = ('Investigación verificable. ' * 30) + '\n' + '\n'.join(
        f'| {i} | Hecho comprobado | https://example.org/1 |' for i in range(1,9))
    result = asyncio.run(flow.deliver_research(producer, rec, research, sources))
    assert result['etapa'] == 'guion'
    text = ' '.join(['tecnología'] * 40)
    result = asyncio.run(adapter.deliver_script(producer, rec, [
        {'id':f's{i:02d}', 'text':text, 'tone':'natural', 'intensity':0.5} for i in range(1,7)], {}))
    assert result['etapa'] == 'medios'
    assert len(json.loads((assets / 'script.json').read_text())['segments']) == 6
    buf = io.BytesIO(); Image.new('RGB', (640,480), 'blue').save(buf, format='JPEG')
    monkeypatch.setattr(flow, '_download', lambda url: buf.getvalue())
    async def clip(url, dest): dest.write_bytes(b'clip')
    monkeypatch.setattr(clip_media, 'prepare', clip)
    items = [{'id':f'foto-{i}', 'url':'https://example.org/x', 'muestra':'foto relevante',
              'licencia':'libre', 'credito':'autor'} for i in range(1,5)]
    clips = [{'id':'clip-1', 'url':'https://videos.pexels.com/test', 'muestra':'clip relevante',
              'licencia':'libre', 'credito':'autor'}]
    media = asyncio.run(flow.deliver_media(producer, rec, items, clips))
    assert media['etapa'] == 'escenas' and media['clips_guardados'] == ['clip-1']
    assert len(json.loads((root / 'licencias.json').read_text())['medios']) == 5
    monkeypatch.setattr(rough.subprocess, 'run', lambda *a, **k: SimpleNamespace(returncode=0))
    async def start_post(*args, **kwargs): return {'etapa':'revision', 'estado':'processing'}
    monkeypatch.setattr(flow, 'start_post', start_post)
    from src.core.explainer import producer as producer_module
    monkeypatch.setattr(producer_module, '_write_phase', lambda *args: None)
    result = asyncio.run(adapter.deliver_scene(producer, rec, {'planos':[{'tipo':(design + ".introv1"),
        'segundo':0, 'parametros':{'text':'TEMA'}}]}))
    assert result['etapa'] == 'revision'
    assert json.loads((assets / 'storyboard.json').read_text())['beats'][0]['use'] == (design + ".introv1")


def test_create_uses_existing_kit_and_stays_in_research(tmp_path):
    class FakeProducer:
        def __init__(self):
            self.rec = {'production_id':'p', 'video_id':'video', 'target_minutes':2, 'topic':'Tema',
                        'category_path':'node_tech', 'design':'rough'}
            self.commands = []
        async def submit(self, **kwargs):
            assert kwargs['not_before'] == flow.FAR_FUTURE and kwargs['auto_record'] is False
            return dict(self.rec)
        def get(self, pid): return dict(self.rec)
        async def _update(self, pid, **kw): self.rec.update(kw)
        def _root(self, rec): return tmp_path / 'nodetech'
        async def _kit(self, args):
            self.commands.append(args)
            assets = self._root(self.rec) / self.rec['video_id'] / 'assets'
            assets.mkdir(parents=True)
            (assets / 'config.json').write_text(json.dumps({'configs':[{'design':'rough'}]}))
            return 0, 'ok'
        def _prepare_video(self, rec, root): pass
    producer = FakeProducer()
    rec = asyncio.run(rough.create(producer, category='node_tech', design='rough', topic='Tema',
                                   description='', minutes=2, short=True, character=None))
    assert rec['agente_stage'] == 'investigacion' and rec['state'] == 'incomplete'
    assert producer.commands[0][:3] == ['new','rough','video']
    cfg = json.loads((tmp_path / 'nodetech/video/assets/config.json').read_text())
    assert cfg['configs'][0]['assistant_shared_domain_components'] is True


def test_audio_rejects_unreliable_narration_before_transcription(tmp_path, monkeypatch):
    from src.core.explainer import producer as producer_module
    root = tmp_path / 'video'
    (root / 'assets').mkdir(parents=True)
    (root / 'work').mkdir()
    rec = {'production_id':'p', 'video_id':'video', 'log_path':str(tmp_path / 'log'), 'target_minutes':2}
    class AudioProducer(Producer):
        def __init__(self, base, rec): super().__init__(base, rec); self.steps=[]
        async def _host_step(self, rec, video_dir, log, step):
            self.steps.append(step)
            (root / 'assets/song.mp3').write_bytes(b'audio')
            (root / 'work/narration.qc.json').write_text(json.dumps({'wer_aprox':0.6}))
    producer = AudioProducer(tmp_path, rec)
    monkeypatch.setattr(producer_module, '_script_hash', lambda root: 'unchanged')
    asyncio.run(rough.audio(producer, 'p'))
    assert producer.steps == ['voice']
    assert rec['agente_stage'] == 'guion' and rec['agente_audio'] == 'none'


def test_uniform_frames_are_rejected_by_visual_review():
    from src.core.agente import review
    buf = io.BytesIO(); Image.new('RGB', (20,20), 'black').save(buf, 'PNG')
    assert review.is_empty_frame(buf.getvalue())
    image = Image.new('RGB', (20,20), 'black'); image.paste('white', (0,0,10,10))
    buf = io.BytesIO(); image.save(buf, 'PNG')
    assert not review.is_empty_frame(buf.getvalue())


def test_visual_review_failure_never_marks_rough_ready(tmp_path, monkeypatch):
    from src.core.agente import review
    root = tmp_path / 'video'; root.mkdir()
    (root / 'manifest.json').write_text(json.dumps({'status':'en revision','duration_seconds':120}))
    rec = {'video_id':'video','production_id':'p','design':'rough'}
    producer = Producer(tmp_path, rec)
    async def broken(root, times, prepare=None, *, strict=False):
        assert strict is True
        raise review.ReviewError('error del reproductor')
    monkeypatch.setattr(review, 'inspect_video', broken)
    asyncio.run(review.review_production(producer, 'p'))
    assert rec['state'] == 'failed' and rec['agente_post'] == 'failed'
    assert json.loads((root / 'manifest.json').read_text())['status'] == 'en revision'


def test_audio_advances_only_after_voice_and_transcription_match_script(tmp_path, monkeypatch):
    from src.core.explainer import producer as producer_module
    root = tmp_path / 'video'; (root / 'assets').mkdir(parents=True); (root / 'work').mkdir()
    rec = {'production_id':'p','video_id':'video','log_path':str(tmp_path/'log'),'target_minutes':2}
    class AudioProducer(Producer):
        def __init__(self, base, rec): super().__init__(base, rec); self.steps=[]
        async def _host_step(self, rec, video_dir, log, step):
            self.steps.append(step)
            if step == 'voice':
                (root/'assets/song.mp3').write_bytes(b'audio')
                (root/'work/narration.qc.json').write_text(json.dumps({'wer_aprox':0.1}))
            else:
                (root/'assets/lyrics.json').write_text(json.dumps({'segments':[]}))
    producer = AudioProducer(tmp_path, rec); markers=[]
    monkeypatch.setattr(producer_module, '_script_hash', lambda root: 'unchanged')
    monkeypatch.setattr(producer_module, '_write_phase', lambda root, phase, digest: markers.append((phase,digest)))
    asyncio.run(rough.audio(producer, 'p'))
    assert producer.steps == ['voice','transcribe']
    assert markers == [('voice_ready','unchanged'),('storyboard','unchanged')]
    assert rec['agente_audio'] == 'ready' and rec['phase'] == 'medios'

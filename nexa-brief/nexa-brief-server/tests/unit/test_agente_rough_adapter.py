import pytest
from src.core.agente.flow import StageError
from src.core.agente.designs import rough


def test_assemble_resolves_catalog_pieces_and_rejects_undelivered_media(tmp_path):
    media = tmp_path / 'assets/media'
    media.mkdir(parents=True)
    (media / 'portada.jpg').write_bytes(b'x')
    plan = {'planos': [{'tipo': 'rough.introv2', 'segundo': 0, 'parametros': {'text': 'La historia', 'src': 'portada'}},
                       {'tipo': 'rough.flow', 'ancla': 'primera idea', 'parametros': {'nodes': [{'icon': 'chip', 'label': 'IDEA'}]}}]}
    result = rough.assemble(tmp_path, {'topic': 'Tecnología'}, plan)
    assert result['beats'][0]['params']['src'] == 'assets/media/portada.jpg'
    assert result['beats'][1]['at'] == 'primera idea'
    plan['planos'][0]['parametros']['src'] = 'desconocida'
    with pytest.raises(StageError):
        rough.assemble(tmp_path, {'topic': 'Tecnología'}, plan)


def test_assemble_rejects_unknown_fields_and_wrong_opening(tmp_path):
    with pytest.raises(StageError):
        rough.assemble(tmp_path, {'topic': 'x'}, {'planos': [{'tipo': 'rough.flow', 'segundo': 0, 'parametros': {'nodes': []}}]})
    with pytest.raises(StageError):
        rough.assemble(tmp_path, {'topic': 'x'}, {'planos': [{'tipo': 'rough.introv1', 'segundo': 0, 'ancla': 'algo', 'parametros': {'text': 'Hola'}}]})


def test_durations_match_product_limits():
    assert rough.plan_request(2)[:2] == (2, True)
    assert rough.plan_request(10)[:2] == (10, False)
    assert rough.plan_request(3)[2]


def test_opening_synchronization_rolls_back_when_visual_check_fails(tmp_path, monkeypatch):
    import asyncio, json, subprocess
    from types import SimpleNamespace
    from src.core.agente import review
    from src.core.explainer import producer
    from src.core.explainer.publishing import opening, store
    root = tmp_path
    (root / 'assets').mkdir()
    (root / 'assets/script.json').write_text(json.dumps({'title':'antes','segments':[{'id':'s01','text':'hola'}]}))
    initial = {'beats': [{'t':0, 'use':'rough.introv1', 'params':{'text':'antes'}},
                         {'at':'hola', 'use':'rough.photo', 'params':{'src':'assets/media/foto.jpg'},
                          'shows':'Persona visible en la foto', 'query':'persona en oficina',
                          'media_review':'La imagen muestra una persona sentada.'}]}
    (root / 'assets/storyboard.json').write_text(json.dumps(initial))
    (root / 'manifest.json').write_text(json.dumps({'duration_seconds':90}))
    package = SimpleNamespace(thumbnail=SimpleNamespace(chosen='with_image',
                              with_image=SimpleNamespace(image='foto.jpg'), tabloid=None))
    monkeypatch.setattr(store, 'load_package', lambda root: package)
    monkeypatch.setattr(producer, '_script_hash', lambda root: 'same')
    monkeypatch.setattr(producer, '_read_phase', lambda root: {'script_sha256':'same'})
    monkeypatch.setattr(producer, '_write_phase', lambda *args: None)
    def apply(root, package):
        path = root / 'assets/storyboard.json'
        data = json.loads(path.read_text()); data['beats'][0] = {'t':0,'use':'rough.introv2','params':{'text':'nuevo','src':'/externa'}}
        path.write_text(json.dumps(data))
    monkeypatch.setattr(opening, 'apply_opening', apply)
    monkeypatch.setattr(subprocess, 'run', lambda *args, **kw: SimpleNamespace(returncode=0))
    async def covered(*args, **kwargs): return {6.0:b'inutil'}, [6.0]
    monkeypatch.setattr(review, 'inspect_video', covered)
    with pytest.raises(StageError):
        asyncio.run(rough.prepare_publication(None, {}, root))
    assert json.loads((root / 'assets/storyboard.json').read_text()) == initial
    assert json.loads((root / 'assets/script.json').read_text())['title'] == 'antes'


def test_selected_photo_becomes_opening_and_is_rechecked(tmp_path, monkeypatch):
    import asyncio, io, json, subprocess
    from types import SimpleNamespace
    from PIL import Image
    from src.core.agente import review
    from src.core.explainer import producer
    from src.core.explainer.publishing import opening, store
    root = tmp_path
    (root / 'assets').mkdir()
    (root / 'assets/script.json').write_text(json.dumps({'title':'antes','segments':[{'id':'s01','text':'hola'}]}))
    initial = {'beats': [{'t':0,'use':'rough.introv1','params':{'text':'antes'}},
                          {'at':'hola','use':'rough.photo','params':{'src':'assets/media/foto.jpg'},
                           'shows':'Persona visible en oficina','query':'persona trabajando en oficina',
                           'media_review':'La foto muestra una persona trabajando.'}]}
    (root / 'assets/storyboard.json').write_text(json.dumps(initial))
    (root / 'manifest.json').write_text(json.dumps({'duration_seconds':90}))
    package = SimpleNamespace(thumbnail=SimpleNamespace(chosen='with_image',
                              with_image=SimpleNamespace(image='foto.jpg'), tabloid=None))
    monkeypatch.setattr(store, 'load_package', lambda root: package)
    monkeypatch.setattr(producer, '_script_hash', lambda root: 'same')
    monkeypatch.setattr(producer, '_read_phase', lambda root: {'script_sha256':'same'})
    markers = []
    monkeypatch.setattr(producer, '_write_phase', lambda *args: markers.append(args))
    def apply(root, package):
        path = root / 'assets/storyboard.json'; data = json.loads(path.read_text())
        data['beats'][0] = {'t':0,'use':'rough.introv2','params':{'text':'nuevo','src':'/externa'}}
        path.write_text(json.dumps(data))
    monkeypatch.setattr(opening, 'apply_opening', apply)
    monkeypatch.setattr(subprocess, 'run', lambda *args, **kw: SimpleNamespace(returncode=0))
    buf = io.BytesIO(); image = Image.new('RGB', (8,8), 'black'); image.putpixel((0,0),(255,255,255)); image.save(buf, format='PNG')
    async def clean(root, times, **kwargs): return {t:buf.getvalue() for t in times}, []
    monkeypatch.setattr(review, 'inspect_video', clean)
    monkeypatch.setattr(review, 'write_poster', lambda *args: None)
    asyncio.run(rough.prepare_publication(None, {}, root))
    opening_beat = json.loads((root / 'assets/storyboard.json').read_text())['beats'][0]
    assert opening_beat['use'] == 'rough.introv2'
    assert opening_beat['params']['src'] == 'assets/media/foto.jpg'
    assert opening_beat['media_review'] == 'La foto muestra una persona trabajando.'
    assert len(markers) == 1


def test_research_requires_distinct_sourced_facts_for_duration():
    sources = [{'url': 'https://example.org/a'}]
    rec = {'target_minutes': 5}
    rows = '\n'.join(f'| {i} | Un hecho verificable | https://example.org/a |' for i in range(1, 11))
    assert rough.validate_research(rec, rows, sources) == []
    assert rough.validate_research(rec, '\n'.join(rows.splitlines()[:9]), sources)
    assert rough.validate_research(rec, '\n'.join(rows.splitlines()[:1] * 10), sources)
    assert rough.validate_research(rec, rows, [{'url': 'https://example.org/otra'}])


def test_long_videos_wait_for_required_photos_and_clips(monkeypatch):
    monkeypatch.setattr(rough, '_targets', lambda rec: {'photos':[8,16]})
    rec = {'target_minutes':10}
    assert not rough.media_complete(rec, 8, 1)
    assert not rough.media_complete(rec, 7, 2)
    assert rough.media_complete(rec, 8, 2)


def test_script_brief_exposes_act_rules_and_question(monkeypatch):
    from types import SimpleNamespace as N
    from src.core.explainer import narrative
    from src.core.explainer.narrative import prompts
    act = N(id='inicio', function='Explica el tema', intensity='maxima', rules=['Usa un hecho comprobado.'])
    question = N(act='pregunta', screen_max_words=8, tone='cercano')
    story = N(spoken_acts=[act], voice=N(allowed_tones={'inicio':['directo']}), question=question,
              checks=N(required_acts=['inicio','pregunta'], order=['inicio','pregunta'], opening_intensity='maxima'))
    monkeypatch.setattr(narrative, 'get_service', lambda: N(get=lambda id: story))
    monkeypatch.setattr(prompts, 'script_level_rules', lambda story, level: ['Sé preciso.'])
    monkeypatch.setattr(rough, '_targets', lambda rec: {'words':[220,260], 'segments':[6,10]})
    rec = {'topic':'Tema', 'description':'', 'narrative_id':'test', 'title_level':None}
    brief = rough.brief(rec, 'guion')
    assert brief['limites']['actos'][0]['reglas'] == ['Usa un hecho comprobado.']
    assert brief['limites']['actos'][0]['intensidad'] == 'maxima'
    assert brief['limites']['pregunta_en_pantalla']['campo'] == 'on_screen_question'
    assert brief['limites']['reglas_del_guion'] == ['Sé preciso.']


def test_scene_context_provides_transcript_question_and_outro_anchor(tmp_path):
    import json
    assets = tmp_path / 'assets'; assets.mkdir()
    (assets/'script.json').write_text(json.dumps({'segments':[{'id':'s01','text':'Hola mundo',
        'on_screen_question':'¿Qué piensas?'}]}))
    (assets/'lyrics.json').write_text(json.dumps({'metadata':{'duration':40}, 'segments':[
        {'words':[{'word':'Hola','start':1,'end':1.2},{'word':' mundo','start':1.3,'end':1.6}]},
        {'outro':True,'words':[{'word':'Gracias'},{'word':' por'},{'word':' ver'}]}]}))
    context = rough.scene_context(tmp_path, {})
    assert context['segmentos'][0]['transcripcion'] == 'Hola mundo'
    assert context['segmentos'][0]['texto_guion'] == 'Hola mundo'
    assert context['pregunta_final'] == '¿Qué piensas?'
    assert context['ancla_inicio_cierre'] == 'Gracias por ver'


def test_publication_brief_exposes_the_required_final_question(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace as N
    from src.core.agente import publication
    from src.core.agente.designs import noticiero
    from src.core.explainer import narrative
    assets = tmp_path / 'assets'; assets.mkdir()
    (assets/'script.json').write_text(json.dumps({'segments':[{'id':'s01','text':'Hola',
        'on_screen_question':'¿Qué opinas?'}]}))
    monkeypatch.setattr(noticiero, '_segment_start_times', lambda root: {'s01':0})
    monkeypatch.setattr(rough, '_publication_strategies', lambda rec, root: object())
    monkeypatch.setattr(publication, 'publication_context', lambda *args, **kw: {})
    story = N(checks=N(pinned_repeats_question=True))
    monkeypatch.setattr(narrative, 'get_service', lambda: N(get=lambda id:story))
    rec = {'category_path':'node_tech','narrative_id':'test','video_id':'v'}
    context = rough.brief_publication(rec, tmp_path)['limites']
    assert context['pregunta_final'] == '¿Qué opinas?'
    assert context['comentario_repite_pregunta'] is True

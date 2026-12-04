"""Vida silent-action external-editorial adapter. No model, recording or publishing is started."""
from __future__ import annotations
import json
import os
import re
import tempfile
from pathlib import Path

from src.config.settings import settings
from src.core.agente import flow
from src.core.agent.orchestrator import load_flow
from src.core.agent.prompt_loader import load_prompt
from src.core.agent.design_context import _package
from .native_asset_plan import plan
from .native_script import validate as validate_script
from .stencil_stage import initialize_vida

DESIGN = 'vida-en-escena'
PUBLISHES_BY_STAGE = True
STRICT_REVIEW = True
REVIEW_FORMATS = ('16x9','9x16')
BACKGROUND_MEDIA = False


def design_flow():
    return load_flow(_package(settings.templates_dir,DESIGN))


def characters(): return []

def durations(): return {'nota': 'La duración se determina por la escena.'}

def plan_request(minutes):
    if minutes is None: return None, False, []
    return None, False, [{'campo': 'duracion_min', 'problema': 'Vida duration is determined by the native compiler'}]

def research_limits(): return design_flow().research_limits

def media_limits(): return {'imagenes_min':0,'imagenes_max':0,'imagenes_por_llamada':0,'clips_max':0,'clips_por_llamada':0}

def brief(rec, stage, root=None):
    stages={'investigacion':'research','guion':'script','medios':'media','escenas':'scenes','publicacion':'publication'}
    native=stages.get(stage)
    step=next((s for s in design_flow().input_steps() if s.id == native), None)
    if not step: raise flow.StageError([{'campo':'etapa','problema':'stage unavailable'}], 'ERR_WRONG_STAGE')
    result={'etapa':stage,'instrucciones':load_prompt(_package(settings.templates_dir,DESIGN),step)}
    if stage == 'investigacion': result['limites']=research_limits()
    if stage == 'medios': result['limites']=media_limits()
    if stage == 'escenas': result['esquema']='vida-episode-v1'
    if stage == 'publicacion':
        from .native_editorial import context
        result['limites']=context(rec,root)
        result['instrucciones'] += (' Use los IDs s01, s02... del contexto como anclas de capítulos. '
            'Seleccione miniatura A; el campo de imagen de la alternativa es un marcador y no se usa hasta revisión humana.')
    return result


async def create(producer, *, category, design, topic, description, minutes, short, character,
                 creation_key=None, request_digest=None):
    if (category, design) != ('node_action', DESIGN) or character or short:
        raise ValueError('Unsupported design request')
    if not isinstance(creation_key,str) or not re.fullmatch(r'[0-9a-f]{48}',creation_key) or not isinstance(request_digest,str) or not re.fullmatch(r'[0-9a-f]{64}',request_digest):
        raise ValueError('Idempotent creation is required')
    rec = await producer.submit(category_path=category, design=design, topic=topic, description=description,
                                minutes=minutes, auto_record=False, external_editorial=True,
                                **flow.creation_options(creation_key,request_digest))
    return await initialize(producer,rec)


async def initialize(producer, rec):
    root=flow.root_of(producer,rec)
    initialize_vida(root, rec)
    producer._prepare_video(rec,root)
    return await flow.open_record(producer,rec)


async def recover_creation(producer, rec):
    # The marker binds a preexisting scaffold to the server record and request.
    root=flow.root_of(producer,rec)
    if root.exists():
        initialize_vida(root,rec,verify_existing=True)
        producer._prepare_video(rec,root)
        return await flow.open_record(producer,rec)
    return await initialize(producer,rec)


async def deliver_script(producer, rec, segments, publication):
    if publication:
        raise flow.StageError([{'campo':'publicacion','problema':'publication follows later'}])
    clean=validate_script(segments)
    root=flow.root_of(producer,rec)
    _write(root/'assets/script.json',{'segments':clean})
    await producer._update(rec['production_id'], agente_stage='medios', agente_wait='input', agente_audio='ready',phase='medios')
    return {'etapa':'medios'}


def _write(path: Path, value):
    data=json.dumps(value,ensure_ascii=False,allow_nan=False)+'\n'
    fd,tmp=tempfile.mkstemp(prefix='.native-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def scene_context(root, rec):
    # Expose only stable native component IDs and parameters, never file paths.
    engine=settings.templates_dir/'node_action/vida-en-escena/_vida'
    try:
        catalog=json.loads((engine/'catalog.json').read_text(encoding='utf-8'))
        characters=[x['name'] for x in catalog['characters']]
        actions=[{k:x[k] for k in ('name','params','required','minDur','defaultDur') if k in x}
                 for x in catalog['actions'] if x.get('name') not in {'talk','listen'}]
        sets=[]
        for item in catalog['sets']:
            ident=item.get('id') or item.get('name')
            if not isinstance(ident,str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,63}',ident):
                raise ValueError('Invalid set identity')
            data=json.loads((engine/'sets'/ident/'set.json').read_text(encoding='utf-8'))
            sets.append({'id':ident,'anclas':list(data.get('anchors',{}))})
    except (OSError,ValueError,KeyError,TypeError) as exc:
        raise flow.StageError([{'campo':'escenas','problema':'Vida catalog unavailable'}]) from exc
    return {'esquema':'vida-episode-v1','formato':'16x9 y 9x16',
            'audio':'Pista de silencio generada con duración exacta; sin diálogo ni narración.',
            'reglas':['Cada escena requiere set, actors y steps con acciones o esperas.',
                      'No se permite say, script hablado ni rutas externas; el backend asigna id, timing y audio.',
                      'La duración, los identificadores y parámetros se verifican con el compilador nativo.',
                      'La entrega pasa a revisión; no inicia una grabación.'],
            'personajes':characters,'escenarios':sets,'acciones':actions,
            'ejemplo':{'version':1,'id':'ejemplo','title':'Encuentro silencioso',
                       'cast':{'tomas':'tomas'},'scenes':[{'id':'encuentro','set':'escuela-entrada',
                       'actors':{'tomas':{'at':'arrive'}},'steps':[{'do':{'who':'tomas','action':'wave','dur':1.2}},
                       {'wait':1}]}]}}


async def deliver_scene(producer, rec, scene_in):
    from .vida_prepare import prepare
    root=flow.root_of(producer,rec)
    if root.is_symlink() or (root/'assets').is_symlink() or (root/'work').is_symlink():
        raise flow.StageError([{'campo':'escenas','problema':'invalid episode paths'}])
    try:
        scene, compiled = await __import__('asyncio').to_thread(prepare, settings.templates_dir, root, rec['video_id'], scene_in)
    except (ValueError,OSError) as exc:
        raise flow.StageError([{'campo':'escenas','problema':'invalid Vida silent episode or unavailable engine resources'}]) from exc
    # The HTML player uses the audio element as clock. A fixed long silent file
    # freezes the final frame long after the native episode has ended.
    import io, math, wave
    samples=math.ceil(compiled['duration']*8000)
    with io.BytesIO() as buffer:
        with wave.open(buffer,'wb') as audio:
            audio.setnchannels(1);audio.setsampwidth(2);audio.setframerate(8000)
            audio.writeframes(b'\x00'*(samples*2))
        silence=buffer.getvalue()
    targets={root/'assets/episode.json':(json.dumps(scene,ensure_ascii=False,allow_nan=False)+'\n').encode(),
             root/'assets/silence.wav':silence,
             root/'work/vida-compiled.json':(json.dumps(compiled,ensure_ascii=False,allow_nan=False)+'\n').encode()}
    previous={}
    for target in [*targets, root/'manifest.json']:
        if target.is_symlink(): raise flow.StageError([{'campo':'escenas','problema':'invalid episode asset'}])
        previous[target]=target.read_bytes() if target.exists() else None
    def replace_bytes(path, data):
        fd,tmp=tempfile.mkstemp(prefix='.vida-',dir=path.parent)
        try:
            with os.fdopen(fd,'wb') as f:
                f.write(data);f.flush();os.fsync(f.fileno())
            os.replace(tmp,path)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    try:
        for target, data in targets.items(): replace_bytes(target,data)
        return await flow.start_post(producer,rec,root,duration=compiled['duration'])
    except BaseException:
        for target, data in previous.items():
            if data is None: target.unlink(missing_ok=True)
            else: replace_bytes(target,data)
        raise



def progress(root):
    try: data=json.loads((root/'work/vida-compiled.json').read_text(encoding='utf-8'))
    except (OSError,ValueError): return []
    return [{'n':i+1,'segundo':row['start'],'pieza':'scene'} for i,row in enumerate(data.get('scenes',[]))]


async def deliver_publication(producer, rec, body):
    """Keep the shared editorial draft explicitly pending human review."""
    from .native_editorial import deliver
    return await deliver(producer,rec,body,_write)

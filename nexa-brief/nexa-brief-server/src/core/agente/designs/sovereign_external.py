"""Sovereign external-editorial adapter. No model, recording or publishing is started."""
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
from . import sovereign_components
from . import sovereign_music
from . import sovereign_video
from .native_script import validate as validate_script
from .stencil_stage import initialize_sovereign

DESIGN = 'sovereign-reel'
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
    return None, False, [{'campo': 'duracion_min', 'problema': 'Sovereign duration is specified in its scene'}]

def research_limits(): return design_flow().research_limits

def media_limits(): return {'imagenes_min':0,'imagenes_max':48,'imagenes_por_llamada':12,'clips_max':8,'clips_por_llamada':2}

def brief(rec, stage, root=None):
    stages={'investigacion':'research','guion':'script','medios':'media','escenas':'scenes','publicacion':'publication'}
    native=stages.get(stage)
    step=next((s for s in design_flow().input_steps() if s.id == native), None)
    if not step: raise flow.StageError([{'campo':'etapa','problema':'stage unavailable'}], 'ERR_WRONG_STAGE')
    result={'etapa':stage,'instrucciones':load_prompt(_package(settings.templates_dir,DESIGN),step)}
    if stage == 'investigacion': result['limites']=research_limits()
    if stage == 'medios': result['limites']=media_limits()
    if stage == 'escenas': result['esquema']='sovereign-scene-v1'
    if stage == 'publicacion':
        from .native_editorial import context
        result['limites']=context(rec,root)
        result['instrucciones'] += (' Use los IDs s01, s02... del contexto como anclas de capítulos. '
            'Seleccione miniatura A; el campo de imagen de la alternativa es un marcador y no se usa hasta revisión humana.')
    return result


async def create(producer, *, category, design, topic, description, minutes, short, character,
                 creation_key=None, request_digest=None):
    if (category, design) != ('node_visual', DESIGN) or character or short:
        raise ValueError('Unsupported design request')
    if not isinstance(creation_key,str) or not re.fullmatch(r'[0-9a-f]{48}',creation_key) or not isinstance(request_digest,str) or not re.fullmatch(r'[0-9a-f]{64}',request_digest):
        raise ValueError('Idempotent creation is required')
    rec = await producer.submit(category_path=category, design=design, topic=topic, description=description,
                                minutes=minutes, auto_record=False, external_editorial=True,
                                **flow.creation_options(creation_key,request_digest))
    return await initialize(producer,rec)


async def initialize(producer, rec):
    root=flow.root_of(producer,rec)
    initialize_sovereign(root, rec)
    producer._prepare_video(rec,root)
    return await flow.open_record(producer,rec)


async def recover_creation(producer, rec):
    # The marker binds a preexisting scaffold to the server record and request.
    root=flow.root_of(producer,rec)
    if root.exists():
        initialize_sovereign(root,rec,verify_existing=True)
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
    return {'esquema':'sovereign-scene-v1','formato':'16x9 y 9x16','audio':'none',
            'component_contract': {'version': sovereign_components.SCHEMA_ID,
                'schema': sovereign_components.component_schema(),
                'components': [sovereign_components.PREFIX + name
                               for name in sovereign_components.CONTRACTS],
                'music': 'Optional music.asset_id from the shared library; native scenes remain silent.',
                'clips': 'Project clips are muted during media preparation; use layers.video for timed playback.'}}


async def deliver_scene(producer, rec, scene_in):
    root=flow.root_of(producer,rec)
    component_input = 'component_schema' in scene_in
    resolved_images = {}
    clip_source_ids = set()
    def authorized_current_image(asset_id):
        # Only media owned by this job is accepted. Alpha is opt-in with the
        # component contract; legacy native scenes keep their existing JPEG.
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]{2,39}', asset_id): return None
        directory = root/'assets/media'
        alpha = directory/f'{asset_id}.rgba.png'
        if component_input and asset_id in clip_source_ids:
            p = directory/f'{asset_id}.mp4'
        else:
            p = alpha if component_input and alpha.is_file() and not alpha.is_symlink() else directory/f'{asset_id}.jpg'
        if p.is_symlink() or p.parent.is_symlink() or not p.is_file(): return None
        resolved_images[asset_id] = p
        return p
    music_spec = None
    if component_input:
        try:
            music_spec = scene_in.get('music')
            scene_in = sovereign_components.materialize(scene_in)
            clip_source_ids = {scene_in['assets'][alias] for alias in scene_in.get('video_assets', [])}
        except sovereign_components.ComponentError as exc:
            raise flow.StageError([{'campo': exc.field, 'problema': exc.issue}]) from exc
    try:
        scene, copies=plan(settings.templates_dir, DESIGN, scene_in, authorized_current_image,
                           allow_plain_text=component_input, video_assets=scene_in.get('video_assets', []) if component_input else ())
        for alias, source_id in scene_in.get('assets',{}).items():
            scene['assets'][alias]=f'media/{resolved_images[source_id].name}'
        if component_input and scene_in.get('video_assets'):
            video_sources = {alias: resolved_images[scene_in['assets'][alias]] for alias in scene_in['video_assets']}
            await __import__('asyncio').to_thread(sovereign_video.validate, scene_in, video_sources)
        from .sovereign_prepare import validate_compilation
        await __import__('asyncio').to_thread(validate_compilation, settings.templates_dir, scene)

    except sovereign_video.VideoError as exc:
        raise flow.StageError([{'campo': exc.field, 'problema': exc.issue}]) from exc
    except (ValueError,OSError) as exc:
        raise flow.StageError([{'campo':'escenas','problema':'invalid Sovereign scene or unavailable media'}]) from exc
    root=flow.root_of(producer,rec)
    if component_input:
        return await _deliver_component_scene(producer, rec, root, scene, music_spec)
    target=root/'assets/scene.json'
    old=target.read_bytes() if target.exists() else None
    manifest=root/'manifest.json'
    old_manifest=manifest.read_bytes()
    try:
        _write(target,scene)
        return await flow.start_post(producer,rec,root,duration=scene['duration'])
    except Exception:
        fd,manifest_tmp=tempfile.mkstemp(prefix='.native-',dir=manifest.parent)
        with os.fdopen(fd,'wb') as f: f.write(old_manifest)
        os.replace(manifest_tmp,manifest)
        if old is None: target.unlink(missing_ok=True)
        else:
            fd,tmp=tempfile.mkstemp(prefix='.native-',dir=target.parent)
            with os.fdopen(fd,'wb') as f: f.write(old)
            os.replace(tmp,target)
        raise


def _restore_bytes(path, content):
    if content is None:
        path.unlink(missing_ok=True)
        return
    fd, name = tempfile.mkstemp(prefix='.native-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


async def _deliver_component_scene(producer, rec, root, scene, music_spec):
    import asyncio
    target = root / 'assets/scene.json'
    config_path = root / 'assets/config.json'
    manifest = root / 'manifest.json'
    licenses_path = root / 'licencias.json'
    if any(path.is_symlink() for path in (target, config_path, manifest, licenses_path)):
        raise flow.StageError([{'campo': 'music.asset_id', 'problema': 'invalid project files'}])
    try:
        old_config = config_path.read_bytes()
        config = json.loads(old_config)
        if not isinstance(config, dict):
            raise ValueError('invalid config')
        old_manifest = manifest.read_bytes()
        old_scene = target.read_bytes() if target.exists() else None
        old_licenses = licenses_path.read_bytes() if licenses_path.exists() else None
        licenses = json.loads(old_licenses) if old_licenses is not None else {'medios': []}
        if not isinstance(licenses, dict) or not isinstance(licenses.get('medios', []), list):
            raise ValueError('invalid licenses')
    except (OSError, ValueError) as exc:
        raise flow.StageError([{'campo': 'music.asset_id', 'problema': 'invalid project files'}]) from exc
    song = metadata = None
    created = False
    if music_spec is not None:
        task = asyncio.create_task(asyncio.to_thread(sovereign_music.prepare, root, music_spec, scene['duration']))
        try:
            song, metadata, created = await asyncio.shield(task)
        except asyncio.CancelledError:
            try:
                song, _metadata, created = await task
                if created:
                    song.unlink(missing_ok=True)
            finally:
                raise
        except (sovereign_music.MusicError, OSError) as exc:
            raise flow.StageError([{'campo': 'music.asset_id', 'problema': str(exc)}]) from exc
    try:
        config['audio'] = {'src': 'assets/' + song.name} if song else None
        if metadata is not None:
            config['music_reference'] = metadata
        else:
            config.pop('music_reference', None)
        existing = licenses.get('medios', [])
        if any(not isinstance(row, dict) for row in existing):
            raise ValueError('invalid license entries')
        licenses['medios'] = [row for row in existing if row.get('managed_by') != 'sovereign_component_music']
        if metadata is not None:
            licenses['medios'].append({
                'id': metadata['asset_id'], 'tipo': 'music', 'archivo': 'assets/' + song.name,
                'muestra': metadata['track_name'], 'credito': metadata['artist'],
                'licencia': metadata['license_note'], 'source_sha256': metadata['source_sha256'],
                'managed_by': 'sovereign_component_music',
            })
        _write(target, scene)
        _write(config_path, config)
        if old_licenses is not None or metadata is not None:
            _write(licenses_path, licenses)
        return await flow.start_post(producer, rec, root, duration=scene['duration'])
    except BaseException:
        _restore_bytes(manifest, old_manifest)
        _restore_bytes(config_path, old_config)
        _restore_bytes(target, old_scene)
        _restore_bytes(licenses_path, old_licenses)
        if created:
            song.unlink(missing_ok=True)
        raise


def progress(root):
    try: data=json.loads((root/'assets/scene.json').read_text(encoding='utf-8'))
    except (OSError,ValueError): return []
    return [{'n':i+1,'segundo':row['t0'],'pieza':'shot'} for i,row in enumerate(data.get('shots',[]))]


async def deliver_publication(producer, rec, body):
    from .native_editorial import deliver
    return await deliver(producer,rec,body,_write)

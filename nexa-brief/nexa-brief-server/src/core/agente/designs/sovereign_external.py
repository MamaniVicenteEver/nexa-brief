"""Sovereign external-editorial adapter. No model, recording or publishing is started.

Flujo del asistente: mira todas las hojas de recetas (planos de los tres videos terminados), escribe el guion por
bloques de poderío, sube su arte, entrega un plan por recetas (el servidor arma la escena y exige mínimos), mira las
hojas de contacto de su video en 16:9 y 9:16 y aprueba o corrige; al aprobar entrega la publicación y el video
queda listo con sus portadas.
"""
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
from . import sovereign_plan
from . import sovereign_review
from . import sovereign_soundtrack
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

MEDIA_MIN = 16
SCRIPT_SEGMENTS = (6, 14)
REVIEW_NOTES_MIN = 40


def media_limits(): return {'imagenes_min':MEDIA_MIN,'imagenes_max':48,'imagenes_por_llamada':12,'clips_max':0,'clips_por_llamada':0}


# ── hojas de recetas: el asistente las mira todas antes de guion, medios y escenas ──

def recipe_pages() -> int:
    return int(sovereign_plan.catalog(settings.templates_dir)['pages'])


def missing_recipe_pages(rec) -> list[int]:
    seen = {int(p) for p in rec.get('agente_recetas_vistas') or [] if str(p).isdigit()}
    return [page for page in range(1, recipe_pages() + 1) if page not in seen]


def require_recipes(rec) -> None:
    missing = missing_recipe_pages(rec)
    if missing:
        raise flow.StageError([{'campo': 'recetas', 'problema': 'look at every recipe sheet first with the recipe sheet tool; pages missing: ' + ', '.join(map(str, missing))}])


def before_media(rec) -> None:
    require_recipes(rec)


def _recipe_summary() -> list[dict]:
    return [{'receta': r['receta'], 'titulo': r['titulo'], 'duracion_s': r['duracion_s'], 'hoja': r['hoja']['page'],
             'imagenes': [f"{i['hueco']}:{i['clase']}" for i in r['imagenes']], 'textos': len(r['textos']),
             'banderas': len(r['banderas']), 'planos_referidos': len(r['planos_referidos'])}
            for r in sovereign_plan.recipe_index(settings.templates_dir)]


async def recipe_sheet(producer, rec, page: int) -> dict:
    total = recipe_pages()
    if not 1 <= page <= total:
        raise flow.StageError([{'campo': 'pagina', 'problema': f'page between 1 and {total}'}])
    path = sovereign_plan.recipes_root(settings.templates_dir) / 'sheets' / f'page-{page}.jpg'
    image = path.read_bytes()
    recipes = [r for r in sovereign_plan.recipe_index(settings.templates_dir) if r['hoja']['page'] == page]
    seen = sorted({*(int(p) for p in rec.get('agente_recetas_vistas') or [] if str(p).isdigit()), page})
    await producer._update(rec['production_id'], agente_recetas_vistas=seen)
    return {'pagina': page, 'paginas': total, 'paginas_por_mirar': [p for p in range(1, total + 1) if p not in seen],
            'como_leer': 'Each tile is one shot of a finished template video; the number on the tile is its position on this page. Fill every image slot with your own image of the same class.',
            'recetas': recipes, 'imagen_jpeg': image}


# ── instrucciones por etapa ──

def _stage_prompt(native: str) -> str:
    step = next((s for s in design_flow().stages if s.id == native), None)
    if step is None: raise flow.StageError([{'campo':'etapa','problema':'stage unavailable'}], 'ERR_WRONG_STAGE')
    return load_prompt(_package(settings.templates_dir, DESIGN), step)


def brief(rec, stage, root=None):
    stages={'investigacion':'research','guion':'script','medios':'media','escenas':'scenes','revision':'review','publicacion':'publication'}
    native=stages.get(stage)
    if native is None: raise flow.StageError([{'campo':'etapa','problema':'stage unavailable'}], 'ERR_WRONG_STAGE')
    result={'etapa':stage,'instrucciones':_stage_prompt(native)}
    recipes = {'paginas': recipe_pages(), 'paginas_por_mirar': missing_recipe_pages(rec), 'herramienta': 'v2_get_recipe_sheet'}
    if stage == 'investigacion':
        result['limites']=research_limits()
    if stage == 'guion':
        result['hojas_de_recetas'] = recipes
        result['recetas'] = _recipe_summary()
        result['limites'] = {'segmentos': list(SCRIPT_SEGMENTS)}
    if stage == 'medios':
        result['limites']=media_limits()
        result['hojas_de_recetas'] = recipes
        result['generacion_de_imagenes'] = {'cliente_con_generador': 'use your own image tool, one image per call', 'cliente_sin_generador': 'delegate generation to local Codex: codex exec --json --skip-git-repo-check -s read-only -m gpt-6.1-terra -c model_reasoning_effort=high "<request>" < /dev/null; image in ~/.codex/generated_images/<thread_id>/', 'sin_ninguno': 'stop and tell the person an image tool is missing', 'detalle': 'section De donde salen las imagenes in the instructions'}
        result['minimos_por_duracion'] = {str(d): sovereign_plan.quality_floor(d) for d in (45, 60, 90, 120)}
    if stage == 'escenas':
        result['hojas_de_recetas'] = recipes
    if stage == 'revision':
        index = sovereign_review.load_index(root) if root is not None else None
        result['hojas_de_revision'] = _review_status(rec, index)
    if stage == 'publicacion':
        from .native_editorial import context
        result['limites']=context(rec,root)
        result['instrucciones'] += (' Use the ids s01, s02... of the context as chapter anchors. '
            'Covers B and C use one of your background images (an id from the media stage, never a cutout).')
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
    require_recipes(rec)
    clean=validate_script(segments)
    if not SCRIPT_SEGMENTS[0] <= len(clean) <= SCRIPT_SEGMENTS[1]:
        raise flow.StageError([{'campo':'segmentos','problema':f'a power montage needs {SCRIPT_SEGMENTS[0]} to {SCRIPT_SEGMENTS[1]} blocks'}])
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


def media_alpha(root) -> dict[str, bool]:
    """Imágenes propias del video: id → tiene transparencia (recorte)."""
    directory = root / 'assets/media'
    if not directory.is_dir() or directory.is_symlink():
        return {}
    return {p.stem: (directory / f'{p.stem}.rgba.png').is_file() for p in directory.glob('*.jpg')
            if not p.is_symlink() and not p.stem.endswith('.rgba')}


def _looks_and_palettes() -> dict:
    base = settings.templates_dir / 'node_visual/sovereign-reel/_engine/presets'
    out = {}
    for name in ('looks', 'palettes'):
        data = json.loads((base / f'{name}.json').read_text(encoding='utf-8'))
        out[name] = sorted(k for k in data if not k.startswith('_'))
    return out


def scene_context(root, rec):
    catalog = sovereign_plan.catalog(settings.templates_dir)
    media = media_alpha(root) if root is not None else {}
    context = {'esquema': sovereign_plan.SCHEMA_ID, 'formato': '16x9 y 9x16',
               'minimos': {str(d): sovereign_plan.quality_floor(d) for d in (45, 60, 75, 90, 120)},
               'regla_minimos': 'for other durations: shots ceil(d/3), different recipes ceil(d/4.5), different own images ceil(d/3.6), cutouts max(5, ceil(d/10))',
               'recetas': _recipe_summary(),
               'transiciones': {k: v['duration'] for k, v in catalog['transitions'].items()},
               'acabados_de_los_videos_originales': catalog.get('looks', {}),
               **_looks_and_palettes(),
               'tus_imagenes': [{'id': k, 'clase': 'recorte (capa u objeto)' if v else 'fondo'} for k, v in sorted(media.items())],
               'musica': {'pistas': sovereign_soundtrack.options(),
                          'uso': 'musica: {asset_id, desde}; desde is the second of the track where the video starts. Beats are in track time: subtract desde. Ask for one track with its beats using the music tool if needed.'},
               'ejemplo_plan': sovereign_plan.plan_example(settings.templates_dir)}
    chosen = rec.get('agente_musica') if isinstance(rec, dict) else None
    if chosen:
        try:
            context['musica']['elegida'] = sovereign_soundtrack.with_beats(chosen)
        except Exception:  # noqa: BLE001 - una pista rota no impide ver el resto
            pass
    return context


def music_track(asset_id: str) -> dict:
    if not isinstance(asset_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{4,64}', asset_id):
        raise flow.StageError([{'campo': 'asset_id', 'problema': 'invalid id'}])
    try:
        return sovereign_soundtrack.with_beats(asset_id)
    except Exception as exc:  # noqa: BLE001
        raise flow.StageError([{'campo': 'asset_id', 'problema': 'track not available in the library'}]) from exc


def _music_spec(plan_in: dict, duration: float) -> dict:
    spec = plan_in.get('musica')
    if not isinstance(spec, dict) or set(spec) - {'asset_id', 'desde', 'volumen'} or not isinstance(spec.get('asset_id'), str):
        raise flow.StageError([{'campo': 'musica', 'problema': 'music is required: {asset_id, desde, volumen} with a track from the list of this stage'}])
    offset = spec.get('desde', 0)
    volume = spec.get('volumen', 1)
    if isinstance(offset, bool) or not isinstance(offset, (int, float)) or offset < 0:
        raise flow.StageError([{'campo': 'musica.desde', 'problema': 'second of the track where the video starts (0 or more)'}])
    if isinstance(volume, bool) or not isinstance(volume, (int, float)) or not 0.2 <= volume <= 1.5:
        raise flow.StageError([{'campo': 'musica.volumen', 'problema': 'between 0.2 and 1.5'}])
    try:
        length = sovereign_soundtrack.beats(spec['asset_id'])['duracion_s']
    except Exception as exc:  # noqa: BLE001
        raise flow.StageError([{'campo': 'musica.asset_id', 'problema': 'track not available in the library'}]) from exc
    if offset + duration > length + 0.3:
        raise flow.StageError([{'campo': 'musica', 'problema': f'the track lasts {length:.1f} s; from {offset} s it does not cover {duration:.1f} s of video'}])
    return {'asset_id': spec['asset_id'], 'start': 0, 'end': duration, 'source_offset': offset, 'volume': volume}


async def deliver_scene(producer, rec, plan_in):
    """Etapa de escenas del asistente: solo planes por recetas; el servidor arma la escena y exige los mínimos."""
    if not isinstance(plan_in, dict) or plan_in.get('plan_schema') != sovereign_plan.SCHEMA_ID:
        raise flow.StageError([{'campo': 'plan_schema', 'problema': f'deliver a recipe plan with plan_schema {sovereign_plan.SCHEMA_ID}; raw scenes are not accepted'}])
    require_recipes(rec)
    root = flow.root_of(producer, rec)
    media = media_alpha(root)
    try:
        scene, summary = sovereign_plan.build(settings.templates_dir, plan_in, media)
    except sovereign_plan.PlanError as exc:
        raise flow.StageError([{'campo': exc.field, 'problema': exc.issue}]) from exc
    issues = sovereign_plan.quality_issues(scene, media, summary['recetas'], summary['planos_con_texto'])
    if issues:
        raise flow.StageError(issues[:40])
    music = _music_spec(plan_in, scene['duration'])
    resolved = {}

    def authorized(asset_id):
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]{2,39}', asset_id): return None
        directory = root / 'assets/media'
        alpha = directory / f'{asset_id}.rgba.png'
        p = alpha if alpha.is_file() and not alpha.is_symlink() else directory / f'{asset_id}.jpg'
        if p.is_symlink() or p.parent.is_symlink() or not p.is_file(): return None
        resolved[asset_id] = p
        return p
    try:
        native, _copies = plan(settings.templates_dir, DESIGN, scene, authorized, allow_plain_text=True, video_assets=())
        for alias, source_id in scene['assets'].items():
            native['assets'][alias] = f'media/{resolved[source_id].name}'
        from .sovereign_prepare import validate_compilation
        await __import__('asyncio').to_thread(validate_compilation, settings.templates_dir, native)
    except (ValueError, OSError, KeyError) as exc:
        raise flow.StageError([{'campo': 'planos', 'problema': 'the plan could not be compiled: ' + str(exc)[:240]}]) from exc
    await producer._update(rec['production_id'], agente_musica=music['asset_id'])
    (root / 'work').mkdir(exist_ok=True)
    _write(root / 'work/plan.json', plan_in)
    result = await _deliver_component_scene(producer, rec, root, native, music)
    return {**result, 'planos': len(native['shots']), 'recetas_distintas': len(set(summary['recetas'])),
            'aviso_musica': None if sovereign_soundtrack.with_beats(music['asset_id'])['publicable'] else 'the license of this track is not verified; publishing needs a verified track'}


async def deliver_legacy_scene(producer, rec, scene_in):
    """Escena nativa o por componentes (herramientas internas y pruebas); el asistente usa deliver_scene."""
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


# ── revisión por hojas de contacto ──

def _review_status(rec, index) -> dict:
    if not index:
        return {'paginas': {}, 'por_mirar': [], 'herramienta': 'v2_get_review_sheet'}
    seen = set(rec.get('agente_revision_vistas') or [])
    pages = sovereign_review.all_pages(index)
    return {'paginas': index['formats'], 'planos': len(index['shots']), 'cuadros_vacios': index['empty'],
            'por_mirar': sorted(pages - seen), 'herramienta': 'v2_get_review_sheet'}


async def after_review(producer, record, root, duration) -> None:
    """La revisión automática pasó: hojas de contacto para que el asistente mire su video y apruebe o corrija."""
    from src.config.content_paths import content_key
    from src.core.agente import review
    scene = json.loads((root / 'assets/scene.json').read_text(encoding='utf-8'))
    url = f"{review.LOCAL_API_BASE_URL}/api/v1/explainer/files/{content_key(root / 'index.html')}"
    await sovereign_review.capture(url, scene, sovereign_review.review_dir(root),
                                   chromium=settings.playwright_chromium_executable_path or None)
    manifest_path = root / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    manifest.update(status='en revision por el asistente', duration_seconds=duration, quality_issues=[])
    _write(manifest_path, manifest)
    rounds = int(record.get('agente_revision_rondas') or 0) + 1
    await producer._update(record['production_id'], agente_stage='revision', agente_wait='input', agente_post='done',
                           agente_post_kind='revision', state='incomplete', phase='revision', error=None, agente_msg='',
                           agente_revision_vistas=[], agente_revision_rondas=rounds)


async def review_sheet(producer, rec, fmt: str, page: int) -> dict:
    root = flow.root_of(producer, rec)
    index = sovereign_review.load_index(root)
    path = sovereign_review.sheet_path(root, fmt, page)
    if index is None or path is None:
        raise flow.StageError([{'campo': 'pagina', 'problema': 'sheet not found; formats 16x9 and 9x16, pages from 1'}])
    per = sovereign_review.LAYOUT[fmt]['per_page']
    shots = index['shots'][(page - 1) * per: page * per]
    seen = sorted({*(rec.get('agente_revision_vistas') or []), f'{fmt}:{page}'})
    await producer._update(rec['production_id'], agente_revision_vistas=seen)
    status = _review_status({**rec, 'agente_revision_vistas': seen}, index)
    return {'formato': fmt, 'pagina': page, 'paginas_del_formato': index['formats'][fmt],
            'planos': [{'n': (page - 1) * per + i + 1, **shot} for i, shot in enumerate(shots)],
            'cuadros_vacios': [e for e in index['empty'] if e['formato'] == fmt],
            'por_mirar': status['por_mirar'], 'imagen_jpeg': path.read_bytes()}


async def deliver_review(producer, rec, body) -> dict:
    from src.core.agente import review
    root = flow.root_of(producer, rec)
    index = sovereign_review.load_index(root)
    if index is None:
        raise flow.StageError([{'campo': 'revision', 'problema': 'no contact sheets; deliver the scenes again'}], 'ERR_WRONG_STAGE')
    missing = sorted(sovereign_review.all_pages(index) - set(rec.get('agente_revision_vistas') or []))
    if missing:
        raise flow.StageError([{'campo': 'revision', 'problema': 'look at every contact sheet first; missing: ' + ', '.join(missing)}])
    if not isinstance(body, dict) or not isinstance(body.get('aprobado'), bool):
        raise flow.StageError([{'campo': 'aprobado', 'problema': 'true or false'}])
    notes = flow.clean(body.get('notas', ''), 'notas', max_len=4000)
    if len(notes) < REVIEW_NOTES_MIN:
        raise flow.StageError([{'campo': 'notas', 'problema': f'describe what you checked (at least {REVIEW_NOTES_MIN} characters)'}])
    problems = body.get('problemas', [])
    ids = {shot['id'] for shot in index['shots']}
    if not isinstance(problems, list) or len(problems) > 120 or any(
            not isinstance(p, dict) or set(p) - {'plano', 'problema'} or p.get('plano') not in ids | {'general'}
            or not isinstance(p.get('problema'), str) or not p['problema'].strip() for p in problems):
        raise flow.StageError([{'campo': 'problemas', 'problema': 'list of {plano: shot id or general, problema: text}'}])
    record = {'ronda': rec.get('agente_revision_rondas') or 1, 'aprobado': body['aprobado'], 'notas': notes,
              'problemas': [{'plano': p['plano'], 'problema': flow.clean(p['problema'], 'problema', max_len=400)} for p in problems]}
    log = root / 'work/revision-asistente.json'
    history = json.loads(log.read_text(encoding='utf-8')) if log.is_file() else []
    _write(log, [*history, record][-30:])
    if body['aprobado']:
        if problems:
            raise flow.StageError([{'campo': 'problemas', 'problema': 'an approved review has no open problems; reject it and fix the plan'}])
        if index['empty']:
            raise flow.StageError([{'campo': 'revision', 'problema': 'some frames are empty; fix those shots before approving'}])
        manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
        await review._wait_for_publication(producer, rec['production_id'], root, float(manifest.get('duration_seconds') or 0))
        return {'etapa': 'publicacion', 'estado': 'needs_input', 'siguiente': 'entregar_publicacion'}
    await producer._update(rec['production_id'], agente_stage='escenas', agente_wait='input', phase='escenas',
                           agente_msg='Fix the plan with your review notes and deliver the scenes again.')
    return {'etapa': 'escenas', 'estado': 'needs_input', 'siguiente': 'entregar_escenas', 'problemas_anotados': len(problems)}


async def deliver_publication(producer, rec, body):
    """Paquete v2 estándar: el servidor dibuja las portadas A, B y C y deja el video listo para grabar."""
    from src.core.agente import publication
    from .native_editorial import scene_times
    root = flow.root_of(producer, rec)
    try:
        rows = scene_times(root, rec['design'])
        manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
        research = json.loads((root / 'research.json').read_text(encoding='utf-8')).get('sources', []) if (root / 'research.json').is_file() else []
        licenses = json.loads((root / 'licencias.json').read_text(encoding='utf-8')).get('medios', []) if (root / 'licencias.json').is_file() else []
    except (OSError, ValueError) as exc:
        raise flow.StageError([{'campo': 'publicacion', 'problema': 'the episode files are not readable'}]) from exc
    return await publication.deliver(
        producer, rec, root, body, category=rec['category_path'].split('/')[0], design_id=DESIGN,
        segment_starts={row['segmento']: row['inicio_s'] for row in rows},
        duration=float(manifest.get('duration_seconds') or 0) or None, research=research, licenses=licenses)

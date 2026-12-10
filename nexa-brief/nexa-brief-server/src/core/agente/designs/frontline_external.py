"""Frontline production via MCP stages and the canonical browser player."""
from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

from pydantic import ValidationError

from src.config.settings import settings
from src.core.agente import flow
from src.core.agent.design_context import _package
from src.core.agent.orchestrator import load_flow
from src.core.agent.prompt_loader import load_prompt
from src.core.ports.sound_effects_port import SoundDesignError
from .frontline_scene import MIN_SHOT, Archive, Map, ReusableSet, ScenePlan, schema, story
from . import frontline_components, frontline_maps, frontline_media
from .native_script import validate as validate_script
from .sovereign_external import _write
from .stencil_stage import _rename_noreplace, _VIDEO_ID

DESIGN = 'frontline-briefing'
TEMPLATE = 'node_visual/frontline-briefing'
PUBLISHES_BY_STAGE = True
STRICT_REVIEW = True
REVIEW_FORMATS = ('16x9', '9x16')
BACKGROUND_MEDIA = True
REOPEN_SCENES_BEFORE_PUBLICATION = True
DEFAULT_LOCALE = 'en-US'
_IMAGE = re.compile(r'arc-[a-z0-9][a-z0-9-]{0,35}')
_MEDIA_REF = re.compile(r'"((?:arc|bg|cut|vid)-[a-z0-9][a-z0-9-]{0,35})"')
# El flujo común llama a estos ganchos para imágenes con alfa y clips de archivo.
MEDIA_ERROR = frontline_media.MediaError
media_image_ids = frontline_media.image_ids
save_media_image = frontline_media.save_image


async def prepare_clip(root, item, target):
    return await frontline_media.prepare_clip(item, target, cache=root / 'work/fuentes-cache')


def design_flow():
    return load_flow(_package(settings.templates_dir, DESIGN))


def characters():
    return []


def durations():
    # De 1 a 2 minutos solo cabe el formato tráiler (30–150 s); el documental pide 2 a 10.
    return {'normal_min': [1, 10], 'default_min': 3.5}


def plan_request(minutes):
    if minutes is None:
        return 3.5, False, []
    return minutes, False, [] if 1 <= minutes <= 10 else [
        {'campo': 'duracion_min', 'problema': 'choose 1 to 10 minutes (under 2 minutes only for trailer format)'}]


def _set_demos():
    path = settings.templates_dir / TEMPLATE / '_engine/presets/set-demos.json'
    return json.loads(path.read_text(encoding='utf-8')).get('sets', {})


def _music_library(limit=80):
    try:
        from src.core.library.asset_library import list_music
        tracks = list_music()
    except Exception:  # noqa: BLE001 - la biblioteca puede no estar disponible en este perfil
        return []
    rows = []
    for track in tracks[:limit]:
        rows.append({'asset_id': track.asset_id, 'name': track.track_name or track.original_filename,
                     'artist': track.artist, 'genre': track.genre, 'category': track.category,
                     'seconds': track.duration_seconds, 'license': track.license_note})
    return rows


def research_limits():
    return design_flow().research_limits


def media_limits():
    return design_flow().media_limits


def brief(rec, stage, root=None):
    package = _package(settings.templates_dir, DESIGN)
    step = load_flow(package).step(stage)
    locale = rec.get('editorial_locale') or DEFAULT_LOCALE
    result = {'etapa': stage, 'instrucciones': f'Production locale: {locale}.\n\n' + load_prompt(package, step)}
    if stage == 'investigacion':
        result['limites'] = research_limits()
    elif stage == 'medios':
        result['limites'] = media_limits()
    elif stage == 'escenas':
        result['esquema'] = 'frontline-story-v1'
    elif stage == 'publicacion':
        from .native_editorial import context
        result['limites'] = context(rec, root)
        if root is not None:
            maps = root / 'assets/frontline-map-resources.json'
            if maps.is_file():
                result['map_resources'] = json.loads(maps.read_text(encoding='utf-8'))
    return result


async def create(producer, *, category, design, topic, description, minutes, short, character,
                 locale=None, creation_key=None, request_digest=None):
    if (category, design) != ('node_visual', DESIGN) or character or short:
        raise ValueError('Invalid Frontline request')
    if not creation_key or not request_digest:
        raise ValueError('Idempotent creation is required')
    rec = await producer.submit(category_path=category, design=design, topic=topic, description=description,
                                minutes=minutes, auto_record=False, external_editorial=True,
                                editorial_locale=locale or DEFAULT_LOCALE,
                                **flow.creation_options(creation_key, request_digest))
    return await _initialize(producer, rec)


async def recover_creation(producer, rec):
    return await _initialize(producer, rec, recover=True)


async def _initialize(producer, rec, *, recover=False):
    root = flow.root_of(producer, rec)
    locale = rec.get('editorial_locale') or DEFAULT_LOCALE
    if (rec.get('design') != DESIGN or rec.get('category_path') != 'node_visual'
            or not _VIDEO_ID.fullmatch(root.name) or root.name != rec['video_id']
            or root.is_symlink() or root.parent.is_symlink() or root.parent.name != 'node_visual'):
        raise ValueError('Invalid episode identity')
    identity = {key: rec[key] for key in ('production_id', 'video_id', 'mcp_request_digest')}
    if recover and root.exists():
        marker = root / 'work/mcp-scaffold.json'
        if marker.is_symlink() or json.loads(marker.read_text()) != identity or not (root / 'index.html').is_file():
            raise ValueError('Existing episode does not belong to this job')
    else:
        root.parent.mkdir(parents=True, exist_ok=True)
        template = settings.templates_dir / TEMPLATE
        with tempfile.TemporaryDirectory(prefix='.frontline-', dir=root.parent) as tmp:
            staging = Path(tmp) / 'episode'
            media = staging / 'assets/media'
            media.mkdir(parents=True)
            (staging / 'work').mkdir()
            _write(staging / 'work/mcp-scaffold.json', identity)
            _write(staging / 'manifest.json', {'video_id': root.name, 'title': rec['topic'],
                'category': 'node_visual', 'design': DESIGN, 'engine': 'frontline',
                'locale': locale, 'status': 'en preparación'})
            _write(staging / 'assets/config.json', {'scene': 'assets/scene.json', 'audio': None})
            page = (template / 'index.html').read_text(encoding='utf-8').replace('lang="es"', f'lang="{locale}"', 1)
            (staging / 'index.html').write_text(page, encoding='utf-8')
            shutil.copyfile(template / 'assets/art/bg-concrete.webp', media / 'bg-concrete.webp')
            _rename_noreplace(staging, root)
    producer._prepare_video(rec, root)
    return await flow.open_record(producer, rec)


async def deliver_script(producer, rec, segments, publication):
    if publication:
        raise flow.StageError([{'campo': 'publicacion', 'problema': 'submit after scene review'}])
    rows = validate_script(segments)
    maximum = int(160 * rec['target_minutes'])
    if sum(len(row['text'].split()) for row in rows) > maximum:
        raise flow.StageError([{'campo': 'segmentos', 'problema': f'use up to {maximum} words'}])
    root = flow.root_of(producer, rec)
    _write(root / 'assets/script.json', {'locale': rec.get('editorial_locale') or DEFAULT_LOCALE, 'segments': rows})
    return await flow.start_audio(producer, rec)


async def audio(producer, production_id):
    from src.adapters.voice.factory import get_voice
    from src.core.ports.voice_port import VoiceQuotaExhausted, VoiceSynthesisError

    rec = producer.get(production_id)
    root = flow.root_of(producer, rec)
    script = json.loads((root / 'assets/script.json').read_text(encoding='utf-8'))
    language = {'en-US': 'US English', 'es-419': 'Latin American Spanish'}[script['locale']]
    text = '\n\n'.join(row['text'] for row in script['segments'])
    work = root / 'work'
    with tempfile.TemporaryDirectory(prefix='.frontline-voice-', dir=work) as tmp:
        try:
            result = await get_voice().synthesize(text, Path(tmp) / 'voice.wav', language=script['locale'],
                instruction=f'Read the transcript verbatim in {language}. Use a restrained documentary pace. '
                            'Leave a brief pause between paragraphs. Do not speak directions or add words.')
        except (VoiceQuotaExhausted, VoiceSynthesisError):
            (work / 'frontline-narration.wav').unlink(missing_ok=True)
            _write(work / 'frontline-narration.json', {'available': False, 'reason': 'voice provider unavailable'})
        else:
            os.replace(result.path, work / 'frontline-narration.wav')
            _write(work / 'frontline-narration.json', {'available': True, 'seconds': result.duration_seconds})
    await producer._update(production_id, agente_audio='ready', phase='medios')


def scene_context(root, rec):
    narration_file = root / 'work/frontline-narration.json'
    catalog_path = settings.templates_dir / '_tools/design-definitions/frontline-briefing/catalog.json'
    try:
        catalog = json.loads(catalog_path.read_text(encoding='utf-8'))
        # Todo escenario registrado en set-demos.json y documentado en el catálogo queda disponible.
        supported = {'sets.' + name for name in _set_demos()}
        components = []
        for entry in catalog.get('entries', []):
            if entry.get('id') not in supported:
                continue
            example = entry.get('example') or {}
            scenes = example.get('scenes') or []
            notes = entry.get('data') or {}
            components.append({
                'id': entry['id'], 'summary': entry.get('summary'), 'params': entry.get('params', {}),
                'example_scene': scenes[0] if scenes else None,
                'guidance': {key: value for key, value in notes.items() if key not in ('escena', 'imagenes')},
            })
    except (OSError, ValueError):
        components = []
    return {'schema': schema(), 'locale': rec.get('editorial_locale') or DEFAULT_LOCALE,
            'target_seconds': round(rec['target_minutes'] * 60),
            'narration': json.loads(narration_file.read_text()) if narration_file.is_file() else {'available': False},
            'available_images': sorted(path.stem for path in (root / 'assets/media').glob('*.jpg') if _IMAGE.fullmatch(path.stem)),
            'available_media': frontline_media.media_index(root),
            'available_media_note': ('images (arc-, bg-) go in archive, poster, gallery, finale and set data; '
                                     'cutouts (cut-, transparent PNG) go in set sprites, panels and collages; '
                                     'clips (vid-) go in archive shots with start = second inside the clip, '
                                     'and in set clips as image with videoStart.'),
            'plan_formats': {
                'documentary': {'seconds': [120, 600], 'min_shot': MIN_SHOT['documentary'], 'narration': 'usual',
                                'ending': 'finale or sets.victory'},
                'trailer': {'seconds': [30, 150], 'min_shot': MIN_SHOT['trailer'], 'narration': 'usually false',
                            'music': 'required', 'ending': 'free; a hold or fade to white works'},
            },
            'music_library': _music_library(),
            'music_note': ('Choose music.asset_id from music_library. start is the second of the track heard at 0:00. '
                           'With snap_cuts (off by default) the server moves each cut up to 0.12 s onto the nearest strong hit; '
                           'with narration the music is lowered under the voice.'),
            'reusable_sets': components,
            'reusable_sets_note': ('Para usar un ejemplo en el plan, crea un shot con type: set, component: id, '
                                   'seconds y data de example_scene; no copies la escena entera como shot. '
                                   'Los valores iniciales pertenecen al demo histórico: sustituye textos, imágenes '
                                   'y ubicaciones por datos del video. Los tiempos de data son relativos al plano. '
                                   'Los montajes de archivo generan varios cortes: usa clips con t0 creciente desde 0. '
                                   'En formato documentary termina con type: finale o con type: set y '
                                   'component: sets.victory; en trailer el final es libre.'),
            'formats': list(REVIEW_FORMATS),
            'urban_street_plan': {
                'contract': frontline_maps.public_contract(),
                'resources': frontline_maps.available_maps(frontline_maps.map_library(settings)),
                'notes': 'El servidor prepara el recorte y guarda la imagen con su fuente. Usa map.source: prepared y resource_id para reutilizar uno. El mapa actual siempre se identifica como tal.',
            },
            'component_contract': {'version': frontline_components.SCHEMA_ID,
                'schema': frontline_components.component_schema(),
                'components': [frontline_components.PREFIX + name for name in frontline_components.CONTRACTS]}}


async def _run(*args, cwd=None):
    proc = await asyncio.create_subprocess_exec(*map(str, args), stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.PIPE, cwd=cwd)
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)
    except (TimeoutError, asyncio.CancelledError):
        if proc.returncode is None:
            proc.kill()
        await proc.wait()
        raise
    if proc.returncode:
        raise ValueError(stderr.decode(errors='replace')[-400:])
    return stdout


def _music_path(asset_id):
    from src.core.library.asset_library import get_music_entry, resolve_music_path
    try:
        entry = get_music_entry(asset_id)
        path = resolve_music_path(asset_id)
    except Exception as exc:  # noqa: BLE001 - ID ausente o archivo no disponible
        raise flow.StageError([{'campo': 'music.asset_id', 'problema': 'track unavailable; choose one from music_library'}]) from exc
    if not Path(path).is_file():
        raise flow.StageError([{'campo': 'music.asset_id', 'problema': 'track file unavailable'}])
    return entry, Path(path)


def _record_music(root, entry, music):
    """La música elegida queda en licencias.json junto a las imágenes y los clips."""
    path = root / 'licencias.json'
    try:
        known = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        known = {'medios': []}
    row = {'id': f'music:{entry.asset_id}', 'archivo': 'assets/mix.mp3', 'tipo': 'musica',
           'muestra': ' — '.join(part for part in (entry.track_name, entry.artist) if part) or entry.original_filename,
           'licencia': entry.license_note, 'credito': entry.artist or entry.provider or 'library',
           'proveedor': entry.provider, 'desde_s': music.start}
    if entry.original_url:
        row['url'] = entry.original_url
    known['medios'] = [item for item in known.get('medios', []) if item.get('tipo') != 'musica'] + [row]
    _write(path, known)


async def _music_bed(plan, staging, path):
    music = plan.music
    duration = plan.duration
    fade = min(music.fade_out, duration / 2)
    chain = f'volume={music.gain_db}dB,apad'
    if fade > 0:
        chain += f',afade=t=out:st={max(0, duration - fade):.3f}:d={fade:.3f}'
    await _run('ffmpeg', '-v', 'error', '-ss', f'{music.start:.3f}', '-i', path, '-af', chain,
               '-ar', '48000', '-ac', '2', '-t', str(duration), staging / 'music.wav')
    return staging / 'music.wav'


async def _prepare_audio(root, plan, staging, music_path=None):
    duration = str(plan.duration)
    voice = root / 'work/frontline-narration.wav'
    if plan.narration and not voice.is_file():
        raise flow.StageError([{'campo': 'narration', 'problema': 'voice is unavailable; use narration=false or ask for a new job'}])
    if not plan.narration and not plan.sound.cues and plan.music is None:
        return None
    if plan.narration:
        metadata = json.loads((root / 'work/frontline-narration.json').read_text())
        rate = max(1, metadata['seconds'] / max(plan.duration - 1, 1))
        if rate > 1.18:
            raise flow.StageError([{'campo': 'shots', 'problema': 'increase the timeline to fit the narration'}])
        await _run('ffmpeg', '-v', 'error', '-i', voice, '-af', f'atempo={rate},volume=-6dB,apad',
                   '-ar', '48000', '-ac', '2', '-t', duration, staging / 'base.wav')
    else:
        await _run('ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
                   '-t', duration, staging / 'base.wav')
    source = staging / 'base.wav'
    if plan.music is not None:
        bed = await _music_bed(plan, staging, music_path)
        if plan.narration and plan.music.duck:
            graph = ('[0:a]asplit=2[key][voice];'
                     '[1:a][key]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=450:makeup=1[ducked];'
                     '[ducked][voice]amix=inputs=2:normalize=0:duration=longest[out]')
        else:
            graph = '[1:a][0:a]amix=inputs=2:normalize=0:duration=longest[out]'
        await _run('ffmpeg', '-v', 'error', '-i', source, '-i', bed, '-filter_complex', graph, '-map', '[out]',
                   '-ar', '48000', '-ac', '2', '-t', duration, staging / 'bed.wav')
        source = staging / 'bed.wav'
    if plan.sound.cues:
        from src.adapters.sound_effects.factory import build_service
        mixed = staging / 'mixed.wav'
        await build_service().mix(source, plan.sound, mixed)
        source = mixed
    await _run('ffmpeg', '-v', 'error', '-i', source, '-c:a', 'libmp3lame', '-q:a', '2', staging / 'mix.mp3')
    return {'src': 'assets/mix.mp3', 'offset': 0}


async def deliver_scene(producer, rec, scene_in):
    root = flow.root_of(producer, rec)
    locale = rec.get('editorial_locale') or DEFAULT_LOCALE
    component_effects = None
    if 'component_schema' in scene_in:
        try:
            scene_in, component_effects = frontline_components.split_input(scene_in)
        except frontline_components.ComponentError as exc:
            raise flow.StageError([{'campo': exc.field, 'problema': exc.issue}]) from exc
    try:
        plan = ScenePlan.model_validate(scene_in)
    except ValidationError as exc:
        raise flow.StageError([{'campo': '.'.join(map(str, row['loc'])) or 'escenas', 'problema': row['msg'][:180]}
                               for row in exc.errors()[:8]]) from None
    if plan.locale is not None and plan.locale != locale:
        raise flow.StageError([{'campo': 'locale', 'problema': 'match the locale selected at creation'}])
    if abs(plan.duration - rec['target_minutes'] * 60) > 15:
        raise flow.StageError([{'campo': 'shots', 'problema': 'timeline must be within 15 seconds of target_seconds'}])
    available_sets = _set_demos()
    unknown_sets = sorted({shot.component for shot in plan.shots if isinstance(shot, ReusableSet)
                           and shot.component.removeprefix('sets.') not in available_sets})
    if unknown_sets:
        raise flow.StageError([{'campo': 'shots', 'problema': 'sets unavailable: ' + ', '.join(unknown_sets)[:160]}])
    media = root / 'assets/media'
    on_disk = {path.stem for path in media.iterdir()} if media.is_dir() else set()
    referenced = set(_MEDIA_REF.findall(json.dumps(plan.model_dump(by_alias=True), ensure_ascii=False)))
    missing_media = sorted(ref for ref in referenced if ref not in on_disk)
    if missing_media:
        raise flow.StageError([{'campo': 'shots', 'problema': 'media without file: ' + ', '.join(missing_media)[:160]}])
    music_entry = music_path = None
    snapped = 0
    if plan.music is not None:
        music_entry, music_path = await asyncio.to_thread(_music_path, plan.music.asset_id)
        if plan.music.snap_cuts:
            beats = await frontline_media.onsets(music_path, root / 'work/beats')
            minimum = [0.25 if isinstance(shot, ReusableSet) else MIN_SHOT[plan.format] for shot in plan.shots]
            seconds, snapped = frontline_media.snap_boundaries([shot.seconds for shot in plan.shots], beats,
                                                               offset=plan.music.start, minimum=minimum)
            for shot, value in zip(plan.shots, seconds):
                shot.seconds = value
    package = _package(settings.templates_dir, DESIGN)
    country_ids = json.loads((package.root / 'country-codes.json').read_text(encoding='utf-8'))
    missing_countries = sorted({code for shot in plan.shots if isinstance(shot, Map)
                                for code in shot.countries if code not in country_ids})
    if missing_countries:
        raise flow.StageError([{'campo': 'shots', 'problema': 'countries unavailable: ' + ', '.join(missing_countries)}])
    template = settings.templates_dir / TEMPLATE
    template_story = json.loads((template / 'assets/story.json').read_text(encoding='utf-8'))
    assets = root / 'assets'
    with tempfile.TemporaryDirectory(prefix='.frontline-build-', dir=assets) as tmp:
        staging = Path(tmp)
        (staging / 'media').symlink_to(assets / 'media', target_is_directory=True)
        try:
            await asyncio.to_thread(frontline_media.write_art_index, root)
            street_maps, map_resources = await frontline_maps.prepare_for_scene(
                plan, frontline_maps.map_library(settings), template, staging, _run,
            )
            spec = story(plan, video_id=root.name, title=rec['topic'], locale=locale,
                         audio=None, film=template_story['film'], country_ids=country_ids, street_maps=street_maps)
            if component_effects is not None:
                spec = frontline_components.apply_to_story(spec, plan, component_effects)
            _write(staging / 'story.json', spec)
            compiler = template / '_engine/kit/build_scene.py'
            await _run(sys.executable, '-B', compiler, staging / 'story.json', '--check')
            audio_config = await _prepare_audio(root, plan, staging, music_path)
            if audio_config:
                spec['audio'] = audio_config
                _write(staging / 'story.json', spec)
            await _run(sys.executable, '-B', compiler, staging / 'story.json')
            if component_effects is not None:
                scene_path = staging / 'scene.json'
                native_scene = json.loads(scene_path.read_text(encoding='utf-8'))
                native_scene = frontline_components.apply_to_compiled(native_scene, component_effects)
                native_scene['component_provenance'] = spec['component_provenance']
                _write(scene_path, native_scene)
        except frontline_components.ComponentError as exc:
            raise flow.StageError([{'campo': exc.field, 'problema': exc.issue}]) from exc
        except (SoundDesignError, OSError, ValueError, TimeoutError) as exc:
            detail = 'check available image IDs, supported shots and approved sound cue timings'
            if 'imagen sin archivo:' in str(exc):
                detail = next(line for line in str(exc).splitlines() if 'imagen sin archivo:' in line)[:180]
            raise flow.StageError([{'campo': 'escenas', 'problema': detail}]) from exc

        _write(staging / 'config.json', {'scene': 'assets/scene.json', 'audio': audio_config})
        _write(staging / 'frontline-plan.json', {**plan.model_dump(), 'cuts_snapped_to_music': snapped})
        if music_entry is not None:
            _record_music(root, music_entry, plan.music)
        compiled = ['story.json', 'scene.json', 'frontline-plan.json', 'config.json']
        if map_resources or (assets / 'frontline-map-resources.json').is_file():
            _write(staging / 'frontline-map-resources.json', map_resources)
            compiled = [*(item['path'] for item in map_resources), 'frontline-map-resources.json', *compiled]
        if audio_config:
            compiled.insert(0, 'mix.mp3')
        saved = []
        previous_manifest = json.loads((root / 'manifest.json').read_text())
        try:
            for filename in compiled:
                dest = assets / filename
                backup = staging / f'{filename}.previous'
                dest.parent.mkdir(parents=True, exist_ok=True)
                if dest.is_file():
                    os.link(dest, backup)
                os.replace(staging / filename, dest)
                saved.append((dest, backup))
            return await flow.start_post(producer, rec, root, duration=plan.duration)
        except BaseException:
            _write(root / 'manifest.json', previous_manifest)
            for dest, backup in reversed(saved):
                if backup.exists():
                    os.replace(backup, dest)
                else:
                    dest.unlink(missing_ok=True)
            raise


def progress(root):
    from .native_editorial import scene_times
    try:
        return [{'n': i, 'segundo': row['inicio_s'], 'pieza': row['texto']}
                for i, row in enumerate(scene_times(root, DESIGN), 1)]
    except FileNotFoundError:
        return []


async def deliver_publication(producer, rec, body):
    from .native_editorial import deliver
    return await deliver(producer, rec, body, _write)

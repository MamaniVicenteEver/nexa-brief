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
from .frontline_scene import Map, ScenePlan, schema, story
from . import frontline_components, frontline_maps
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


def design_flow():
    return load_flow(_package(settings.templates_dir, DESIGN))


def characters():
    return []


def durations():
    return {'normal_min': [2, 10], 'default_min': 3.5}


def plan_request(minutes):
    if minutes is None:
        return 3.5, False, []
    return minutes, False, [] if 2 <= minutes <= 10 else [
        {'campo': 'duracion_min', 'problema': 'choose 2 to 10 minutes'}]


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
        supported = {'sets.three-years', 'sets.barbarossa', 'sets.typhoon', 'sets.casualties',
                     'sets.stalingrad', 'sets.years', 'sets.allied', 'sets.seelow',
                     'sets.explosions', 'sets.seelow-top', 'sets.assault-cuts', 'sets.offensive', 'sets.train',
                     'sets.archive-1', 'sets.defenses', 'sets.banner', 'sets.target', 'sets.push',
                     'sets.stamp-1945', 'sets.old-young-weak', 'sets.street-war', 'sets.berlin-map', 'sets.street-assault',
                     'sets.archive-2', 'sets.reichstag-model', 'sets.photo-cards', 'sets.fast-cuts', 'sets.statue-bridge',
                     'sets.diary', 'sets.archive-3', 'sets.bars-seelow', 'sets.tank', 'sets.paper-reichstag',
                     'sets.insignia', 'sets.bombers', 'sets.bomber-close', 'sets.street-plan', 'sets.archive-dark',
                     'sets.enter-berlin', 'sets.archive-4', 'sets.bars-through', 'sets.archive-5', 'sets.interior',
                     'sets.hitler-dead', 'sets.arrow-down', 'sets.run-to', 'sets.archive-6', 'sets.victory'}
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
            'reusable_sets': components,
            'reusable_sets_note': ('Para usar un ejemplo en el plan, crea un shot con type: set, component: id, '
                                   'seconds y data de example_scene; no copies la escena entera como shot. '
                                   'Los valores iniciales pertenecen al demo histórico: sustituye textos, imágenes '
                                   'y ubicaciones por datos del video. Los tiempos de data son relativos al plano. '
                                   'Los montajes de archivo generan varios cortes: usa clips con t0 creciente desde 0. '
                                   'Termina el video con type: finale o con type: set y component: sets.victory.'),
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


async def _prepare_audio(root, plan, staging):
    duration = str(plan.duration)
    voice = root / 'work/frontline-narration.wav'
    if plan.narration and not voice.is_file():
        raise flow.StageError([{'campo': 'narration', 'problema': 'voice is unavailable; use narration=false or ask for a new job'}])
    if not plan.narration and not plan.sound.cues:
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
    if plan.sound.cues:
        from src.adapters.sound_effects.factory import build_service
        source = staging / 'mixed.wav'
        await build_service().mix(staging / 'base.wav', plan.sound, source)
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
            audio_config = await _prepare_audio(root, plan, staging)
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
        _write(staging / 'frontline-plan.json', plan.model_dump())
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

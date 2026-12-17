"""Adaptador Rough del modo asistente: el servidor compone y valida los datos."""
from __future__ import annotations

import asyncio
import importlib.util
import json
import math
import re
import subprocess
import sys
from pathlib import Path

from src.core.agente import flow, publication
from src.core.agente.designs import docs, rough_catalog
from src.core.agente.flow import StageError, clean, root_of
from src.core.explainer import narrative

NAME = 'rough'
PUBLISHES_BY_STAGE = True
BACKGROUND_MEDIA = True
_ID = re.compile(r'^[a-z][a-z0-9_]{1,29}$')


def characters():
    return []


def durations():
    return {'prueba_corta_min': [2, 2], 'normal_min': [5, 30]}


def plan_request(minutes):
    if minutes is None:
        return None, False, []
    if minutes == 2:
        return minutes, True, []
    if 5 <= minutes <= 30:
        return minutes, False, []
    return minutes, False, [{'campo': 'duracion_min', 'problema': 'use 2 for a short test or 5 to 30 minutes'}]


async def create(producer, *, category, design, topic, description, minutes, short, character,
                 creation_key=None, request_digest=None, external_editorial=False):
    execution = ({"external_editorial": True} if external_editorial else
                 {"agent": "claude", "not_before": flow.FAR_FUTURE})
    rec = await producer.submit(category_path=category, design=design, topic=topic, description=description,
                                minutes=minutes, short_test=short, character_id=None, auto_record=False,
                                **execution, **flow.creation_options(creation_key, request_digest))
    return await initialize(producer, rec)


async def initialize(producer, rec, *, resume=False):
    rec = await flow.open_record(producer, rec)
    root = root_of(producer, rec)
    design = rec["design"]
    args = ['new', design, rec['video_id'], '--title', rec['topic'], '--folder', producer._root(rec).name]
    if resume and root.exists():
        args += ['--force']
    if rec.get('target_minutes'):
        args += ['--minutes', f"{rec['target_minutes']:g}"]
    code, output = await producer._kit(args)
    if code:
        await producer._update(rec['production_id'], state='failed', error='Could not create the video')
        raise RuntimeError('Could not create the video')
    producer._prepare_video(rec, root)
    config_path = root / 'assets/config.json'
    config = json.loads(config_path.read_text(encoding='utf-8'))
    if design == 'rough' or rough_catalog.storyboard_profile(design) is not None:
        config['configs'][0]['assistant_shared_domain_components'] = True
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return rec


def research_limits():
    return {'markdown_min_chars': 600, 'markdown_max_chars': 20000, 'fuentes_min': 3, 'fuentes_max': 25}


def validate_research(rec, markdown, sources):
    """Exige hechos enumerados con fuentes entregadas, como la guía del productor."""
    minimum = max(8, int(float(rec.get('target_minutes') or 10) * 2))
    urls = [s['url'] for s in sources]
    facts = set()
    for line in markdown.splitlines():
        match = re.match(r'^\|\s*(\d+)\s*\|', line)
        if match and any(url in line for url in urls):
            facts.add(int(match.group(1)))
    if len(facts) < minimum:
        return [{'campo': 'markdown', 'problema': f'include at least {minimum} distinct facts numbered in a table, each with a link to a submitted source'}]
    return []


def media_limits():
    return {'imagenes_min': 4, 'imagenes_max': 48, 'imagenes_por_llamada': 12, 'clips_max': 24, 'clips_por_llamada': 12}


def _targets(rec):
    from src.core.explainer.producer import KIT_DIR
    path = KIT_DIR / 'tools/lengths.py'
    spec = importlib.util.spec_from_file_location('agente_rough_lengths', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    design = rec.get('design', 'rough')
    script = {'target_minutes': rec['target_minutes'], 'design': design}
    if rec.get('short_test'):
        script['format'] = 'short_preparation'
    return module.of_script(script, design)


def media_complete(rec, images, clips):
    targets = _targets(rec)
    photo_min = max(media_limits()['imagenes_min'], targets['photos'][0])
    clip_min = 2 if float(rec.get('target_minutes') or 10) >= 8 else 0
    return images >= photo_min and clips >= clip_min


def brief(rec, stage, root=None):
    base = f"Video about «{rec['topic']}». Instructions: {rec.get('description') or 'none'}. Produce the editorial content in Latin American Spanish."
    if stage == 'investigacion':
        return {'etapa': stage, 'instrucciones': base + ' Research using verifiable sources, date each fact, and distinguish unconfirmed information. Submit sources with a title and link. Include a numbered facts table: each row must start with its number and contain a link from the submitted sources.', 'limites': {**research_limits(), 'hechos_min': max(8, int(float(rec.get('target_minutes') or 10) * 2))}}
    if stage == 'guion':
        story = narrative.get_service().get(rec['narrative_id']) if rec.get('narrative_id') else None
        from src.core.explainer.narrative.prompts import script_level_rules
        acts = [{'id': a.id, 'funcion': a.function, 'intensidad': a.intensity,
                 'reglas': [rule for rule in a.rules if not docs.INTERNAL.search(rule)],
                 'tonos': story.voice.allowed_tones.get(a.id, [])} for a in story.spoken_acts] if story else []
        question = None
        if story and story.question:
            question = {'acto': story.question.act, 'max_palabras': story.question.screen_max_words,
                        'tono': story.question.tone, 'campo': 'on_screen_question',
                        'regla': 'una pregunta que termine en ?; debe ir en el último acto hablado'}
        level_rules = [rule for rule in script_level_rules(story, rec.get('title_level'))
                       if not docs.INTERNAL.search(rule)] if story else []
        limits = {'palabras': _targets(rec)['words'], 'segmentos': _targets(rec)['segments'], 'actos': acts,
                  'intensidad': 'número de 0 a 1: máxima ≥ 0.9, alta ≥ 0.7, media ≥ 0.4',
                  'pregunta_en_pantalla': question, 'reglas_del_guion': level_rules}
        if story:
            limits['actos_obligatorios'] = story.checks.required_acts
            limits['orden_de_actos'] = story.checks.order
            limits['intensidad_apertura'] = story.checks.opening_intensity
        return {'etapa': stage, 'instrucciones': base + ' Write the segments as spoken text, without stage directions, and provide sources for factual claims. Use the specified acts, tones, and intensities. Publication is submitted in a later stage.', 'limites': limits}
    if stage == 'medios':
        return {'etapa': stage, 'instrucciones': base + ' Find relevant images and clips with licenses that permit publication. Provide each identifier, direct URL, description of what it shows, author, and license. Clips must come from Pexels or Pixabay, last at least 8 seconds, and are prepared up to 20 seconds. For videos of eight minutes or longer, use at least two clips that each appear for twelve seconds.', 'limites': {**media_limits(), 'imagenes_min': max(media_limits()['imagenes_min'], _targets(rec)['photos'][0]), 'clips_min': 2 if float(rec.get('target_minutes') or 10) >= 8 else 0}}
    if stage == 'publicacion':
        return brief_publication(rec, root)
    return {'etapa': stage, 'instrucciones': base + ' Compose shots using catalog components. Use seconds or exact phrases from the script as anchors; identify images and clips by their identifiers. State what each medium shows and review its relevance. In long videos use at least four different specific components; for each one provide an anchor and explain its concrete relationship to the topic in the relation field (relacion in v1). If there is a final question, include common.question with the exact specified text and the until field (hasta in v1) anchored to the start of the closing. The closing is added automatically.', 'limites': {'piezas': rough_catalog.public_catalog(), 'formato': {'planos': [{'tipo': 'rough.introv1', 'segundo': 0, 'duracion': 5, 'parametros': {'text': 'TÍTULO DE EJEMPLO'}}, {'tipo': 'rough.codeReview', 'ancla': 'frase exacta del guion', 'relacion': 'La escena representa el proceso explicado en esta frase.', 'parametros': {'header': 'Ejemplo'}}]}, 'reglas': {'duracion_o_hasta': 'elige solo uno', 'segundo_o_ancla': 'elige exactamente uno', 'relacion_min_caracteres': 24}}}


def scene_context(root, rec):
    from src.core.agente.designs import noticiero
    script = _load(root, 'assets/script.json', {}).get('segments', [])
    lyrics = _load(root, 'assets/lyrics.json', {})
    lyric_segments = lyrics.get('segments', []) if isinstance(lyrics, dict) else []
    spoken = [word for segment in lyric_segments if not segment.get('outro') for word in segment.get('words', [])]
    outro = [word for segment in lyric_segments if segment.get('outro') for word in segment.get('words', [])]
    segments, cursor = [], 0
    for row in script:
        count = len(row.get('text', '').split())
        words = spoken[cursor:cursor + count]
        cursor += count
        segment = {'segmento': row['id'], 'texto_guion': row.get('text', ''),
                   'transcripcion': ' '.join(str(w.get('word', '')).strip() for w in words)}
        if words:
            segment.update(inicio_s=round(float(words[0].get('start', 0)), 1),
                           fin_s=round(float(words[-1].get('end', words[-1].get('start', 0))), 1))
        segments.append(segment)
    question = next((row.get('on_screen_question') for row in script if row.get('on_screen_question')), None)
    anchor = ' '.join(str(word.get('word', '')).strip() for word in outro[:5]) if outro else None
    return {'segmentos': segments, 'duracion_s': noticiero._voice_end(root), 'pregunta_final': question,
            'ancla_inicio_cierre': anchor,
            'imagenes_disponibles': sorted(p.stem for p in (root / 'assets/media').glob('*.jpg')),
            'clips_disponibles': sorted(p.stem for p in (root / 'assets/media').glob('*.mp4'))}


async def deliver_script(producer, rec, segments, publication):
    from src.core.explainer.producer import _validate_script
    root = root_of(producer, rec)
    file = root / 'assets/script.json'
    old = file.read_bytes()
    script = json.loads(old)
    if not isinstance(segments, list) or not 3 <= len(segments) <= 150:
        raise StageError([{'campo': 'segmentos', 'problema': 'submit between 3 and 150 segments'}])
    rows, seen = [], set()
    for i, seg in enumerate(segments):
        if not isinstance(seg, dict):
            raise StageError([{'campo': f'segmentos[{i}]', 'problema': 'invalid segment'}])
        sid = seg.get('id', '')
        if not _ID.fullmatch(sid) or sid in seen:
            raise StageError([{'campo': f'segmentos[{i}].id', 'problema': 'invalid or duplicate ID'}])
        seen.add(sid)
        row = {'id': sid, 'text': clean(seg.get('text', ''), f'segmentos[{i}].text', max_len=2500)}
        for field in ('act', 'tone', 'on_screen_question'):
            if seg.get(field) is not None:
                row[field] = clean(seg[field], f'segmentos[{i}].{field}', max_len=120)
        intensity = seg.get('intensity')
        if intensity is not None:
            if isinstance(intensity, bool) or not isinstance(intensity, (float, int)) or not math.isfinite(intensity) or not 0 <= intensity <= 1:
                raise StageError([{'campo': f'segmentos[{i}].intensity', 'problema': 'must be a number between 0 and 1'}])
            row['intensity'] = intensity
        rows.append(row)
    targets = _targets(rec)
    if len(rows) > targets['segments'][1] or sum(len(row['text'].split()) for row in rows) > targets['words'][1]:
        raise StageError([{'campo': 'guion', 'problema': 'exceeds the maximum segments or words for the selected duration'}])
    if rec.get("rough_direction"):
        flow.adapter(rec).check_dialogue(rows)
        script["rough_direction"] = rec["rough_direction"]
    script['segments'] = rows
    try:
        file.write_text(json.dumps(script, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        errors = _validate_script(root, rec.get('narrative_id'), rec.get('target_minutes'))
        if errors:
            raise StageError([{'campo': 'guion', 'problema': str(e)[:250] if not docs.INTERNAL.search(str(e)) else 'the script does not satisfy the design contract'} for e in errors])
    except Exception:
        file.write_bytes(old)
        raise
    return await flow.start_audio(producer, rec)


async def audio(producer, production_id):
    from src.core.explainer.producer import _script_hash, _write_phase
    rec = producer.get(production_id)
    root = root_of(producer, rec)
    log = Path(rec['log_path'])
    log.parent.mkdir(parents=True, exist_ok=True)
    digest = _script_hash(root)
    await producer._host_step(rec, root, log, 'voice')
    if not (root / 'assets/song.mp3').is_file() or _script_hash(root) != digest:
        raise ValueError('la voz no corresponde al guion')
    qc = _load(root, 'work/narration.qc.json', {})
    error = qc.get('wer_aprox')
    if isinstance(error, bool) or not isinstance(error, (float, int)) or not math.isfinite(error):
        raise ValueError('no se pudo comprobar la calidad de la voz')
    if error > 0.25:
        await producer._update(production_id, agente_stage='guion', agente_wait='input', agente_audio='none',
                               phase='guion', agente_msg='The voice does not match the script closely enough; correct the phrases and resubmit it.')
        return
    _write_phase(root, 'voice_ready', digest)
    await producer._host_step(rec, root, log, 'transcribe')
    if not (root / 'assets/lyrics.json').is_file() or _script_hash(root) != digest:
        raise ValueError('la transcripción no corresponde al guion')
    _write_phase(root, 'storyboard', digest)
    await producer._update(production_id, agente_audio='ready', phase='medios')


def _load(root, name, fallback):
    try:
        return json.loads((root / name).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return fallback


def _publication_strategies(rec, root):
    from src.core.explainer.catalog import get_video
    from src.core.explainer.publishing.strategies import strategies_for_review
    video = get_video(rec['video_id'])
    if video is None or Path(video.path).resolve() != root.resolve():
        raise StageError([{'campo': 'publicacion', 'problema': 'could not retrieve the video rules'}])
    return strategies_for_review(video)


def _publication_example():
    return publication.publication_example()


def brief_publication(rec, root, *, strategies=None):
    if root is None:
        raise StageError([{'campo': 'job', 'problema': 'the video is missing'}], 'ERR_WRONG_STAGE')
    from src.core.agente.designs import noticiero
    starts = noticiero._segment_start_times(root)
    rows = _load(root, 'assets/script.json', {}).get('segments', [])
    segments = [{'segmento': f's{i:02d}', 'inicio_s': round(starts.get(f's{i:02d}', 0), 1), 'texto': row.get('text', '')[:140]}
                for i, row in enumerate(rows, 1)]
    context = publication.publication_context(
        root, design_id=rec.get('design', NAME), category=rec['category_path'].split('/')[0],
        example_payload=_publication_example(), segments=segments,
        strategies=strategies or _publication_strategies(rec, root))
    question = next((row.get('on_screen_question') for row in rows if row.get('on_screen_question')), None)
    story = narrative.get_service().get(rec['narrative_id']) if rec.get('narrative_id') else None
    repeats = bool(story and story.checks.pinned_repeats_question and question)
    context['pregunta_final'] = question
    context['comentario_repite_pregunta'] = repeats
    return {'etapa': 'publicacion', 'instrucciones': 'Prepare titles, thumbnails, description, tags and a pinned comment according to the rules. The server adds credits and chapter times. The example shows only the structure: adjust counts, strategies and tags to the current rules. If pinned_comment_repeats_question (comentario_repite_pregunta in v1) is set, the first question in the pinned comment must exactly match final_question (pregunta_final in v1). For legacy covers, use an image already present and reviewed in the scenes. For reusable recipes, follow thumbnail_library and use approved episode images.', 'limites': context}


async def deliver_publication(producer, rec, body, *, strategies=None):
    from src.core.agente.designs import noticiero
    root = root_of(producer, rec)
    manifest = _load(root, 'manifest.json', {})
    return await publication.deliver(
        producer, rec, root, body, category=rec['category_path'].split('/')[0],
        design_id=rec.get('design', NAME), segment_starts=noticiero._segment_start_times(root),
        duration=float(manifest.get('duration_seconds') or 0) or None,
        research=_load(root, 'research.json', {}).get('sources', []),
        licenses=_load(root, 'licencias.json', {}).get('medios', []),
        strategies=strategies or _publication_strategies(rec, root))


def assemble(root: Path, rec: dict, plan: dict, *, family='rough') -> dict:
    if not isinstance(plan, dict) or set(plan) != {'planos'} or not isinstance(plan['planos'], list):
        raise StageError([{'campo': 'escenas', 'problema': 'submit a list of shots'}])
    if not 1 <= len(plan['planos']) <= 1000:
        raise StageError([{'campo': 'planos', 'problema': 'invalid count'}])
    beats = []
    allowed = {'tipo', 'segundo', 'ancla', 'duracion', 'hasta', 'capa', 'parametros', 'muestra', 'busqueda', 'revision_medio', 'relacion'}
    for i, item in enumerate(plan['planos']):
        field = f'planos[{i}]'
        if not isinstance(item, dict) or set(item) - allowed:
            raise StageError([{'campo': field, 'problema': 'shot or field not allowed'}])
        name = item.get('tipo')
        if not isinstance(name, str):
            raise StageError([{'campo': field + '.tipo', 'problema': 'component is required'}])
        beat = {'use': name, 'params': rough_catalog.validate_params(root, name, item.get('parametros', {}), field + '.parametros', design=family)}
        if ('segundo' in item) == ('ancla' in item):
            raise StageError([{'campo': field, 'problema': 'provide exactly one second or anchor'}])
        if 'segundo' in item:
            value = item['segundo']
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise StageError([{'campo': field + '.segundo', 'problema': 'invalid second'}])
            beat['t'] = value
        else:
            anchor = clean(item['ancla'], field + '.ancla', max_len=200)
            if not anchor:
                raise StageError([{'campo': field + '.ancla', 'problema': 'anchor is required'}])
            beat['at'] = anchor
        if 'duracion' in item:
            duration = item['duracion']
            if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or not 0 < duration <= 120:
                raise StageError([{'campo': field + '.duracion', 'problema': 'invalid duration'}])
            beat['dur'] = duration
        if 'hasta' in item:
            if 'duracion' in item:
                raise StageError([{'campo': field, 'problema': 'use duration or until, not both (duracion or hasta in v1)'}])
            beat['until'] = clean(item['hasta'], field + '.hasta', max_len=200)
        if 'capa' in item:
            if item['capa'] not in {'main', 'overlay', 'bg'}:
                raise StageError([{'campo': field + '.capa', 'problema': 'invalid layer'}])
            beat['layer'] = item['capa']
        for source, target in [('muestra', 'shows'), ('busqueda', 'query'), ('revision_medio', 'media_review'), ('relacion', 'domain_reason')]:
            if source in item:
                beat[target] = clean(item[source], field + '.' + source, max_len=500)
        beats.append(beat)
    if rec.get("rough_direction"):
        choices = [b for b in beats if b["use"] == "rough.decision"]
        questions = [b for b in beats if b["use"] == "common.question"]
        if (len(choices) != 1 or len(questions) != 1 or beats[-2:] != [choices[0], questions[0]]
                or not choices[0].get("at") or not questions[0].get("at")
                or not choices[0].get("until") or choices[0]["until"] != questions[0].get("until")):
            raise StageError([{"campo": "cierre", "problema": "End with rough.decision anchored to the bridge, then common.question anchored to the spoken question. Both until the outro."}])
        choices[0]["layer"] = "main"
        questions[0]["layer"] = "overlay"
        questions[0]["params"]["y"] = 0.24
    openings = {
        'rough': {'rough.introv1', 'rough.introv2', 'common.tabloid'},
        'atlas': {'atlas.introv1', 'atlas.introv2', 'atlas.title', 'common.tabloid'},
        'imperio': {'imperio.introv1', 'imperio.introv2', 'common.tabloid'},
    }
    if rough_catalog.storyboard_profile(family) is not None:
        openings[family] = {f'{family}.title', f'{family}.intro', f'{family}.introv1',
                            f'{family}.introv2', 'common.tabloid'}
    if family not in openings or beats[0].get('t') != 0 or beats[0]['use'] not in openings[family]:
        raise StageError([{'campo': 'planos[0]', 'problema': 'the opening starts at zero with an introduction component'}])
    return {'version': 1, 'family': family, 'title': rec['topic'], 'defaults': {'offset': -0.12}, 'beats': beats}


async def deliver_scene(producer, rec, scene_in, *, family="rough"):
    from src.core.explainer.producer import KIT_DIR, _script_hash, _write_phase
    from src.core.agente.designs import docs
    if rec.get('agente_audio') != 'ready':
        raise StageError([{'campo': 'job', 'problema': 'voice preparation is still running'}], 'ERR_WRONG_STAGE')
    root = root_of(producer, rec)
    storyboard = root / 'assets/storyboard.json'
    manifest = root / 'manifest.json'
    backup = {p: p.read_bytes() if p.exists() else None for p in (storyboard, manifest)}
    try:
        result = assemble(root, rec, scene_in, family=family)
        storyboard.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        check = await asyncio.to_thread(subprocess.run,
                                        [sys.executable, str(KIT_DIR / 'tools/check_storyboard.py'), str(root)],
                                        capture_output=True, text=True, timeout=180, check=False)
        if check.returncode:
            messages = [line.split('✗', 1)[1].strip() for line in check.stdout.splitlines() if '✗' in line]
            fields = [{'campo': 'escenas', 'problema': (m[:250] if not docs.INTERNAL.search(m) else 'a shot does not satisfy the design rules')}
                      for m in messages[:30]]
            raise StageError(fields or [{'campo': 'escenas', 'problema': 'could not validate the composition'}])
        lyrics = _load(root, 'assets/lyrics.json', {})
        duration = float(lyrics.get('metadata', {}).get('duration') or 0)
        if not math.isfinite(duration) or duration <= 0:
            raise StageError([{'campo': 'escenas', 'problema': 'duration is not available'}])
    except Exception:
        for path, data in backup.items():
            if data is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(data)
        raise
    _write_phase(root, 'scene_ready', _script_hash(root))
    started = await flow.start_post(producer, rec, root, duration=duration)
    return {**started, 'planos': len(result['beats']), 'duracion_s': round(duration, 1)}


def progress(root):
    return [{'n': i + 1, 'segundo': row.get('t'), 'titular': (row.get('params') or {}).get('text', '')}
            for i, row in enumerate(_load(root, 'assets/storyboard.json', {}).get('beats', []))]


async def _inspect_opening(root, sampled_times, formats, *, prepare=None):
    # Check the updated opening in every format declared by the design.
    from src.core.agente import review as video_review
    if not formats or any(fmt not in {'16x9', '9x16'} for fmt in formats):
        raise StageError([{'campo': 'miniatura', 'problema': 'unsupported review format'}])
    poster_frames = None
    for orientation in formats:
        try:
            options = {'strict': True}
            if orientation != '16x9':
                options['orientation'] = orientation
            if prepare is not None:
                options['prepare'] = prepare
            frames, occluded = await video_review.inspect_video(root, sampled_times, **options)
        except video_review.ReviewError as exc:
            raise StageError([{'campo': 'miniatura', 'problema': 'the player encountered an error in the opening'}]) from exc
        if occluded or set(frames) != set(sampled_times) or any(video_review.is_empty_frame(data) for data in frames.values()):
            raise StageError([{'campo': 'miniatura', 'problema': f'the opening did not pass visual review in {orientation}'}])
        if orientation == '16x9' or poster_frames is None:
            poster_frames = frames
    return poster_frames


async def prepare_publication(producer, rec, root):
    """Sincroniza la portada elegida con el primer plano y vuelve a revisar la escena."""
    from src.core.agente import review as video_review
    from src.core.explainer.producer import KIT_DIR, _read_phase, _script_hash, _write_phase
    from src.core.explainer.publishing.opening import apply_opening
    from src.core.explainer.publishing.store import load_package

    package = load_package(root)
    if package is None:
        raise StageError([{'campo': 'publicacion', 'problema': 'the validated package is missing'}])
    old_digest = _script_hash(root)
    if _read_phase(root).get('script_sha256') != old_digest:
        raise StageError([{'campo': 'guion', 'problema': 'the voice does not match the current script'}])
    render_dir = root / 'render'
    if any(render_dir.glob('*.mp4')) or any((render_dir / 'preview').glob('*.mp4')):
        raise StageError([{'campo': 'publicacion', 'problema': 'this video already has a recording; review the opening in the application'}])
    script, storyboard, manifest = (root / 'assets/script.json', root / 'assets/storyboard.json', root / 'manifest.json')
    backup = {p: p.read_bytes() for p in (script, storyboard, manifest)}
    prior = json.loads(backup[storyboard])
    thumb = package.thumbnail
    chosen_photo = (thumb.with_image.image if thumb.chosen == 'with_image' else
                    thumb.tabloid.image if thumb.chosen == 'tabloid' and thumb.tabloid else None)
    review = None
    if chosen_photo:
        for beat in prior.get('beats', []):
            if f'assets/media/{chosen_photo}' in (beat.get('params') or {}).values():
                if all(isinstance(beat.get(k), str) and len(beat[k].strip()) >= n
                       for k, n in [('shows', 5), ('query', 5), ('media_review', 12)]):
                    review = {k: beat[k] for k in ('shows', 'query', 'media_review')}
                    break
        if review is None:
            raise StageError([{'campo': 'miniatura', 'problema': 'choose an image already used and reviewed in the scenes'}])
    try:
        apply_opening(root, package)
        updated = json.loads(storyboard.read_text(encoding='utf-8'))
        opening = updated['beats'][0]
        if chosen_photo:
            opening['params']['src'] = f'assets/media/{chosen_photo}'
            opening.update(review)
        else:
            for key in ('shows', 'query', 'media_review'):
                opening.pop(key, None)
        storyboard.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        after_script = json.loads(script.read_text(encoding='utf-8'))
        before_script = json.loads(backup[script])
        # La apertura actualiza únicamente título, antetítulo y subtítulo; el audio sigue siendo el mismo.
        if any(after_script.get(k) != before_script.get(k) for k in set(after_script) | set(before_script)
               if k not in {'title', 'kicker', 'subtitle'}):
            raise ValueError('el guion hablado cambió')
        check = await asyncio.to_thread(subprocess.run,
                                        [sys.executable, str(KIT_DIR / 'tools/check_storyboard.py'), str(root)],
                                        capture_output=True, text=True, timeout=180, check=False)
        if check.returncode:
            raise StageError([{'campo': 'miniatura', 'problema': 'the opening does not meet scene quality requirements; adjust the thumbnail'}])
        duration = float(json.loads(manifest.read_text()).get('duration_seconds') or 0)
        sampled_times = video_review.sample_times(duration)
        module = flow.adapter(rec) if rec.get('design') else None
        formats = getattr(module, 'REVIEW_FORMATS', ('16x9',))
        prepare = getattr(module, 'prepare_review', None) if module else None
        captured_frames = await _inspect_opening(root, sampled_times, formats, prepare=prepare)
        video_review.write_poster(root, captured_frames[video_review.POSTER_TIME])
        _write_phase(root, 'scene_ready', _script_hash(root))
    except Exception:
        for path, data in backup.items():
            path.write_bytes(data)
        raise


brief_publicacion = brief_publication

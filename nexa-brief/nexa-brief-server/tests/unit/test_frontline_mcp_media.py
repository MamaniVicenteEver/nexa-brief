"""Formato tráiler, clips de archivo, recortes con alfa y cortes a ritmo en el flujo MCP de Frontline."""
from __future__ import annotations

import asyncio
import base64
import builtins
import io
import json
from unittest.mock import patch

import pytest
from PIL import Image
from pydantic import ValidationError

from src.core.agente import flow
from src.core.agente.designs import frontline_media
from src.core.agente.designs.frontline_scene import ScenePlan, story


def _archive(seconds, image='arc-photo', **extra):
    return {'type': 'archive', 'seconds': seconds, 'image': image, **extra}


def _trailer(**extra):
    shots = [_archive(0.5, 'vid-march', start=1.5, place={'year': '1937', 'name': 'China'})] + [
        _archive(4.5) for _ in range(9)]
    return {'format': 'trailer', 'narration': False, 'shots': shots,
            'music': {'asset_id': 'track_01', 'start': 2}, **extra}


def test_trailer_accepts_short_cuts_clips_and_free_ending():
    plan = ScenePlan.model_validate(_trailer())
    assert plan.duration == 41
    assert plan.shots[0].start == 1.5 and plan.shots[0].place.name == 'China'


def test_trailer_requires_music_and_its_length():
    with pytest.raises(ValidationError, match='needs music'):
        ScenePlan.model_validate(_trailer(music=None))
    body = _trailer()
    body['shots'] = body['shots'][:8]
    body['shots'][1]['seconds'] = 1
    with pytest.raises(ValidationError, match='30–150'):
        ScenePlan.model_validate(body)


def test_documentary_keeps_two_second_shots_and_closing_rule():
    shots = [_archive(0.5)] + [_archive(20) for _ in range(6)] + [
        {'type': 'finale', 'seconds': 8, 'title': 'END', 'image': 'arc-photo'}]
    with pytest.raises(ValidationError, match='at least 2'):
        ScenePlan.model_validate({'shots': shots})
    shots[0]['seconds'] = 2
    shots[-1] = _archive(8)
    with pytest.raises(ValidationError, match='finish with finale'):
        ScenePlan.model_validate({'shots': shots})


def test_start_is_only_for_clips():
    body = _trailer()
    body['shots'][1]['start'] = 1
    with pytest.raises(ValidationError, match='only to vid- clips'):
        ScenePlan.model_validate(body)


def test_any_registered_set_id_passes_the_schema():
    body = _trailer()
    body['shots'][2] = {'type': 'set', 'component': 'sets.pacific-new-scene', 'seconds': 4.5}
    assert ScenePlan.model_validate(body).shots[2].component == 'sets.pacific-new-scene'


def test_story_passes_clip_in_point_and_place_stamp():
    plan = ScenePlan.model_validate(_trailer())
    spec = story(plan, video_id='v', title='T', locale='en-US', audio=None, film={}, country_ids={})
    clip = spec['scenes'][0]['data']['clips'][0]
    assert clip['image'] == 'vid-march' and clip['videoStart'] == 1.5
    stamp = clip['layers'][-1]
    assert [line['text'] for line in stamp['lines']] == ['1937', 'CHINA']
    assert stamp['pivot'] == 'bottom-left' and spec['format'] == 'trailer'


def test_cuts_move_to_the_nearest_hit_without_changing_length():
    seconds, moved = frontline_media.snap_boundaries([2, 2, 2], [1.0, 3.1, 4.95, 9.0], offset=1.0,
                                                     minimum=[0.25, 0.25, 0.25])
    assert moved == 2
    assert seconds == [2.1, 1.85, 2.05]
    assert sum(seconds) == pytest.approx(6)


def test_snapping_respects_minimum_shot_length():
    seconds, moved = frontline_media.snap_boundaries([0.3, 2], [0.2], offset=0, minimum=[0.25, 0.25])
    assert moved == 0 and seconds == [0.3, 2]


def test_onsets_follow_sudden_energy_rises():
    levels = ([-60.0] * 20 + [-10.0] * 5) * 4
    hits = frontline_media.onsets_from_levels(levels, 0.02)
    assert len(hits) == 4
    assert hits[0] == pytest.approx(0.4, abs=0.03)


def _png(mode='RGBA', alpha=True, size=(640, 800)):
    image = Image.new(mode, size, (200, 30, 30, 255) if mode == 'RGBA' else (200, 30, 30))
    if alpha:
        for x in range(size[0] // 3):
            for y in range(size[1]):
                image.putpixel((x, y), (0, 0, 0, 0))
    out = io.BytesIO()
    image.save(out, 'PNG')
    return out.getvalue()


def test_cutout_keeps_transparency_and_replaces_older_jpg(tmp_path):
    media = tmp_path / 'assets/media'
    media.mkdir(parents=True)
    (media / 'cut-figure.jpg').write_bytes(b'old')
    path = asyncio.run(_save(_png(), media, 'cut-figure'))
    assert path.name == 'cut-figure.png' and not (media / 'cut-figure.jpg').exists()
    assert Image.open(path).mode == 'RGBA'
    index = frontline_media.media_index(tmp_path)
    assert index['cutouts'] == [{'id': 'cut-figure', 'size': [640, 800]}]
    assert frontline_media.image_ids(media) == {'cut-figure'}


def test_opaque_cutout_without_background_removal_is_rejected(tmp_path, monkeypatch):
    real_import = builtins.__import__

    def no_rembg(name, *args, **kwargs):
        if name == 'rembg':
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', no_rembg)
    with pytest.raises(frontline_media.MediaError, match='transparent background'):
        asyncio.run(_save(_png('RGB', alpha=False), tmp_path, 'cut-figure'))


def test_photo_is_saved_as_jpeg(tmp_path):
    path = asyncio.run(_save(_png('RGB', alpha=False), tmp_path / 'assets/media', 'arc-photo', mkdir=True))
    assert path.suffix == '.jpg' and Image.open(path).mode == 'RGB'


async def _save(data, media, mid, mkdir=False):
    if mkdir:
        media.mkdir(parents=True)

    class Slot:
        async def __aenter__(self):
            return None

        async def __aexit__(self, *exc):
            return False

    with patch.object(frontline_media.clip_media, 'preparation_slot', lambda: Slot()):
        return await frontline_media.save_image(data, media, mid)


def test_uploaded_images_are_decoded_with_a_size_cap():
    assert flow._decode_upload(base64.b64encode(b'abc').decode()) == b'abc'
    with pytest.raises(ValueError):
        flow._decode_upload('not base64!')
    with pytest.raises(ValueError):
        flow._decode_upload('A' * (flow.MAX_IMAGE_BYTES * 2))


def test_archive_hosts_are_allowed_only_on_public_addresses():
    with patch.object(frontline_media.socket, 'getaddrinfo', return_value=[(0, 0, 0, '', ('8.8.8.8', 443))]):
        assert frontline_media.permitted('https://upload.wikimedia.org/a.webm')
        assert frontline_media.permitted('https://ia800300.us.archive.org/1/items/x/x.mp4')
        assert not frontline_media.permitted('https://archive.org.evil.test/x.mp4')
        assert not frontline_media.permitted('http://upload.wikimedia.org/a.webm')
    with patch.object(frontline_media.socket, 'getaddrinfo', return_value=[(0, 0, 0, '', ('10.0.0.1', 443))]):
        assert not frontline_media.permitted('https://upload.wikimedia.org/a.webm')


def test_clip_window_is_checked_before_any_download(tmp_path):
    with pytest.raises(frontline_media.MediaError, match='window'):
        asyncio.run(frontline_media.prepare_clip({'url': 'https://upload.wikimedia.org/a.webm',
                                                  'desde_s': 10, 'hasta_s': 40}, tmp_path / 'vid-a.mp4',
                                                 cache=tmp_path / 'cache'))
    assert not (tmp_path / 'cache').exists()


def test_container_detection_accepts_webm_and_rejects_other_files(tmp_path):
    webm = tmp_path / 'a'
    webm.write_bytes(b'\x1a\x45\xdf\xa3' + b'\0' * 20)
    assert frontline_media._container(webm) == 'matroska'
    other = tmp_path / 'b'
    other.write_bytes(json.dumps({}).encode() * 4)
    with pytest.raises(frontline_media.MediaError):
        frontline_media._container(other)


def test_art_index_lists_every_medium_with_its_real_size(tmp_path):
    media = tmp_path / 'assets/media'
    media.mkdir(parents=True)
    Image.new('RGB', (900, 600)).save(media / 'arc-photo.jpg')
    Image.new('RGBA', (400, 800)).save(media / 'cut-figure.png')
    Image.new('RGB', (1920, 1080)).save(media / 'bg-concrete.webp')
    (media / 'vid-march.mp4').write_bytes(b'clip')
    (media / 'CREDITS.md').write_text('x')
    (tmp_path / 'work').mkdir()
    (tmp_path / 'work/media-index.json').write_text(json.dumps({'vid-march': {'kind': 'clip', 'size': [960, 720]}}))
    index = frontline_media.write_art_index(tmp_path)
    assert index == {
        'arc-photo': {'file': 'arc-photo.jpg', 'size': [900, 600]},
        'bg-concrete': {'file': 'bg-concrete.webp', 'size': [1920, 1080]},
        'cut-figure': {'file': 'cut-figure.png', 'size': [400, 800]},
        'vid-march': {'file': 'vid-march.mp4', 'size': [960, 720]},
    }
    assert json.loads((media / '_art.json').read_text()) == index
    assert frontline_media.image_ids(media) == {'arc-photo', 'cut-figure'}

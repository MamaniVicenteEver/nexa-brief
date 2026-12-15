"""Prepare NodeAtlas cover backgrounds with the actual engine of each episode."""

import argparse
import asyncio
from base64 import b64decode
import json
from pathlib import Path
from io import BytesIO
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode, urlsplit

from PIL import Image, ImageStat
from playwright.async_api import async_playwright

from src.config.settings import settings
from src.core.explainer.catalog import list_videos
from src.core.explainer.static_thumbnails import atlas_geo, design_overrides, engine_map_path
from src.presentation.api.routers.explainer import _video_preview_url

SIZE = (1280, 720)
BASE = 'http://127.0.0.1:8000'
FILES = '/api/v1/explainer/files/'
STATIC_MAPS = {'atlas': 'atlas.world', 'imperio': 'imperio.map'}
OVERLAYS = {'photo', 'image', 'video', 'text', 'title', 'subtitle', 'banner', 'newspaper',
            'footage', 'media', 'big', 'word', 'number', 'chapter', 'pole-photo'}


def map_output(video, impact=False):
    path = engine_map_path(video)
    return path.with_name('impact-v1.jpg') if impact else path


def target(video, moment, beat_index=None):
    if component := STATIC_MAPS.get(video.design):
        geo = atlas_geo(video.path)
        center, country = geo.get('center'), geo.get('country')
        if video.design == 'atlas':
            params = {'state': 'white', 'paintAt': 0, 'move': 0.35}
            if country:
                params.update(countries=[country], paint=[country], zoom=0.83)
            elif center:
                params.update(center=center, span=geo.get('span') or 18)
        else:
            params = {'country': country or '', 'compass': True}
            if country:
                params['from'] = params['to'] = country + '*1.35'
            elif center:
                params['from'] = params['to'] = [*center, geo.get('span') or 28, 0]
        if beat_index is not None:
            storyboard = json.loads((video.path / 'assets/storyboard.json').read_text())
            beat = storyboard['beats'][beat_index]
            component = beat['use']
            if component not in {'atlas.world', 'atlas.country', 'imperio.map', 'imperio.campaign'}:
                raise ValueError('La escena elegida no es un componente cartográfico')
            prefix = _video_preview_url(video).rsplit('/', 1)[0]

            def media(value):
                if isinstance(value, str) and value.startswith('assets/'):
                    return f'{prefix}/{value}'
                if isinstance(value, list):
                    return [media(item) for item in value]
                if isinstance(value, dict):
                    return {key: media(item) for key, item in value.items()}
                return value

            params = media(beat.get('params') or {})
            for key in ('text', 'kicker', 'subtitle'):
                params.pop(key, None)
        query = urlencode({'d': video.design, 'c': component, 'p': json.dumps(params),
                           'paused': '1', 'dur': '6', 'solo': '1'})
        return f'{FILES}_tools/explainer-kit/showcase/stage.html?{query}', moment if moment is not None else 2.2
    url = _video_preview_url(video)
    seconds = 5
    if video.design == 'atlas-cinematico':
        seconds = 18
    if video.design.startswith('sandbox-'):
        seconds = 12
    if moment is not None:
        seconds = moment
    return url + f'?controls=0&formato=escritorio&t={seconds}&paused=1', seconds


def map_scene(scene, design, impact=False):
    if not isinstance(scene, dict) or 'camera' not in scene:
        return scene
    scene.update(intro=False, outro=False, captions={'enabled': False}, hud=[])
    if design == 'atlas-en-movimiento':
        scene.update(end=7, duration=7, motionBlur=False)
        # The 2D engine preloads tiles for the whole scene before its first
        # frame. For a cover only the first camera move and map are needed.
        camera = scene.get('camera') or []
        def has_location(key):
            if not isinstance(key, dict):
                return False
            location = key.get('center') or key.get('c') or key.get('focus')
            return location is not None and location != [0, 0]

        first = next((key for key in camera if has_location(key)), None)
        if first:
            scene['camera'] = [{**first, 't': 0}]
        scene.pop('items', None)
    if design.startswith('sandbox-') and not impact:
        # Keep the news renderer and its look, and pin the cover to the
        # first story camera instead of warming the live program timeline.
        cameras = scene.get('camera') or []
        first = next((key for key in cameras if isinstance(key, dict) and key.get('focus')), None)
        if first:
            scene['camera'] = [{**first, 't': 0, 'dur': 0}]
        scene.update(end=5, duration=5, layers=[])
    if isinstance(scene.get('layers'), list):
        # Keep original indices for the episode's resolved geographic layers.
        scene['layers'] = [
            item if isinstance(item, dict) and item.get('type') not in OVERLAYS
            else {'type': 'cover-hidden'} for item in scene['layers']
        ]
    return scene


async def capture(browser, video, moment, impact=False, beat_index=None):
    native = video.design not in STATIC_MAPS
    width, height = (960, 540) if native else SIZE
    page = await browser.new_page(viewport={'width': width, 'height': height}, device_scale_factor=1)
    url, seconds = target(video, moment, beat_index)
    project_assets = url.split('/index.html', 1)[0] + '/assets/'

    async def local_only(route):
        endpoint = urlsplit(route.request.url)
        if endpoint.scheme != 'http' or endpoint.netloc != '127.0.0.1:8000' or not endpoint.path.startswith('/api/v1/'):
            await route.abort()
            return
        headers = {**route.request.headers, 'X-Nexa-Internal': settings.nexa_internal_token}
        if video.demo and endpoint.path == project_assets.removesuffix('assets/') + 'info.json':
            response = await route.fetch(headers=headers, max_redirects=0)
            if response.status == 404:
                await route.fulfill(json={})
            else:
                await route.fulfill(response=response)
            return
        if endpoint.path.startswith(project_assets) and endpoint.path.endswith('.json'):
            filename = endpoint.path.rsplit('/', 1)[-1]
            if 'scene' in filename:
                response = await route.fetch(headers=headers, max_redirects=0)
                if response.ok:
                    await route.fulfill(response=response, json=map_scene(await response.json(), video.design, impact))
                    return
            if filename == 'overlays.json':
                await route.fulfill(json={'items': []})
                return
        await route.continue_(headers=headers)

    try:
        await page.route('**/*', local_only)
        response = await page.goto(BASE + url, wait_until='commit', timeout=45_000)
        if not response or not response.ok:
            raise RuntimeError(f'HTTP {response.status if response else "sin respuesta"}')
        await page.wait_for_function(
            "Boolean(window.__promo && typeof window.__promo.seek === 'function')", timeout=75_000)
        if native:
            # Proto prepares and draws this frame once using the native
            # ?t= control. Read its stage after the canvas contains a map.
            await page.wait_for_function("""() => {
              const source = document.querySelector('#stage > canvas');
              if (!source?.width) return false;
              const probe = document.createElement('canvas');
              probe.width = 32;
              probe.height = 18;
              const ctx = probe.getContext('2d');
              ctx.drawImage(source, 0, 0, 32, 18);
              const data = ctx.getImageData(0, 0, 32, 18).data;
              let min = 255, max = 0;
              for (let i = 0; i < data.length; i += 4) {
                const v = (data[i] + data[i + 1] + data[i + 2]) / 3;
                min = Math.min(min, v);
                max = Math.max(max, v);
              }
              return max - min > 30;
            }""", timeout=55_000)
            data_url = await page.locator('#stage > canvas').evaluate("canvas => canvas.toDataURL('image/png')")
            raw = b64decode(data_url.split(',', 1)[1])
        else:
            await asyncio.wait_for(page.evaluate("time => window.__promo.seek(time)", seconds), timeout=28)
            data_url = await page.evaluate("""() => {
              const stage = document.querySelector('#stage');
              const canvas = document.createElement('canvas');
              canvas.width = innerWidth;
              canvas.height = innerHeight;
              const ctx = canvas.getContext('2d');
              ctx.fillStyle = getComputedStyle(stage).backgroundColor;
              ctx.fillRect(0, 0, canvas.width, canvas.height);
              const layers = [...stage.querySelectorAll('canvas')];
              layers.sort((a, b) => Number(a.style.zIndex) - Number(b.style.zIndex));
              for (const layer of layers) ctx.drawImage(layer, 0, 0, canvas.width, canvas.height);
              return canvas.toDataURL('image/png');
            }""")
            raw = b64decode(data_url.split(',', 1)[1])
        with Image.open(BytesIO(raw)) as image:
            frame = image.convert('RGB')
        if ImageStat.Stat(frame.resize((160, 90)).convert('L')).stddev[0] < 6:
            raise RuntimeError('El motor no produjo una imagen de mapa visible')
        out = map_output(video, impact)
        out.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=out.parent, suffix='.jpg', delete=False) as temp:
            pending = Path(temp.name)
        try:
            frame.resize(SIZE, Image.Resampling.LANCZOS).save(pending, 'JPEG', quality=92, optimize=True)
            pending.replace(out)
        finally:
            pending.unlink(missing_ok=True)
        return out
    finally:
        await page.close()


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--sample', action='store_true')
    group.add_argument('--remaining', action='store_true')
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--video', action='append', default=[])
    parser.add_argument('--at', type=float, help='Segundo del mapa para un video concreto')
    parser.add_argument('--impact', action='store_true', help='Guarda la escena de C aparte del fondo de A y B')
    parser.add_argument('--beat', type=int, help='Índice de escena cartográfica del storyboard para C')
    args = parser.parse_args()
    if args.at is not None and (len(args.video) != 1 or args.at < 0):
        parser.error('--at requiere un único --video y un tiempo positivo')
    if args.beat is not None and (args.beat < 0 or not args.impact or len(args.video) != 1):
        parser.error('--beat requiere --impact y un único --video')
    videos = []
    for video in list_videos():
        if 'node_atlas' not in video.category_paths:
            continue
        design = design_overrides(video.design)
        is_sample = design.get('sample_video') == video.video_id
        if (args.sample and not is_sample) or (args.remaining and is_sample):
            continue
        if args.video and video.video_id not in args.video:
            continue
        if not design.get('profile'):
            continue
        if args.impact and design["profile"].get("cover_style") == "tactical":
            continue
        if map_output(video, args.impact).is_file() and not args.force:
            continue
        capture_settings = {}
        if args.impact:
            capture_settings = (design.get("sample_impact", {}) if is_sample
                                else design.get("episode_impact", {}).get(video.video_id, {}))
        videos.append((video, capture_settings))
    failures = 0
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            executable_path=settings.playwright_chromium_executable_path or '/usr/bin/chromium',
            args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--enable-webgl'])
        for video, capture_settings in videos:
            try:
                moment = args.at if args.at is not None else capture_settings.get('time')
                beat = args.beat if args.beat is not None else capture_settings.get('beat')
                await capture(browser, video, moment, args.impact, beat)
                print(video.video_id, video.design, 'OK', flush=True)
            except Exception as exc:
                failures += 1
                print(video.video_id, video.design, type(exc).__name__, str(exc).partition('\n')[0] or 'tiempo de espera agotado', flush=True)
        await browser.close()
    return int(failures > 0)


if __name__ == '__main__':
    raise SystemExit(asyncio.run(main()))

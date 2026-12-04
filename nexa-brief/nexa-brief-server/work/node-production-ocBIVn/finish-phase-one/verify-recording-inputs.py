"""Run the real recorder's content server and player contract without recording."""

import asyncio
import importlib.util
from pathlib import Path
from urllib.parse import urlencode

from playwright.async_api import async_playwright

from src.config.content_paths import content_key
from src.config.settings import settings
from src.core.explainer.catalog import get_video
from src.core.explainer.native_playback import RECORDING_FORMATS


VIDEOS = (
    'vida-en-escena', 'vida-en-escena-heladeria', 'promo-silhouette',
    'promo-silhouette-campana', 'sovereign-reel', 'sovereign-usa',
)
VIEWPORTS = {'16x9': {'width': 640, 'height': 360}, '9x16': {'width': 360, 'height': 640}}


async def inspect(browser, url, viewport, intro, outro):
    query = urlencode({'headless': 1, 't': 0, 'intro': int(intro), 'outro': int(outro)})
    page = await browser.new_page(viewport=viewport)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    try:
        await page.goto(f'{url}?{query}', wait_until='domcontentloaded')
        await page.wait_for_function("(typeof window.__promo?.scenes === 'function' && window.__promo.scenes().length > 0) || document.documentElement.dataset.ready === 'error'",
                                     timeout=120000)
        if await page.evaluate("document.documentElement.dataset.ready === 'error'"):
            raise RuntimeError(await page.evaluate("document.querySelector('#status')?.textContent || 'Error de carga'"))
        result = await page.evaluate('''() => {
            const engine = window.__promo;
            const info = window.__promoInfo;
            return {last: engine.scenes().at(-1).t1, intro: engine.introDuration ?? 0, outro: engine.outroDuration ?? 0,
                    libraryOK: info?.engine !== 'stencil' || (Boolean(info.library) && !info.libraryFailed.length)};
        }''')
        assert result['last'] > 0 and result['libraryOK'], result
        assert (result['intro'] > 0) == intro and (result['outro'] > 0) == outro, result
        for time in (0, result['intro'] + 2, max(result['last'] - .2, 0)):
            await page.evaluate('(sec) => window.__promo.seek(sec)', time)
        if errors:
            raise RuntimeError(f'Errores de reproductor: {errors[:3]}')
        return result
    finally:
        await page.close()


async def main():
    file = settings.templates_dir / '_tools/nodemotion/promo/compiler/render_promo.py'
    spec = importlib.util.spec_from_file_location('installed_recorder_contract', file)
    recorder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(recorder)
    server = recorder.serve(recorder.HERE)
    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(executable_path=recorder.CHROMIUM)
            try:
                for ident in VIDEOS:
                    video = get_video(ident)
                    key = content_key(video.path / 'index.html')
                    folder, config, audio, edition = recorder.render_inputs(key)
                    assert folder == video.path and edition is None and config['recording_design'] == video.design
                    assert (audio is None) == (video.design == 'promo-silhouette')
                    address = f'http://127.0.0.1:{server.server_address[1]}/{key}'
                    for orientation in RECORDING_FORMATS[video.design]:
                        print(ident, orientation, 'comprobando', flush=True)
                        default = await inspect(browser, address, VIEWPORTS[orientation], False, False)
                        both = await inspect(browser, address, VIEWPORTS[orientation], True, True)
                        assert abs(both['last'] - default['last'] - both['intro'] - both['outro']) < .05
                        print(ident, orientation, default['last'], both['intro'], both['outro'],
                              audio.name if audio else 'silencio declarado', flush=True)
            finally:
                await browser.close()
    finally:
        server.shutdown()
        server.server_close()
        server.worker_thread.join(timeout=2)


if __name__ == '__main__':
    asyncio.run(main())

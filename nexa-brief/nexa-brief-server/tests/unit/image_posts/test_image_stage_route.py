from urllib.parse import urlsplit

import pytest
from playwright.async_api import async_playwright

from src.config.settings import settings
from src.core.image_posts import render


@pytest.mark.asyncio
@pytest.mark.parametrize("design", ["rough", "binary"])
@pytest.mark.parametrize("profile_version", [1, 3])
async def test_legacy_stage_redirects_to_image_kit_without_video_resources(
    design, profile_version, tmp_path, monkeypatch
):
    from image_export import shoot

    monkeypatch.setattr(settings, "storage_profile_dir", tmp_path if profile_version == 3 else None)
    monkeypatch.setattr(settings, "storage_layout_version", profile_version)
    server = shoot.serve(render.SERVER_ROOT / "src/templates")
    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(executable_path=shoot.CHROMIUM)
            try:
                page = await browser.new_page()
                paths = []
                page.on("request", lambda request: paths.append(urlsplit(request.url).path))
                await page.goto(
                    f"http://127.0.0.1:{server.server_port}/_tools/explainer-kit/"
                    f"showcase/image-stage.html?d={design}"
                )
                await page.wait_for_function("window.ImageStage && window.ImageStage.ready")
                assert "/_tools/image-kit/showcase/image-stage.html" in page.url
                assert not any(path.startswith("/_tools/explainer-kit/")
                               for path in paths[1:])
                if profile_version == 3:
                    denied = await page.request.get(
                        f"http://127.0.0.1:{server.server_port}/_tools/image-kit/tools/image_export.py"
                    )
                    assert denied.status == 404
            finally:
                await browser.close()
    finally:
        server.shutdown()
        server.server_close()

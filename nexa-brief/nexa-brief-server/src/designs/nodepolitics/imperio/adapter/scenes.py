"""Storyboards for the original Imperio components."""

from src.core.agente.designs import rough

from .config import DESIGN

scene_context = rough.scene_context
progress = rough.progress


def assemble(root, record, plan):
    return rough.assemble(root, record, plan, family=DESIGN)


async def deliver_scene(producer, record, scene):
    return await rough.deliver_scene(producer, record, scene, family=DESIGN)


async def prepare_review(page):
    await page.wait_for_function("() => !!window.__promo?.seek", timeout=180_000)
    await page.evaluate("""async () => {
        await document.fonts.ready;
        if (window.__tabloidFontReady) await window.__tabloidFontReady;
        await window.__promo.seek(Number(new URLSearchParams(location.search).get("t") || 0));
    }""")

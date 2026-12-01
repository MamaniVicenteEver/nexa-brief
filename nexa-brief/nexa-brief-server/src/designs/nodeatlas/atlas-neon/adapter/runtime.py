"""Prepare a stable Atlas Neón frame for inspection."""


async def prepare_review(page) -> None:
    """Wait for the chosen cover font and redraw the same requested instant."""
    await page.wait_for_function("() => !!window.__promo && !!window.__promo.seek", timeout=180_000)
    await page.evaluate("""async () => {
        if (window.__tabloidFontReady) await window.__tabloidFontReady;
        await window.__promo.seek(Number(new URLSearchParams(location.search).get("t") || 0));
    }""")

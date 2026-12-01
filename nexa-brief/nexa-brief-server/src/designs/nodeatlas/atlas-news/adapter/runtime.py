"""Runtime preparation for the existing Atlas player."""


async def prepare_review(page) -> None:
    """Wait for Atlas to draw the requested frame before inspecting it."""
    await page.wait_for_function(
        "() => window.__atlas && window.__atlas.stats().frames > 0",
        timeout=300_000,
    )

from playwright.async_api import async_playwright
from io import BytesIO
import asyncio


async def capture_screenshot(
    url: str,
    width: int = 1280,
    height: int = 720,
    format: str = "png",
    full_page: bool = False,
) -> bytes:
    """Capture a screenshot of the given URL."""
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": width, "height": height},
            device_scale_factor=1,
        )
        page = await context.new_page()
        try:
            await page.goto(url, wait_until="networkidle", timeout=30000)
        except Exception:
            await page.goto(url, wait_until="load", timeout=30000)

        if format == "pdf":
            content = await page.pdf(format="A4", print_background=True)
        else:
            screenshot_type = "jpeg" if format == "jpeg" else "png"
            content = await page.screenshot(
                type=screenshot_type,
                full_page=full_page,
                quality=90 if screenshot_type == "jpeg" else None,
            )

        await browser.close()
        return content

import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from app.screenshot import capture_screenshot


@pytest.mark.asyncio
async def test_capture_screenshot_png():
    """Test screenshot capture with mocked Playwright."""
    mock_page = AsyncMock()
    mock_page.screenshot.return_value = b"fake-png-data"
    mock_page.goto = AsyncMock()

    mock_context = AsyncMock()
    mock_context.new_page.return_value = mock_page

    mock_browser = AsyncMock()
    mock_browser.new_context.return_value = mock_context

    mock_chromium = AsyncMock()
    mock_chromium.launch.return_value = mock_browser

    mock_pw = AsyncMock()
    mock_pw.chromium = mock_chromium

    with patch("app.screenshot.async_playwright") as mock_apw:
        mock_apw.return_value.__aenter__.return_value = mock_pw
        result = await capture_screenshot("https://example.com")
        assert result == b"fake-png-data"


@pytest.mark.asyncio
async def test_capture_screenshot_pdf():
    """Test PDF capture."""
    mock_page = AsyncMock()
    mock_page.pdf.return_value = b"fake-pdf-data"
    mock_page.goto = AsyncMock()

    mock_context = AsyncMock()
    mock_context.new_page.return_value = mock_page

    mock_browser = AsyncMock()
    mock_browser.new_context.return_value = mock_context

    mock_chromium = AsyncMock()
    mock_chromium.launch.return_value = mock_browser

    mock_pw = AsyncMock()
    mock_pw.chromium = mock_chromium

    with patch("app.screenshot.async_playwright") as mock_apw:
        mock_apw.return_value.__aenter__.return_value = mock_pw
        result = await capture_screenshot("https://example.com", format="pdf")
        assert result == b"fake-pdf-data"

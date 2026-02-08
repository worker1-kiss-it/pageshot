# ⚡ PageShot

Screenshot & OG Image API — capture pixel-perfect screenshots, OG images, and PDFs of any webpage with a single API call.

## Quick Start

```bash
# Clone & setup
git clone https://github.com/worker1-kiss-it/pageshot.git
cd pageshot
cp .env.example .env
pip install -r requirements.txt
playwright install chromium

# Run
uvicorn app.main:app --reload
```

Visit http://localhost:8000, register, grab your API key, and:

```bash
curl "http://localhost:8000/api/screenshot?url=https://example.com" \
  -H "X-API-Key: ps_your_key" -o screenshot.png
```

## API

### `GET /api/screenshot`

| Param | Default | Description |
|-------|---------|-------------|
| `url` | required | URL to capture |
| `width` | 1280 | Viewport width (320-3840) |
| `height` | 720 | Viewport height (200-2160) |
| `format` | png | `png`, `jpeg`, or `pdf` |
| `full_page` | false | Capture full scrollable page |

**Headers:** `X-API-Key: ps_...`

## Plans

| Plan | Price | Screenshots/mo |
|------|-------|----------------|
| Free | $0 | 50 |
| Starter | $5/mo | 500 |
| Pro | $15/mo | 5,000 |

## Docker

```bash
docker-compose up -d
```

## Tests

```bash
pip install -r requirements.txt
pytest tests/ -v
```

## Stack

- **FastAPI** — API framework
- **Playwright** — Headless Chromium screenshots
- **SQLite** — Users, API keys, usage tracking
- **Stripe** — Subscription billing
- **Jinja2** — Server-rendered templates

## License

MIT

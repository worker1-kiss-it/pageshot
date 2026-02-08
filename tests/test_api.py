from unittest.mock import patch, AsyncMock


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_landing_page(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "PageShot" in resp.text


def test_login_page(client):
    resp = client.get("/login")
    assert resp.status_code == 200
    assert "Log in" in resp.text or "log in" in resp.text.lower()


def test_register_page(client):
    resp = client.get("/register")
    assert resp.status_code == 200
    assert "Create" in resp.text or "Sign" in resp.text


def test_screenshot_no_key(client):
    resp = client.get("/api/screenshot?url=https://example.com")
    assert resp.status_code == 401


def test_screenshot_invalid_key(client):
    resp = client.get("/api/screenshot?url=https://example.com", headers={"X-API-Key": "invalid"})
    assert resp.status_code == 401


@patch("app.main.capture_screenshot", new_callable=AsyncMock)
def test_screenshot_success(mock_capture, client, test_user, test_api_key):
    mock_capture.return_value = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
    resp = client.get(
        "/api/screenshot?url=https://example.com",
        headers={"X-API-Key": test_api_key.key},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    mock_capture.assert_called_once()


@patch("app.main.capture_screenshot", new_callable=AsyncMock)
def test_screenshot_jpeg(mock_capture, client, test_user, test_api_key):
    mock_capture.return_value = b"\xff\xd8\xff" + b"\x00" * 100
    resp = client.get(
        "/api/screenshot?url=https://example.com&format=jpeg",
        headers={"X-API-Key": test_api_key.key},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/jpeg"


@patch("app.main.capture_screenshot", new_callable=AsyncMock)
def test_screenshot_pdf(mock_capture, client, test_user, test_api_key):
    mock_capture.return_value = b"%PDF-1.4" + b"\x00" * 100
    resp = client.get(
        "/api/screenshot?url=https://example.com&format=pdf",
        headers={"X-API-Key": test_api_key.key},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"


def test_create_api_key(auth_client):
    resp = auth_client.post("/api/keys", data={"name": "Test Key"}, follow_redirects=False)
    assert resp.status_code == 302


def test_revoke_api_key(auth_client, test_api_key):
    resp = auth_client.post(f"/api/keys/{test_api_key.id}/revoke", follow_redirects=False)
    assert resp.status_code == 302

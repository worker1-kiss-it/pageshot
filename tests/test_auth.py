def test_register(client):
    resp = client.post("/auth/register", data={"email": "new@example.com", "password": "secret123"}, follow_redirects=False)
    assert resp.status_code == 302
    assert "/dashboard" in resp.headers["location"]
    assert "access_token" in resp.cookies


def test_register_duplicate(client, test_user):
    resp = client.post("/auth/register", data={"email": "test@example.com", "password": "secret123"})
    assert resp.status_code == 400


def test_register_short_password(client):
    resp = client.post("/auth/register", data={"email": "x@x.com", "password": "123"})
    assert resp.status_code == 400


def test_login_success(client, test_user):
    resp = client.post("/auth/login", data={"email": "test@example.com", "password": "password123"}, follow_redirects=False)
    assert resp.status_code == 302
    assert "access_token" in resp.cookies


def test_login_wrong_password(client, test_user):
    resp = client.post("/auth/login", data={"email": "test@example.com", "password": "wrong"})
    assert resp.status_code == 400


def test_logout(auth_client):
    resp = auth_client.get("/auth/logout", follow_redirects=False)
    assert resp.status_code == 302


def test_dashboard_unauthenticated(client):
    resp = client.get("/dashboard", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.headers["location"]


def test_dashboard_authenticated(auth_client):
    resp = auth_client.get("/dashboard")
    assert resp.status_code == 200
    assert "Dashboard" in resp.text

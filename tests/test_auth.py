from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import User
from tests.conftest import register_and_login


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_register_login_and_me(client, auth_headers):
    response = client.get("/auth/me", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["email"] == "user@example.com"
    assert response.json()["role"] == "user"


def test_register_duplicate_email(client, auth_headers):
    response = client.post(
        "/auth/register", json={"email": "user@example.com", "password": "password123"}
    )
    assert response.status_code == 409


def test_register_rejects_short_password(client):
    response = client.post("/auth/register", json={"email": "a@example.com", "password": "short"})
    assert response.status_code == 422


def test_login_wrong_password(client, auth_headers):
    response = client.post(
        "/auth/login", data={"username": "user@example.com", "password": "wrong-password"}
    )
    assert response.status_code == 401
    assert response.json()["code"] == "invalid_credentials"


def test_protected_endpoints_require_token(client):
    for path in ("/documents", "/templates", "/agents/tasks", "/auth/me"):
        assert client.get(path).status_code == 401
    assert client.get("/documents", headers={"Authorization": "Bearer bad"}).status_code == 401


def test_registration_can_be_disabled(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "allow_registration", False)
    response = client.post(
        "/auth/register", json={"email": "new@example.com", "password": "password123"}
    )
    assert response.status_code == 403


def test_demo_login_signs_in_as_demo_account(client, monkeypatch):
    register_and_login(client, "demo@example.com")
    monkeypatch.setattr(get_settings(), "demo_email", "demo@example.com")

    response = client.post("/auth/demo")
    assert response.status_code == 200
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert client.get("/auth/me", headers=headers).json()["email"] == "demo@example.com"


def test_demo_login_is_off_without_demo_email(client):
    response = client.post("/auth/demo")
    assert response.status_code == 404
    assert response.json()["code"] == "demo_disabled"


def test_demo_login_refuses_missing_or_admin_account(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "demo_email", "missing@example.com")
    assert client.post("/auth/demo").status_code == 404

    register_and_login(client, "boss@example.com")
    with SessionLocal() as db:
        db.query(User).filter_by(email="boss@example.com").one().role = "admin"
        db.commit()
    monkeypatch.setattr(get_settings(), "demo_email", "boss@example.com")
    assert client.post("/auth/demo").status_code == 404


def test_frontend_is_served(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/app/"

    page = client.get("/app/")
    assert page.status_code == 200
    assert "DocFlow AI" in page.text
    assert client.get("/app/js/app.js").status_code == 200
    assert client.get("/app/images/background.jpg").status_code == 200


def test_frontend_files_are_revalidated(client):
    script = client.get("/app/js/app.js")
    assert script.headers["cache-control"] == "no-cache"

    # Unchanged files still answer 304, so revalidation stays cheap.
    revalidated = client.get("/app/js/app.js", headers={"If-None-Match": script.headers["etag"]})
    assert revalidated.status_code == 304
    assert client.get("/app/").headers["cache-control"] == "no-cache"

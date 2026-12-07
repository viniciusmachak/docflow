import uuid
from datetime import timedelta

from app.core import storage
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import AIUsage, Document, User
from app.models.base import utcnow
from tests.conftest import make_pdf, register_and_login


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


def guest_headers(client) -> dict:
    response = client.post("/auth/demo")
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_guest_login_is_off_by_default(client):
    response = client.post("/auth/demo")
    assert response.status_code == 404
    assert response.json()["code"] == "demo_disabled"


def test_each_guest_gets_a_private_account(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "guest_login", True)
    first, second = guest_headers(client), guest_headers(client)

    me = client.get("/auth/me", headers=first).json()
    assert me["role"] == "guest"
    assert me["id"] != client.get("/auth/me", headers=second).json()["id"]

    upload = client.post(
        "/documents/upload",
        files={"file": ("invoice.pdf", make_pdf("private"), "application/pdf")},
        headers=first,
    ).json()
    assert client.get("/documents", headers=second).json() == []
    assert client.get(f"/documents/{upload['id']}", headers=second).status_code == 404
    assert client.delete(f"/documents/{upload['id']}", headers=second).status_code == 404
    assert len(client.get("/documents", headers=first).json()) == 1


def test_expired_guests_are_purged_with_their_files(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "guest_login", True)
    old = guest_headers(client)
    document = client.post(
        "/documents/upload",
        files={"file": ("invoice.pdf", make_pdf("old"), "application/pdf")},
        headers=old,
    ).json()
    keep = register_and_login(client, "user@example.com")
    with SessionLocal() as db:
        guest = db.query(User).filter_by(role="guest").one()
        guest.created_at = utcnow() - timedelta(hours=26)
        db.add(AIUsage(user_id=guest.id, operation="test", model="m"))
        path = storage.resolve_path(db.get(Document, uuid.UUID(document["id"])).storage_path)
        db.commit()
    assert path.exists()

    guest_headers(client)  # a new guest login sweeps expired ones

    assert client.get("/auth/me", headers=old).status_code == 401
    assert not path.exists()
    with SessionLocal() as db:
        assert db.query(User).filter_by(role="guest").count() == 1
        assert db.query(Document).count() == 0
        assert db.query(AIUsage).one().user_id is None  # cost history is kept
    assert client.get("/auth/me", headers=keep).status_code == 200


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

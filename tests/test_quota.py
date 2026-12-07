from datetime import timedelta
from types import SimpleNamespace

import pytest

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import AIUsage, User
from app.models.base import utcnow
from app.services import llm
from tests.fakes import fake_parse_structured, tool_call


@pytest.fixture
def fake_llm(monkeypatch):
    monkeypatch.setattr(llm, "parse_structured", fake_parse_structured)


def record_usage(email: str, calls: int, age: timedelta = timedelta(0)) -> None:
    with SessionLocal() as db:
        user = db.query(User).filter_by(email=email).one()
        for _ in range(calls):
            db.add(AIUsage(user_id=user.id, operation="test", model="m", created_at=utcnow() - age))
        db.commit()


def test_extract_is_blocked_after_hourly_limit(
    client, auth_headers, uploaded_invoice, fake_llm, monkeypatch
):
    monkeypatch.setattr(get_settings(), "ai_calls_per_hour", 3)
    record_usage("user@example.com", 3)

    response = client.post(f"/documents/{uploaded_invoice['id']}/extract", headers=auth_headers)
    assert response.status_code == 429
    assert response.json()["code"] == "ai_rate_limited"


def test_agent_execute_is_blocked_after_hourly_limit(client, auth_headers, monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_calls_per_hour", 1)
    record_usage("user@example.com", 1)

    response = client.post(
        "/agents/execute", json={"request": "anything", "document_ids": []}, headers=auth_headers
    )
    assert response.status_code == 429
    assert response.json()["code"] == "ai_rate_limited"


def test_old_calls_do_not_count(client, auth_headers, uploaded_invoice, fake_llm, monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_calls_per_hour", 3)
    record_usage("user@example.com", 5, age=timedelta(hours=2))

    response = client.post(f"/documents/{uploaded_invoice['id']}/extract", headers=auth_headers)
    assert response.status_code == 200


def test_limit_is_per_user(
    client, auth_headers, other_headers, uploaded_invoice, fake_llm, monkeypatch
):
    monkeypatch.setattr(get_settings(), "ai_calls_per_hour", 3)
    record_usage("other@example.com", 10)

    response = client.post(f"/documents/{uploaded_invoice['id']}/extract", headers=auth_headers)
    assert response.status_code == 200


def test_zero_disables_limit_and_admins_are_exempt(
    client, auth_headers, uploaded_invoice, fake_llm, monkeypatch
):
    monkeypatch.setattr(get_settings(), "ai_calls_per_hour", 0)
    record_usage("user@example.com", 100)
    url = f"/documents/{uploaded_invoice['id']}/extract"
    assert client.post(url, headers=auth_headers).status_code == 200

    monkeypatch.setattr(get_settings(), "ai_calls_per_hour", 1)
    with SessionLocal() as db:
        db.query(User).filter_by(email="user@example.com").one().role = "admin"
        db.commit()
    assert client.post(url, headers=auth_headers).status_code == 200


def test_auth_config_reports_registration_and_guest_login(client, monkeypatch):
    assert client.get("/auth/config").json() == {"allow_registration": True, "demo_login": False}
    monkeypatch.setattr(get_settings(), "allow_registration", False)
    monkeypatch.setattr(get_settings(), "guest_login", True)
    assert client.get("/auth/config").json() == {"allow_registration": False, "demo_login": True}


def test_guests_share_one_ai_pool(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "guest_login", True)
    monkeypatch.setattr(get_settings(), "guest_ai_calls_per_hour", 2)
    for _ in range(2):
        client.post("/auth/demo")
    with SessionLocal() as db:
        for guest in db.query(User).filter_by(role="guest"):
            db.add(AIUsage(user_id=guest.id, operation="test", model="m"))
        db.commit()

    # A brand-new guest is still blocked: opening sessions does not reset the budget.
    fresh = {"Authorization": f"Bearer {client.post('/auth/demo').json()['access_token']}"}
    body = {"request": "anything", "document_ids": []}
    response = client.post("/agents/execute", json=body, headers=fresh)
    assert response.status_code == 429


class EndlessAgentClient:
    """Fake OpenAI client whose agent never finishes: every reply asks for another tool."""

    def __init__(self, document_id: str):
        self.calls = 0
        self.document_id = document_id
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls += 1
        arguments = {"document_id": self.document_id}
        message = tool_call(f"c{self.calls}", "get_document_info", arguments)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=None)


def test_limit_applies_to_each_call_inside_an_agent_run(
    client, auth_headers, uploaded_invoice, monkeypatch
):
    fake = EndlessAgentClient(uploaded_invoice["id"])
    monkeypatch.setattr(llm, "get_client", lambda: fake)
    monkeypatch.setattr(get_settings(), "ai_calls_per_hour", 3)

    body = {"request": "loop", "document_ids": [uploaded_invoice["id"]]}
    task = client.post("/agents/execute", json=body, headers=auth_headers).json()
    task = client.get(f"/agents/tasks/{task['id']}", headers=auth_headers).json()

    assert fake.calls == 3  # the 4th call is refused before it reaches OpenAI
    assert task["status"] == "failed"
    assert task["error_code"] == "ai_rate_limited"
    assert task["attempts"] == 1  # quota errors are not retried
    with SessionLocal() as db:
        assert db.query(AIUsage).count() == 3  # refused calls do not use up the quota

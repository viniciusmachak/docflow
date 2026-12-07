import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.main import app
from app.models import AgentTask
from app.services import llm
from tests.fakes import fake_parse_structured, final_answer, scripted_chat, tool_call

REPORT_DATA = {
    "company_name": "Acme",
    "supplier": "Example Company",
    "tax_id": "12345678000199",
    "invoice_number": "1024",
    "issue_date": "2026-12-01",
    "total_amount": 1500.0,
    "prepared_on": "2026-12-02",
}


@pytest.fixture(autouse=True)
def fake_extraction(monkeypatch):
    monkeypatch.setattr(llm, "parse_structured", fake_parse_structured)


def execute(client, headers, document_id, request="Generate a financial report"):
    response = client.post(
        "/agents/execute",
        json={"request": request, "document_ids": [document_id]},
        headers=headers,
    )
    assert response.status_code == 202
    # TestClient runs background tasks before returning, so the task has already run.
    return client.get(f"/agents/tasks/{response.json()['id']}", headers=headers).json()


def invoice_to_report_script(document_id: str, data: dict | None = None):
    return scripted_chat(
        [
            tool_call("c1", "extract_document", {"document_id": document_id}),
            tool_call(
                "c2",
                "generate_document",
                {
                    "template_name": "financial_report",
                    "data": data or REPORT_DATA,
                    "output_format": "docx",
                },
            ),
        ]
    )


def test_workflow_pauses_for_approval_then_generates(
    client, auth_headers, uploaded_invoice, monkeypatch
):
    document_id = uploaded_invoice["id"]
    monkeypatch.setattr(llm, "chat_with_tools", invoice_to_report_script(document_id))

    task = execute(client, auth_headers, document_id)
    assert task["status"] == "awaiting_approval"
    assert [s["tool"] for s in task["steps"]] == ["extract_document", "generate_document"]
    assert task["steps"][0]["result"]["extracted_data"]["supplier"] == "Example Company"
    assert task["pending_action"]["tool"] == "generate_document"
    # Nothing was generated before approval.
    assert client.get("/documents/generated", headers=auth_headers).json() == []

    response = client.post(
        f"/agents/tasks/{task['id']}/approve",
        json={"approved": True, "comment": "Looks good"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    task = response.json()
    assert task["status"] == "completed"
    assert task["reviewer_comment"] == "Looks good"

    generated = client.get("/documents/generated", headers=auth_headers).json()
    assert len(generated) == 1
    assert generated[0]["source"] == "agent"
    assert generated[0]["agent_task_id"] == task["id"]
    assert task["result"]["generated_document_id"] == generated[0]["id"]


def test_rejection_does_not_generate(client, auth_headers, uploaded_invoice, monkeypatch):
    document_id = uploaded_invoice["id"]
    monkeypatch.setattr(llm, "chat_with_tools", invoice_to_report_script(document_id))
    task = execute(client, auth_headers, document_id)

    response = client.post(
        f"/agents/tasks/{task['id']}/approve", json={"approved": False}, headers=auth_headers
    )
    assert response.json()["status"] == "rejected"
    assert client.get("/documents/generated", headers=auth_headers).json() == []

    # A decided task cannot be approved again.
    response = client.post(
        f"/agents/tasks/{task['id']}/approve", json={"approved": True}, headers=auth_headers
    )
    assert response.status_code == 409


def test_invalid_generation_data_is_returned_to_agent(
    client, auth_headers, uploaded_invoice, monkeypatch
):
    document_id = uploaded_invoice["id"]
    invalid = {"company_name": "Acme"}  # missing required fields
    monkeypatch.setattr(
        llm,
        "chat_with_tools",
        scripted_chat(
            [
                tool_call(
                    "c1",
                    "generate_document",
                    {"template_name": "financial_report", "data": invalid},
                ),
                final_answer("Missing supplier and total amount."),
            ]
        ),
    )
    task = execute(client, auth_headers, document_id)
    assert task["status"] == "completed"
    assert "error" in task["steps"][0]["result"]
    # The agent receives the exact fields to fix.
    assert {"field": "supplier", "type": "missing"} in task["steps"][0]["result"]["fields"]
    assert task["pending_action"] is None
    assert task["result"]["summary"] == "Missing supplier and total amount."


def test_agent_cannot_access_unattached_documents(
    client, auth_headers, uploaded_invoice, monkeypatch
):
    monkeypatch.setattr(
        llm,
        "chat_with_tools",
        scripted_chat(
            [
                tool_call(
                    "c1",
                    "get_document_info",
                    {"document_id": "00000000-0000-0000-0000-000000000000"},
                ),
                final_answer("Done."),
            ]
        ),
    )
    task = execute(client, auth_headers, uploaded_invoice["id"])
    assert "not attached" in task["steps"][0]["result"]["error"]


def test_execute_rejects_other_users_documents(client, uploaded_invoice, other_headers):
    response = client.post(
        "/agents/execute",
        json={"request": "Summarize", "document_ids": [uploaded_invoice["id"]]},
        headers=other_headers,
    )
    assert response.status_code == 404


def test_ai_failure_is_retried_then_marked_failed(
    client, auth_headers, uploaded_invoice, monkeypatch
):
    from app.core.errors import ExternalServiceError

    calls = []

    def failing_chat(db, user_id, messages, tools):
        calls.append(1)
        raise ExternalServiceError("The AI service is unavailable, try again later")

    monkeypatch.setattr(llm, "chat_with_tools", failing_chat)
    task = execute(client, auth_headers, uploaded_invoice["id"])
    assert task["status"] == "failed"
    assert task["attempts"] == 2
    assert len(calls) == 2
    assert "unavailable" in task["error"]
    assert task["error_code"] == "external_service_error"


def test_tasks_are_private(client, auth_headers, other_headers, uploaded_invoice, monkeypatch):
    monkeypatch.setattr(llm, "chat_with_tools", scripted_chat([final_answer("Hi")]))
    task = execute(client, auth_headers, uploaded_invoice["id"])
    assert client.get(f"/agents/tasks/{task['id']}", headers=other_headers).status_code == 404
    response = client.post(
        f"/agents/tasks/{task['id']}/approve", json={"approved": True}, headers=other_headers
    )
    assert response.status_code == 404
    assert client.delete(f"/agents/tasks/{task['id']}", headers=other_headers).status_code == 404


def test_delete_task_removes_history_and_generated_documents(
    client, auth_headers, uploaded_invoice, monkeypatch
):
    from app.core import storage

    document_id = uploaded_invoice["id"]
    monkeypatch.setattr(llm, "chat_with_tools", invoice_to_report_script(document_id))
    task = execute(client, auth_headers, document_id)
    client.post(
        f"/agents/tasks/{task['id']}/approve", json={"approved": True}, headers=auth_headers
    )
    generated = client.get("/documents/generated", headers=auth_headers).json()
    path = storage.resolve_path(_storage_path(generated[0]["id"]))
    assert path.exists()

    assert client.delete(f"/agents/tasks/{task['id']}", headers=auth_headers).status_code == 204

    assert client.get(f"/agents/tasks/{task['id']}", headers=auth_headers).status_code == 404
    assert client.get("/agents/tasks", headers=auth_headers).json() == []
    assert client.get("/documents/generated", headers=auth_headers).json() == []
    assert not path.exists()
    # The uploaded document itself is kept: it has its own delete.
    assert client.get(f"/documents/{document_id}", headers=auth_headers).status_code == 200


def test_running_task_cannot_be_deleted(client, auth_headers, uploaded_invoice, monkeypatch):
    from app.core import database
    from app.models import AgentTask

    monkeypatch.setattr(llm, "chat_with_tools", scripted_chat([final_answer("Hi")]))
    task = execute(client, auth_headers, uploaded_invoice["id"])
    with database.SessionLocal() as db:
        db.get(AgentTask, uuid.UUID(task["id"])).status = "running"
        db.commit()

    response = client.delete(f"/agents/tasks/{task['id']}", headers=auth_headers)
    assert response.status_code == 409
    assert response.json()["code"] == "task_still_running"


def _storage_path(generated_id: str) -> str:
    from app.core import database
    from app.models import GeneratedDocument

    with database.SessionLocal() as db:
        return db.get(GeneratedDocument, uuid.UUID(generated_id)).storage_path


def test_tasks_interrupted_by_a_restart_are_marked_failed(
    client, auth_headers, uploaded_invoice, monkeypatch
):
    monkeypatch.setattr(llm, "chat_with_tools", scripted_chat([final_answer("Hi")]))
    done = execute(client, auth_headers, uploaded_invoice["id"])
    with SessionLocal() as db:
        owner_id = db.get(AgentTask, uuid.UUID(done["id"])).owner_id
        stuck = [
            AgentTask(owner_id=owner_id, request="r", status=status, steps=[])
            for status in ("pending", "running")
        ]
        db.add_all(stuck)
        db.commit()
        stuck_ids = [str(task.id) for task in stuck]

    with TestClient(app):  # runs the startup hook, as a container restart would
        pass

    for task_id in stuck_ids:
        task = client.get(f"/agents/tasks/{task_id}", headers=auth_headers).json()
        assert task["status"] == "failed"
        assert task["error_code"] == "task_interrupted"
    finished = client.get(f"/agents/tasks/{done['id']}", headers=auth_headers).json()
    assert finished["status"] == "completed"

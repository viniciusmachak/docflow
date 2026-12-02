import io

import docx
import pytest

from tests.conftest import LIBREOFFICE_AVAILABLE

EMPLOYMENT_DATA = {
    "employee_name": "Maria Silva",
    "employee_document": "123.456.789-00",
    "position": "Accountant",
    "start_date": "2024-03-01",
    "salary": 5500.0,
    "company_name": "Example Company",
    "company_tax_id": "12345678000199",
    "company_address": "Rua A, 100",
    "city": "São Paulo",
    "issue_date": "2026-12-02",
}


def docx_text(content: bytes) -> str:
    return "\n".join(p.text for p in docx.Document(io.BytesIO(content)).paragraphs)


def test_list_templates(client, auth_headers):
    response = client.get("/templates", headers=auth_headers)
    assert response.status_code == 200
    templates = {t["name"]: t for t in response.json()}
    assert set(templates) == {"employment_declaration", "financial_report"}
    employment_fields = templates["employment_declaration"]["fields"]
    assert "employee_name" in employment_fields["required"]


def test_generate_docx_and_download(client, auth_headers):
    response = client.post(
        "/documents/generate",
        json={
            "template_name": "employment_declaration",
            "data": EMPLOYMENT_DATA,
            "output_format": "docx",
        },
        headers=auth_headers,
    )
    assert response.status_code == 201
    generated = response.json()
    assert generated["source"] == "user"

    download = client.get(f"/documents/generated/{generated['id']}/download", headers=auth_headers)
    assert download.status_code == 200
    text = docx_text(download.content)
    assert "Maria Silva" in text
    assert "Accountant" in text
    assert "5500.00" in text
    assert "{{" not in text

    history = client.get("/documents/generated", headers=auth_headers).json()
    assert [g["id"] for g in history] == [generated["id"]]
    detail = client.get(f"/documents/generated/{generated['id']}", headers=auth_headers)
    assert detail.json()["input_data"]["employee_name"] == "Maria Silva"


def test_financial_report_renders_items(client, auth_headers):
    response = client.post(
        "/documents/generate",
        json={
            "template_name": "financial_report",
            "data": {
                "company_name": "Acme",
                "supplier": "Example Company",
                "total_amount": 1500,
                "items": [{"description": "Consulting", "total": 1500}],
                "prepared_on": "2026-12-02",
            },
            "output_format": "docx",
        },
        headers=auth_headers,
    )
    assert response.status_code == 201
    download = client.get(
        f"/documents/generated/{response.json()['id']}/download", headers=auth_headers
    )
    text = docx_text(download.content)
    assert "Consulting: BRL 1500.00" in text
    assert "No items listed" not in text


def test_generate_rejects_missing_fields(client, auth_headers):
    response = client.post(
        "/documents/generate",
        json={"template_name": "employment_declaration", "data": {"employee_name": "Maria"}},
        headers=auth_headers,
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    missing = {e["field"] for e in body["errors"] if e["type"] == "missing"}
    assert {"position", "company_name", "city"} <= missing


def test_generate_unknown_template(client, auth_headers):
    response = client.post(
        "/documents/generate", json={"template_name": "nope", "data": {}}, headers=auth_headers
    )
    assert response.status_code == 404
    assert response.json()["code"] == "template_not_found"


def test_generated_documents_are_private(client, auth_headers, other_headers):
    generated = client.post(
        "/documents/generate",
        json={
            "template_name": "employment_declaration",
            "data": EMPLOYMENT_DATA,
            "output_format": "docx",
        },
        headers=auth_headers,
    ).json()
    response = client.get(f"/documents/generated/{generated['id']}", headers=other_headers)
    assert response.status_code == 404


@pytest.mark.skipif(not LIBREOFFICE_AVAILABLE, reason="LibreOffice not installed")
def test_generate_pdf(client, auth_headers):
    response = client.post(
        "/documents/generate",
        json={"template_name": "employment_declaration", "data": EMPLOYMENT_DATA},
        headers=auth_headers,
    )
    assert response.status_code == 201
    assert response.json()["format"] == "pdf"
    download = client.get(
        f"/documents/generated/{response.json()['id']}/download?inline=true",
        headers=auth_headers,
    )
    assert download.content.startswith(b"%PDF")
    assert download.headers["content-disposition"].startswith("inline")

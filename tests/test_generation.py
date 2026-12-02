import io

import docx
import pytest

from app.services.generation.formatting import format_date, format_money
from app.services.generation.templates import TEMPLATES
from tests.conftest import LIBREOFFICE_AVAILABLE

EMPLOYMENT_DATA = TEMPLATES["employment_declaration"].example


def docx_text(content: bytes) -> str:
    document = docx.Document(io.BytesIO(content))
    parts = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(parts)


def generate(client, headers, template, data, **options):
    body = {"template_name": template, "data": data, "output_format": "docx", **options}
    return client.post("/documents/generate", json=body, headers=headers)


def download(client, headers, generated_id) -> bytes:
    return client.get(f"/documents/generated/{generated_id}/download", headers=headers).content


def test_list_templates(client, auth_headers):
    response = client.get("/templates", headers=auth_headers)
    assert response.status_code == 200
    templates = {t["name"]: t for t in response.json()}
    assert set(templates) == set(TEMPLATES)
    employment = templates["employment_declaration"]
    assert employment["category"] == "hr"
    assert "employee_name" in employment["fields"]["required"]
    assert employment["fields"]["properties"]["employee_name"]["group"] == "employee"
    assert employment["example"]["employee_name"] == "Maria Silva"


@pytest.mark.parametrize("language", ["pt", "en"])
@pytest.mark.parametrize("template_name", sorted(TEMPLATES))
def test_every_template_renders_example(client, auth_headers, template_name, language):
    response = generate(
        client, auth_headers, template_name, TEMPLATES[template_name].example, language=language
    )
    assert response.status_code == 201, response.text
    assert response.json()["language"] == language

    text = docx_text(download(client, auth_headers, response.json()["id"]))
    assert "{{" not in text and "{%" not in text and "None" not in text
    assert len(text) > 200


def test_employment_declaration_content_and_formatting(client, auth_headers):
    pt = generate(client, auth_headers, "employment_declaration", EMPLOYMENT_DATA, language="pt")
    text = docx_text(download(client, auth_headers, pt.json()["id"]))
    assert "Maria Silva" in text
    assert "1 de março de 2024" in text
    assert "R$ 5.500,00" in text
    assert "CLT" in text

    en = generate(client, auth_headers, "employment_declaration", EMPLOYMENT_DATA, language="en")
    text = docx_text(download(client, auth_headers, en.json()["id"]))
    assert "March 1, 2024" in text
    assert "R$ 5,500.00" in text
    assert "permanent employment" in text


def test_quotation_totals_are_computed(client, auth_headers):
    response = generate(client, auth_headers, "quotation", TEMPLATES["quotation"].example)
    stored = response.json()["input_data"]
    # 5*5200 + 5*1900 + 800 = 36300; 5% discount = 1815
    assert stored["subtotal"] == 36300
    assert stored["discount_amount"] == 1815
    assert stored["grand_total"] == 34485
    text = docx_text(download(client, auth_headers, response.json()["id"]))
    assert "R$ 34.485,00" in text
    assert "R$ 26.000,00" in text  # first item line total


def test_payment_reminder_late_fee(client, auth_headers):
    response = generate(
        client, auth_headers, "payment_reminder", TEMPLATES["payment_reminder"].example
    )
    stored = response.json()["input_data"]
    assert stored["days_overdue"] == 22
    assert stored["late_fee"] == 64
    assert stored["total_due"] == 3264


def test_styles_change_document_fonts(client, auth_headers):
    fonts = {}
    for style in ("classic", "modern", "minimal"):
        response = generate(
            client,
            auth_headers,
            "payment_receipt",
            TEMPLATES["payment_receipt"].example,
            style=style,
        )
        assert response.json()["style"] == style
        document = docx.Document(io.BytesIO(download(client, auth_headers, response.json()["id"])))
        fonts[style] = document.styles["Normal"].font.name
    assert fonts == {
        "classic": "Liberation Serif",
        "modern": "Carlito",
        "minimal": "Liberation Sans",
    }


def test_generate_rejects_missing_fields(client, auth_headers):
    response = generate(client, auth_headers, "employment_declaration", {"employee_name": "Maria"})
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    missing = {e["field"] for e in body["errors"] if e["type"] == "missing"}
    assert {"position", "company_name", "city"} <= missing


def test_generate_rejects_invalid_style(client, auth_headers):
    response = generate(client, auth_headers, "payment_receipt", {}, style="neon")
    assert response.status_code == 422


def test_generate_unknown_template(client, auth_headers):
    response = generate(client, auth_headers, "nope", {})
    assert response.status_code == 404
    assert response.json()["code"] == "template_not_found"


def test_history_and_privacy(client, auth_headers, other_headers):
    generated = generate(client, auth_headers, "employment_declaration", EMPLOYMENT_DATA).json()
    history = client.get("/documents/generated", headers=auth_headers).json()
    assert [g["id"] for g in history] == [generated["id"]]
    assert generated["source"] == "user"
    response = client.get(f"/documents/generated/{generated['id']}", headers=other_headers)
    assert response.status_code == 404


def test_formatting_helpers():
    assert format_money(1234.5, "BRL", "pt") == "R$ 1.234,50"
    assert format_money(1234.5, "USD", "en") == "US$ 1,234.50"
    assert format_date("2026-12-02", "pt") == "2 de dezembro de 2026"
    assert format_date("2026-12-02", "en") == "December 2, 2026"


@pytest.mark.skipif(not LIBREOFFICE_AVAILABLE, reason="LibreOffice not installed")
def test_generate_pdf(client, auth_headers):
    response = generate(
        client, auth_headers, "employment_declaration", EMPLOYMENT_DATA, output_format="pdf"
    )
    assert response.status_code == 201
    assert response.json()["format"] == "pdf"
    file = client.get(
        f"/documents/generated/{response.json()['id']}/download?inline=true",
        headers=auth_headers,
    )
    assert file.content.startswith(b"%PDF")
    assert file.headers["content-disposition"].startswith("inline")

import io

import docx
import httpx
import pytest
from PIL import Image, ImageDraw

from app.core.errors import InvalidInputError
from app.models import AIUsage
from app.services import llm
from app.services.extraction.text import extract_text
from tests.conftest import INVOICE_TEXT, TESSERACT_AVAILABLE, make_pdf
from tests.fakes import fake_parse_structured


def test_extract_text_from_pdf():
    result = extract_text(make_pdf(INVOICE_TEXT), "pdf")
    assert "Example Company" in result.text
    assert result.used_ocr is False


def test_extract_text_from_docx():
    document = docx.Document()
    document.add_paragraph("Contract between A and B")
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Value"
    table.rows[0].cells[1].text = "1000"
    buffer = io.BytesIO()
    document.save(buffer)

    result = extract_text(buffer.getvalue(), "docx")
    assert "Contract between A and B" in result.text
    assert "Value | 1000" in result.text


def test_extract_text_rejects_corrupted_pdf():
    with pytest.raises(InvalidInputError):
        extract_text(b"%PDF-broken", "pdf")


@pytest.mark.skipif(not TESSERACT_AVAILABLE, reason="Tesseract not installed")
def test_ocr_on_image():
    image = Image.new("RGB", (800, 200), "white")
    ImageDraw.Draw(image).text((20, 80), "INVOICE TOTAL 1500", fill="black", font_size=48)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")

    result = extract_text(buffer.getvalue(), "png")
    assert result.used_ocr is True
    assert "1500" in result.text


@pytest.fixture
def fake_llm(monkeypatch):
    monkeypatch.setattr(llm, "parse_structured", fake_parse_structured)


def test_extract_endpoint_returns_structured_json(client, auth_headers, uploaded_invoice, fake_llm):
    document_id = uploaded_invoice["id"]
    response = client.post(f"/documents/{document_id}/extract", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["document_type"] == "invoice"
    assert body["data"]["supplier"] == "Example Company"
    assert body["data"]["total_amount"] == 1500.0

    document = client.get(f"/documents/{document_id}", headers=auth_headers).json()
    assert document["status"] == "extracted"
    assert document["document_type"] == "invoice"

    stored = client.get(f"/documents/{document_id}/extraction", headers=auth_headers)
    assert stored.json()["data"] == body["data"]


def test_get_extraction_before_extract_returns_404(client, auth_headers, uploaded_invoice):
    response = client.get(f"/documents/{uploaded_invoice['id']}/extraction", headers=auth_headers)
    assert response.status_code == 404


def test_correct_extraction(client, auth_headers, uploaded_invoice, fake_llm):
    document_id = uploaded_invoice["id"]
    data = client.post(f"/documents/{document_id}/extract", headers=auth_headers).json()["data"]

    data["total_amount"] = 1600.0
    response = client.put(
        f"/documents/{document_id}/extraction", json={"data": data}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["data"]["total_amount"] == 1600.0
    assert response.json()["corrected_by_user"] is True

    data["total_amount"] = "not a number"
    response = client.put(
        f"/documents/{document_id}/extraction", json={"data": data}, headers=auth_headers
    )
    assert response.status_code == 422


def test_ai_usage_is_recorded(client, auth_headers, uploaded_invoice, monkeypatch):
    """The real LLM wrapper logs one usage row per call, including failures."""
    import openai

    class FailingCompletions:
        def parse(self, **kwargs):
            raise openai.APIConnectionError(request=httpx.Request("POST", "https://api.openai.com"))

    class FailingClient:
        class beta:  # noqa: N801
            class chat:  # noqa: N801
                completions = FailingCompletions()

    monkeypatch.setattr(llm, "get_client", lambda: FailingClient())
    response = client.post(f"/documents/{uploaded_invoice['id']}/extract", headers=auth_headers)
    assert response.status_code == 502

    from app.core.database import SessionLocal

    with SessionLocal() as db:
        usage = db.query(AIUsage).one()
        assert usage.success is False
        assert usage.operation == "classify_document"

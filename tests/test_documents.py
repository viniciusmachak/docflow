from app.core.config import get_settings
from tests.conftest import make_pdf


def upload(client, headers, filename, content, content_type="application/octet-stream"):
    return client.post(
        "/documents/upload", files={"file": (filename, content, content_type)}, headers=headers
    )


def test_upload_pdf(uploaded_invoice):
    assert uploaded_invoice["original_filename"] == "invoice.pdf"
    assert uploaded_invoice["status"] == "uploaded"
    assert uploaded_invoice["content_type"] == "application/pdf"


def test_upload_rejects_unsupported_extension(client, auth_headers):
    response = upload(client, auth_headers, "script.exe", b"MZ...")
    assert response.status_code == 422
    assert "Unsupported file type" in response.json()["detail"]
    assert response.json()["code"] == "unsupported_file_type"


def test_upload_rejects_content_mismatch(client, auth_headers):
    response = upload(client, auth_headers, "fake.pdf", b"not really a pdf")
    assert response.status_code == 422
    assert "does not match" in response.json()["detail"]
    assert response.json()["code"] == "file_content_mismatch"


def test_upload_rejects_empty_file(client, auth_headers):
    assert upload(client, auth_headers, "empty.pdf", b"").status_code == 422


def test_upload_rejects_oversized_file(client, auth_headers, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    response = upload(client, auth_headers, "doc.pdf", make_pdf("hello"))
    assert response.status_code == 422
    assert "limit" in response.json()["detail"]
    assert response.json()["code"] == "file_too_large"


def test_list_get_download_delete(client, auth_headers, uploaded_invoice):
    document_id = uploaded_invoice["id"]

    listed = client.get("/documents", headers=auth_headers).json()
    assert [d["id"] for d in listed] == [document_id]

    assert client.get(f"/documents/{document_id}", headers=auth_headers).status_code == 200

    download = client.get(f"/documents/{document_id}/file", headers=auth_headers)
    assert download.status_code == 200
    assert download.content.startswith(b"%PDF")

    assert client.delete(f"/documents/{document_id}", headers=auth_headers).status_code == 204
    assert client.get(f"/documents/{document_id}", headers=auth_headers).status_code == 404


def test_users_cannot_access_other_users_documents(client, uploaded_invoice, other_headers):
    document_id = uploaded_invoice["id"]
    assert client.get("/documents", headers=other_headers).json() == []
    assert client.get(f"/documents/{document_id}", headers=other_headers).status_code == 404
    assert client.get(f"/documents/{document_id}/file", headers=other_headers).status_code == 404
    assert client.delete(f"/documents/{document_id}", headers=other_headers).status_code == 404

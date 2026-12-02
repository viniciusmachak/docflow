import os
import shutil
import tempfile
from pathlib import Path

# Configure the app for tests before any app module is imported.
_TMP = Path(tempfile.mkdtemp(prefix="docflow-tests-"))
ROOT = Path(__file__).resolve().parent.parent
os.environ.update(
    {
        "DATABASE_URL": f"sqlite:///{_TMP / 'test.db'}",
        "STORAGE_DIR": str(_TMP / "storage"),
        "TEMPLATES_DIR": str(ROOT / "templates"),
        "SECRET_KEY": "test-secret-key",
        "OPENAI_API_KEY": "test-key",
        "LOG_LEVEL": "WARNING",
    }
)

import fitz  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import models  # noqa: E402,F401
from app.core.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

TESSERACT_AVAILABLE = shutil.which("tesseract") is not None
LIBREOFFICE_AVAILABLE = shutil.which("soffice") is not None


@pytest.fixture(autouse=True)
def database():
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def register_and_login(client: TestClient, email: str, password: str = "password123") -> dict:
    client.post("/auth/register", json={"email": email, "password": password})
    response = client.post("/auth/login", data={"username": email, "password": password})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def auth_headers(client: TestClient) -> dict:
    return register_and_login(client, "user@example.com")


@pytest.fixture
def other_headers(client: TestClient) -> dict:
    return register_and_login(client, "other@example.com")


def make_pdf(text: str) -> bytes:
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((72, 72), text)
    content = pdf.tobytes()
    pdf.close()
    return content


INVOICE_TEXT = (
    "INVOICE 1024\nSupplier: Example Company\nCNPJ: 12345678000199\n"
    "Issue date: 2026-12-01\nTotal: 1500.00"
)


@pytest.fixture
def uploaded_invoice(client: TestClient, auth_headers: dict) -> dict:
    response = client.post(
        "/documents/upload",
        files={"file": ("invoice.pdf", make_pdf(INVOICE_TEXT), "application/pdf")},
        headers=auth_headers,
    )
    assert response.status_code == 201
    return response.json()

"""Render DOCX templates with docxtpl and convert them to PDF with LibreOffice."""

import io
import logging
import subprocess
import tempfile
from pathlib import Path

from docxtpl import DocxTemplate

from app.core.config import get_settings
from app.core.errors import ExternalServiceError

logger = logging.getLogger(__name__)


def render_docx(template_path: Path, context: dict) -> bytes:
    template = DocxTemplate(template_path)
    template.render(context, autoescape=True)
    buffer = io.BytesIO()
    template.save(buffer)
    return buffer.getvalue()


def convert_to_pdf(docx_content: bytes) -> bytes:
    settings = get_settings()
    with tempfile.TemporaryDirectory() as workdir:
        source = Path(workdir) / "document.docx"
        source.write_bytes(docx_content)
        command = [
            settings.libreoffice_binary,
            "--headless",
            "--norestore",
            # Isolated profile so concurrent conversions do not lock each other.
            f"-env:UserInstallation=file://{workdir}/profile",
            "--convert-to",
            "pdf",
            "--outdir",
            workdir,
            str(source),
        ]
        try:
            subprocess.run(
                command,
                check=True,
                capture_output=True,
                timeout=settings.pdf_conversion_timeout_seconds,
            )
        except FileNotFoundError as exc:
            raise ExternalServiceError(
                "LibreOffice is not installed", code="pdf_unavailable"
            ) from exc
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            logger.error("PDF conversion failed", extra={"error": str(exc)})
            raise ExternalServiceError("PDF conversion failed", code="pdf_failed") from exc

        output = Path(workdir) / "document.pdf"
        if not output.exists():
            raise ExternalServiceError("PDF conversion produced no output", code="pdf_failed")
        return output.read_bytes()

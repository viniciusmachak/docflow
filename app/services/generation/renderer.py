"""Render DOCX templates with docxtpl, apply a visual style and convert to PDF with LibreOffice."""

import io
import logging
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from docxtpl import DocxTemplate

from app.core.config import get_settings
from app.core.errors import ExternalServiceError
from app.services.generation.formatting import jinja_environment

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DocumentStyle:
    body_font: str
    heading_font: str
    body_size: int
    heading_color: str  # hex without '#'
    title_alignment: int
    table_header_fill: str  # hex without '#'
    table_header_text: str


# Fonts are installed in the Docker image (Liberation and Carlito are metric-compatible
# with Times/Arial/Calibri, so Word renders the DOCX the same way).
STYLES: dict[str, DocumentStyle] = {
    "classic": DocumentStyle(
        body_font="Liberation Serif",
        heading_font="Liberation Serif",
        body_size=12,
        heading_color="000000",
        title_alignment=WD_ALIGN_PARAGRAPH.CENTER,
        table_header_fill="EEEEEE",
        table_header_text="000000",
    ),
    "modern": DocumentStyle(
        body_font="Carlito",
        heading_font="Carlito",
        body_size=11,
        heading_color="2B5797",
        title_alignment=WD_ALIGN_PARAGRAPH.LEFT,
        table_header_fill="2B5797",
        table_header_text="FFFFFF",
    ),
    "minimal": DocumentStyle(
        body_font="Liberation Sans",
        heading_font="Liberation Sans",
        body_size=10,
        heading_color="444444",
        title_alignment=WD_ALIGN_PARAGRAPH.LEFT,
        table_header_fill="F2F2F2",
        table_header_text="444444",
    ),
}


def render_docx(template_path: Path, context: dict, language: str, style: str) -> bytes:
    template = DocxTemplate(template_path)
    template.render(context, jinja_env=jinja_environment(language))
    buffer = io.BytesIO()
    template.save(buffer)
    return apply_style(buffer.getvalue(), STYLES[style])


def apply_style(content: bytes, style: DocumentStyle) -> bytes:
    document = docx.Document(io.BytesIO(content))

    _set_font(document.styles["Normal"], style.body_font, Pt(style.body_size))
    heading_sizes = {"Title": 22, "Heading 1": 18, "Heading 2": 13}
    for name, size in heading_sizes.items():
        if name in document.styles:
            heading = document.styles[name]
            _set_font(heading, style.heading_font, Pt(size), color=style.heading_color, bold=True)

    for paragraph in document.paragraphs:
        if paragraph.style.name in ("Title", "Heading 1"):
            paragraph.alignment = style.title_alignment

    for table in document.tables:
        # Only item tables (bordered grid) get a header row; signature blocks are plain tables.
        if not table.rows or table.style is None or table.style.name != "Table Grid":
            continue
        for cell in table.rows[0].cells:
            _shade(cell, style.table_header_fill)
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.bold = True
                    run.font.color.rgb = RGBColor.from_string(style.table_header_text)

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _set_font(doc_style, name: str, size, color: str | None = None, bold: bool | None = None):
    font = doc_style.font
    font.name = name
    font.size = size
    if color:
        font.color.rgb = RGBColor.from_string(color)
    if bold is not None:
        font.bold = bold
    # Also set the East Asian font slot; otherwise Word may keep the theme font.
    rpr = doc_style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fonts.set(qn(attr), name)


def _shade(cell, fill: str) -> None:
    properties = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), fill)
    properties.append(shading)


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

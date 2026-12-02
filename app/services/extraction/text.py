"""Plain-text extraction from PDF, DOCX and images, with OCR for scanned content."""

import io
import logging
from dataclasses import dataclass

import docx
import fitz  # PyMuPDF
import pytesseract
from PIL import Image, UnidentifiedImageError

from app.core.errors import ExternalServiceError, InvalidInputError

logger = logging.getLogger(__name__)

# Pages with less text than this are treated as scanned images.
MIN_PAGE_TEXT_CHARS = 20
OCR_DPI = 300
OCR_LANGUAGES = "por+eng"


@dataclass
class ExtractedText:
    text: str
    used_ocr: bool


def extract_text(content: bytes, extension: str) -> ExtractedText:
    if extension == "pdf":
        return _from_pdf(content)
    if extension == "docx":
        return ExtractedText(text=_from_docx(content), used_ocr=False)
    if extension in {"png", "jpg", "jpeg", "tif", "tiff"}:
        try:
            image = Image.open(io.BytesIO(content))
        except (UnidentifiedImageError, OSError) as exc:
            raise InvalidInputError("Invalid or corrupted image file", code="invalid_file") from exc
        return ExtractedText(text=_ocr_image(image), used_ocr=True)
    raise InvalidInputError(
        f"Cannot extract text from '.{extension}' files", code="unsupported_file_type"
    )


def _from_pdf(content: bytes) -> ExtractedText:
    try:
        pdf = fitz.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise InvalidInputError("Invalid or corrupted PDF file", code="invalid_file") from exc

    pages: list[str] = []
    used_ocr = False
    with pdf:
        for page in pdf:
            text = page.get_text().strip()
            if len(text) < MIN_PAGE_TEXT_CHARS:
                pixmap = page.get_pixmap(dpi=OCR_DPI)
                image = Image.open(io.BytesIO(pixmap.tobytes("png")))
                text = _ocr_image(image)
                used_ocr = True
            pages.append(text)
    return ExtractedText(text="\n\n".join(pages).strip(), used_ocr=used_ocr)


def _from_docx(content: bytes) -> str:
    try:
        document = docx.Document(io.BytesIO(content))
    except Exception as exc:
        raise InvalidInputError("Invalid or corrupted DOCX file", code="invalid_file") from exc

    lines = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:
        for row in table.rows:
            lines.append(" | ".join(cell.text.strip() for cell in row.cells))
    return "\n".join(lines).strip()


def _ocr_image(image: Image.Image) -> str:
    try:
        return pytesseract.image_to_string(image, lang=OCR_LANGUAGES).strip()
    except pytesseract.TesseractNotFoundError as exc:
        raise ExternalServiceError(
            "OCR engine (Tesseract) is not installed", code="ocr_unavailable"
        ) from exc
    except pytesseract.TesseractError as exc:
        logger.exception("OCR failed")
        raise ExternalServiceError("OCR processing failed", code="ocr_failed") from exc

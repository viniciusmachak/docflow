import logging
import uuid

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core import storage
from app.core.errors import AppError, InvalidInputError, NotFoundError, field_errors
from app.models import Document, Extraction, User
from app.schemas.extraction import SCHEMAS_BY_TYPE
from app.services.documents import get_document
from app.services.extraction import structured
from app.services.extraction.text import extract_text

logger = logging.getLogger(__name__)


def run_extraction(db: Session, user: User, document_id: uuid.UUID) -> Extraction:
    document = get_document(db, user, document_id)
    try:
        return _extract(db, document)
    except AppError:
        document.status = "failed"
        db.commit()
        raise


def _extract(db: Session, document: Document) -> Extraction:
    extracted = extract_text(storage.read_file(document.storage_path), document.extension)
    if not extracted.text:
        raise InvalidInputError(
            "No text could be extracted from the document", code="no_text_extracted"
        )

    classification = structured.classify(db, document.owner_id, extracted.text)
    data = structured.extract(db, document.owner_id, extracted.text, classification.document_type)

    extraction = document.extraction or Extraction(document_id=document.id)
    extraction.document_type = classification.document_type
    extraction.data = data.model_dump(mode="json")
    extraction.raw_text = extracted.text
    extraction.used_ocr = extracted.used_ocr
    extraction.corrected_by_user = False
    db.add(extraction)

    document.document_type = classification.document_type
    document.status = "extracted"
    db.commit()
    db.refresh(extraction)
    logger.info(
        "Document extracted",
        extra={"document_id": str(document.id), "document_type": document.document_type},
    )
    return extraction


def get_extraction(db: Session, user: User, document_id: uuid.UUID) -> Extraction:
    document = get_document(db, user, document_id)
    if document.extraction is None:
        raise NotFoundError("Document has not been extracted yet", code="not_extracted")
    return document.extraction


def correct_extraction(db: Session, user: User, document_id: uuid.UUID, data: dict) -> Extraction:
    """Replace extracted data with a user-reviewed version, validated against the type schema."""
    extraction = get_extraction(db, user, document_id)
    schema = SCHEMAS_BY_TYPE[extraction.document_type]
    try:
        validated = schema.model_validate(data)
    except ValidationError as exc:
        raise InvalidInputError(
            f"Invalid {extraction.document_type} data",
            code="validation_error",
            errors=field_errors(exc),
        ) from exc
    extraction.data = validated.model_dump(mode="json")
    extraction.corrected_by_user = True
    db.commit()
    db.refresh(extraction)
    return extraction

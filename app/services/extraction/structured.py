"""LLM-based document classification and structured data extraction."""

import uuid

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.schemas.extraction import SCHEMAS_BY_TYPE, DocumentClassification
from app.services import llm

# Keeps prompts within a predictable token budget for long documents.
MAX_TEXT_CHARS = 20_000

CLASSIFY_PROMPT = (
    "You classify business documents. Given the document text, return its type: "
    "invoice, receipt, contract, id_document, or other."
)

EXTRACT_PROMPT = (
    "You extract structured data from a {document_type} document. "
    "Use only information present in the text. Use null for missing values. "
    "Dates must be ISO 8601 (YYYY-MM-DD). Amounts must be plain numbers."
)


def classify(db: Session, user_id: uuid.UUID | None, text: str) -> DocumentClassification:
    return llm.parse_structured(
        db,
        user_id,
        "classify_document",
        [
            {"role": "system", "content": CLASSIFY_PROMPT},
            {"role": "user", "content": text[:MAX_TEXT_CHARS]},
        ],
        DocumentClassification,
    )


def extract(db: Session, user_id: uuid.UUID | None, text: str, document_type: str) -> BaseModel:
    return llm.parse_structured(
        db,
        user_id,
        "extract_document",
        [
            {"role": "system", "content": EXTRACT_PROMPT.format(document_type=document_type)},
            {"role": "user", "content": text[:MAX_TEXT_CHARS]},
        ],
        SCHEMAS_BY_TYPE[document_type],
    )

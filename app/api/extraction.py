import uuid

from fastapi import APIRouter

from app.core.deps import CurrentUser, DbSession
from app.schemas.extraction import ExtractionResponse, ExtractionUpdate
from app.services import quota
from app.services.extraction import service as extraction_service

router = APIRouter(prefix="/documents", tags=["extraction"])


@router.post("/{document_id}/extract", response_model=ExtractionResponse)
def extract_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession):
    quota.check_ai_quota(db, user)
    return extraction_service.run_extraction(db, user, document_id)


@router.get("/{document_id}/extraction", response_model=ExtractionResponse)
def get_extraction(document_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return extraction_service.get_extraction(db, user, document_id)


@router.put("/{document_id}/extraction", response_model=ExtractionResponse)
def correct_extraction(
    document_id: uuid.UUID, body: ExtractionUpdate, user: CurrentUser, db: DbSession
):
    """Save user-reviewed data. It is validated against the schema of the document type."""
    return extraction_service.correct_extraction(db, user, document_id, body.data)

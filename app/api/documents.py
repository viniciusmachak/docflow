import uuid

from fastapi import APIRouter, UploadFile, status

from app.api.common import PaginationParams, file_response
from app.core.config import get_settings
from app.core.deps import CurrentUser, DbSession
from app.core.errors import InvalidInputError
from app.schemas.document import DocumentResponse
from app.services import documents as document_service

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
def upload_document(file: UploadFile, user: CurrentUser, db: DbSession):
    max_bytes = get_settings().max_upload_bytes
    content = file.file.read(max_bytes + 1)  # read at most one byte past the limit
    if len(content) > max_bytes:
        raise InvalidInputError(
            f"File exceeds the {get_settings().max_upload_mb} MB limit", code="file_too_large"
        )
    return document_service.create_document(db, user, file.filename or "", content)


@router.get("", response_model=list[DocumentResponse])
def list_documents(user: CurrentUser, db: DbSession, page: PaginationParams):
    return document_service.list_documents(db, user, page.limit, page.offset)


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return document_service.get_document(db, user, document_id)


@router.get("/{document_id}/file")
def download_document(
    document_id: uuid.UUID, user: CurrentUser, db: DbSession, inline: bool = False
):
    document = document_service.get_document(db, user, document_id)
    return file_response(
        document.storage_path, document.content_type, document.original_filename, inline
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession):
    document_service.delete_document(db, user, document_id)

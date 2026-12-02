import uuid
from pathlib import PurePath

from sqlalchemy.orm import Session

from app.core import storage
from app.core.config import get_settings
from app.core.errors import InvalidInputError, NotFoundError
from app.models import Document, User
from app.repositories.scoping import get_owned, list_owned

ALLOWED_TYPES: dict[str, str] = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "tif": "image/tiff",
    "tiff": "image/tiff",
}

_MAGIC_BYTES: dict[str, tuple[bytes, ...]] = {
    "pdf": (b"%PDF",),
    "docx": (b"PK\x03\x04",),
    "png": (b"\x89PNG\r\n\x1a\n",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
    "tif": (b"II*\x00", b"MM\x00*"),
    "tiff": (b"II*\x00", b"MM\x00*"),
}


def validate_upload(filename: str, content: bytes) -> str:
    """Return the normalized extension, or raise if the file is not acceptable."""
    extension = PurePath(filename).suffix.lower().lstrip(".")
    if extension not in ALLOWED_TYPES:
        allowed = ", ".join(sorted(ALLOWED_TYPES))
        raise InvalidInputError(
            f"Unsupported file type '.{extension}'. Allowed: {allowed}",
            code="unsupported_file_type",
        )
    if not content:
        raise InvalidInputError("File is empty", code="file_empty")
    if len(content) > get_settings().max_upload_bytes:
        raise InvalidInputError(
            f"File exceeds the {get_settings().max_upload_mb} MB limit", code="file_too_large"
        )
    if not content.startswith(_MAGIC_BYTES[extension]):
        raise InvalidInputError(
            "File content does not match its extension", code="file_content_mismatch"
        )
    return extension


def create_document(db: Session, user: User, filename: str, content: bytes) -> Document:
    extension = validate_upload(filename, content)
    path = storage.save_file(content, extension, folder="uploads")
    document = Document(
        owner_id=user.id,
        original_filename=PurePath(filename).name[:255],
        extension=extension,
        content_type=ALLOWED_TYPES[extension],
        size_bytes=len(content),
        storage_path=path,
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    return document


def get_document(db: Session, user: User, document_id: uuid.UUID) -> Document:
    document = get_owned(db, Document, document_id, user)
    if document is None:
        raise NotFoundError("Document not found", code="document_not_found")
    return document


def list_documents(db: Session, user: User, limit: int, offset: int) -> list[Document]:
    return list_owned(db, Document, user, limit, offset)


def delete_document(db: Session, user: User, document_id: uuid.UUID) -> None:
    document = get_document(db, user, document_id)
    storage.delete_file(document.storage_path)
    db.delete(document)
    db.commit()

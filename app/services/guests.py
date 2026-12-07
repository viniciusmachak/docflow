"""Temporary guest accounts: one per visitor, deleted with their data when the session ends."""

import secrets
from datetime import timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core import storage
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.models import AgentTask, AIUsage, Document, Extraction, GeneratedDocument, User
from app.models.base import utcnow
from app.services.quota import WINDOW

GUEST_ROLE = "guest"


def create_guest_session(db: Session) -> str:
    """Create a fresh guest account and return its token, valid for the guest session."""
    purge_expired_guests(db)
    user = User(
        email=f"guest-{secrets.token_hex(8)}@guest.invalid",
        # Random secret nobody knows: guests can only enter through their token.
        password_hash=hash_password(secrets.token_urlsafe(32)),
        role=GUEST_ROLE,
    )
    db.add(user)
    db.commit()
    return create_access_token(str(user.id), get_settings().guest_session_hours * 60)


def purge_expired_guests(db: Session) -> int:
    """Delete guests whose session ended, with their documents, tasks and files.

    Waits one quota window past the session end so their AI calls still count
    against the shared guest limit until they leave it.
    """
    cutoff = utcnow() - timedelta(hours=get_settings().guest_session_hours) - WINDOW
    ids = list(db.scalars(select(User.id).where(User.role == GUEST_ROLE, User.created_at < cutoff)))
    if not ids:
        return 0
    paths = list(db.scalars(select(Document.storage_path).where(Document.owner_id.in_(ids))))
    paths += db.scalars(
        select(GeneratedDocument.storage_path).where(GeneratedDocument.owner_id.in_(ids))
    )
    owned_documents = select(Document.id).where(Document.owner_id.in_(ids))
    db.execute(delete(Extraction).where(Extraction.document_id.in_(owned_documents)))
    db.execute(delete(GeneratedDocument).where(GeneratedDocument.owner_id.in_(ids)))
    db.execute(delete(AgentTask).where(AgentTask.owner_id.in_(ids)))
    db.execute(delete(Document).where(Document.owner_id.in_(ids)))
    db.execute(update(AIUsage).where(AIUsage.user_id.in_(ids)).values(user_id=None))
    db.execute(delete(User).where(User.id.in_(ids)))
    db.commit()
    for path in paths:  # after the commit, so a failed commit never leaves rows without files
        storage.delete_file(path)
    return len(ids)

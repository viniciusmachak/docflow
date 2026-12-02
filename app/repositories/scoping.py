"""Ownership rules shared by repositories: users see their own records, admins see all."""

import uuid
from typing import TypeVar

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.models import User

T = TypeVar("T")


def owned_query(model: type[T], user: User) -> Select:
    query = select(model)
    if not user.is_admin:
        query = query.where(model.owner_id == user.id)
    return query


def get_owned(db: Session, model: type[T], record_id: uuid.UUID, user: User) -> T | None:
    return db.scalar(owned_query(model, user).where(model.id == record_id))


def list_owned(db: Session, model: type[T], user: User, limit: int, offset: int) -> list[T]:
    query = owned_query(model, user).order_by(model.created_at.desc()).limit(limit).offset(offset)
    return list(db.scalars(query))

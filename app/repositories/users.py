import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


def get_by_id(db: Session, user_id: str | uuid.UUID) -> User | None:
    try:
        return db.get(User, uuid.UUID(str(user_id)))
    except ValueError:
        return None


def get_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower()))


def create(db: Session, email: str, password_hash: str, role: str = "user") -> User:
    user = User(email=email.lower(), password_hash=password_hash, role=role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

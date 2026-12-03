from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ConflictError, NotFoundError
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.repositories import users as user_repo


class AuthenticationError(AppError):
    status_code = 401


class RegistrationDisabledError(AppError):
    status_code = 403


def register(db: Session, email: str, password: str) -> User:
    if not get_settings().allow_registration:
        raise RegistrationDisabledError("Registration is disabled", code="registration_disabled")
    if user_repo.get_by_email(db, email):
        raise ConflictError("Email is already registered", code="email_taken")
    return user_repo.create(db, email, hash_password(password))


def demo_login(db: Session) -> str:
    """Token for the shared demo account, without a password. Never for an admin account."""
    email = get_settings().demo_email
    user = user_repo.get_by_email(db, email) if email else None
    if user is None or not user.is_active or user.is_admin:
        raise NotFoundError("Guest access is not available", code="demo_disabled")
    return create_access_token(str(user.id))


def login(db: Session, email: str, password: str) -> str:
    user = user_repo.get_by_email(db, email)
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        raise AuthenticationError("Incorrect email or password", code="invalid_credentials")
    return create_access_token(str(user.id))

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.config import get_settings
from app.core.deps import CurrentUser, DbSession
from app.schemas.auth import RegisterRequest, TokenResponse, UserResponse
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/config")
def auth_config():
    """Public settings the login screen needs: whether to show sign-up and guest login."""
    settings = get_settings()
    return {
        "allow_registration": settings.allow_registration,
        "demo_login": bool(settings.demo_email),
    }


@router.post("/demo", response_model=TokenResponse)
def demo_login(db: DbSession):
    """Sign in as the shared demo account (DEMO_EMAIL). 404 when guest access is off."""
    return TokenResponse(access_token=auth_service.demo_login(db))


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: DbSession):
    return auth_service.register(db, body.email, body.password)


@router.post("/login", response_model=TokenResponse)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    """OAuth2 password flow: send `username` (email) and `password` as form data."""
    return TokenResponse(access_token=auth_service.login(db, form.username, form.password))


@router.get("/me", response_model=UserResponse)
def me(user: CurrentUser):
    return user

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
    """Public settings the login screen needs, e.g. whether to show the sign-up tab."""
    return {"allow_registration": get_settings().allow_registration}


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

"""Per-user limit on AI usage, counted from the ai_usage table (survives restarts)."""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import RateLimitError
from app.models import AIUsage, User
from app.models.base import utcnow

WINDOW = timedelta(hours=1)


def check_ai_quota(db: Session, user: User) -> None:
    """Raise RateLimitError once the user made `ai_calls_per_hour` LLM calls in the last hour.

    Guests also share one pool of `guest_ai_calls_per_hour`, since anyone can open more.
    """
    if user.is_admin:
        return
    settings = get_settings()
    _check(db, settings.ai_calls_per_hour, AIUsage.user_id == user.id)
    if user.is_guest:
        guests = select(User.id).where(User.role == "guest")
        _check(db, settings.guest_ai_calls_per_hour, AIUsage.user_id.in_(guests))


def _check(db: Session, limit: int, scope) -> None:
    if limit <= 0:
        return
    used = db.scalar(
        select(func.count())
        .select_from(AIUsage)
        .where(scope, AIUsage.created_at >= utcnow() - WINDOW)
    )
    if used >= limit:
        raise RateLimitError(
            f"AI usage limit of {limit} calls per hour reached. Try again later.",
            code="ai_rate_limited",
        )

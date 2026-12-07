"""Per-user limit on AI usage, counted from the ai_usage table (survives restarts)."""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import RateLimitError
from app.models import AIUsage, User
from app.models.base import utcnow

WINDOW = timedelta(hours=1)


def check_ai_quota(db: Session, user: User, reserved: bool = False) -> None:
    """Raise RateLimitError when one more LLM call would exceed the user's hourly limit.

    Guests also share one pool of `guest_ai_calls_per_hour`, since anyone can open more.
    `reserved` means the call being checked is already recorded in ai_usage.
    """
    if user.is_admin:
        return
    settings = get_settings()
    pending = 0 if reserved else 1
    _check(db, settings.ai_calls_per_hour, AIUsage.user_id == user.id, pending)
    if user.is_guest:
        guests = select(User.id).where(User.role == "guest")
        _check(db, settings.guest_ai_calls_per_hour, AIUsage.user_id.in_(guests), pending)


def reserve_ai_call(db: Session, usage: AIUsage) -> None:
    """Record an LLM call before it is made, then refuse it if it goes over a limit.

    Every LLM call passes here, so a request that makes many calls (an agent run) is
    limited call by call. Counting after the committed insert means concurrent calls
    always see each other: together they can never exceed the limit.
    """
    db.add(usage)
    db.commit()
    user = db.get(User, usage.user_id) if usage.user_id else None
    if user is None:
        return
    try:
        check_ai_quota(db, user, reserved=True)
    except RateLimitError:
        # Refused calls cost nothing, so they must not use up the quota either.
        db.delete(usage)
        db.commit()
        raise


def _check(db: Session, limit: int, scope, pending: int) -> None:
    if limit <= 0:
        return
    used = db.scalar(
        select(func.count())
        .select_from(AIUsage)
        .where(scope, AIUsage.created_at >= utcnow() - WINDOW)
    )
    if used + pending > limit:
        raise RateLimitError(
            f"AI usage limit of {limit} calls per hour reached. Try again later.",
            code="ai_rate_limited",
        )

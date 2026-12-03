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
    """Raise RateLimitError once the user made `ai_calls_per_hour` LLM calls in the last hour."""
    limit = get_settings().ai_calls_per_hour
    if limit <= 0 or user.is_admin:
        return
    used = db.scalar(
        select(func.count())
        .select_from(AIUsage)
        .where(AIUsage.user_id == user.id, AIUsage.created_at >= utcnow() - WINDOW)
    )
    if used >= limit:
        raise RateLimitError(
            f"AI usage limit of {limit} calls per hour reached. Try again later.",
            code="ai_rate_limited",
        )

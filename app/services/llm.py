"""Thin wrapper over the OpenAI client: timeouts, retries, and usage/cost tracking per call."""

import logging
import time
import uuid
from functools import lru_cache
from typing import Any, TypeVar

import openai
from openai import OpenAI
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ExternalServiceError
from app.models import AIUsage
from app.services import quota

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


@lru_cache
def get_client() -> OpenAI:
    settings = get_settings()
    if not settings.openai_api_key:
        raise ExternalServiceError("OPENAI_API_KEY is not configured", code="ai_not_configured")
    return OpenAI(
        api_key=settings.openai_api_key,
        timeout=settings.openai_timeout_seconds,
        max_retries=settings.openai_max_retries,
    )


def parse_structured(
    db: Session,
    user_id: uuid.UUID | None,
    operation: str,
    messages: list[dict[str, Any]],
    response_format: type[T],
) -> T:
    """Call the model with a Pydantic schema as the required output format."""
    response = _call(
        db,
        user_id,
        operation,
        lambda client, model: client.beta.chat.completions.parse(
            model=model, messages=messages, response_format=response_format, temperature=0
        ),
    )
    message = response.choices[0].message
    if message.refusal or message.parsed is None:
        raise ExternalServiceError(f"The model could not complete '{operation}'", code="ai_refused")
    return message.parsed


def chat_with_tools(
    db: Session,
    user_id: uuid.UUID | None,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
) -> Any:
    """Return the assistant message, which may contain tool calls."""
    response = _call(
        db,
        user_id,
        "agent_step",
        lambda client, model: client.chat.completions.create(
            model=model, messages=messages, tools=tools, temperature=0
        ),
    )
    return response.choices[0].message


def _call(db: Session, user_id: uuid.UUID | None, operation: str, request: Any) -> Any:
    client = get_client()
    model = get_settings().openai_model
    usage = AIUsage(user_id=user_id, operation=operation, model=model)
    quota.reserve_ai_call(db, usage)  # raises RateLimitError before anything is sent
    started = time.monotonic()
    try:
        response = request(client, model)
        if response.usage:
            usage.prompt_tokens = response.usage.prompt_tokens
            usage.completion_tokens = response.usage.completion_tokens
        return response
    except openai.OpenAIError as exc:
        usage.success = False
        usage.error = str(exc)[:1000]
        logger.error("LLM call failed", extra={"operation": operation, "error": usage.error})
        raise ExternalServiceError(
            "The AI service is unavailable, try again later", code="ai_unavailable"
        ) from exc
    finally:
        usage.latency_ms = int((time.monotonic() - started) * 1000)
        db.commit()

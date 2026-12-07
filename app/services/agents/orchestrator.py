"""Tool-calling loop: the model plans, tools execute, approval-gated actions pause the task."""

import json
import logging
from typing import Any

from app.core.config import get_settings
from app.core.errors import AppError, RateLimitError
from app.models.base import utcnow
from app.services import llm
from app.services.agents.tools import TOOLS, ToolContext
from app.services.generation import service as generation_service

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a document automation agent.
You can only act through the provided tools. Work step by step:
1. Inspect or extract the attached documents you need.
2. Pick the template that fits the user's request and check its required fields.
3. Map extracted data to the template fields. Never invent values that are not in the documents
   or the request; if required information is missing, stop and explain what is missing.
4. Call generate_document once the data is complete. It will be sent for human approval.
   Set `language` to the language of the user's request ("pt" or "en") unless they ask otherwise.
Use ISO 8601 dates (YYYY-MM-DD). Answer the user in the same language as their request."""


def run(ctx: ToolContext) -> None:
    """Advance the task until it completes, needs approval, or fails. Mutates ctx.task."""
    task = ctx.task
    attached = ", ".join(task.document_ids) or "none"
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"{task.request}\n\nAttached document ids: {attached}\n"
            f"Today's date: {utcnow().date().isoformat()}",
        },
    ]
    tool_schemas = [tool.openai_schema() for tool in TOOLS.values()]

    for _ in range(get_settings().agent_max_steps):
        message = llm.chat_with_tools(ctx.db, task.owner_id, messages, tool_schemas)
        if not message.tool_calls:
            task.status = "completed"
            task.result = {"summary": message.content}
            return

        messages.append(message.model_dump(exclude_none=True))
        for call in message.tool_calls:
            if _handle_tool_call(ctx, call, messages):
                return  # paused for approval

    task.status = "failed"
    task.error = "The agent reached the maximum number of steps without finishing"
    task.error_code = "agent_max_steps"


def _handle_tool_call(ctx: ToolContext, call: Any, messages: list[dict[str, Any]]) -> bool:
    """Execute one tool call. Returns True when the task was paused for approval."""
    name = call.function.name
    tool = TOOLS.get(name)
    arguments: dict[str, Any] = {}
    try:
        arguments = json.loads(call.function.arguments or "{}")
        if tool is None:
            raise AppError(f"Unknown tool '{name}'")
        if tool.requires_approval:
            # Validate now so the agent can fix bad data before a human ever sees it.
            generation_service.validate_template_data(
                arguments.get("template_name", ""), arguments.get("data", {})
            )
            ctx.task.pending_action = {"tool": name, "arguments": arguments}
            ctx.task.status = "awaiting_approval"
            _record(ctx, name, arguments, {"status": "awaiting_approval"})
            return True
        result = tool.handler(ctx, **arguments)
    except RateLimitError:
        raise  # out of AI quota: end the task instead of asking the model to work around it
    except (AppError, json.JSONDecodeError, TypeError) as exc:
        message = exc.message if isinstance(exc, AppError) else f"Invalid arguments: {exc}"
        result = {"error": message}
        if isinstance(exc, AppError) and exc.errors:
            result["fields"] = exc.errors  # lets the model fix exactly what is wrong

    _record(ctx, name, arguments, result)
    messages.append(
        {"role": "tool", "tool_call_id": call.id, "content": json.dumps(result, default=str)}
    )
    return False


def _record(ctx: ToolContext, tool: str, arguments: Any, result: dict[str, Any]) -> None:
    step = {"tool": tool, "arguments": arguments, "result": result, "at": utcnow().isoformat()}
    # Reassign so SQLAlchemy detects the change on the JSON column.
    ctx.task.steps = [*ctx.task.steps, step]
    ctx.db.commit()  # persist progress so clients can follow the task while it runs
    logger.info("Agent step", extra={"task_id": str(ctx.task.id), "tool": tool})

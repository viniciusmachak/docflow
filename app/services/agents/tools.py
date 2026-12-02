"""Predefined tools the agent may call. Nothing outside this registry is reachable by the agent.

Tools flagged `requires_approval` are never executed by the agent: the orchestrator pauses the
task and a human must approve the action through the API.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import ExternalServiceError, InvalidInputError
from app.models import AgentTask, User
from app.services import documents
from app.services.extraction import service as extraction_service
from app.services.generation import service as generation_service
from app.services.generation.templates import TEMPLATES


@dataclass
class ToolContext:
    db: Session
    user: User
    task: AgentTask

    def document_id(self, raw: str) -> uuid.UUID:
        """Agents may only touch documents explicitly attached to their task."""
        if raw not in self.task.document_ids:
            raise InvalidInputError(
                f"Document {raw} is not attached to this task", code="document_not_attached"
            )
        return uuid.UUID(raw)


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[..., dict[str, Any]]
    requires_approval: bool = False

    def openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def _document_summary(ctx: ToolContext, document_id: str) -> dict[str, Any]:
    document = documents.get_document(ctx.db, ctx.user, ctx.document_id(document_id))
    extraction = document.extraction
    return {
        "document_id": str(document.id),
        "filename": document.original_filename,
        "status": document.status,
        "document_type": document.document_type,
        "extracted_data": extraction.data if extraction else None,
    }


def get_document_info(ctx: ToolContext, document_id: str) -> dict[str, Any]:
    return _document_summary(ctx, document_id)


def extract_document(ctx: ToolContext, document_id: str) -> dict[str, Any]:
    target = ctx.document_id(document_id)
    try:
        extraction_service.run_extraction(ctx.db, ctx.user, target)
    except ExternalServiceError:
        # One retry for transient AI/OCR failures.
        extraction_service.run_extraction(ctx.db, ctx.user, target)
    return _document_summary(ctx, document_id)


def list_templates(ctx: ToolContext) -> dict[str, Any]:
    return {
        "templates": [
            {
                "name": t.name,
                "category": t.category,
                "description": t.description,
                "fields": t.schema.model_json_schema(),
            }
            for t in TEMPLATES.values()
        ]
    }


def validate_template_data(ctx: ToolContext, template_name: str, data: dict) -> dict[str, Any]:
    generation_service.validate_template_data(template_name, data)
    return {"valid": True}


def generate_document(
    ctx: ToolContext,
    template_name: str,
    data: dict,
    output_format: str = "pdf",
    language: str = "pt",
    style: str = "modern",
) -> dict[str, Any]:
    generated = generation_service.generate_document(
        ctx.db,
        ctx.user,
        template_name,
        data,
        output_format,
        agent_task_id=ctx.task.id,
        language=language,
        style=style,
    )
    return {
        "generated_document_id": str(generated.id),
        "format": generated.format,
        "template_name": generated.template_name,
    }


_DOCUMENT_ID_PARAMS = {
    "type": "object",
    "properties": {"document_id": {"type": "string", "description": "Attached document id"}},
    "required": ["document_id"],
    "additionalProperties": False,
}

_TEMPLATE_DATA_PARAMS = {
    "type": "object",
    "properties": {
        "template_name": {"type": "string"},
        "data": {"type": "object", "description": "Values for the template fields"},
    },
    "required": ["template_name", "data"],
}

TOOLS: dict[str, Tool] = {
    tool.name: tool
    for tool in (
        Tool(
            name="get_document_info",
            description="Get metadata and any previously extracted data for a document.",
            parameters=_DOCUMENT_ID_PARAMS,
            handler=get_document_info,
        ),
        Tool(
            name="extract_document",
            description="Read a document, identify its type and extract structured data.",
            parameters=_DOCUMENT_ID_PARAMS,
            handler=extract_document,
        ),
        Tool(
            name="list_templates",
            description="List document templates and the fields each one requires.",
            parameters={"type": "object", "properties": {}},
            handler=list_templates,
        ),
        Tool(
            name="validate_template_data",
            description="Check whether data satisfies a template's required fields.",
            parameters=_TEMPLATE_DATA_PARAMS,
            handler=validate_template_data,
        ),
        Tool(
            name="generate_document",
            description=(
                "Generate a document from a template. Requires human approval: the request is "
                "queued for review and is not executed immediately."
            ),
            parameters={
                **_TEMPLATE_DATA_PARAMS,
                "properties": {
                    **_TEMPLATE_DATA_PARAMS["properties"],
                    "output_format": {"type": "string", "enum": ["docx", "pdf"]},
                    "language": {
                        "type": "string",
                        "enum": ["pt", "en"],
                        "description": "Language of the generated document",
                    },
                    "style": {"type": "string", "enum": ["classic", "modern", "minimal"]},
                },
            },
            handler=generate_document,
            requires_approval=True,
        ),
    )
}

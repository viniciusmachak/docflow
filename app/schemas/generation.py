import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class TemplateResponse(BaseModel):
    name: str
    category: str
    description: str
    fields: dict
    example: dict


class GenerateRequest(BaseModel):
    template_name: str
    data: dict
    output_format: Literal["docx", "pdf"] = "pdf"
    language: Literal["pt", "en"] = "pt"
    style: Literal["classic", "modern", "minimal"] = "modern"


class GeneratedDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    template_name: str
    input_data: dict
    format: str
    language: str | None
    style: str | None
    source: str
    agent_task_id: uuid.UUID | None
    created_at: datetime

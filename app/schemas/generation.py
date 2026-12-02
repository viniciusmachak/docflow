import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class TemplateResponse(BaseModel):
    name: str
    description: str
    fields: dict


class GenerateRequest(BaseModel):
    template_name: str
    data: dict
    output_format: Literal["docx", "pdf"] = "pdf"


class GeneratedDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    template_name: str
    input_data: dict
    format: str
    source: str
    agent_task_id: uuid.UUID | None
    created_at: datetime

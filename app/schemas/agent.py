import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AgentExecuteRequest(BaseModel):
    request: str = Field(min_length=3, max_length=4000)
    document_ids: list[uuid.UUID] = Field(default=[], max_length=20)


class AgentApprovalRequest(BaseModel):
    approved: bool
    comment: str | None = Field(default=None, max_length=2000)


class AgentTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    request: str
    document_ids: list[str]
    status: str
    steps: list[dict]
    pending_action: dict | None
    result: dict | None
    error: str | None
    error_code: str | None
    attempts: int
    reviewer_comment: str | None
    created_at: datetime
    updated_at: datetime

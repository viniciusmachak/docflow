import uuid

from sqlalchemy import JSON, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import IdMixin


class GeneratedDocument(IdMixin, Base):
    __tablename__ = "generated_documents"

    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True)
    template_name: Mapped[str] = mapped_column(String(100))
    input_data: Mapped[dict] = mapped_column(JSON)
    format: Mapped[str] = mapped_column(String(10))
    language: Mapped[str | None] = mapped_column(String(5), nullable=True)
    style: Mapped[str | None] = mapped_column(String(20), nullable=True)
    storage_path: Mapped[str] = mapped_column(String(255))
    source: Mapped[str] = mapped_column(String(20), default="user")
    agent_task_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("agent_tasks.id"), nullable=True
    )

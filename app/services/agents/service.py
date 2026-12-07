import logging
import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core import database, storage
from app.core.errors import AppError, ConflictError, ExternalServiceError, NotFoundError
from app.models import AgentTask, GeneratedDocument, User
from app.repositories import users as user_repo
from app.repositories.scoping import get_owned, list_owned
from app.services import documents
from app.services.agents import orchestrator
from app.services.agents.tools import TOOLS, ToolContext

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 2


def create_task(db: Session, user: User, request: str, document_ids: list[uuid.UUID]) -> AgentTask:
    for document_id in document_ids:
        documents.get_document(db, user, document_id)  # ownership check
    task = AgentTask(
        owner_id=user.id,
        request=request,
        document_ids=[str(document_id) for document_id in dict.fromkeys(document_ids)],
        steps=[],
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def run_task(task_id: uuid.UUID) -> None:
    """Background entry point: uses its own session because the request session is closed."""
    with database.SessionLocal() as db:
        task = db.get(AgentTask, task_id)
        user = user_repo.get_by_id(db, task.owner_id) if task else None
        if task is None or user is None:
            logger.error("Agent task not found", extra={"task_id": str(task_id)})
            return
        _execute_with_retries(db, task, user)


def _execute_with_retries(db: Session, task: AgentTask, user: User) -> None:
    while task.attempts < MAX_ATTEMPTS:
        task.attempts += 1
        task.status = "running"
        task.steps = []
        task.error = None
        task.error_code = None
        db.commit()
        try:
            orchestrator.run(ToolContext(db=db, user=user, task=task))
            db.commit()
            return
        except ExternalServiceError as exc:
            db.rollback()
            task.error = exc.message
            task.error_code = exc.code
            logger.warning(
                "Agent attempt failed", extra={"task_id": str(task.id), "attempt": task.attempts}
            )
        except Exception as exc:
            db.rollback()
            logger.exception("Agent task crashed", extra={"task_id": str(task.id)})
            task.error = exc.message if isinstance(exc, AppError) else "Unexpected error"
            task.error_code = exc.code if isinstance(exc, AppError) else "internal_error"
            break
    task.status = "failed"
    db.commit()


def fail_interrupted_tasks(db: Session) -> int:
    """Mark tasks left pending or running by a previous process as failed.

    Tasks run in-process, so a restart or deploy kills them without a trace. Call once at
    startup, before this process starts any task: whatever is still active is orphaned.
    """
    result = db.execute(
        update(AgentTask)
        .where(AgentTask.status.in_(("pending", "running")))
        .values(
            status="failed",
            error="The server restarted while the task was running",
            error_code="task_interrupted",
        )
    )
    db.commit()
    return result.rowcount


def get_task(db: Session, user: User, task_id: uuid.UUID) -> AgentTask:
    task = get_owned(db, AgentTask, task_id, user)
    if task is None:
        raise NotFoundError("Agent task not found", code="task_not_found")
    return task


def list_tasks(db: Session, user: User, limit: int, offset: int) -> list[AgentTask]:
    return list_owned(db, AgentTask, user, limit, offset)


def delete_task(db: Session, user: User, task_id: uuid.UUID) -> None:
    """Delete a task's history, with the documents it generated (they hold the extracted data)."""
    task = get_task(db, user, task_id)
    if task.status in ("pending", "running"):
        # The background worker still holds this row; deleting it now would race with it.
        raise ConflictError("Task is still running", code="task_still_running")
    generated = list(
        db.scalars(select(GeneratedDocument).where(GeneratedDocument.agent_task_id == task.id))
    )
    paths = [document.storage_path for document in generated]
    for document in generated:
        db.delete(document)
    db.flush()  # no ORM relationship orders these deletes, so remove the referencing rows first
    db.delete(task)
    db.commit()
    for path in paths:  # after the commit, so a failed commit never leaves rows without files
        storage.delete_file(path)


def review_task(
    db: Session, user: User, task_id: uuid.UUID, approved: bool, comment: str | None
) -> AgentTask:
    """Human decision on the action the agent proposed. Approval executes it."""
    task = get_task(db, user, task_id)
    if task.status != "awaiting_approval" or not task.pending_action:
        raise ConflictError(
            f"Task is not awaiting approval (status: {task.status})",
            code="task_not_awaiting_approval",
        )

    task.reviewer_comment = comment
    if not approved:
        task.status = "rejected"
        db.commit()
        return task

    owner = user_repo.get_by_id(db, task.owner_id)
    action = task.pending_action
    tool = TOOLS[action["tool"]]
    try:
        result = tool.handler(ToolContext(db=db, user=owner, task=task), **action["arguments"])
    except AppError as exc:
        task.status = "failed"
        task.error = exc.message
        task.error_code = exc.code
        db.commit()
        raise
    task.status = "completed"
    task.result = result
    task.pending_action = None
    db.commit()
    db.refresh(task)
    return task

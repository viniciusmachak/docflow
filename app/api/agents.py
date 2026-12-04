import uuid

from fastapi import APIRouter, BackgroundTasks, status

from app.api.common import PaginationParams
from app.core.deps import CurrentUser, DbSession
from app.schemas.agent import AgentApprovalRequest, AgentExecuteRequest, AgentTaskResponse
from app.services import quota
from app.services.agents import service as agent_service

router = APIRouter(prefix="/agents", tags=["agents"])


@router.post("/execute", response_model=AgentTaskResponse, status_code=status.HTTP_202_ACCEPTED)
def execute(
    body: AgentExecuteRequest, user: CurrentUser, db: DbSession, background: BackgroundTasks
):
    """Start an agent workflow. Poll GET /agents/tasks/{id} for progress."""
    quota.check_ai_quota(db, user)
    task = agent_service.create_task(db, user, body.request, body.document_ids)
    background.add_task(agent_service.run_task, task.id)
    return task


@router.get("/tasks", response_model=list[AgentTaskResponse])
def list_tasks(user: CurrentUser, db: DbSession, page: PaginationParams):
    return agent_service.list_tasks(db, user, page.limit, page.offset)


@router.get("/tasks/{task_id}", response_model=AgentTaskResponse)
def get_task(task_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return agent_service.get_task(db, user, task_id)


@router.post("/tasks/{task_id}/approve", response_model=AgentTaskResponse)
def approve(task_id: uuid.UUID, body: AgentApprovalRequest, user: CurrentUser, db: DbSession):
    """Approve (executes the pending action) or reject the action proposed by the agent."""
    return agent_service.review_task(db, user, task_id, body.approved, body.comment)


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: uuid.UUID, user: CurrentUser, db: DbSession):
    """Delete the task and the documents it generated. 409 while the task is still running."""
    agent_service.delete_task(db, user, task_id)

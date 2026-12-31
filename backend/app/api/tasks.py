from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import AuthPrincipal, get_db, require_admin, require_auth
from app.services import tracker_service
from app.services.tracker_service import (
    DuplicateEntityError,
    ForbiddenTaskError,
    InvalidInputError,
    UnknownEntityError,
    UnknownProjectError,
    UnknownTaskError,
)

router = APIRouter(tags=["tasks"])

TaskStatus = Literal["todo", "in_progress", "qa", "done"]


def _actor_kwargs(principal: AuthPrincipal) -> dict:
    if principal.kind == "mcp" or principal.role == "admin":
        return {"actor_role": "admin", "actor_member_id": None, "actor_team_id": None}
    return {
        "actor_role": principal.role or "ai_intern",
        "actor_member_id": principal.member_id,
        "actor_team_id": principal.team_id,
    }


class TaskCreate(BaseModel):
    project_id: int
    title: str
    due_date: date
    owner: str | None = None
    status: TaskStatus = "todo"


class TaskOut(BaseModel):
    id: int
    title: str
    status: TaskStatus
    due_date: date
    client: str
    project: str
    owner: str | None
    team: str | None = None
    allowed_statuses: list[TaskStatus] = []


class TaskStatusPatch(BaseModel):
    status: TaskStatus


class TaskDueDatePatch(BaseModel):
    due_date: date


class TaskOwnerPatch(BaseModel):
    owner_id: int | None


class TaskStatusUpdateOut(BaseModel):
    task_id: int
    old_status: TaskStatus
    new_status: TaskStatus
    redirected_to_qa: bool = False
    message: str | None = None


class TaskDueDateUpdateOut(BaseModel):
    task_id: int
    old_due_date: date
    new_due_date: date


class TaskOwnerUpdateOut(BaseModel):
    task_id: int
    old_owner_id: int | None
    new_owner_id: int | None
    old_status: TaskStatus
    new_status: TaskStatus


class TaskDeleteOut(BaseModel):
    task_id: int
    title: str
    client: str
    project: str
    confirmation_required: bool
    deleted: bool


class TaskListResponse(BaseModel):
    items: list[TaskOut]
    total: int
    counts_per_client: dict[str, int]
    truncated: bool
    today: date


@router.post("/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def post_task(
    body: TaskCreate,
    principal: AuthPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TaskOut:
    """Create a task for an existing project."""
    try:
        task = tracker_service.create_task(
            db,
            project_id=body.project_id,
            title=body.title,
            due_date=body.due_date,
            owner_name=body.owner,
            status=body.status,
        )
    except InvalidInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except UnknownEntityError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except UnknownProjectError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except DuplicateEntityError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return TaskOut(
        id=task.id,
        title=task.title,
        status=task.status,
        due_date=task.due_date,
        client=task.project.client.name,
        project=task.project.name,
        owner=task.owner.name if task.owner else None,
        team=task.owner.team.name if task.owner and task.owner.team else None,
        allowed_statuses=tracker_service.get_allowed_statuses(task, **_actor_kwargs(principal)),
    )


@router.patch("/tasks/{task_id}/status", response_model=TaskStatusUpdateOut)
def patch_task_status(
    task_id: int,
    body: TaskStatusPatch,
    principal: AuthPrincipal = Depends(require_auth),
    db: Session = Depends(get_db),
) -> TaskStatusUpdateOut:
    """Update a task's status following role, team, and QA review rules."""
    try:
        result = tracker_service.update_task_status(
            db,
            task_id,
            body.status,
            **_actor_kwargs(principal),
        )
    except InvalidInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except UnknownTaskError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ForbiddenTaskError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    return TaskStatusUpdateOut(**result)


@router.patch("/tasks/{task_id}/due-date", response_model=TaskDueDateUpdateOut)
def patch_task_due_date(
    task_id: int,
    body: TaskDueDatePatch,
    _: AuthPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TaskDueDateUpdateOut:
    """Update a task's due date and return its old and new values."""
    try:
        result = tracker_service.update_task_due_date(db, task_id, body.due_date)
    except UnknownTaskError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return TaskDueDateUpdateOut(**result)


@router.patch("/tasks/{task_id}/owner", response_model=TaskOwnerUpdateOut)
def patch_task_owner(
    task_id: int,
    body: TaskOwnerPatch,
    _: AuthPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TaskOwnerUpdateOut:
    """Assign an active team member to a task, or clear its owner."""
    try:
        result = tracker_service.update_task_owner(db, task_id, body.owner_id)
    except UnknownTaskError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnknownEntityError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return TaskOwnerUpdateOut(**result)


@router.delete("/tasks/{task_id}", response_model=TaskDeleteOut)
def delete_task(
    task_id: int,
    confirm: bool = Query(default=False),
    _: AuthPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TaskDeleteOut:
    """Delete a task only after explicit confirmation."""
    try:
        result = tracker_service.delete_task(db, task_id, confirm=confirm)
    except UnknownTaskError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if result["confirmation_required"]:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=result)
    return TaskDeleteOut(**result)


@router.get("/tasks", response_model=TaskListResponse)
def get_tasks(
    client: str | None = Query(default=None),
    owner: str | None = Query(default=None),
    team: str | None = Query(default=None),
    task_status: TaskStatus | None = Query(default=None, alias="status"),
    due: Literal["overdue", "this_week", "calendar_week"] | None = Query(default=None),
    search: str | None = Query(default=None),
    pending_review: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    principal: AuthPrincipal = Depends(require_auth),
    db: Session = Depends(get_db),
) -> TaskListResponse:
    """List tasks with role visibility, team/QA filters, IST date rules, and full counts."""
    try:
        result = tracker_service.list_tasks(
            db,
            client_name=client,
            owner_name=owner,
            team_name=team,
            status=task_status,
            due=due,
            search=search,
            pending_review=pending_review,
            limit=limit,
            **_actor_kwargs(principal),
        )
    except UnknownEntityError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return TaskListResponse(**result)

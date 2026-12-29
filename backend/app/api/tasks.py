from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import AuthPrincipal, get_db, require_auth
from app.services import tracker_service
from app.services.tracker_service import UnknownEntityError

router = APIRouter(tags=["tasks"])


class TaskOut(BaseModel):
    id: int
    title: str
    status: str
    due_date: date
    client: str
    project: str
    owner: str | None


class TaskListResponse(BaseModel):
    items: list[TaskOut]
    total: int
    counts_per_client: dict[str, int]
    truncated: bool
    today: date


@router.get("/tasks", response_model=TaskListResponse)
def get_tasks(
    client: str | None = Query(default=None),
    owner: str | None = Query(default=None),
    task_status: Literal["todo", "in_progress", "done"] | None = Query(
        default=None, alias="status"
    ),
    due: Literal["overdue", "this_week"] | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    _: AuthPrincipal = Depends(require_auth),
    db: Session = Depends(get_db),
) -> TaskListResponse:
    """List tasks with optional filters, IST date rules, and full counts per client."""
    try:
        result = tracker_service.list_tasks(
            db,
            client_name=client,
            owner_name=owner,
            status=task_status,
            due=due,
            search=search,
            limit=limit,
        )
    except UnknownEntityError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return TaskListResponse(**result)

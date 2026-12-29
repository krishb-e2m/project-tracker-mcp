from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import AuthPrincipal, get_db, require_auth
from app.services import tracker_service
from app.services.tracker_service import UnknownEntityError

router = APIRouter(tags=["projects"])


class ProjectOut(BaseModel):
    id: int
    client_id: int
    client: str
    name: str
    created_at: datetime


@router.get("/projects", response_model=list[ProjectOut])
def get_projects(
    client: str | None = Query(default=None),
    _: AuthPrincipal = Depends(require_auth),
    db: Session = Depends(get_db),
) -> list[ProjectOut]:
    """List projects, optionally filtered by client name."""
    try:
        projects = tracker_service.list_projects(db, client_name=client)
    except UnknownEntityError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return [
        ProjectOut(
            id=p.id,
            client_id=p.client_id,
            client=p.client.name,
            name=p.name,
            created_at=p.created_at,
        )
        for p in projects
    ]

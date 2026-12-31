from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthPrincipal, get_db, require_admin
from app.models import Team

router = APIRouter(tags=["teams"])


class TeamOut(BaseModel):
    id: int
    name: str
    created_at: datetime


@router.get("/teams", response_model=list[TeamOut])
def list_teams(
    _: AuthPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[TeamOut]:
    """List all engineering teams ordered alphabetically."""
    teams = db.scalars(select(Team).order_by(Team.name)).all()
    return [TeamOut(id=t.id, name=t.name, created_at=t.created_at) for t in teams]

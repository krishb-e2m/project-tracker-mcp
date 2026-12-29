from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthPrincipal, get_db, require_auth
from app.models import TeamMember

router = APIRouter(tags=["team-members"])


class TeamMemberOut(BaseModel):
    id: int
    name: str
    email: str


@router.get("/team-members", response_model=list[TeamMemberOut])
def list_team_members(
    _: AuthPrincipal = Depends(require_auth),
    db: Session = Depends(get_db),
) -> list[TeamMemberOut]:
    """List team members without exposing password hashes."""
    members = db.scalars(select(TeamMember).order_by(TeamMember.id)).all()
    return [TeamMemberOut(id=m.id, name=m.name, email=m.email) for m in members]

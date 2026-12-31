from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import AuthPrincipal, get_db, require_auth
from app.config import get_settings
from app.models import TeamMember
from app.services.auth_service import authenticate_member, create_access_token

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


class TeamMemberOut(BaseModel):
    id: int
    name: str
    email: str


class CurrentUserOut(TeamMemberOut):
    role: str
    team_id: int | None
    team: str | None


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    member: TeamMemberOut


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    """Authenticate a team member and issue a signed JWT."""
    member = authenticate_member(db, body.email, body.password)
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = create_access_token(member, get_settings())
    return LoginResponse(
        access_token=token,
        member=TeamMemberOut(id=member.id, name=member.name, email=member.email),
    )


@router.get("/me", response_model=CurrentUserOut)
def get_current_user(
    principal: AuthPrincipal = Depends(require_auth),
    db: Session = Depends(get_db),
) -> CurrentUserOut:
    """Return the current JWT user's public profile, current role, and team."""
    if principal.kind != "user" or principal.member_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A user login is required",
        )
    member = db.scalar(
        select(TeamMember)
        .where(TeamMember.id == principal.member_id)
        .options(joinedload(TeamMember.team))
    )
    if member is None or not member.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inactive or unknown team member",
        )
    return CurrentUserOut(
        id=member.id,
        name=member.name,
        email=member.email,
        role=member.role,
        team_id=member.team_id,
        team=member.team.name if member.team else None,
    )

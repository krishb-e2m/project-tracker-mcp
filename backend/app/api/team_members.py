from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.deps import AuthPrincipal, Role, get_db, require_admin, require_admin_user
from app.models import Team, TeamMember
from app.services.auth_service import hash_password

router = APIRouter(tags=["team-members"])


class TeamMemberOut(BaseModel):
    id: int
    name: str
    email: str
    role: Role
    team_id: int | None
    team: str | None
    is_active: bool


class TeamMemberCreate(BaseModel):
    name: str
    email: str
    password: str = Field(min_length=8)
    role: Role = "ai_intern"
    team_id: int | None = None

    @field_validator("password")
    @classmethod
    def validate_password(cls, password: str) -> str:
        if len(password.strip()) < 8:
            raise ValueError("password must be at least 8 characters")
        if len(password.encode("utf-8")) > 72:
            raise ValueError("password cannot exceed bcrypt's 72-byte limit")
        return password


class TeamMemberPatch(BaseModel):
    is_active: bool | None = None
    role: Role | None = None
    team_id: int | None = None


def _public_member(member: TeamMember) -> TeamMemberOut:
    return TeamMemberOut(
        id=member.id,
        name=member.name,
        email=member.email,
        role=member.role,
        team_id=member.team_id,
        team=member.team.name if member.team else None,
        is_active=member.is_active,
    )


def _validate_role_and_team(db: Session, role: str, team_id: int | None) -> Team | None:
    if role == "admin":
        if team_id is not None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Admin accounts must not belong to a team",
            )
        return None
    if team_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Non-admin team members must belong to a team",
        )
    team = db.get(Team, team_id)
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown team_id '{team_id}'",
        )
    return team


@router.get("/team-members", response_model=list[TeamMemberOut])
def list_team_members(
    _: AuthPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[TeamMemberOut]:
    """List team members without exposing password hashes."""
    members = db.scalars(
        select(TeamMember).options(joinedload(TeamMember.team)).order_by(TeamMember.id)
    ).all()
    return [_public_member(member) for member in members]


@router.post(
    "/team-members",
    response_model=TeamMemberOut,
    status_code=status.HTTP_201_CREATED,
)
def create_team_member(
    body: TeamMemberCreate,
    _: AuthPrincipal = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> TeamMemberOut:
    """Create a team member account; only an admin user can manage accounts."""
    name = body.name.strip()
    email = body.email.strip().lower()
    if not name or not email:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="name and email cannot be blank",
        )

    team = _validate_role_and_team(db, body.role, body.team_id)

    member = TeamMember(
        name=name,
        email=email,
        password_hash=hash_password(body.password),
        role=body.role,
        team_id=team.id if team else None,
        is_active=True,
    )
    db.add(member)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        diagnostic = getattr(exc.orig, "diag", None)
        if getattr(diagnostic, "constraint_name", None) == "uq_team_members_email_lower":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A team member with this email already exists",
            ) from exc
        raise
    db.refresh(member)
    member.team = team
    return _public_member(member)


@router.patch("/team-members/{member_id}", response_model=TeamMemberOut)
def update_team_member(
    member_id: int,
    body: TeamMemberPatch,
    _: AuthPrincipal = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> TeamMemberOut:
    """Update a member's role, team, or active status; admin accounts cannot be deactivated."""
    member = db.scalar(
        select(TeamMember)
        .where(TeamMember.id == member_id)
        .options(joinedload(TeamMember.team))
    )
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown team_member_id '{member_id}'",
        )

    fields_set = body.model_fields_set
    new_role = body.role if "role" in fields_set and body.role is not None else member.role
    if "team_id" in fields_set:
        new_team_id = body.team_id
    elif new_role == "admin":
        new_team_id = None
    else:
        new_team_id = member.team_id
    new_is_active = (
        body.is_active
        if "is_active" in fields_set and body.is_active is not None
        else member.is_active
    )

    if member.role == "admin" and not new_is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin accounts cannot be deactivated",
        )
    if new_role == "admin" and not new_is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin accounts cannot be deactivated",
        )

    team = _validate_role_and_team(db, new_role, new_team_id)

    member.role = new_role
    member.team_id = team.id if team else None
    member.is_active = new_is_active
    db.commit()
    db.refresh(member)
    member.team = team
    return _public_member(member)

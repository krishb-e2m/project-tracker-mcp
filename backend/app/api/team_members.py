from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import AuthPrincipal, get_db, require_admin, require_admin_user
from app.models import TeamMember
from app.services.auth_service import hash_password

router = APIRouter(tags=["team-members"])


class TeamMemberOut(BaseModel):
    id: int
    name: str
    email: str
    role: Literal["admin", "member"]
    is_active: bool


class TeamMemberCreate(BaseModel):
    name: str
    email: str
    password: str = Field(min_length=8)

    @field_validator("password")
    @classmethod
    def validate_password(cls, password: str) -> str:
        if len(password.strip()) < 8:
            raise ValueError("password must be at least 8 characters")
        if len(password.encode("utf-8")) > 72:
            raise ValueError("password cannot exceed bcrypt's 72-byte limit")
        return password


class TeamMemberActivationPatch(BaseModel):
    is_active: bool


def _public_member(member: TeamMember) -> TeamMemberOut:
    return TeamMemberOut(
        id=member.id,
        name=member.name,
        email=member.email,
        role=member.role,
        is_active=member.is_active,
    )


@router.get("/team-members", response_model=list[TeamMemberOut])
def list_team_members(
    _: AuthPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[TeamMemberOut]:
    """List team members without exposing password hashes."""
    members = db.scalars(select(TeamMember).order_by(TeamMember.id)).all()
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
    """Create an active team member account; only an admin user can manage accounts."""
    name = body.name.strip()
    email = body.email.strip().lower()
    if not name or not email:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="name and email cannot be blank",
        )

    member = TeamMember(
        name=name,
        email=email,
        password_hash=hash_password(body.password),
        role="member",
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
    return _public_member(member)


@router.patch("/team-members/{member_id}", response_model=TeamMemberOut)
def set_team_member_active(
    member_id: int,
    body: TeamMemberActivationPatch,
    _: AuthPrincipal = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> TeamMemberOut:
    """Activate or deactivate a member account; admin accounts cannot be deactivated."""
    member = db.get(TeamMember, member_id)
    if member is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown team_member_id '{member_id}'",
        )
    if member.role == "admin" and not body.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin accounts cannot be deactivated",
        )
    member.is_active = body.is_active
    db.commit()
    db.refresh(member)
    return _public_member(member)

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import AuthPrincipal, get_db, require_auth, require_user_jwt
from app.config import get_settings
from app.models import TeamMember
from app.services.auth_service import (
    authenticate_member,
    create_access_token,
    get_active_mcp_key,
    issue_personal_mcp_key,
    revoke_personal_mcp_key,
)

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


class McpKeyStatusOut(BaseModel):
    has_key: bool
    key_prefix: str | None = None
    created_at: datetime | None = None
    last_used_at: datetime | None = None


class McpKeyIssuedOut(BaseModel):
    key: str
    key_prefix: str
    created_at: datetime
    last_used_at: datetime | None = None


class McpKeyRevokedOut(BaseModel):
    revoked: bool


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
    """Return the authenticated user's public profile, role, and team (JWT or personal key)."""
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


@router.get("/mcp-key", response_model=McpKeyStatusOut)
def get_mcp_key_status(
    principal: AuthPrincipal = Depends(require_user_jwt),
    db: Session = Depends(get_db),
) -> McpKeyStatusOut:
    """Return metadata for the signed-in user's active personal MCP key (JWT only)."""
    mcp_key = get_active_mcp_key(db, principal.member_id)
    if mcp_key is None:
        return McpKeyStatusOut(has_key=False)
    return McpKeyStatusOut(
        has_key=True,
        key_prefix=mcp_key.key_prefix,
        created_at=mcp_key.created_at,
        last_used_at=mcp_key.last_used_at,
    )


@router.post("/mcp-key", response_model=McpKeyIssuedOut)
def generate_mcp_key(
    principal: AuthPrincipal = Depends(require_user_jwt),
    db: Session = Depends(get_db),
) -> McpKeyIssuedOut:
    """Generate or regenerate a personal MCP key; the plaintext value is returned once."""
    raw_key, mcp_key = issue_personal_mcp_key(db, principal.member_id)
    return McpKeyIssuedOut(
        key=raw_key,
        key_prefix=mcp_key.key_prefix,
        created_at=mcp_key.created_at,
        last_used_at=mcp_key.last_used_at,
    )


@router.delete("/mcp-key", response_model=McpKeyRevokedOut)
def revoke_mcp_key(
    principal: AuthPrincipal = Depends(require_user_jwt),
    db: Session = Depends(get_db),
) -> McpKeyRevokedOut:
    """Revoke the signed-in user's active personal MCP key (JWT only)."""
    revoked = revoke_personal_mcp_key(db, principal.member_id)
    return McpKeyRevokedOut(revoked=revoked)

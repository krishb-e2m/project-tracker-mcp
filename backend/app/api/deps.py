from collections.abc import Generator
from dataclasses import dataclass
from typing import Literal

import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import TeamMember
from app.services.auth_service import (
    MCP_KEY_PREFIX,
    authenticate_personal_key,
    decode_access_token,
)

Role = Literal["admin", "ai_engineer", "associate_ai_engineer", "ai_intern"]


@dataclass(frozen=True)
class AuthPrincipal:
    """Authenticated caller identity, either a web JWT login or a personal MCP key."""

    kind: Literal["user", "personal_key"]
    member_id: int
    email: str
    role: Role
    team_id: int | None = None


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request."""
    with SessionLocal() as session:
        yield session


def require_auth(
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
) -> AuthPrincipal:
    """Authenticate a request via Bearer JWT or Bearer personal MCP key."""
    if authorization is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header",
        )

    if token.startswith(MCP_KEY_PREFIX):
        member = authenticate_personal_key(db, token)
        if member is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or revoked MCP key",
            )
        return AuthPrincipal(
            kind="personal_key",
            member_id=member.id,
            email=member.email,
            role=member.role,
            team_id=member.team_id,
        )

    settings = get_settings()
    try:
        payload = decode_access_token(token, settings)
        member_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from exc

    member = db.get(TeamMember, member_id)
    if member is None or not member.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inactive or unknown team member",
        )
    return AuthPrincipal(
        kind="user",
        member_id=member.id,
        email=member.email,
        role=member.role,
        team_id=member.team_id,
    )


def require_user_jwt(principal: AuthPrincipal = Depends(require_auth)) -> AuthPrincipal:
    """Allow only a web login authenticated by a JWT (not a personal MCP key)."""
    if principal.kind == "user":
        return principal
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Web login (JWT) required",
    )


def require_admin(principal: AuthPrincipal = Depends(require_auth)) -> AuthPrincipal:
    """Allow admin users (via JWT or personal MCP key)."""
    if principal.role == "admin":
        return principal
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")


def require_admin_user(principal: AuthPrincipal = Depends(require_auth)) -> AuthPrincipal:
    """Allow only an admin authenticated by a web login JWT."""
    if principal.kind == "user" and principal.role == "admin":
        return principal
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin user access required")


AuthDep = Depends(require_auth)
DbDep = Depends(get_db)

import hmac
from collections.abc import Generator
from dataclasses import dataclass
from typing import Literal

import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import TeamMember
from app.services.auth_service import decode_access_token

Role = Literal["admin", "ai_engineer", "associate_ai_engineer", "ai_intern"]


@dataclass(frozen=True)
class AuthPrincipal:
    """Authenticated caller identity, either a logged-in web user or the MCP server."""

    kind: Literal["user", "mcp"]
    member_id: int | None = None
    email: str | None = None
    role: Role | None = None
    team_id: int | None = None


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request."""
    with SessionLocal() as session:
        yield session


def require_auth(
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> AuthPrincipal:
    """Authenticate a request via Bearer JWT or X-API-Key header."""
    settings = get_settings()

    if x_api_key is not None:
        if hmac.compare_digest(x_api_key, settings.mcp_api_key):
            return AuthPrincipal(kind="mcp", role="admin")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )

    if authorization is not None:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authorization header",
            )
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

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
    )


def require_admin(principal: AuthPrincipal = Depends(require_auth)) -> AuthPrincipal:
    """Allow the API key and admin users, rejecting non-admin members."""
    if principal.kind == "mcp" or principal.role == "admin":
        return principal
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")


def require_admin_user(principal: AuthPrincipal = Depends(require_auth)) -> AuthPrincipal:
    """Allow only an admin authenticated by a team-member JWT."""
    if principal.kind == "user" and principal.role == "admin":
        return principal
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin user access required")


AuthDep = Depends(require_auth)
DbDep = Depends(get_db)

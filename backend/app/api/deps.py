import hmac
from collections.abc import Generator
from dataclasses import dataclass
from typing import Literal

import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.services.auth_service import decode_access_token


@dataclass(frozen=True)
class AuthPrincipal:
    """Authenticated caller identity, either a logged-in web user or the MCP server."""

    kind: Literal["user", "mcp"]
    member_id: int | None = None
    email: str | None = None


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request."""
    with SessionLocal() as session:
        yield session


def require_auth(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> AuthPrincipal:
    """Authenticate a request via Bearer JWT or X-API-Key header."""
    settings = get_settings()

    if x_api_key is not None:
        if hmac.compare_digest(x_api_key, settings.mcp_api_key):
            return AuthPrincipal(kind="mcp")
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
        return AuthPrincipal(kind="user", member_id=member_id, email=payload.get("email"))

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
    )


AuthDep = Depends(require_auth)
DbDep = Depends(get_db)

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import TeamMember


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))


def create_access_token(member: TeamMember, settings: Settings) -> str:
    """Create a signed JWT access token with an expiration claim."""
    now = datetime.now(UTC)
    payload = {
        "sub": str(member.id),
        "email": member.email,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_access_token(token: str, settings: Settings) -> dict:
    """Decode and validate a JWT access token, raising jwt.InvalidTokenError on failure."""
    return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])


def authenticate_member(db: Session, email: str, password: str) -> TeamMember | None:
    """Return the matching TeamMember when email and password are valid, else None."""
    normalized_email = email.strip().lower()
    if not normalized_email or not password:
        return None
    member = db.scalar(
        select(TeamMember).where(func.lower(TeamMember.email) == normalized_email)
    )
    if member is None:
        return None
    if not member.is_active:
        return None
    if not verify_password(password, member.password_hash):
        return None
    return member

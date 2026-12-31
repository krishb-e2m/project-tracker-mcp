import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import McpKey, TeamMember

MCP_KEY_PREFIX = "ptm_"


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))


def hash_mcp_key(raw_key: str) -> str:
    """Return a SHA-256 hex digest of a high-entropy personal MCP key."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def generate_personal_mcp_key() -> tuple[str, str, str]:
    """Generate a new personal MCP key, returning (raw_key, key_prefix, key_hash)."""
    raw_key = f"{MCP_KEY_PREFIX}{secrets.token_urlsafe(32)}"
    key_prefix = raw_key[:12]
    key_hash = hash_mcp_key(raw_key)
    return raw_key, key_prefix, key_hash


def get_active_mcp_key(db: Session, user_id: int) -> McpKey | None:
    """Return the user's currently active (non-revoked) personal MCP key, if any."""
    return db.scalar(
        select(McpKey).where(McpKey.user_id == user_id, McpKey.revoked_at.is_(None))
    )


def issue_personal_mcp_key(db: Session, user_id: int) -> tuple[str, McpKey]:
    """Revoke any active key and create a new personal key in a single transaction."""
    raw_key, key_prefix, key_hash = generate_personal_mcp_key()
    now = datetime.now(UTC)

    db.execute(
        update(McpKey)
        .where(McpKey.user_id == user_id, McpKey.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    new_key = McpKey(
        user_id=user_id,
        key_prefix=key_prefix,
        key_hash=key_hash,
        created_at=now,
    )
    db.add(new_key)
    db.commit()
    db.refresh(new_key)
    return raw_key, new_key


def revoke_personal_mcp_key(db: Session, user_id: int) -> bool:
    """Revoke the user's active personal MCP key. Returns True if a key was revoked."""
    now = datetime.now(UTC)
    result = db.execute(
        update(McpKey)
        .where(McpKey.user_id == user_id, McpKey.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()
    return (result.rowcount or 0) > 0


def authenticate_personal_key(db: Session, raw_key: str) -> TeamMember | None:
    """Validate a personal MCP key and return its active owner, updating last_used_at."""
    if not raw_key or not raw_key.startswith(MCP_KEY_PREFIX):
        return None
    key_hash = hash_mcp_key(raw_key)
    mcp_key = db.scalar(
        select(McpKey).where(McpKey.key_hash == key_hash, McpKey.revoked_at.is_(None))
    )
    if mcp_key is None:
        return None
    member = db.get(TeamMember, mcp_key.user_id)
    if member is None or not member.is_active:
        return None
    mcp_key.last_used_at = datetime.now(UTC)
    db.commit()
    return member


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

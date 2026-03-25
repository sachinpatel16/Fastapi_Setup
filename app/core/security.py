"""
Security utilities — password hashing and JWT token management.
All functions are stateless and importable anywhere.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import anyio
import bcrypt
from jose import JWTError, jwt
from pydantic import BaseModel

from app.core.config import settings

async def hash_password(plain_password: str) -> str:
    """Hash a plain-text password using bcrypt (non-blocking)."""
    pwd_bytes = plain_password.encode('utf-8')
    def _hash() -> str:
        salt = bcrypt.gensalt()
        return bcrypt.hashpw(pwd_bytes, salt).decode('utf-8')
    return await anyio.to_thread.run_sync(_hash)


async def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a bcrypt hash (non-blocking)."""
    pwd_bytes = plain_password.encode('utf-8')
    hash_bytes = hashed_password.encode('utf-8')
    def _verify() -> bool:
        try:
            return bcrypt.checkpw(pwd_bytes, hash_bytes)
        except ValueError:
            return False
    return await anyio.to_thread.run_sync(_verify)


# ── Token payload schema ──────────────────────────────────────────────────────
class TokenPayload(BaseModel):
    """Decoded JWT payload — sub holds the user UUID string."""

    sub: str          # user id (UUID as string)
    type: str         # "access" | "refresh"
    exp: datetime


# ── JWT helpers ───────────────────────────────────────────────────────────────
def _create_token(subject: str, token_type: str, expire_delta: timedelta) -> str:
    """
    Internal factory — create a signed JWT.

    Args:
        subject:     User identifier (UUID string).
        token_type:  "access" or "refresh".
        expire_delta: Token lifetime.

    Returns:
        Signed JWT string.
    """
    now = datetime.now(timezone.utc)
    expire = now + expire_delta

    payload: dict[str, Any] = {
        "sub": str(subject),
        "type": token_type,
        "iat": now,
        "exp": expire,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_access_token(subject: str) -> str:
    """
    Create a short-lived access token (default: 15 min).

    Usage::

        token = create_access_token(subject=str(user.id))
    """
    return _create_token(
        subject=subject,
        token_type="access",
        expire_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )


def create_refresh_token(subject: str) -> str:
    """
    Create a long-lived refresh token (default: 7 days).
    Stored in Redis; can be revoked on logout.
    """
    return _create_token(
        subject=subject,
        token_type="refresh",
        expire_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )


def decode_token(token: str) -> TokenPayload:
    """
    Decode and validate a JWT.

    Raises:
        JWTError: If the token is invalid or expired.

    Returns:
        TokenPayload with ``sub``, ``type``, and ``exp``.
    """
    payload = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )
    return TokenPayload(**payload)

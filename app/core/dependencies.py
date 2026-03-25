"""
FastAPI reusable dependencies.

Import and inject these into route handlers to:
  - Get a DB session
  - Get the current authenticated user
  - Enforce roles (RBAC)
  - Get the Redis client

Usage::

    @router.get("/me")
    async def get_me(current_user: User = Depends(get_current_user)):
        ...

    @router.delete("/admin-only")
    async def admin_only(_: User = Depends(require_role("admin"))):
        ...
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header
from jose import JWTError
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import CacheService, get_redis
from app.core.exceptions import AuthException, PermissionException
from app.core.security import decode_token
from app.db.session import get_db


# ── Type aliases (shorter signatures in routers) ──────────────────────────────
DBSession = Annotated[AsyncSession, Depends(get_db)]
RedisClient = Annotated[Redis, Depends(get_redis)]


# ── Auth token extraction ─────────────────────────────────────────────────────

async def get_token_from_header(authorization: str = Header(default="")) -> str:
    """
    Extract Bearer token from Authorization header.

    Raises:
        AuthException: if header is missing or malformed.
    """
    if not authorization.startswith("Bearer "):
        raise AuthException(
            message="Missing or invalid Authorization header",
            error_code="AUTH_MISSING_TOKEN",
        )
    return authorization.removeprefix("Bearer ").strip()


# ── Current user dependency ───────────────────────────────────────────────────

async def get_current_user(
    db: DBSession,
    redis: RedisClient,
    token: str = Depends(get_token_from_header),
):
    """
    Decode JWT, check blacklist, return the User ORM object.

    Raises:
        AuthException: for expired/invalid/blacklisted tokens.
    """
    # Import here to avoid circular imports
    from app.modules.user.crud import user_crud

    try:
        payload = decode_token(token)
    except JWTError:
        raise AuthException(message="Invalid or expired token", error_code="AUTH_INVALID_TOKEN")

    if payload.type != "access":
        raise AuthException(message="Expected an access token", error_code="AUTH_WRONG_TOKEN_TYPE")

    cache = CacheService(redis)
    if await cache.is_token_blacklisted(token):
        raise AuthException(message="Token has been revoked", error_code="AUTH_TOKEN_REVOKED")

    user = await user_crud.get_by_id(db, user_id=payload.sub)
    if not user:
        raise AuthException(message="User not found", error_code="USER_NOT_FOUND")

    if not user.is_active:
        raise AuthException(message="Account is deactivated", error_code="AUTH_ACCOUNT_INACTIVE")

    return user


# ── Current user type alias ───────────────────────────────────────────────────
# Import the model lazily to avoid circular imports at module load time.
# Use this annotation in routers:
#   async def my_route(current_user: CurrentUser): ...
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.modules.user.model import User

CurrentUser = Annotated["User", Depends(get_current_user)]


# ── RBAC helper ───────────────────────────────────────────────────────────────

def require_role(*roles: str):
    """
    Dependency factory — restrict endpoint to specific roles.

    Usage::

        @router.get("/admin")
        async def admin_endpoint(_: User = Depends(require_role("admin", "superadmin"))):
            ...
    """

    async def _check_role(current_user=Depends(get_current_user)):
        if current_user.role not in roles:
            raise PermissionException(
                message=f"Requires one of roles: {', '.join(roles)}",
                error_code="PERMISSION_INSUFFICIENT_ROLE",
            )
        return current_user

    return _check_role

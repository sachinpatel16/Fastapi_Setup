"""
Auth business logic service.

Contains all authentication flows. This file should never touch HTTP concerns —
no Request/Response objects. Routers call these functions and handle HTTP.

Functions:
  register        → create user + send verification email
  login           → verify credentials + issue tokens
  refresh_tokens  → validate refresh token + issue new pair
  logout          → revoke both tokens
  forgot_password → generate reset token + send email
  reset_password  → validate token + update password
  verify_email    → validate token + mark user as verified
"""

from __future__ import annotations

import logging

from fastapi import BackgroundTasks
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import CacheService
from app.core.config import settings
from app.core.exceptions import AuthException, ConflictException, NotFoundException
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.modules.auth.schemas import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from app.modules.auth.utils import (
    generate_secure_token,
    send_password_reset_email,
    send_verification_email,
)
from app.modules.user.crud import user_crud
from app.modules.user.model import User
from app.modules.user.schemas import UserCreate, UserResponse

logger = logging.getLogger(__name__)


# ── Internal helpers ──────────────────────────────────────────────────────────

def _build_token_response(user_id: str) -> TokenResponse:
    """Create and return a fresh access + refresh token pair."""
    return TokenResponse(
        access_token=create_access_token(subject=user_id),
        refresh_token=create_refresh_token(subject=user_id),
        expires_in=settings.access_token_expire_seconds,
    )


# ── Register ──────────────────────────────────────────────────────────────────

async def register(
    db: AsyncSession,
    redis: Redis,
    payload: RegisterRequest,
    background_tasks: BackgroundTasks,
) -> UserResponse:
    import time
    t0 = time.time()
    
    if await user_crud.email_exists(db, email=payload.email):
        raise ConflictException(
            message="An account with this email already exists.",
            error_code="AUTH_EMAIL_TAKEN",
        )
    t1 = time.time()
    logger.info(f"[PROFILING] user_crud.email_exists took {t1 - t0:.4f}s")

    user = await user_crud.create(
        db,
        obj_in=UserCreate(
            email=payload.email,
            password=payload.password,
            full_name=payload.full_name,
        ),
    )
    t2 = time.time()
    logger.info(f"[PROFILING] user_crud.create took {t2 - t1:.4f}s")

    # Store verification token
    cache = CacheService(redis)
    verify_token = generate_secure_token()
    await cache.set_verify_token(
        email=user.email,
        token=verify_token,
        ttl_seconds=settings.EMAIL_RESET_TOKEN_EXPIRE_HOURS * 3600,
    )
    t3 = time.time()
    logger.info(f"[PROFILING] cache.set_verify_token took {t3 - t2:.4f}s")
    
    # background_tasks.add_task(send_verification_email, to=user.email, token=verify_token)
    
    t4 = time.time()
    logger.info(f"[PROFILING] send_verification_email (BackgroundTasks) setup took {t4 - t3:.4f}s")

    logger.info("New user registered: %s", user.email)
    logger.info(f"[PROFILING] Total service.register elapsed: {time.time() - t0:.4f}s")
    return UserResponse.model_validate(user)


# ── Login ─────────────────────────────────────────────────────────────────────

async def login(
    db: AsyncSession,
    redis: Redis,
    payload: LoginRequest,
) -> TokenResponse:
    """
    Authenticate a user and issue access + refresh tokens.

    Steps:
      1. Look up user by email.
      2. Verify password with bcrypt.
      3. Store refresh token in Redis.
      4. Return token pair.
    """
    user = await user_crud.get_by_email(db, email=payload.email)

    if not user or not await verify_password(payload.password, user.hashed_password):
        raise AuthException(
            message="Invalid email or password.",
            error_code="AUTH_INVALID_CREDENTIALS",
        )

    if not user.is_active:
        raise AuthException(
            message="Account is deactivated. Contact support.",
            error_code="AUTH_ACCOUNT_INACTIVE",
        )

    tokens = _build_token_response(str(user.id))

    # Persist refresh token in Redis (one session per user strategy)
    cache = CacheService(redis)
    await cache.set_refresh_token(
        user_id=str(user.id),
        token=tokens.refresh_token,
        ttl_seconds=settings.refresh_token_expire_seconds,
    )

    logger.info("User logged in: %s", user.email)
    return tokens


# ── Refresh tokens ────────────────────────────────────────────────────────────

async def refresh_tokens(
    db: AsyncSession,
    redis: Redis,
    refresh_token: str,
) -> TokenResponse:
    """
    Validate the refresh token and issue a new access + refresh pair.
    The old refresh token is replaced in Redis (token rotation).
    """
    from jose import JWTError

    try:
        payload = decode_token(refresh_token)
    except JWTError:
        raise AuthException(
            message="Invalid or expired refresh token.",
            error_code="AUTH_INVALID_REFRESH_TOKEN",
        )

    if payload.type != "refresh":
        raise AuthException(
            message="Expected a refresh token.",
            error_code="AUTH_WRONG_TOKEN_TYPE",
        )

    cache = CacheService(redis)
    stored = await cache.get_refresh_token(user_id=payload.sub)
    if stored != refresh_token:
        raise AuthException(
            message="Refresh token has been revoked or replaced.",
            error_code="AUTH_REFRESH_TOKEN_MISMATCH",
        )

    user = await user_crud.get_by_id(db, user_id=payload.sub)
    if not user or not user.is_active:
        raise AuthException(message="User not found or inactive.", error_code="USER_NOT_FOUND")

    # Rotate: delete old, store new
    await cache.delete_refresh_token(user_id=payload.sub)
    tokens = _build_token_response(str(user.id))
    await cache.set_refresh_token(
        user_id=str(user.id),
        token=tokens.refresh_token,
        ttl_seconds=settings.refresh_token_expire_seconds,
    )
    return tokens


# ── Logout ────────────────────────────────────────────────────────────────────

async def logout(
    redis: Redis,
    access_token: str,
    user: User,
) -> None:
    """
    Revoke access token (blacklist) and delete refresh token from Redis.
    After this, neither token will be accepted.
    """
    cache = CacheService(redis)
    await cache.blacklist_token(
        token=access_token,
        ttl_seconds=settings.access_token_expire_seconds,
    )
    await cache.delete_refresh_token(user_id=str(user.id))
    logger.info("User logged out: %s", user.email)


# ── Forgot password ───────────────────────────────────────────────────────────

async def forgot_password(
    db: AsyncSession,
    redis: Redis,
    email: str,
) -> None:
    """
    Generate and store a password-reset token, then email it.

    Note: Always returns success to avoid email enumeration attacks.
    """
    user = await user_crud.get_by_email(db, email=email)
    if not user:
        # Silently ignore — don't reveal whether email exists
        logger.info("Password reset requested for unknown email: %s", email)
        return

    cache = CacheService(redis)
    reset_token = generate_secure_token()
    await cache.set_reset_token(
        email=user.email,
        token=reset_token,
        ttl_seconds=settings.EMAIL_RESET_TOKEN_EXPIRE_HOURS * 3600,
    )
    send_password_reset_email(to=user.email, token=reset_token)
    logger.info("Password reset token issued for: %s", user.email)


# ── Reset password ────────────────────────────────────────────────────────────

async def reset_password(
    db: AsyncSession,
    redis: Redis,
    email: str,
    token: str,
    new_password: str,
) -> None:
    """
    Validate the reset token and update the user's password.
    Deletes the token from Redis after use (single-use).
    """
    cache = CacheService(redis)
    stored_token = await cache.get_reset_token(email=email)

    if not stored_token or stored_token != token:
        raise AuthException(
            message="Invalid or expired password reset token.",
            error_code="AUTH_INVALID_RESET_TOKEN",
        )

    user = await user_crud.get_by_email(db, email=email)
    if not user:
        raise NotFoundException(message="User not found.", error_code="USER_NOT_FOUND")

    await user_crud.update_password(db, user=user, new_password=new_password)
    await cache.delete_reset_token(email=email)

    # Invalidate existing refresh token so old sessions can't be reused
    await cache.delete_refresh_token(user_id=str(user.id))
    logger.info("Password reset successful for: %s", email)


# ── Email verification ────────────────────────────────────────────────────────

async def verify_email(
    db: AsyncSession,
    redis: Redis,
    email: str,
    token: str,
) -> None:
    """Validate the email-verify token and activate the user account."""
    cache = CacheService(redis)
    stored = await cache.get_verify_token(email=email)

    if not stored or stored != token:
        raise AuthException(
            message="Invalid or expired verification token.",
            error_code="AUTH_INVALID_VERIFY_TOKEN",
        )

    user = await user_crud.get_by_email(db, email=email)
    if not user:
        raise NotFoundException(message="User not found.", error_code="USER_NOT_FOUND")

    await user_crud.activate(db, user=user)
    await cache.delete_verify_token(email=email)
    logger.info("Email verified for: %s", email)

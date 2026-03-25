"""
Auth API routes.

Keeps HTTP concerns here — all business logic lives in auth/service.py.
Every endpoint returns APIResponse for consistent response envelopes.
"""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, status

from app.core.dependencies import CurrentUser, DBSession, RedisClient, get_token_from_header
from app.core.responses import APIResponse
from app.modules.auth import service
from app.modules.auth.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
)
from app.modules.user.schemas import UserResponse

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=APIResponse[UserResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
async def register(
    payload: RegisterRequest,
    db: DBSession,
    redis: RedisClient,
    background_tasks: BackgroundTasks,
) -> APIResponse[UserResponse]:
    """
    Create a new account.
    A verification email is sent in the background.
    """
    user = await service.register(db=db, redis=redis, payload=payload, background_tasks=background_tasks)
    return APIResponse.ok(data=user, message="Registration successful. Check your email to verify your account.")


@router.post(
    "/login",
    response_model=APIResponse[TokenResponse],
    summary="Login and get access + refresh tokens",
)
async def login(
    payload: LoginRequest,
    db: DBSession,
    redis: RedisClient,
) -> APIResponse[TokenResponse]:
    """Authenticate and return JWT access + refresh tokens."""
    tokens = await service.login(db=db, redis=redis, payload=payload)
    return APIResponse.ok(data=tokens, message="Login successful.")


@router.post(
    "/refresh",
    response_model=APIResponse[TokenResponse],
    summary="Refresh access token using refresh token",
)
async def refresh(
    payload: RefreshTokenRequest,
    db: DBSession,
    redis: RedisClient,
) -> APIResponse[TokenResponse]:
    """
    Provide a valid refresh token to receive a new access + refresh pair.
    Old refresh token is rotated (invalidated) for security.
    """
    tokens = await service.refresh_tokens(
        db=db, redis=redis, refresh_token=payload.refresh_token
    )
    return APIResponse.ok(data=tokens, message="Token refreshed.")


@router.post(
    "/logout",
    response_model=APIResponse[None],
    summary="Logout — revoke tokens",
)
async def logout(
    current_user: CurrentUser,
    redis: RedisClient,
    token: str = Depends(get_token_from_header),
) -> APIResponse[None]:
    """Blacklist the access token and delete the refresh token from Redis."""
    await service.logout(redis=redis, access_token=token, user=current_user)
    return APIResponse.ok(message="Logged out successfully.")


@router.post(
    "/forgot-password",
    response_model=APIResponse[None],
    summary="Request a password reset email",
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    db: DBSession,
    redis: RedisClient,
) -> APIResponse[None]:
    """
    Send a password-reset token to the email address.
    Always returns 200 (to prevent email enumeration).
    """
    await service.forgot_password(db=db, redis=redis, email=payload.email)
    return APIResponse.ok(message="If that email exists, a reset link has been sent.")


@router.post(
    "/reset-password",
    response_model=APIResponse[None],
    summary="Reset password using token from email",
)
async def reset_password(
    payload: ResetPasswordRequest,
    db: DBSession,
    redis: RedisClient,
) -> APIResponse[None]:
    """Validate the reset token and update the user's password."""
    await service.reset_password(
        db=db,
        redis=redis,
        email=payload.email,
        token=payload.token,
        new_password=payload.new_password,
    )
    return APIResponse.ok(message="Password reset successful. You can now log in.")


@router.get(
    "/verify-email",
    response_model=APIResponse[None],
    summary="Verify email address with token",
)
async def verify_email(
    email: str,
    token: str,
    db: DBSession,
    redis: RedisClient,
) -> APIResponse[None]:
    """Verify user's email using the token sent during registration."""
    await service.verify_email(db=db, redis=redis, email=email, token=token)
    return APIResponse.ok(message="Email verified successfully. Your account is now active.")

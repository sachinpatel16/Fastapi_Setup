"""
Auth Pydantic schemas — request bodies and response models for all auth endpoints.
"""

from __future__ import annotations

import uuid
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


# ── Register ──────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    """Body for POST /auth/register."""

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: Optional[str] = Field(None, max_length=255)

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        has_letter = any(c.isalpha() for c in value)
        has_digit = any(c.isdigit() for c in value)
        if not (has_letter and has_digit):
            raise ValueError("Password must contain at least one letter and one digit.")
        return value


# ── Login ─────────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    """Body for POST /auth/login."""

    email: EmailStr
    password: str


# ── Tokens ────────────────────────────────────────────────────────────────────

class TokenResponse(BaseModel):
    """Returned by login and refresh endpoints."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # access token TTL in seconds


class RefreshTokenRequest(BaseModel):
    """Body for POST /auth/refresh."""

    refresh_token: str


# ── Forgot / Reset password ───────────────────────────────────────────────────

class ForgotPasswordRequest(BaseModel):
    """Body for POST /auth/forgot-password."""

    email: EmailStr


class ResetPasswordRequest(BaseModel):
    """Body for POST /auth/reset-password."""

    email: EmailStr
    token: str
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        has_letter = any(c.isalpha() for c in value)
        has_digit = any(c.isdigit() for c in value)
        if not (has_letter and has_digit):
            raise ValueError("Password must contain at least one letter and one digit.")
        return value


# ── Email verify ──────────────────────────────────────────────────────────────

class MessageResponse(BaseModel):
    """Generic message response (for forgot-password, logout, etc.)."""

    message: str

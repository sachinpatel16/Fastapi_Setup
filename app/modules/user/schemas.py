"""
User Pydantic schemas — request validation and response serialization.

Naming convention:
  UserCreate   → data required to create a user
  UserUpdate   → fields that can be updated (all optional)
  UserResponse → what the API returns (never expose hashed_password)
  UserInDB     → internal representation including sensitive fields
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.modules.user.model import UserRole


# ── Base ──────────────────────────────────────────────────────────────────────

class UserBase(BaseModel):
    """Shared fields — used as a base for Create/Update/Response."""

    email: EmailStr
    full_name: Optional[str] = Field(None, max_length=255)


# ── Create ────────────────────────────────────────────────────────────────────

class UserCreate(UserBase):
    """Schema for registering a new user."""

    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        """Ensure password has at least one digit and one letter."""
        has_letter = any(c.isalpha() for c in value)
        has_digit = any(c.isdigit() for c in value)
        if not (has_letter and has_digit):
            raise ValueError("Password must contain at least one letter and one digit.")
        return value


# ── Update ────────────────────────────────────────────────────────────────────

class UserUpdate(BaseModel):
    """
    Schema for updating user profile.
    All fields are optional — only provided fields are updated.
    """

    full_name: Optional[str] = Field(None, max_length=255)
    email: Optional[EmailStr] = None


class UserPasswordUpdate(BaseModel):
    """Schema for changing the current user's password."""

    current_password: str
    new_password: str = Field(..., min_length=8, max_length=128)


# ── Internal ──────────────────────────────────────────────────────────────────

class UserInDB(UserBase):
    """Internal schema — includes sensitive fields. Never return this from API."""

    id: uuid.UUID
    hashed_password: str
    role: UserRole
    is_active: bool
    is_verified: bool

    model_config = {"from_attributes": True}


# ── Response ──────────────────────────────────────────────────────────────────

class UserResponse(BaseModel):
    """
    Safe public user representation — returned by all endpoints.
    Sensitive fields (hashed_password) are excluded.
    """

    id: uuid.UUID
    email: EmailStr
    full_name: Optional[str] = None
    role: UserRole
    is_active: bool
    is_verified: bool
    avatar_url: Optional[str] = None  # resolved URL, not raw path
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

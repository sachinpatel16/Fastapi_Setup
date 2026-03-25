"""
User SQLAlchemy ORM model.

Represents the `users` table. Inherits UUID primary key
and timestamp columns from mixins — keep this file focused
on User-specific columns only.
"""

from __future__ import annotations

import enum

from sqlalchemy import Boolean, Enum, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class UserRole(str, enum.Enum):
    """
    User roles for RBAC.
    Add new roles here — never hardcode strings in routers.
    """

    USER = "user"
    ADMIN = "admin"
    SUPERADMIN = "superadmin"


class User(Base, UUIDMixin, TimestampMixin):
    """
    Users table — stores authentication and profile data.

    Do NOT add business-domain columns here. Create a
    separate Profile model linked via foreign key instead.
    """

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role"),
        default=UserRole.USER,
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Stored as S3 key or local relative path — use StorageService.get_url() to resolve
    avatar_path: Mapped[str | None] = mapped_column(String(500), nullable=True)

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email} role={self.role}>"

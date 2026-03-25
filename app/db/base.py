"""
SQLAlchemy declarative base and reusable model mixins.

All ORM models should inherit from Base.
Add TimestampMixin to get created_at / updated_at automatically.

Usage::

    from app.db.base import Base, TimestampMixin

    class MyModel(Base, TimestampMixin):
        __tablename__ = "my_table"
        id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """
    SQLAlchemy 2.x declarative base.
    All models inherit from this.
    """
    pass


class TimestampMixin:
    """
    Mixin that adds created_at and updated_at columns to any model.

    - created_at: set once on INSERT via server default
    - updated_at: auto-updated on every UPDATE via onupdate
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class UUIDMixin:
    """
    Mixin that adds a UUID primary key column.

    Prefer UUIDs over auto-increment integers for:
     - API security (non-guessable IDs)
     - Cross-service uniqueness
    """

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )

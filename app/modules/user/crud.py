"""
User CRUD operations — extends the generic CRUDBase with user-specific queries.

Usage::

    from app.modules.user.crud import user_crud

    user = await user_crud.get_by_email(db, email="test@example.com")
    new_user = await user_crud.create(db, obj_in=UserCreate(...))
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.base_crud import CRUDBase
from app.modules.user.model import User
from app.modules.user.schemas import UserCreate, UserUpdate


class UserCRUD(CRUDBase[User, UserCreate, UserUpdate]):
    """User-specific CRUD. Add custom queries here."""

    async def get_by_email(self, db: AsyncSession, *, email: str) -> Optional[User]:
        """Fetch a user by email address (case-insensitive)."""
        result = await db.execute(
            select(User).where(User.email == email.lower().strip())
        )
        return result.scalars().first()

    async def get_by_id(self, db: AsyncSession, *, user_id: str) -> Optional[User]:
        """Fetch a user by UUID string or UUID object."""
        result = await db.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalars().first()

    async def create(self, db: AsyncSession, *, obj_in: UserCreate) -> User:
        """
        Create a user — hashes the password before storing.
        Overrides CRUDBase.create to handle the password field.
        """
        hashed = await hash_password(obj_in.password)
        db_obj = User(
            email=obj_in.email.lower().strip(),
            hashed_password=hashed,
            full_name=obj_in.full_name,
        )
        db.add(db_obj)
        await db.flush()
        await db.refresh(db_obj)
        return db_obj

    async def update_password(
        self,
        db: AsyncSession,
        *,
        user: User,
        new_password: str,
    ) -> User:
        """Hash and save a new password for an existing user."""
        user.hashed_password = await hash_password(new_password)
        db.add(user)
        await db.flush()
        await db.refresh(user)
        return user

    async def activate(self, db: AsyncSession, *, user: User) -> User:
        """Mark user as email-verified and active."""
        user.is_verified = True
        user.is_active = True
        db.add(user)
        await db.flush()
        await db.refresh(user)
        return user

    async def email_exists(self, db: AsyncSession, *, email: str) -> bool:
        """Quick check — True if the email is already registered."""
        user = await self.get_by_email(db, email=email)
        return user is not None


# ── Singleton ─────────────────────────────────────────────────────────────────
# Import this instance everywhere — never instantiate UserCRUD manually.
user_crud = UserCRUD(User)

"""
Generic async CRUD base class.

Every module gets full create / read / update / delete
for free by extending CRUDBase — no duplicated code.

Usage::

    # In your module's crud.py:
    from app.db.base_crud import CRUDBase
    from app.modules.user.model import User
    from app.modules.user.schemas import UserCreate, UserUpdate

    class UserCRUD(CRUDBase[User, UserCreate, UserUpdate]):
        # Add extra methods here (e.g. get_by_email)
        async def get_by_email(self, db: AsyncSession, email: str) -> User | None:
            result = await db.execute(select(self.model).where(self.model.email == email))
            return result.scalars().first()

    user_crud = UserCRUD(User)
"""

from __future__ import annotations

from typing import Any, Generic, Sequence, Type, TypeVar
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base

# ── Generic type vars ─────────────────────────────────────────────────────────
ModelType = TypeVar("ModelType", bound=Base)
CreateSchemaType = TypeVar("CreateSchemaType", bound=BaseModel)
UpdateSchemaType = TypeVar("UpdateSchemaType", bound=BaseModel)


class CRUDBase(Generic[ModelType, CreateSchemaType, UpdateSchemaType]):
    """
    Generic async CRUD operations for any SQLAlchemy model.

    Type parameters:
        ModelType:        Your SQLAlchemy ORM model class.
        CreateSchemaType: Pydantic schema for creation (fields to insert).
        UpdateSchemaType: Pydantic schema for updates (fields to update).
    """

    def __init__(self, model: Type[ModelType]) -> None:
        self.model = model

    # ── Read ──────────────────────────────────────────────────────────────────

    async def get_by_id(self, db: AsyncSession, *, obj_id: Any) -> ModelType | None:
        """Fetch one record by primary key. Returns None if not found."""
        result = await db.execute(
            select(self.model).where(self.model.id == obj_id)
        )
        return result.scalars().first()

    async def get_multi(
        self,
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[Sequence[ModelType], int]:
        """
        Fetch a paginated list of records.

        Returns:
            Tuple of (items, total_count).
        """
        from sqlalchemy import func as sql_func

        count_result = await db.execute(
            select(sql_func.count()).select_from(self.model)
        )
        total = count_result.scalar_one()

        result = await db.execute(
            select(self.model).offset(skip).limit(limit)
        )
        items = result.scalars().all()
        return items, total

    # ── Create ────────────────────────────────────────────────────────────────

    async def create(self, db: AsyncSession, *, obj_in: CreateSchemaType) -> ModelType:
        """
        Create a new record from a Pydantic create-schema.

        The session is flushed so the returned object has its DB-generated
        fields (id, created_at) populated. Commit happens in get_db().
        """
        obj_data = obj_in.model_dump(exclude_unset=False)
        db_obj = self.model(**obj_data)
        db.add(db_obj)
        await db.flush()
        await db.refresh(db_obj)
        return db_obj

    # ── Update ────────────────────────────────────────────────────────────────

    async def update(
        self,
        db: AsyncSession,
        *,
        db_obj: ModelType,
        obj_in: UpdateSchemaType | dict[str, Any],
    ) -> ModelType:
        """
        Update an existing record.

        Args:
            db_obj: The ORM object fetched from DB.
            obj_in: Pydantic update-schema or plain dict.
                    Only fields that are set (not None by default) are updated.
        """
        if isinstance(obj_in, dict):
            update_data = obj_in
        else:
            update_data = obj_in.model_dump(exclude_unset=True)

        for field, value in update_data.items():
            setattr(db_obj, field, value)

        db.add(db_obj)
        await db.flush()
        await db.refresh(db_obj)
        return db_obj

    # ── Delete ────────────────────────────────────────────────────────────────

    async def delete(self, db: AsyncSession, *, obj_id: Any) -> ModelType | None:
        """
        Delete a record by primary key.

        Returns:
            The deleted object, or None if it did not exist.
        """
        obj = await self.get_by_id(db, obj_id=obj_id)
        if obj:
            await db.delete(obj)
            await db.flush()
        return obj

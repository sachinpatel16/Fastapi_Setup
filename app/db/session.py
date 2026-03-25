"""
Async database session factory.

This module provides:
 - Async SQLAlchemy engine (using asyncpg driver)
 - AsyncSession factory
 - get_db() FastAPI dependency

Usage::

    # In a FastAPI route
    @router.get("/example")
    async def example(db: AsyncSession = Depends(get_db)):
        result = await db.execute(select(User))
        ...
"""

from __future__ import annotations

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings

# ── Engine ─────────────────────────────────────────────────────────────────────
# echo=True in dev prints all SQL queries — helpful for debugging.
engine = create_async_engine(
    settings.POSTGRES_DSN,
    echo=settings.is_development,
    pool_pre_ping=True,          # auto-reconnect on stale connections
    pool_size=10,
    max_overflow=20,
)

# ── Session factory ────────────────────────────────────────────────────────────
AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,      # objects remain accessible after commit
    autoflush=False,
)


# ── FastAPI dependency ─────────────────────────────────────────────────────────
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Yield an async database session, auto-close on exit.

    Usage::

        async def my_route(db: AsyncSession = Depends(get_db)):
            ...
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise

"""
Async Redis client — caching, token blacklist, rate limiting.

Usage::

    # In a FastAPI dependency
    redis = await get_redis()
    await redis.set("key", "value", ex=300)

    # In a service
    await cache.set_token_blacklist(token, ttl=900)
"""

from __future__ import annotations

from typing import AsyncGenerator, Optional

import redis.asyncio as aioredis
from redis.asyncio import Redis

from app.core.config import settings

# ── Client factory ─────────────────────────────────────────────────────────────
_redis_client: Optional[Redis] = None


async def init_redis() -> None:
    """Create the Redis connection pool. Call on app startup."""
    global _redis_client
    _redis_client = aioredis.from_url(
        settings.REDIS_URL,
        encoding="utf-8",
        decode_responses=True,
    )


async def close_redis() -> None:
    """Close the Redis connection pool. Call on app shutdown."""
    global _redis_client
    if _redis_client:
        await _redis_client.aclose()
        _redis_client = None


def get_redis_client() -> Redis:
    """Return the active Redis client (must call init_redis first)."""
    if _redis_client is None:
        raise RuntimeError("Redis client is not initialized. Call init_redis() on startup.")
    return _redis_client


# ── FastAPI dependency ────────────────────────────────────────────────────────
async def get_redis() -> AsyncGenerator[Redis, None]:
    """
    Async dependency — inject into route handlers.

    Usage::

        @router.get("/example")
        async def example(redis: Redis = Depends(get_redis)):
            await redis.set("foo", "bar")
    """
    yield get_redis_client()


# ── Cache helper service ──────────────────────────────────────────────────────
class CacheService:
    """
    High-level async cache operations.

    Centralises all Redis key namespacing and TTL management.
    Inject or instantiate once and reuse.
    """

    def __init__(self, redis: Redis) -> None:
        self._r = redis

    # ── Token blacklist (logout / password-reset invalidation) ────────────────

    async def blacklist_token(self, token: str, ttl_seconds: int) -> None:
        """Mark a JWT as revoked until it naturally expires."""
        await self._r.set(f"blacklist:{token}", "1", ex=ttl_seconds)

    async def is_token_blacklisted(self, token: str) -> bool:
        """Return True if the token is in the blacklist."""
        return await self._r.exists(f"blacklist:{token}") == 1

    # ── Password-reset / email-verify tokens ──────────────────────────────────

    async def set_reset_token(self, email: str, token: str, ttl_seconds: int) -> None:
        """Store a password-reset token keyed by email."""
        await self._r.set(f"reset:{email}", token, ex=ttl_seconds)

    async def get_reset_token(self, email: str) -> Optional[str]:
        """Retrieve the stored reset token for an email."""
        return await self._r.get(f"reset:{email}")

    async def delete_reset_token(self, email: str) -> None:
        """Remove the reset token after it has been used."""
        await self._r.delete(f"reset:{email}")

    async def set_verify_token(self, email: str, token: str, ttl_seconds: int) -> None:
        """Store an email-verification token."""
        await self._r.set(f"verify:{email}", token, ex=ttl_seconds)

    async def get_verify_token(self, email: str) -> Optional[str]:
        return await self._r.get(f"verify:{email}")

    async def delete_verify_token(self, email: str) -> None:
        await self._r.delete(f"verify:{email}")

    # ── Refresh token store ───────────────────────────────────────────────────

    async def set_refresh_token(self, user_id: str, token: str, ttl_seconds: int) -> None:
        """Store refresh token for a user (one active session per user)."""
        await self._r.set(f"refresh:{user_id}", token, ex=ttl_seconds)

    async def get_refresh_token(self, user_id: str) -> Optional[str]:
        return await self._r.get(f"refresh:{user_id}")

    async def delete_refresh_token(self, user_id: str) -> None:
        await self._r.delete(f"refresh:{user_id}")

"""
FastAPI application factory — entry point.

Start dev server:
    uvicorn app.main:app --reload

Open API docs:
    http://localhost:8000/docs
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.cache import close_redis, init_redis
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.modules.auth.router import router as auth_router
from app.modules.user.router import router as user_router

# ── Logging setup ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.DEBUG if settings.is_development else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


# ── Lifespan (startup / shutdown) ─────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Manage application lifecycle resources.
    - Startup:  initialise Redis connection pool.
    - Shutdown: cleanly close Redis connections.
    """
    logger.info("Starting %s [%s]", settings.APP_NAME, settings.ENVIRONMENT)
    await init_redis()
    logger.info("Redis connected: %s", settings.REDIS_URL)

    yield  # application runs here

    logger.info("Shutting down %s", settings.APP_NAME)
    await close_redis()
    logger.info("Redis disconnected")


# ── App factory ───────────────────────────────────────────────────────────────
def create_app() -> FastAPI:
    """
    Build and configure the FastAPI application.

    Extensibility:
      - Add new routers here by importing and calling app.include_router().
      - Add new middleware here (rate limiting, logging, tracing, etc.).
    """
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "Production-ready FastAPI authentication boilerplate. "
            "JWT access + refresh tokens, Redis caching, AWS S3 storage."
        ),
        docs_url="/docs" if settings.is_development else None,   # hide in prod
        redoc_url="/redoc" if settings.is_development else None,
        lifespan=lifespan,
    )

    # ── CORS ──────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.BACKEND_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Static files (local avatar uploads in dev mode) ───────────────────────
    if settings.is_development:
        import os
        os.makedirs(settings.LOCAL_UPLOAD_DIR, exist_ok=True)
        app.mount(
            "/static",
            StaticFiles(directory=settings.LOCAL_UPLOAD_DIR),
            name="static",
        )

    # ── Exception handlers ────────────────────────────────────────────────────
    register_exception_handlers(app)

    # ── Routers ───────────────────────────────────────────────────────────────
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(user_router, prefix="/api/v1")

    # ── Health check ──────────────────────────────────────────────────────────
    @app.get("/health", tags=["Health"], include_in_schema=True)
    async def health_check() -> dict:
        """Kubernetes / Docker readiness probe endpoint."""
        return {
            "status": "ok",
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "environment": settings.ENVIRONMENT,
        }

    return app


# ── Application instance ──────────────────────────────────────────────────────
app: FastAPI = create_app()

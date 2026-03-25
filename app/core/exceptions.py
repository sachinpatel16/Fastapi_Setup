"""
Custom HTTP exceptions and global exception handlers.

All errors return the same APIResponse envelope so the frontend
always gets a predictable structure.

Usage::

    raise NotFoundException("User not found", error_code="USER_NOT_FOUND")
"""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from jose import JWTError

from app.core.responses import APIResponse


# ── Custom exception classes ──────────────────────────────────────────────────

class AppException(Exception):
    """Base exception for all application-level errors."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        error_code: str | None = None,
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        super().__init__(message)


class AuthException(AppException):
    """401 — Authentication errors (bad token, wrong password, etc.)."""

    def __init__(self, message: str = "Authentication failed", error_code: str = "AUTH_ERROR") -> None:
        super().__init__(message, status.HTTP_401_UNAUTHORIZED, error_code)


class PermissionException(AppException):
    """403 — Authorisation errors (insufficient role/scope)."""

    def __init__(self, message: str = "Permission denied", error_code: str = "PERMISSION_DENIED") -> None:
        super().__init__(message, status.HTTP_403_FORBIDDEN, error_code)


class NotFoundException(AppException):
    """404 — Resource not found."""

    def __init__(self, message: str = "Resource not found", error_code: str = "NOT_FOUND") -> None:
        super().__init__(message, status.HTTP_404_NOT_FOUND, error_code)


class ConflictException(AppException):
    """409 — Resource conflict (duplicate email, etc.)."""

    def __init__(self, message: str = "Conflict", error_code: str = "CONFLICT") -> None:
        super().__init__(message, status.HTTP_409_CONFLICT, error_code)


class ValidationException(AppException):
    """422 — Business-logic validation failure (not Pydantic validation)."""

    def __init__(self, message: str = "Validation error", error_code: str = "VALIDATION_ERROR") -> None:
        super().__init__(message, status.HTTP_422_UNPROCESSABLE_ENTITY, error_code)


# ── Exception handlers ────────────────────────────────────────────────────────

def _json_response(response: APIResponse, status_code: int) -> JSONResponse:
    return JSONResponse(content=response.model_dump(), status_code=status_code)


def register_exception_handlers(app: FastAPI) -> None:
    """
    Attach all exception handlers to the FastAPI app.
    Called once in app/main.py during app creation.
    """

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        return _json_response(
            APIResponse.error(message=exc.message, error_code=exc.error_code),
            exc.status_code,
        )

    @app.exception_handler(JWTError)
    async def jwt_exception_handler(request: Request, exc: JWTError) -> JSONResponse:
        return _json_response(
            APIResponse.error(message="Invalid or expired token", error_code="AUTH_INVALID_TOKEN"),
            status.HTTP_401_UNAUTHORIZED,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Surface the first validation error message in a readable way
        errors = exc.errors()
        message = errors[0]["msg"] if errors else "Request validation failed"
        return _json_response(
            APIResponse.error(message=message, error_code="REQUEST_VALIDATION_ERROR"),
            status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        return _json_response(
            APIResponse.error(message="An unexpected error occurred", error_code="INTERNAL_SERVER_ERROR"),
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

"""
Standard API response models.

Every endpoint returns APIResponse[T] — the frontend always knows
where to find data, messages, and error codes.

Usage::

    # Success
    return APIResponse.ok(data=user, message="User fetched")

    # Error (usually raised by exception handlers)
    return APIResponse.error(message="Not found", error_code="USER_NOT_FOUND")
"""

from __future__ import annotations

from typing import Generic, Optional, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    """
    Universal response envelope.

    Shape::

        {
            "success": true,
            "message": "OK",
            "data": { ... },
            "error_code": null
        }
    """

    success: bool = True
    message: str = "OK"
    data: Optional[T] = None
    error_code: Optional[str] = None  # machine-readable, e.g. "AUTH_INVALID_TOKEN"

    @classmethod
    def ok(
        cls,
        data: T = None,
        message: str = "OK",
    ) -> "APIResponse[T]":
        """Create a successful response."""
        return cls(success=True, message=message, data=data)

    @classmethod
    def error(
        cls,
        message: str,
        error_code: Optional[str] = None,
    ) -> "APIResponse[None]":
        """Create an error response (usually used inside exception handlers)."""
        return cls(success=False, message=message, data=None, error_code=error_code)


class PaginatedData(BaseModel, Generic[T]):
    """
    Paginated list wrapper — used as the ``data`` field inside APIResponse.

    Usage::

        return APIResponse.ok(
            data=PaginatedData(items=users, total=100, page=1, page_size=20),
            message="Users fetched",
        )
    """

    items: list[T]
    total: int
    page: int
    page_size: int

    @property
    def pages(self) -> int:
        """Total number of pages."""
        if self.page_size == 0:
            return 0
        return (self.total + self.page_size - 1) // self.page_size

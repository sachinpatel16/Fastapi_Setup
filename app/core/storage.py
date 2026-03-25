"""
Storage service — abstract interface with local (dev) and S3 (prod) backends.

Switch backends by changing ENVIRONMENT in your .env — zero code changes.

Usage::

    storage = get_storage()
    url = await storage.upload_file(file_bytes, filename="avatar.png", folder="avatars")
    await storage.delete_file("avatars/avatar.png")
    public_url = storage.get_url("avatars/avatar.png")
"""

from __future__ import annotations

import abc
import os
import uuid
from pathlib import Path
from typing import Optional

from app.core.config import settings


# ── Abstract interface ────────────────────────────────────────────────────────

class StorageService(abc.ABC):
    """
    Abstract storage backend.
    Implement this interface to add a new storage provider (GCS, Azure, etc.).
    """

    @abc.abstractmethod
    async def upload_file(
        self,
        file_bytes: bytes,
        filename: str,
        folder: str = "",
        content_type: str = "application/octet-stream",
    ) -> str:
        """
        Upload a file and return its public URL or relative path.

        Args:
            file_bytes:   Raw file content.
            filename:     Original filename (used to derive extension).
            folder:       Sub-directory / S3 prefix (e.g. "avatars").
            content_type: MIME type for S3 metadata.

        Returns:
            Accessible URL or path string.
        """

    @abc.abstractmethod
    async def delete_file(self, path: str) -> None:
        """Delete a file by its path/key."""

    @abc.abstractmethod
    def get_url(self, path: str) -> str:
        """Return the public URL for a stored file path/key."""

    @staticmethod
    def _unique_filename(original: str) -> str:
        """Generate a collision-safe filename preserving the extension."""
        ext = Path(original).suffix
        return f"{uuid.uuid4().hex}{ext}"


# ── Local filesystem backend (development) ────────────────────────────────────

class LocalStorageService(StorageService):
    """
    Stores files in the local upload directory.
    Suitable for development only — no public URL without a web server.
    """

    def __init__(self) -> None:
        self._base = Path(settings.LOCAL_UPLOAD_DIR)
        self._base.mkdir(parents=True, exist_ok=True)

    async def upload_file(
        self,
        file_bytes: bytes,
        filename: str,
        folder: str = "",
        content_type: str = "application/octet-stream",
    ) -> str:
        unique_name = self._unique_filename(filename)
        target_dir = self._base / folder
        target_dir.mkdir(parents=True, exist_ok=True)
        file_path = target_dir / unique_name
        file_path.write_bytes(file_bytes)
        # Return relative path; serve via /static/ in main.py if needed
        relative = Path(folder) / unique_name if folder else Path(unique_name)
        return str(relative).replace("\\", "/")

    async def delete_file(self, path: str) -> None:
        target = self._base / path
        if target.exists():
            target.unlink()

    def get_url(self, path: str) -> str:
        """Returns a local static path — mount /static in main.py."""
        return f"/static/{path}"


# ── AWS S3 backend (production) ───────────────────────────────────────────────

class S3StorageService(StorageService):
    """
    Stores files in AWS S3.
    Requires: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_S3_BUCKET in .env.
    """

    def __init__(self) -> None:
        try:
            import aioboto3  # type: ignore
        except ImportError as exc:
            raise RuntimeError("aioboto3 is required for S3 storage. Run: pip install aioboto3") from exc

        self._aioboto3 = aioboto3
        self._bucket = settings.AWS_S3_BUCKET
        self._region = settings.AWS_REGION
        self._base_url = settings.AWS_S3_BASE_URL or (
            f"https://{self._bucket}.s3.{self._region}.amazonaws.com"
        )

    def _session(self):
        return self._aioboto3.Session(
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=self._region,
        )

    async def upload_file(
        self,
        file_bytes: bytes,
        filename: str,
        folder: str = "",
        content_type: str = "application/octet-stream",
    ) -> str:
        unique_name = self._unique_filename(filename)
        key = f"{folder}/{unique_name}" if folder else unique_name

        async with self._session().client("s3") as s3:
            await s3.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=file_bytes,
                ContentType=content_type,
            )
        return key

    async def delete_file(self, path: str) -> None:
        async with self._session().client("s3") as s3:
            await s3.delete_object(Bucket=self._bucket, Key=path)

    def get_url(self, path: str) -> str:
        return f"{self._base_url}/{path}"


# ── Factory ───────────────────────────────────────────────────────────────────

def get_storage() -> StorageService:
    """
    Return the correct storage backend based on ENVIRONMENT.

    - development → LocalStorageService
    - production  → S3StorageService
    """
    if settings.is_production:
        return S3StorageService()
    return LocalStorageService()

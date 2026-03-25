"""
User API routes — profile management and avatar upload.

All routes require authentication (get_current_user dependency).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile, status

from app.core.dependencies import CurrentUser, DBSession, require_role
from app.core.responses import APIResponse
from app.core.storage import get_storage
from app.modules.user.crud import user_crud
from app.modules.user.schemas import UserPasswordUpdate, UserResponse, UserUpdate

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=APIResponse[UserResponse],
    summary="Get current user profile",
)
async def get_me(current_user: CurrentUser) -> APIResponse[UserResponse]:
    """Return the authenticated user's profile."""
    return APIResponse.ok(
        data=UserResponse.model_validate(current_user),
        message="Profile fetched",
    )


@router.patch(
    "/me",
    response_model=APIResponse[UserResponse],
    summary="Update current user profile",
)
async def update_me(
    payload: UserUpdate,
    current_user: CurrentUser,
    db: DBSession,
) -> APIResponse[UserResponse]:
    """Update name and/or email. Returns updated profile."""
    updated = await user_crud.update(db, db_obj=current_user, obj_in=payload)
    return APIResponse.ok(
        data=UserResponse.model_validate(updated),
        message="Profile updated",
    )


@router.post(
    "/me/avatar",
    response_model=APIResponse[UserResponse],
    summary="Upload profile avatar",
)
async def upload_avatar(
    current_user: CurrentUser,
    db: DBSession,
    file: UploadFile = File(...),
) -> APIResponse[UserResponse]:
    """
    Upload a profile picture.
    - DEV: saved to local ./uploads/avatars/
    - PROD: uploaded to AWS S3 avatars/ prefix
    """
    content = await file.read()
    storage = get_storage()
    path = await storage.upload_file(
        file_bytes=content,
        filename=file.filename or "avatar",
        folder="avatars",
        content_type=file.content_type or "image/jpeg",
    )
    updated = await user_crud.update(
        db,
        db_obj=current_user,
        obj_in={"avatar_path": path},
    )
    user_response = UserResponse.model_validate(updated)
    user_response.avatar_url = storage.get_url(path)
    return APIResponse.ok(data=user_response, message="Avatar uploaded")

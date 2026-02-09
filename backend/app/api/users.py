"""User management API routes"""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.user import UserProfileResponse, UpdateUserRequest
from app.services.user_service import UserService
from app.utils.response import (
    generate_request_id,
    success_response,
    error_response,
)
from app.utils.logger import Logger

logger = Logger(__name__)

router = APIRouter(tags=["users"])


def _user_to_response(user: User) -> UserProfileResponse:
    """Convert user model to response schema"""
    return UserProfileResponse(
        id=str(user.id),
        email=user.email,
        name=user.name,
        email_verified=user.email_verified,
        created_at=user.created_at,
    )


@router.get(
    "/me",
    response_model=dict,
    status_code=200,
    summary="Get current user profile",
    description="Get the profile of the currently authenticated user",
)
async def get_current_user_profile(
    current_user: User = Depends(get_current_user),
):
    """
    Get current user profile.

    Requirements: 1.3

    - Require authentication
    - Return current user profile
    """
    request_id = generate_request_id()

    try:
        logger.info(
            "User profile retrieved",
            metadata={"user_id": str(current_user.id)},
        )

        return success_response(
            data=_user_to_response(current_user),
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        logger.error(
            "Failed to retrieve user profile",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        error_data = error_response(
            code="INTERNAL_ERROR",
            message="Failed to retrieve user profile",
            request_id=request_id,
        ).model_dump()
        # Convert datetime to ISO format string for JSON serialization
        if error_data.get("metadata") and error_data["metadata"].get("timestamp"):
            error_data["metadata"]["timestamp"] = error_data["metadata"]["timestamp"].isoformat()
        raise HTTPException(
            status_code=500,
            detail=error_data,
        )


@router.put(
    "/me",
    response_model=dict,
    status_code=200,
    summary="Update current user profile",
    description="Update the profile of the currently authenticated user",
)
async def update_current_user_profile(
    request: UpdateUserRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Update current user profile.

    Requirements: 1.3

    - Require authentication
    - Update user profile
    - Validate input
    """
    request_id = generate_request_id()

    try:
        # Create user service
        user_service = UserService(db)

        # Update user
        updated_user = await user_service.update_user(
            user_id=current_user.id,
            name=request.name,
            email=request.email,
        )

        if not updated_user:
            error_data = error_response(
                code="RESOURCE_NOT_FOUND",
                message="User not found",
                request_id=request_id,
            ).model_dump()
            # Convert datetime to ISO format string for JSON serialization
            if error_data.get("metadata") and error_data["metadata"].get("timestamp"):
                error_data["metadata"]["timestamp"] = error_data["metadata"][
                    "timestamp"
                ].isoformat()
            raise HTTPException(
                status_code=404,
                detail=error_data,
            )

        logger.info(
            "User profile updated",
            metadata={"user_id": str(current_user.id)},
        )

        return success_response(
            data=_user_to_response(updated_user),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            f"Profile update validation error: {error_msg}",
            metadata={"user_id": str(current_user.id)},
        )

        # Determine error code based on message
        if "already registered" in error_msg.lower():
            status_code = 409
            error_code = "RESOURCE_ALREADY_EXISTS"
        else:
            status_code = 400
            error_code = "VALIDATION_ERROR"

        error_data = error_response(
            code=error_code,
            message=error_msg,
            request_id=request_id,
        ).model_dump()
        # Convert datetime to ISO format string for JSON serialization
        if error_data.get("metadata") and error_data["metadata"].get("timestamp"):
            error_data["metadata"]["timestamp"] = error_data["metadata"]["timestamp"].isoformat()
        raise HTTPException(
            status_code=status_code,
            detail=error_data,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Failed to update user profile",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        error_data = error_response(
            code="INTERNAL_ERROR",
            message="Failed to update user profile",
            request_id=request_id,
        ).model_dump()
        # Convert datetime to ISO format string for JSON serialization
        if error_data.get("metadata") and error_data["metadata"].get("timestamp"):
            error_data["metadata"]["timestamp"] = error_data["metadata"]["timestamp"].isoformat()
        raise HTTPException(
            status_code=500,
            detail=error_data,
        )


@router.delete(
    "/me",
    response_model=dict,
    status_code=200,
    summary="Delete current user account",
    description="Soft delete the account of the currently authenticated user",
)
async def delete_current_user_account(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Delete current user account (soft delete).

    Requirements: 1.3

    - Require authentication
    - Soft delete user account
    """
    request_id = generate_request_id()

    try:
        # Create user service
        user_service = UserService(db)

        # Delete user (soft delete)
        result = await user_service.delete_user(current_user.id)

        if not result:
            error_data = error_response(
                code="RESOURCE_NOT_FOUND",
                message="User not found",
                request_id=request_id,
            ).model_dump()
            # Convert datetime to ISO format string for JSON serialization
            if error_data.get("metadata") and error_data["metadata"].get("timestamp"):
                error_data["metadata"]["timestamp"] = error_data["metadata"][
                    "timestamp"
                ].isoformat()
            raise HTTPException(
                status_code=404,
                detail=error_data,
            )

        logger.info(
            "User account deleted",
            metadata={"user_id": str(current_user.id)},
        )

        return success_response(
            data={"message": "Account deleted successfully"},
            request_id=request_id,
        ).model_dump()

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Failed to delete user account",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        error_data = error_response(
            code="INTERNAL_ERROR",
            message="Failed to delete user account",
            request_id=request_id,
        ).model_dump()
        # Convert datetime to ISO format string for JSON serialization
        if error_data.get("metadata") and error_data["metadata"].get("timestamp"):
            error_data["metadata"]["timestamp"] = error_data["metadata"]["timestamp"].isoformat()
        raise HTTPException(
            status_code=500,
            detail=error_data,
        )

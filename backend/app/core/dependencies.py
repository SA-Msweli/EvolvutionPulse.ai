"""Dependency injection utilities"""

from typing import Optional
from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.auth_service import AuthService
from app.services.user_service import UserService
from app.models.user import User
from app.utils.response import generate_request_id, error_response


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Get the current authenticated user from the request token.

    Raises:
        HTTPException: If token is missing, invalid, or expired
    """
    request_id = generate_request_id()

    # Get token from header
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        error_data = error_response(
            code="AUTH_UNAUTHORIZED",
            message="Missing or invalid authorization header",
            request_id=request_id,
        ).model_dump()
        # Convert datetime to ISO format string for JSON serialization
        if error_data.get("metadata") and error_data["metadata"].get("timestamp"):
            error_data["metadata"]["timestamp"] = error_data["metadata"]["timestamp"].isoformat()
        raise HTTPException(
            status_code=401,
            detail=error_data,
        )

    token = auth_header.split(" ")[1]

    # Validate token
    auth_service = AuthService(db)
    user_id_obj = await auth_service.validate_token(token)

    if not user_id_obj:
        error_data = error_response(
            code="AUTH_TOKEN_INVALID",
            message="Invalid or expired token",
            request_id=request_id,
        ).model_dump()
        # Convert datetime to ISO format string for JSON serialization
        if error_data.get("metadata") and error_data["metadata"].get("timestamp"):
            error_data["metadata"]["timestamp"] = error_data["metadata"]["timestamp"].isoformat()
        raise HTTPException(
            status_code=401,
            detail=error_data,
        )

    # Get full user from database
    user_service = UserService(db)
    user = await user_service.get_user_by_id(user_id_obj.id)

    if not user:
        error_data = error_response(
            code="RESOURCE_NOT_FOUND",
            message="User not found",
            request_id=request_id,
        ).model_dump()
        # Convert datetime to ISO format string for JSON serialization
        if error_data.get("metadata") and error_data["metadata"].get("timestamp"):
            error_data["metadata"]["timestamp"] = error_data["metadata"]["timestamp"].isoformat()
        raise HTTPException(
            status_code=404,
            detail=error_data,
        )

    return user

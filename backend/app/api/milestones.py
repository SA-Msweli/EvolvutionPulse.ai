"""Milestones API routes"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.services.milestone_tracker import MilestoneTracker
from app.utils.response import (
    generate_request_id,
    success_response,
    error_response,
    list_response,
)
from app.utils.logger import Logger

logger = Logger(__name__)

router = APIRouter(tags=["milestones"])


@router.get(
    "/goals/{goal_id}",
    status_code=200,
    summary="Get goal milestones",
    description="Get all milestones for a specific goal",
    response_model=dict,
)
async def get_goal_milestones(
    goal_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
):
    """
    Get goal milestones.

    Requirements: 7.1, 7.2, 7.3, 7.4, 7.5

    - Return milestones at 25%, 50%, 75%, 100% progress
    - Include milestone achievement dates
    - Support pagination
    """
    request_id = generate_request_id()

    try:
        # Create milestone tracker
        tracker = MilestoneTracker(db)

        # Calculate skip
        skip = (page - 1) * page_size

        # Get milestones
        milestones = await tracker.get_milestones(
            goal_id=goal_id,
            user_id=current_user.id,
            skip=skip,
            limit=page_size,
        )

        # Get total count
        total = await tracker.count_milestones(
            goal_id=goal_id,
            user_id=current_user.id,
        )

        # Convert to response
        milestones_data = [
            {
                "id": str(m.id),
                "goal_id": str(m.goal_id),
                "progress_percentage": m.progress_percentage,
                "achieved_at": m.achieved_at.isoformat() if m.achieved_at else None,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in milestones
        ]

        # Log milestones retrieval
        logger.info(
            "Goal milestones retrieved",
            metadata={
                "goal_id": str(goal_id),
                "milestones_count": len(milestones_data),
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return list_response(
            data=milestones_data,
            request_id=request_id,
            page=page,
            page_size=page_size,
            total=total,
        ).model_dump()

    except ValueError as e:
        # Authorization or validation error
        error_msg = str(e)
        logger.warning(
            "Goal milestones retrieval failed",
            metadata={
                "goal_id": str(goal_id),
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=403 if "not found" not in error_msg.lower() else 404,
            detail=error_response(
                code="FORBIDDEN" if "not found" not in error_msg.lower() else "RESOURCE_NOT_FOUND",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to get goal milestones",
            error=e,
            metadata={"goal_id": str(goal_id), "user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get goal milestones",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/users/me",
    status_code=200,
    summary="Get user milestones",
    description="Get all milestones achieved by the authenticated user",
    response_model=dict,
)
async def get_user_milestones(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
):
    """
    Get user milestones.

    Requirements: 7.1, 7.2, 7.3, 7.4, 7.5

    - Return all milestones for user
    - Include goal information
    - Sort by achievement date (newest first)
    - Support pagination
    """
    request_id = generate_request_id()

    try:
        # Create milestone tracker
        tracker = MilestoneTracker(db)

        # Calculate skip
        skip = (page - 1) * page_size

        # Get user milestones
        milestones = await tracker.get_user_milestones(
            user_id=current_user.id,
            skip=skip,
            limit=page_size,
        )

        # Get total count
        total = await tracker.count_user_milestones(
            user_id=current_user.id,
        )

        # Convert to response
        milestones_data = [
            {
                "id": str(m.id),
                "goal_id": str(m.goal_id),
                "goal_title": m.goal.title if hasattr(m, "goal") and m.goal else None,
                "progress_percentage": m.progress_percentage,
                "achieved_at": m.achieved_at.isoformat() if m.achieved_at else None,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in milestones
        ]

        # Log milestones retrieval
        logger.info(
            "User milestones retrieved",
            metadata={
                "milestones_count": len(milestones_data),
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return list_response(
            data=milestones_data,
            request_id=request_id,
            page=page,
            page_size=page_size,
            total=total,
        ).model_dump()

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to get user milestones",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get user milestones",
                request_id=request_id,
            ).model_dump(),
        )

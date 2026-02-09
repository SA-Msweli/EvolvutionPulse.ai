"""Progress tracking API routes"""

from uuid import UUID
from datetime import datetime, timedelta, UTC

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.services.progress_calculator import ProgressCalculator
from app.services.streak_tracker import StreakTracker
from app.utils.response import (
    generate_request_id,
    success_response,
    error_response,
)
from app.utils.logger import Logger

logger = Logger(__name__)

router = APIRouter(tags=["progress"])


@router.get(
    "/goals/{goal_id}",
    status_code=200,
    summary="Get goal progress",
    description="Get progress percentage and metrics for a specific goal",
    response_model=dict,
)
async def get_goal_progress(
    goal_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get goal progress.

    Requirements: 1.1, 1.2, 1.3, 1.4, 1.5

    - Calculate progress percentage
    - Return tasks completed and total
    - Include progress timestamp
    """
    request_id = generate_request_id()

    try:
        # Create progress calculator
        calculator = ProgressCalculator(db)

        # Calculate goal progress
        progress = await calculator.calculate_goal_progress(
            goal_id=goal_id,
            user_id=current_user.id,
        )

        # Log progress retrieval
        logger.info(
            "Goal progress retrieved",
            metadata={
                "goal_id": str(goal_id),
                "progress": progress["progress_percentage"],
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return success_response(
            data=progress,
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Authorization or validation error
        error_msg = str(e)
        logger.warning(
            "Goal progress retrieval failed",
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
            "Failed to get goal progress",
            error=e,
            metadata={"goal_id": str(goal_id), "user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get goal progress",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/plans/{plan_id}",
    status_code=200,
    summary="Get plan progress",
    description="Get progress percentage and metrics for a specific plan",
    response_model=dict,
)
async def get_plan_progress(
    plan_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get plan progress.

    Requirements: 1.1, 1.2, 1.3, 1.4, 1.5

    - Calculate progress percentage
    - Return tasks completed and total
    - Include progress timestamp
    """
    request_id = generate_request_id()

    try:
        # Create progress calculator
        calculator = ProgressCalculator(db)

        # Calculate plan progress
        progress = await calculator.calculate_plan_progress(
            plan_id=plan_id,
            user_id=current_user.id,
        )

        # Log progress retrieval
        logger.info(
            "Plan progress retrieved",
            metadata={
                "plan_id": str(plan_id),
                "progress": progress["progress_percentage"],
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return success_response(
            data=progress,
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Authorization or validation error
        error_msg = str(e)
        logger.warning(
            "Plan progress retrieval failed",
            metadata={
                "plan_id": str(plan_id),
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
            "Failed to get plan progress",
            error=e,
            metadata={"plan_id": str(plan_id), "user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get plan progress",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/users/me",
    status_code=200,
    summary="Get overall progress",
    description="Get overall progress metrics for the authenticated user",
    response_model=dict,
)
async def get_overall_progress(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get overall progress.

    Requirements: 2.1, 2.2, 2.3, 2.4, 2.5

    - Calculate success rate
    - Return completed and total goals
    - Include success rate by category
    """
    request_id = generate_request_id()

    try:
        # Create progress calculator
        calculator = ProgressCalculator(db)

        # Calculate overall progress
        progress = await calculator.calculate_success_rate(
            user_id=current_user.id,
        )

        # Log progress retrieval
        logger.info(
            "Overall progress retrieved",
            metadata={
                "success_rate": progress["success_rate"],
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return success_response(
            data=progress,
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to get overall progress",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get overall progress",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/streaks/me",
    status_code=200,
    summary="Get user streaks",
    description="Get current and longest streaks for the authenticated user",
    response_model=dict,
)
async def get_user_streaks(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get user streaks.

    Requirements: 3.1, 3.2, 3.3, 3.4, 3.5

    - Return current streak
    - Return longest streak
    - Include last activity date
    """
    request_id = generate_request_id()

    try:
        # Create streak tracker
        tracker = StreakTracker(db)

        # Get streaks
        streaks = await tracker.get_streaks(user_id=current_user.id)

        # Log streaks retrieval
        logger.info(
            "User streaks retrieved",
            metadata={
                "current_streak": streaks["current_streak"],
                "longest_streak": streaks["longest_streak"],
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return success_response(
            data=streaks,
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to get user streaks",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get user streaks",
                request_id=request_id,
            ).model_dump(),
        )

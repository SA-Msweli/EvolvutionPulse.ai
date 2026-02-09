"""Habit Formation Support API endpoints

Provides endpoints for:
- Getting habit statistics
- Tracking streaks
- Providing guidance
- Celebrating milestones

All operations are tracked with Opik for quality measurement.

Validates Requirements 7.1-7.5 (Habit Formation Support)
"""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, get_current_user
from app.models.user import User
from app.services.habit_tracker import HabitTracker
from app.core.gemini_client import GeminiClient
from app.utils.response import success_response, error_response
from app.utils.logger import Logger

logger = Logger(__name__)
router = APIRouter()


@router.get("/stats", tags=["habits"])
async def get_habit_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Get habit statistics for the current user
    
    Returns statistics about all recurring tasks (habits) for the user,
    including current streaks and milestones reached.
    
    Validates Requirement 7.1-7.5 (Habit Formation Support)
    
    Returns:
        Dict with habit statistics including:
        - total_habits: Total number of recurring tasks
        - active_streaks: Number of active streaks
        - milestones_reached: Number of milestones reached
        - habits: List of habit details with streaks and milestones
    """
    try:
        # Initialize habit tracker
        gemini_client = GeminiClient()
        habit_tracker = HabitTracker(gemini_client, db)
        
        # Get habit statistics
        stats = await habit_tracker.get_habit_stats(current_user.id)
        
        logger.info(
            f"Retrieved habit stats: user_id={current_user.id}, "
            f"habits={stats.get('total_habits', 0)}"
        )
        
        return success_response(
            data=stats,
            message="Habit statistics retrieved successfully"
        )
        
    except Exception as e:
        logger.error(f"Failed to get habit stats: {e}")
        return error_response(
            code="HABIT_STATS_ERROR",
            message="Failed to retrieve habit statistics",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@router.post("/guidance/{task_id}", tags=["habits"])
async def get_habit_guidance(
    task_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Get habit formation guidance for a recurring task
    
    Provides guidance for building and maintaining a habit.
    
    Validates Requirement 7.1:
    - WHEN a user creates a recurring task, provide habit formation guidance
    
    Args:
        task_id: UUID of the recurring task
        
    Returns:
        Dict with guidance message and tips
    """
    try:
        from app.models.task import Task
        from sqlalchemy import select, and_
        
        # Get the task
        task_stmt = select(Task).where(
            and_(
                Task.id == task_id,
                Task.user_id == current_user.id,
                Task.recurrence_pattern.isnot(None),
                Task.deleted_at.is_(None),
            )
        )
        result = await db.execute(task_stmt)
        task = result.scalar_one_or_none()
        
        if not task:
            return error_response(
                code="TASK_NOT_FOUND",
                message="Recurring task not found",
                status_code=status.HTTP_404_NOT_FOUND
            )
        
        # Initialize habit tracker
        gemini_client = GeminiClient()
        habit_tracker = HabitTracker(gemini_client, db)
        
        # Get habit guidance
        guidance = await habit_tracker.provide_habit_guidance(
            user_id=current_user.id,
            task_id=task_id,
            task_title=task.title,
            recurrence_pattern=task.recurrence_pattern,
        )
        
        logger.info(
            f"Provided habit guidance: user_id={current_user.id}, "
            f"task_id={task_id}"
        )
        
        return success_response(
            data=guidance,
            message="Habit guidance provided successfully"
        )
        
    except Exception as e:
        logger.error(f"Failed to get habit guidance: {e}")
        return error_response(
            code="HABIT_GUIDANCE_ERROR",
            message="Failed to provide habit guidance",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@router.post("/encouragement/{task_id}", tags=["habits"])
async def get_streak_encouragement(
    task_id: UUID,
    current_streak: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Get encouragement for maintaining a streak
    
    Provides motivational support for maintaining a habit streak.
    
    Validates Requirement 7.2:
    - WHEN a user maintains a streak, provide encouragement
    
    Args:
        task_id: UUID of the recurring task
        current_streak: Current streak count (days)
        
    Returns:
        Dict with encouragement message
    """
    try:
        from app.models.task import Task
        from sqlalchemy import select, and_
        
        # Get the task
        task_stmt = select(Task).where(
            and_(
                Task.id == task_id,
                Task.user_id == current_user.id,
                Task.recurrence_pattern.isnot(None),
                Task.deleted_at.is_(None),
            )
        )
        result = await db.execute(task_stmt)
        task = result.scalar_one_or_none()
        
        if not task:
            return error_response(
                code="TASK_NOT_FOUND",
                message="Recurring task not found",
                status_code=status.HTTP_404_NOT_FOUND
            )
        
        # Initialize habit tracker
        gemini_client = GeminiClient()
        habit_tracker = HabitTracker(gemini_client, db)
        
        # Get streak encouragement
        encouragement = await habit_tracker.provide_streak_encouragement(
            user_id=current_user.id,
            task_id=task_id,
            task_title=task.title,
            current_streak=current_streak,
        )
        
        logger.info(
            f"Provided streak encouragement: user_id={current_user.id}, "
            f"task_id={task_id}, streak={current_streak}"
        )
        
        return success_response(
            data=encouragement,
            message="Streak encouragement provided successfully"
        )
        
    except Exception as e:
        logger.error(f"Failed to get streak encouragement: {e}")
        return error_response(
            code="STREAK_ENCOURAGEMENT_ERROR",
            message="Failed to provide streak encouragement",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@router.post("/recovery/{task_id}", tags=["habits"])
async def get_recovery_guidance(
    task_id: UUID,
    previous_streak: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Get recovery guidance when a streak breaks
    
    Provides compassionate guidance for recovering from a broken streak.
    
    Validates Requirement 7.3:
    - WHEN a user breaks a streak, provide recovery guidance
    
    Args:
        task_id: UUID of the recurring task
        previous_streak: The streak that was broken (days)
        
    Returns:
        Dict with recovery guidance message
    """
    try:
        from app.models.task import Task
        from sqlalchemy import select, and_
        
        # Get the task
        task_stmt = select(Task).where(
            and_(
                Task.id == task_id,
                Task.user_id == current_user.id,
                Task.recurrence_pattern.isnot(None),
                Task.deleted_at.is_(None),
            )
        )
        result = await db.execute(task_stmt)
        task = result.scalar_one_or_none()
        
        if not task:
            return error_response(
                code="TASK_NOT_FOUND",
                message="Recurring task not found",
                status_code=status.HTTP_404_NOT_FOUND
            )
        
        # Initialize habit tracker
        gemini_client = GeminiClient()
        habit_tracker = HabitTracker(gemini_client, db)
        
        # Get recovery guidance
        recovery = await habit_tracker.provide_recovery_guidance(
            user_id=current_user.id,
            task_id=task_id,
            task_title=task.title,
            previous_streak=previous_streak,
        )
        
        logger.info(
            f"Provided recovery guidance: user_id={current_user.id}, "
            f"task_id={task_id}, previous_streak={previous_streak}"
        )
        
        return success_response(
            data=recovery,
            message="Recovery guidance provided successfully"
        )
        
    except Exception as e:
        logger.error(f"Failed to get recovery guidance: {e}")
        return error_response(
            code="RECOVERY_GUIDANCE_ERROR",
            message="Failed to provide recovery guidance",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@router.post("/check-milestones/{task_id}", tags=["habits"])
async def check_habit_milestones(
    task_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Check if a habit has reached a milestone
    
    Checks if the current streak for a recurring task has reached
    30 days or 66 days, and returns celebration if so.
    
    Validates Requirements 7.4 and 7.5:
    - 7.4: WHEN a user completes a habit for 30 days, celebrate
    - 7.5: WHEN a user completes a habit for 66 days, celebrate
    
    Args:
        task_id: UUID of the recurring task
        
    Returns:
        Dict with milestone celebration if reached, or empty dict if not
    """
    try:
        # Initialize habit tracker
        gemini_client = GeminiClient()
        habit_tracker = HabitTracker(gemini_client, db)
        
        # Check for milestones
        milestone = await habit_tracker.check_habit_milestones(
            user_id=current_user.id,
            task_id=task_id,
        )
        
        if milestone:
            logger.info(
                f"Habit milestone reached: user_id={current_user.id}, "
                f"task_id={task_id}, milestone={milestone.get('milestone_type')}"
            )
            return success_response(
                data=milestone,
                message="Milestone reached!"
            )
        else:
            return success_response(
                data={},
                message="No milestone reached yet"
            )
        
    except Exception as e:
        logger.error(f"Failed to check habit milestones: {e}")
        return error_response(
            code="MILESTONE_CHECK_ERROR",
            message="Failed to check habit milestones",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

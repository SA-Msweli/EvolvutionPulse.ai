"""Habit Formation Support service for tracking and guiding habit formation

This module implements the HabitTracker class which provides:
- Habit formation guidance for recurring tasks
- Streak tracking and encouragement
- Recovery guidance when streaks break
- Milestone celebrations (30 days, 66 days)

All operations are tracked with Opik for quality measurement.

Validates Requirements 7.1-7.5:
- 7.1: WHEN a user creates a recurring task, provide habit formation guidance
- 7.2: WHEN a user maintains a streak, provide encouragement
- 7.3: WHEN a user breaks a streak, provide recovery guidance
- 7.4: WHEN a user completes a habit for 30 days, celebrate
- 7.5: WHEN a user completes a habit for 66 days, celebrate
"""

import logging
import time
from datetime import datetime, UTC, timedelta
from typing import Optional, Dict, Any, List
from uuid import UUID

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task import Task
from app.models.streak import Streak
from app.models.coaching_message import CoachingMessage
from app.services.trace_recorder import (
    safe_track,
    get_trace,
    safe_log_metrics,
    safe_log_metadata,
)
from app.core.gemini_client import GeminiClient

logger = logging.getLogger(__name__)


class HabitTracker:
    """Habit Formation Support service
    
    Provides guidance and tracking for habit formation through:
    - Identifying recurring tasks as habits
    - Tracking streaks for recurring tasks
    - Providing encouragement and guidance
    - Celebrating milestones (30 days, 66 days)
    - Helping users recover from broken streaks
    
    Validates Requirements 7.1-7.5 (Habit Formation Support)
    """
    
    # Milestone days for celebration
    MILESTONE_30_DAYS = 30
    MILESTONE_66_DAYS = 66
    
    def __init__(self, gemini_client: GeminiClient, db_session: AsyncSession):
        """Initialize HabitTracker
        
        Args:
            gemini_client: Gemini AI client for generating guidance
            db_session: Database session for persistence
        """
        self.gemini_client = gemini_client
        self.db_session = db_session

    @safe_track(project_name="Habit Formation")
    async def provide_habit_guidance(
        self,
        user_id: UUID,
        task_id: UUID,
        task_title: str,
        recurrence_pattern: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Provide habit formation guidance for a recurring task
        
        Validates Requirement 7.1:
        - WHEN a user creates a recurring task, provide habit formation guidance
        
        Args:
            user_id: UUID of the user
            task_id: UUID of the task
            task_title: Title of the task
            recurrence_pattern: Recurrence pattern (daily, weekly, etc.)
            
        Returns:
            Dict with guidance message and tips
            
        Raises:
            Exception: If guidance generation fails
        """
        trace = get_trace()
        start_time = time.time()
        
        try:
            # Log metadata
            safe_log_metadata(trace, {
                "user_id": str(user_id),
                "task_id": str(task_id),
                "task_title": task_title,
                "recurrence_pattern": recurrence_pattern,
            })
            
            # Generate habit formation guidance using AI
            prompt = f"""
            A user is creating a recurring habit: "{task_title}"
            Recurrence pattern: {recurrence_pattern or 'daily'}
            
            Provide habit formation guidance that includes:
            1. Why this habit is valuable
            2. Tips for building the habit successfully
            3. How to stay consistent
            4. What to do if they miss a day
            
            Keep the response concise and motivating.
            """
            
            response = await self.gemini_client.generate(prompt)
            guidance_text = response.get("text", "")
            
            # Create coaching message for the guidance
            coaching_msg = CoachingMessage(
                user_id=user_id,
                type="habit_formation_guidance",
                message=guidance_text,
                context=f"Habit: {task_title}",
            )
            self.db_session.add(coaching_msg)
            await self.db_session.flush()
            
            # Log metrics
            generation_time_ms = (time.time() - start_time) * 1000
            safe_log_metrics(trace, {
                "guidance_generated": True,
                "generation_time_ms": generation_time_ms,
                "task_id": str(task_id),
                "user_id": str(user_id),
            })
            
            logger.info(
                f"Provided habit guidance: user_id={user_id}, "
                f"task_id={task_id}, time={generation_time_ms:.0f}ms"
            )
            
            return {
                "success": True,
                "guidance": guidance_text,
                "coaching_message_id": str(coaching_msg.id),
                "task_id": str(task_id),
            }
            
        except Exception as e:
            logger.error(f"Failed to provide habit guidance: {e}")
            safe_log_metrics(trace, {
                "guidance_generated": False,
                "error": str(e),
            })
            raise

    @safe_track(project_name="Habit Formation")
    async def provide_streak_encouragement(
        self,
        user_id: UUID,
        task_id: UUID,
        task_title: str,
        current_streak: int,
    ) -> Dict[str, Any]:
        """Provide encouragement for maintaining a streak
        
        Validates Requirement 7.2:
        - WHEN a user maintains a streak, provide encouragement
        
        Args:
            user_id: UUID of the user
            task_id: UUID of the task
            task_title: Title of the task
            current_streak: Current streak count (days)
            
        Returns:
            Dict with encouragement message
            
        Raises:
            Exception: If encouragement generation fails
        """
        trace = get_trace()
        start_time = time.time()
        
        try:
            # Log metadata
            safe_log_metadata(trace, {
                "user_id": str(user_id),
                "task_id": str(task_id),
                "task_title": task_title,
                "current_streak": current_streak,
            })
            
            # Generate encouragement using AI
            prompt = f"""
            A user has maintained a {current_streak}-day streak for the habit: "{task_title}"
            
            Provide encouraging and motivating feedback that:
            1. Celebrates their consistency
            2. Acknowledges the difficulty of maintaining habits
            3. Encourages them to continue
            4. Mentions upcoming milestones (30 days, 66 days)
            
            Keep the response concise and uplifting.
            """
            
            response = await self.gemini_client.generate(prompt)
            encouragement_text = response.get("text", "")
            
            # Create coaching message for the encouragement
            coaching_msg = CoachingMessage(
                user_id=user_id,
                type="streak_encouragement",
                message=encouragement_text,
                context=f"Streak: {current_streak} days for {task_title}",
            )
            self.db_session.add(coaching_msg)
            await self.db_session.flush()
            
            # Log metrics
            generation_time_ms = (time.time() - start_time) * 1000
            safe_log_metrics(trace, {
                "encouragement_generated": True,
                "generation_time_ms": generation_time_ms,
                "current_streak": current_streak,
                "task_id": str(task_id),
                "user_id": str(user_id),
            })
            
            logger.info(
                f"Provided streak encouragement: user_id={user_id}, "
                f"streak={current_streak}, time={generation_time_ms:.0f}ms"
            )
            
            return {
                "success": True,
                "encouragement": encouragement_text,
                "coaching_message_id": str(coaching_msg.id),
                "current_streak": current_streak,
            }
            
        except Exception as e:
            logger.error(f"Failed to provide streak encouragement: {e}")
            safe_log_metrics(trace, {
                "encouragement_generated": False,
                "error": str(e),
            })
            raise

    @safe_track(project_name="Habit Formation")
    async def provide_recovery_guidance(
        self,
        user_id: UUID,
        task_id: UUID,
        task_title: str,
        previous_streak: int,
    ) -> Dict[str, Any]:
        """Provide recovery guidance when a streak breaks
        
        Validates Requirement 7.3:
        - WHEN a user breaks a streak, provide recovery guidance
        
        Args:
            user_id: UUID of the user
            task_id: UUID of the task
            task_title: Title of the task
            previous_streak: The streak that was broken (days)
            
        Returns:
            Dict with recovery guidance message
            
        Raises:
            Exception: If guidance generation fails
        """
        trace = get_trace()
        start_time = time.time()
        
        try:
            # Log metadata
            safe_log_metadata(trace, {
                "user_id": str(user_id),
                "task_id": str(task_id),
                "task_title": task_title,
                "previous_streak": previous_streak,
            })
            
            # Generate recovery guidance using AI
            prompt = f"""
            A user broke their {previous_streak}-day streak for the habit: "{task_title}"
            
            Provide compassionate recovery guidance that:
            1. Normalizes breaking streaks (it happens to everyone)
            2. Emphasizes that one missed day doesn't mean failure
            3. Provides practical tips to get back on track
            4. Encourages them to start a new streak immediately
            5. Reminds them of their previous success
            
            Keep the response supportive and motivating.
            """
            
            response = await self.gemini_client.generate(prompt)
            recovery_text = response.get("text", "")
            
            # Create coaching message for the recovery guidance
            coaching_msg = CoachingMessage(
                user_id=user_id,
                type="streak_recovery_guidance",
                message=recovery_text,
                context=f"Broken streak: {previous_streak} days for {task_title}",
            )
            self.db_session.add(coaching_msg)
            await self.db_session.flush()
            
            # Log metrics
            generation_time_ms = (time.time() - start_time) * 1000
            safe_log_metrics(trace, {
                "recovery_guidance_generated": True,
                "generation_time_ms": generation_time_ms,
                "previous_streak": previous_streak,
                "task_id": str(task_id),
                "user_id": str(user_id),
            })
            
            logger.info(
                f"Provided recovery guidance: user_id={user_id}, "
                f"previous_streak={previous_streak}, time={generation_time_ms:.0f}ms"
            )
            
            return {
                "success": True,
                "recovery_guidance": recovery_text,
                "coaching_message_id": str(coaching_msg.id),
                "previous_streak": previous_streak,
            }
            
        except Exception as e:
            logger.error(f"Failed to provide recovery guidance: {e}")
            safe_log_metrics(trace, {
                "recovery_guidance_generated": False,
                "error": str(e),
            })
            raise

    @safe_track(project_name="Habit Formation")
    async def celebrate_milestone(
        self,
        user_id: UUID,
        task_id: UUID,
        task_title: str,
        days_completed: int,
    ) -> Dict[str, Any]:
        """Celebrate habit milestones (30 days, 66 days)
        
        Validates Requirements 7.4 and 7.5:
        - 7.4: WHEN a user completes a habit for 30 days, celebrate
        - 7.5: WHEN a user completes a habit for 66 days, celebrate
        
        Args:
            user_id: UUID of the user
            task_id: UUID of the task
            task_title: Title of the task
            days_completed: Number of days completed
            
        Returns:
            Dict with celebration message
            
        Raises:
            Exception: If celebration generation fails
        """
        trace = get_trace()
        start_time = time.time()
        
        try:
            # Determine milestone type
            if days_completed == self.MILESTONE_30_DAYS:
                milestone_type = "30_days"
                milestone_name = "30-Day Habit Master"
            elif days_completed == self.MILESTONE_66_DAYS:
                milestone_type = "66_days"
                milestone_name = "66-Day Habit Expert"
            else:
                milestone_type = "custom"
                milestone_name = f"{days_completed}-Day Milestone"
            
            # Log metadata
            safe_log_metadata(trace, {
                "user_id": str(user_id),
                "task_id": str(task_id),
                "task_title": task_title,
                "days_completed": days_completed,
                "milestone_type": milestone_type,
            })
            
            # Generate celebration message using AI
            prompt = f"""
            A user has completed the habit "{task_title}" for {days_completed} consecutive days!
            This is a major achievement - they've earned the "{milestone_name}" badge.
            
            Create an enthusiastic celebration message that:
            1. Celebrates their incredible achievement
            2. Acknowledges the discipline and commitment required
            3. Highlights what they've accomplished
            4. Encourages them to continue building on this success
            5. Mentions the next milestone if applicable
            
            Make it celebratory and inspiring!
            """
            
            response = await self.gemini_client.generate(prompt)
            celebration_text = response.get("text", "")
            
            # Create coaching message for the celebration
            coaching_msg = CoachingMessage(
                user_id=user_id,
                type="milestone_celebration",
                message=celebration_text,
                context=f"Milestone: {milestone_name} - {days_completed} days for {task_title}",
            )
            self.db_session.add(coaching_msg)
            await self.db_session.flush()
            
            # Log metrics
            generation_time_ms = (time.time() - start_time) * 1000
            safe_log_metrics(trace, {
                "celebration_generated": True,
                "generation_time_ms": generation_time_ms,
                "milestone_type": milestone_type,
                "days_completed": days_completed,
                "task_id": str(task_id),
                "user_id": str(user_id),
            })
            
            logger.info(
                f"Celebrated milestone: user_id={user_id}, "
                f"milestone={milestone_type}, days={days_completed}, time={generation_time_ms:.0f}ms"
            )
            
            return {
                "success": True,
                "celebration": celebration_text,
                "coaching_message_id": str(coaching_msg.id),
                "milestone_type": milestone_type,
                "milestone_name": milestone_name,
                "days_completed": days_completed,
            }
            
        except Exception as e:
            logger.error(f"Failed to celebrate milestone: {e}")
            safe_log_metrics(trace, {
                "celebration_generated": False,
                "error": str(e),
            })
            raise

    async def check_habit_milestones(
        self,
        user_id: UUID,
        task_id: UUID,
    ) -> Optional[Dict[str, Any]]:
        """Check if a habit has reached a milestone
        
        Checks if the current streak for a recurring task has reached
        30 days or 66 days, and returns celebration if so.
        
        Args:
            user_id: UUID of the user
            task_id: UUID of the task
            
        Returns:
            Dict with milestone celebration if reached, None otherwise
        """
        try:
            # Get the task to verify it's recurring
            task_stmt = select(Task).where(
                and_(
                    Task.id == task_id,
                    Task.user_id == user_id,
                    Task.recurrence_pattern.isnot(None),
                    Task.deleted_at.is_(None),
                )
            )
            result = await self.db_session.execute(task_stmt)
            task = result.scalar_one_or_none()
            
            if not task:
                logger.debug(f"Task not found or not recurring: task_id={task_id}")
                return None
            
            # Calculate current streak for this task
            completion_dates_stmt = select(
                func.date(Task.completed_at).label("completion_date")
            ).where(
                and_(
                    Task.id == task_id,
                    Task.completed_at.isnot(None),
                    Task.deleted_at.is_(None),
                )
            ).distinct().order_by("completion_date")
            
            result = await self.db_session.execute(completion_dates_stmt)
            completion_dates = [row[0] for row in result.fetchall()]
            
            if not completion_dates:
                return None
            
            # Calculate current streak
            current_streak = 1
            for i in range(len(completion_dates) - 1, 0, -1):
                prev_date = completion_dates[i - 1]
                curr_date = completion_dates[i]
                
                if (curr_date - prev_date).days == 1:
                    current_streak += 1
                else:
                    break
            
            # Check if milestone reached
            if current_streak == self.MILESTONE_30_DAYS or current_streak == self.MILESTONE_66_DAYS:
                logger.info(
                    f"Habit milestone reached: user_id={user_id}, "
                    f"task_id={task_id}, days={current_streak}"
                )
                return await self.celebrate_milestone(
                    user_id=user_id,
                    task_id=task_id,
                    task_title=task.title,
                    days_completed=current_streak,
                )
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to check habit milestones: {e}")
            return None

    async def get_habit_stats(
        self,
        user_id: UUID,
    ) -> Dict[str, Any]:
        """Get habit statistics for a user
        
        Returns statistics about all recurring tasks (habits) for a user,
        including current streaks and milestones reached.
        
        Args:
            user_id: UUID of the user
            
        Returns:
            Dict with habit statistics
        """
        try:
            # Get all recurring tasks for the user
            recurring_tasks_stmt = select(Task).where(
                and_(
                    Task.user_id == user_id,
                    Task.recurrence_pattern.isnot(None),
                    Task.deleted_at.is_(None),
                )
            )
            result = await self.db_session.execute(recurring_tasks_stmt)
            recurring_tasks = result.scalars().all()
            
            habits = []
            total_active_streaks = 0
            total_milestones = 0
            
            for task in recurring_tasks:
                # Calculate streak for this task
                completion_dates_stmt = select(
                    func.date(Task.completed_at).label("completion_date")
                ).where(
                    and_(
                        Task.id == task.id,
                        Task.completed_at.isnot(None),
                        Task.deleted_at.is_(None),
                    )
                ).distinct().order_by("completion_date")
                
                result = await self.db_session.execute(completion_dates_stmt)
                completion_dates = [row[0] for row in result.fetchall()]
                
                current_streak = 0
                if completion_dates:
                    current_streak = 1
                    for i in range(len(completion_dates) - 1, 0, -1):
                        prev_date = completion_dates[i - 1]
                        curr_date = completion_dates[i]
                        
                        if (curr_date - prev_date).days == 1:
                            current_streak += 1
                        else:
                            break
                
                # Check for milestones
                milestone_reached = None
                if current_streak >= self.MILESTONE_66_DAYS:
                    milestone_reached = "66_days"
                    total_milestones += 1
                elif current_streak >= self.MILESTONE_30_DAYS:
                    milestone_reached = "30_days"
                    total_milestones += 1
                
                if current_streak > 0:
                    total_active_streaks += 1
                
                habits.append({
                    "task_id": str(task.id),
                    "task_title": task.title,
                    "current_streak": current_streak,
                    "milestone_reached": milestone_reached,
                    "recurrence_pattern": task.recurrence_pattern,
                })
            
            logger.info(
                f"Retrieved habit stats: user_id={user_id}, "
                f"habits={len(habits)}, active_streaks={total_active_streaks}"
            )
            
            return {
                "user_id": str(user_id),
                "total_habits": len(recurring_tasks),
                "active_streaks": total_active_streaks,
                "milestones_reached": total_milestones,
                "habits": habits,
            }
            
        except Exception as e:
            logger.error(f"Failed to get habit stats: {e}")
            return {
                "user_id": str(user_id),
                "total_habits": 0,
                "active_streaks": 0,
                "milestones_reached": 0,
                "habits": [],
                "error": str(e),
            }

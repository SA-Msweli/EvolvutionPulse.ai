"""Progress Calculator service for calculating goal and plan progress metrics"""

import logging
from datetime import datetime, timedelta, UTC
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.goal import Goal
from app.models.plan import Plan
from app.models.task import Task
from app.models.progress_metric import ProgressMetric
from app.models.streak import Streak

logger = logging.getLogger(__name__)


class ProgressCalculator:
    """
    Calculates progress metrics for goals, plans, and user success rates.
    
    Provides methods to:
    - Calculate goal progress percentage
    - Calculate plan progress percentage
    - Calculate user success rate
    - Calculate and track streaks
    """

    def __init__(self, session: AsyncSession):
        """
        Initialize ProgressCalculator with database session.
        
        Args:
            session: AsyncSession for database operations
        """
        self.session = session

    async def calculate_goal_progress(self, goal_id: UUID, user_id: UUID) -> dict:
        """
        Calculate progress percentage for a goal.
        
        Progress is calculated as: (tasks_completed / tasks_total) * 100
        
        Args:
            goal_id: UUID of the goal
            user_id: UUID of the user
            
        Returns:
            dict with keys:
                - progress_percentage: float (0-100)
                - tasks_completed: int
                - tasks_total: int
                - goal_id: UUID
                - user_id: UUID
                
        Raises:
            ValueError: If goal not found or doesn't belong to user
        """
        # Verify goal exists and belongs to user
        goal_stmt = select(Goal).where(
            (Goal.id == goal_id) & (Goal.user_id == user_id)
        )
        goal_result = await self.session.execute(goal_stmt)
        goal = goal_result.scalar_one_or_none()
        
        if not goal:
            raise ValueError(f"Goal {goal_id} not found for user {user_id}")
        
        # Get all tasks for this goal (through plans)
        tasks_stmt = select(func.count(Task.id)).select_from(Task).join(
            Plan, Task.plan_id == Plan.id
        ).where(
            (Plan.goal_id == goal_id) & (Task.deleted_at.is_(None))
        )
        
        tasks_completed_stmt = select(func.count(Task.id)).select_from(Task).join(
            Plan, Task.plan_id == Plan.id
        ).where(
            (Plan.goal_id == goal_id) & 
            (Task.completed_at.isnot(None)) &
            (Task.deleted_at.is_(None))
        )
        
        # Execute queries
        total_result = await self.session.execute(tasks_stmt)
        tasks_total = total_result.scalar() or 0
        
        completed_result = await self.session.execute(tasks_completed_stmt)
        tasks_completed = completed_result.scalar() or 0
        
        # Calculate progress percentage
        progress_percentage = (
            (tasks_completed / tasks_total * 100) if tasks_total > 0 else 0.0
        )
        
        logger.info(
            f"Calculated goal progress: goal_id={goal_id}, "
            f"progress={progress_percentage:.1f}%, "
            f"tasks={tasks_completed}/{tasks_total}"
        )
        
        return {
            "progress_percentage": progress_percentage,
            "tasks_completed": tasks_completed,
            "tasks_total": tasks_total,
            "goal_id": goal_id,
            "user_id": user_id,
        }

    async def calculate_plan_progress(self, plan_id: UUID, user_id: UUID) -> dict:
        """
        Calculate progress percentage for a plan.
        
        Progress is calculated as: (tasks_completed / tasks_total) * 100
        
        Args:
            plan_id: UUID of the plan
            user_id: UUID of the user
            
        Returns:
            dict with keys:
                - progress_percentage: float (0-100)
                - tasks_completed: int
                - tasks_total: int
                - plan_id: UUID
                - user_id: UUID
                
        Raises:
            ValueError: If plan not found or doesn't belong to user
        """
        # Verify plan exists and belongs to user
        plan_stmt = select(Plan).where(
            (Plan.id == plan_id) & (Plan.user_id == user_id)
        )
        plan_result = await self.session.execute(plan_stmt)
        plan = plan_result.scalar_one_or_none()
        
        if not plan:
            raise ValueError(f"Plan {plan_id} not found for user {user_id}")
        
        # Get all tasks for this plan
        tasks_stmt = select(func.count(Task.id)).where(
            (Task.plan_id == plan_id) & (Task.deleted_at.is_(None))
        )
        
        tasks_completed_stmt = select(func.count(Task.id)).where(
            (Task.plan_id == plan_id) & 
            (Task.completed_at.isnot(None)) &
            (Task.deleted_at.is_(None))
        )
        
        # Execute queries
        total_result = await self.session.execute(tasks_stmt)
        tasks_total = total_result.scalar() or 0
        
        completed_result = await self.session.execute(tasks_completed_stmt)
        tasks_completed = completed_result.scalar() or 0
        
        # Calculate progress percentage
        progress_percentage = (
            (tasks_completed / tasks_total * 100) if tasks_total > 0 else 0.0
        )
        
        logger.info(
            f"Calculated plan progress: plan_id={plan_id}, "
            f"progress={progress_percentage:.1f}%, "
            f"tasks={tasks_completed}/{tasks_total}"
        )
        
        return {
            "progress_percentage": progress_percentage,
            "tasks_completed": tasks_completed,
            "tasks_total": tasks_total,
            "plan_id": plan_id,
            "user_id": user_id,
        }

    async def calculate_success_rate(self, user_id: UUID) -> dict:
        """
        Calculate user's overall success rate.
        
        Success rate is calculated as: (completed_goals / total_goals) * 100
        
        A goal is considered completed when status = 'completed'.
        
        Args:
            user_id: UUID of the user
            
        Returns:
            dict with keys:
                - success_rate_percentage: float (0-100)
                - goals_completed: int
                - goals_total: int
                - user_id: UUID
        """
        # Count total goals (not deleted)
        total_goals_stmt = select(func.count(Goal.id)).where(
            (Goal.user_id == user_id) & (Goal.deleted_at.is_(None))
        )
        
        # Count completed goals
        completed_goals_stmt = select(func.count(Goal.id)).where(
            (Goal.user_id == user_id) & 
            (Goal.status == "completed") &
            (Goal.deleted_at.is_(None))
        )
        
        # Execute queries
        total_result = await self.session.execute(total_goals_stmt)
        goals_total = total_result.scalar() or 0
        
        completed_result = await self.session.execute(completed_goals_stmt)
        goals_completed = completed_result.scalar() or 0
        
        # Calculate success rate
        success_rate_percentage = (
            (goals_completed / goals_total * 100) if goals_total > 0 else 0.0
        )
        
        logger.info(
            f"Calculated success rate: user_id={user_id}, "
            f"success_rate={success_rate_percentage:.1f}%, "
            f"goals={goals_completed}/{goals_total}"
        )
        
        return {
            "success_rate_percentage": success_rate_percentage,
            "goals_completed": goals_completed,
            "goals_total": goals_total,
            "user_id": user_id,
        }

    async def calculate_streaks(self, user_id: UUID) -> dict:
        """
        Calculate current and longest streaks for a user.
        
        A streak is a consecutive sequence of days where at least one task was completed.
        
        Args:
            user_id: UUID of the user
            
        Returns:
            dict with keys:
                - current_streak: int (days)
                - longest_streak: int (days)
                - last_activity_date: datetime or None
                - user_id: UUID
        """
        # Get all task completion dates for this user (ordered by date)
        completion_dates_stmt = select(
            func.date(Task.completed_at).label("completion_date")
        ).where(
            (Task.user_id == user_id) & 
            (Task.completed_at.isnot(None)) &
            (Task.deleted_at.is_(None))
        ).distinct().order_by("completion_date")
        
        result = await self.session.execute(completion_dates_stmt)
        completion_dates = [row[0] for row in result.fetchall()]
        
        if not completion_dates:
            # No completed tasks, no streak
            logger.info(f"No completed tasks for user {user_id}, streak=0")
            return {
                "current_streak": 0,
                "longest_streak": 0,
                "last_activity_date": None,
                "user_id": user_id,
            }
        
        # Calculate streaks
        current_streak = 0
        longest_streak = 0
        streak_count = 1
        
        for i in range(len(completion_dates)):
            if i == 0:
                streak_count = 1
            else:
                # Check if consecutive day
                prev_date = completion_dates[i - 1]
                curr_date = completion_dates[i]
                
                if (curr_date - prev_date).days == 1:
                    # Consecutive day, increment streak
                    streak_count += 1
                else:
                    # Gap in streak, reset
                    longest_streak = max(longest_streak, streak_count)
                    streak_count = 1
        
        # Don't forget the last streak
        longest_streak = max(longest_streak, streak_count)
        
        # Calculate current streak as the most recent consecutive streak
        # Start from the most recent completion date and count backwards
        current_streak = 1  # At least 1 if we have completion dates
        
        # Count backwards from the most recent date
        for i in range(len(completion_dates) - 1, 0, -1):
            prev_date = completion_dates[i - 1]
            curr_date = completion_dates[i]
            
            if (curr_date - prev_date).days == 1:
                # Consecutive day, increment streak
                current_streak += 1
            else:
                # Gap found, stop counting
                break
        
        last_activity_date = completion_dates[-1] if completion_dates else None
        
        logger.info(
            f"Calculated streaks: user_id={user_id}, "
            f"current_streak={current_streak}, "
            f"longest_streak={longest_streak}, "
            f"last_activity={last_activity_date}"
        )
        
        return {
            "current_streak": current_streak,
            "longest_streak": longest_streak,
            "last_activity_date": last_activity_date,
            "user_id": user_id,
        }

    async def record_progress_metric(
        self,
        user_id: UUID,
        goal_id: UUID,
        plan_id: Optional[UUID] = None,
        progress_percentage: float = 0.0,
        tasks_completed: int = 0,
        tasks_total: int = 0,
    ) -> ProgressMetric:
        """
        Record a progress metric in the database.
        
        Args:
            user_id: UUID of the user
            goal_id: UUID of the goal
            plan_id: Optional UUID of the plan
            progress_percentage: Progress percentage (0-100)
            tasks_completed: Number of completed tasks
            tasks_total: Total number of tasks
            
        Returns:
            ProgressMetric: The created metric record
        """
        metric = ProgressMetric(
            user_id=user_id,
            goal_id=goal_id,
            plan_id=plan_id,
            progress_percentage=progress_percentage,
            tasks_completed=tasks_completed,
            tasks_total=tasks_total,
            recorded_at=datetime.now(UTC),
        )
        
        self.session.add(metric)
        await self.session.flush()
        
        logger.info(
            f"Recorded progress metric: user_id={user_id}, "
            f"goal_id={goal_id}, progress={progress_percentage:.1f}%"
        )
        
        return metric

    async def update_streak(
        self,
        user_id: UUID,
        current_streak: int,
        longest_streak: int,
        last_activity_date: Optional[datetime] = None,
    ) -> Streak:
        """
        Update or create streak record for a user.
        
        Args:
            user_id: UUID of the user
            current_streak: Current streak count
            longest_streak: Longest streak count
            last_activity_date: Date of last activity
            
        Returns:
            Streak: The updated or created streak record
        """
        # Try to get existing streak
        stmt = select(Streak).where(Streak.user_id == user_id)
        result = await self.session.execute(stmt)
        streak = result.scalar_one_or_none()
        
        if streak:
            # Update existing
            streak.current_streak = current_streak
            streak.longest_streak = max(streak.longest_streak, longest_streak)
            streak.last_activity_date = last_activity_date
        else:
            # Create new
            streak = Streak(
                user_id=user_id,
                current_streak=current_streak,
                longest_streak=longest_streak,
                last_activity_date=last_activity_date,
            )
            self.session.add(streak)
        
        await self.session.flush()
        
        logger.info(
            f"Updated streak: user_id={user_id}, "
            f"current={current_streak}, longest={longest_streak}"
        )
        
        return streak

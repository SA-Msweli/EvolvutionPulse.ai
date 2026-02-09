"""Milestone Tracker service for tracking goal achievement milestones"""

import logging
from datetime import datetime, UTC
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.goal import Goal
from app.models.plan import Plan
from app.models.task import Task
from app.models.milestone import Milestone

logger = logging.getLogger(__name__)

# Standard milestone thresholds
MILESTONE_THRESHOLDS = [25, 50, 75, 100]


class MilestoneTracker:
    """
    Tracks milestone achievements for goals.
    
    Provides methods to:
    - Check for milestone achievements at 25%, 50%, 75%, 100% progress
    - Record milestones when achieved
    - Retrieve milestones for a goal
    """

    def __init__(self, session: AsyncSession):
        """
        Initialize MilestoneTracker with database session.
        
        Args:
            session: AsyncSession for database operations
        """
        self.session = session

    async def check_milestones(self, goal_id: UUID, user_id: UUID) -> list[Milestone]:
        """
        Check for milestone achievements and record any new ones.
        
        Milestones are achieved at 25%, 50%, 75%, and 100% progress.
        
        Args:
            goal_id: UUID of the goal
            user_id: UUID of the user
            
        Returns:
            list of Milestone objects that were newly achieved
            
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
        
        # Calculate current progress
        progress = await self._calculate_goal_progress(goal_id)
        
        logger.info(
            f"Checking milestones for goal {goal_id}: progress={progress:.1f}%"
        )
        
        # Check each threshold
        newly_achieved = []
        for threshold in MILESTONE_THRESHOLDS:
            if progress >= threshold:
                # Check if milestone already exists
                existing_stmt = select(Milestone).where(
                    (Milestone.goal_id == goal_id) &
                    (Milestone.progress_percentage == threshold)
                )
                existing_result = await self.session.execute(existing_stmt)
                existing_milestone = existing_result.scalar_one_or_none()
                
                if not existing_milestone:
                    # Create new milestone
                    milestone = await self.record_milestone(
                        goal_id=goal_id,
                        user_id=user_id,
                        progress_percentage=threshold,
                    )
                    newly_achieved.append(milestone)
                    logger.info(
                        f"New milestone achieved: goal_id={goal_id}, "
                        f"progress={threshold}%"
                    )
        
        return newly_achieved

    async def record_milestone(
        self,
        goal_id: UUID,
        user_id: UUID,
        progress_percentage: int,
        plan_id: Optional[UUID] = None,
    ) -> Milestone:
        """
        Record a milestone achievement.
        
        Args:
            goal_id: UUID of the goal
            user_id: UUID of the user
            progress_percentage: Progress percentage at which milestone is achieved
            plan_id: Optional UUID of the plan
            
        Returns:
            Milestone: The created milestone record
            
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
        
        # Generate milestone name and description
        name = f"{progress_percentage}% Complete"
        description = self._get_milestone_description(progress_percentage)
        
        # Create milestone
        milestone = Milestone(
            user_id=user_id,
            goal_id=goal_id,
            plan_id=plan_id,
            name=name,
            description=description,
            progress_percentage=progress_percentage,
            achieved_at=datetime.now(UTC),
            notification_sent="pending",
        )
        
        self.session.add(milestone)
        await self.session.flush()
        
        logger.info(
            f"Recorded milestone: goal_id={goal_id}, "
            f"progress={progress_percentage}%, milestone_id={milestone.id}"
        )
        
        return milestone

    async def get_milestones(self, goal_id: UUID, user_id: UUID) -> list[Milestone]:
        """
        Get all milestones for a goal.
        
        Args:
            goal_id: UUID of the goal
            user_id: UUID of the user
            
        Returns:
            list of Milestone objects for the goal
            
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
        
        # Get all milestones for this goal
        milestones_stmt = select(Milestone).where(
            Milestone.goal_id == goal_id
        ).order_by(Milestone.progress_percentage)
        
        result = await self.session.execute(milestones_stmt)
        milestones = result.scalars().all()
        
        logger.info(
            f"Retrieved milestones for goal {goal_id}: count={len(milestones)}"
        )
        
        return milestones

    async def get_user_milestones(self, user_id: UUID) -> list[Milestone]:
        """
        Get all milestones for a user across all goals.
        
        Args:
            user_id: UUID of the user
            
        Returns:
            list of Milestone objects for the user
        """
        # Get all milestones for this user
        milestones_stmt = select(Milestone).where(
            Milestone.user_id == user_id
        ).order_by(Milestone.achieved_at.desc())
        
        result = await self.session.execute(milestones_stmt)
        milestones = result.scalars().all()
        
        logger.info(
            f"Retrieved milestones for user {user_id}: count={len(milestones)}"
        )
        
        return milestones

    async def mark_notification_sent(self, milestone_id: UUID) -> Milestone:
        """
        Mark a milestone's notification as sent.
        
        Args:
            milestone_id: UUID of the milestone
            
        Returns:
            Milestone: The updated milestone record
            
        Raises:
            ValueError: If milestone not found
        """
        # Get milestone
        stmt = select(Milestone).where(Milestone.id == milestone_id)
        result = await self.session.execute(stmt)
        milestone = result.scalar_one_or_none()
        
        if not milestone:
            raise ValueError(f"Milestone {milestone_id} not found")
        
        # Update notification status
        milestone.notification_sent = "sent"
        await self.session.flush()
        
        logger.info(
            f"Marked notification sent for milestone {milestone_id}"
        )
        
        return milestone

    async def _calculate_goal_progress(self, goal_id: UUID) -> float:
        """
        Calculate progress percentage for a goal.
        
        Args:
            goal_id: UUID of the goal
            
        Returns:
            float: Progress percentage (0-100)
        """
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
        
        return progress_percentage

    @staticmethod
    def _get_milestone_description(progress_percentage: int) -> str:
        """
        Get a description for a milestone based on progress percentage.
        
        Args:
            progress_percentage: Progress percentage
            
        Returns:
            str: Description of the milestone
        """
        descriptions = {
            25: "You're 1/4 of the way there! Keep up the momentum.",
            50: "Halfway there! You're making great progress.",
            75: "Almost done! Just a little more to go.",
            100: "Congratulations! You've completed your goal!",
        }
        return descriptions.get(progress_percentage, "Milestone achieved!")

"""Streak Tracker service for tracking consecutive task completions"""

import logging
from datetime import datetime, UTC
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task import Task
from app.models.streak import Streak

logger = logging.getLogger(__name__)


class StreakTracker:
    """
    Tracks consecutive daily task completions for users.
    
    Provides methods to:
    - Calculate current streak (consecutive days with completions)
    - Calculate longest streak (maximum consecutive days ever achieved)
    - Track daily completions
    - Update streak records
    """

    def __init__(self, session: AsyncSession):
        """
        Initialize StreakTracker with database session.
        
        Args:
            session: AsyncSession for database operations
        """
        self.session = session

    async def calculate_current_streak(self, user_id: UUID) -> int:
        """
        Calculate the current streak for a user.
        
        A streak is a consecutive sequence of days where at least one task was completed.
        The current streak is the most recent consecutive sequence.
        
        Args:
            user_id: UUID of the user
            
        Returns:
            int: Current streak count (days)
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
            logger.debug(f"No completed tasks for user {user_id}, current_streak=0")
            return 0
        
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
        
        logger.debug(f"Calculated current streak: user_id={user_id}, current_streak={current_streak}")
        return current_streak

    async def calculate_longest_streak(self, user_id: UUID) -> int:
        """
        Calculate the longest streak ever achieved by a user.
        
        Args:
            user_id: UUID of the user
            
        Returns:
            int: Longest streak count (days)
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
            logger.debug(f"No completed tasks for user {user_id}, longest_streak=0")
            return 0
        
        # Calculate longest streak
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
        
        logger.debug(f"Calculated longest streak: user_id={user_id}, longest_streak={longest_streak}")
        return longest_streak

    async def get_last_activity_date(self, user_id: UUID) -> Optional[datetime]:
        """
        Get the date of the user's last task completion.
        
        Args:
            user_id: UUID of the user
            
        Returns:
            datetime: Date of last activity, or None if no completions
        """
        # Get the most recent task completion date
        last_completion_stmt = select(
            func.max(func.date(Task.completed_at)).label("last_date")
        ).where(
            (Task.user_id == user_id) & 
            (Task.completed_at.isnot(None)) &
            (Task.deleted_at.is_(None))
        )
        
        result = await self.session.execute(last_completion_stmt)
        last_date = result.scalar()
        
        logger.debug(f"Got last activity date: user_id={user_id}, last_date={last_date}")
        return last_date

    async def track_daily_completions(self, user_id: UUID) -> dict:
        """
        Get daily completion counts for a user.
        
        Returns a dictionary mapping dates to completion counts.
        
        Args:
            user_id: UUID of the user
            
        Returns:
            dict: Mapping of dates to completion counts
                Example: {
                    datetime.date(2024, 1, 26): 3,
                    datetime.date(2024, 1, 25): 2,
                    ...
                }
        """
        # Get completion counts by date
        daily_completions_stmt = select(
            func.date(Task.completed_at).label("completion_date"),
            func.count(Task.id).label("completion_count")
        ).where(
            (Task.user_id == user_id) & 
            (Task.completed_at.isnot(None)) &
            (Task.deleted_at.is_(None))
        ).group_by("completion_date").order_by("completion_date")
        
        result = await self.session.execute(daily_completions_stmt)
        daily_completions = {row[0]: row[1] for row in result.fetchall()}
        
        logger.debug(f"Tracked daily completions: user_id={user_id}, days={len(daily_completions)}")
        return daily_completions

    async def update_streak_record(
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
            f"Updated streak record: user_id={user_id}, "
            f"current={current_streak}, longest={longest_streak}"
        )
        
        return streak

    async def get_streak_record(self, user_id: UUID) -> Optional[Streak]:
        """
        Get the streak record for a user.
        
        Args:
            user_id: UUID of the user
            
        Returns:
            Streak: The streak record, or None if not found
        """
        stmt = select(Streak).where(Streak.user_id == user_id)
        result = await self.session.execute(stmt)
        streak = result.scalar_one_or_none()
        
        logger.debug(f"Retrieved streak record: user_id={user_id}, found={streak is not None}")
        return streak

    async def calculate_all_streaks(self, user_id: UUID) -> dict:
        """
        Calculate all streak metrics for a user.
        
        This is a convenience method that calculates current streak, longest streak,
        and last activity date in one call.
        
        Args:
            user_id: UUID of the user
            
        Returns:
            dict with keys:
                - current_streak: int (days)
                - longest_streak: int (days)
                - last_activity_date: datetime or None
                - user_id: UUID
        """
        current_streak = await self.calculate_current_streak(user_id)
        longest_streak = await self.calculate_longest_streak(user_id)
        last_activity_date = await self.get_last_activity_date(user_id)
        
        logger.info(
            f"Calculated all streaks: user_id={user_id}, "
            f"current={current_streak}, longest={longest_streak}"
        )
        
        return {
            "current_streak": current_streak,
            "longest_streak": longest_streak,
            "last_activity_date": last_activity_date,
            "user_id": user_id,
        }

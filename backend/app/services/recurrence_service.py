"""Recurrence service for managing recurring tasks"""

from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task import Task
from app.repositories.task_repository import TaskRepository
from app.schemas.task import TaskCreate
from app.services.task_service import TaskService
from app.utils.validators import sanitize_string


class RecurrenceService:
    """Service for managing recurring tasks"""

    def __init__(self, db: AsyncSession):
        """Initialize recurrence service with database session"""
        self.db = db
        self.task_repo = TaskRepository(db)
        self.task_service = TaskService(db)

    async def create_recurring_task(
        self,
        user_id: UUID,
        plan_id: UUID,
        title: str,
        description: Optional[str] = None,
        priority: str = "medium",
        due_date: Optional[datetime] = None,
        estimated_duration_hours: Optional[int] = None,
        frequency: str = "daily",
        interval: int = 1,
        end_date: Optional[datetime] = None,
        days_of_week: Optional[list[int]] = None,
        dependencies: Optional[list[UUID]] = None,
        parent_task_id: Optional[UUID] = None,
    ) -> Task:
        """
        Create a recurring task.

        Parameters:
        - frequency: 'daily', 'weekly', 'monthly', 'yearly'
        - interval: repeat every N periods (e.g., interval=2 with frequency='weekly' = every 2 weeks)
        - end_date: when to stop creating occurrences (None = no end)
        - days_of_week: for weekly recurrence, which days (0=Monday, 6=Sunday)

        Returns:
        - The first occurrence of the recurring task

        Requirements: 7.1, 7.2, 7.3, 7.4, 7.5
        """
        # Validate frequency
        valid_frequencies = ["daily", "weekly", "monthly", "yearly"]
        if frequency not in valid_frequencies:
            raise ValueError(f"Frequency must be one of: {', '.join(valid_frequencies)}")

        # Validate interval
        if interval < 1:
            raise ValueError("Interval must be at least 1")

        # Validate days_of_week for weekly recurrence
        if frequency == "weekly" and days_of_week:
            for day in days_of_week:
                if day < 0 or day > 6:
                    raise ValueError("Days of week must be between 0 (Monday) and 6 (Sunday)")

        # Create recurrence pattern
        recurrence_pattern = {
            "frequency": frequency,
            "interval": interval,
            "end_date": end_date.isoformat() if end_date else None,
            "days_of_week": days_of_week or [],
        }

        # Create the first occurrence
        task_data = TaskCreate(
            title=title,
            description=description,
            priority=priority,
            due_date=due_date,
            estimated_duration_hours=estimated_duration_hours,
            dependencies=dependencies,
            parent_task_id=parent_task_id,
            recurrence_pattern=recurrence_pattern,
        )

        task = await self.task_service.create_task(user_id, plan_id, task_data)

        return task

    async def generate_next_occurrence(
        self,
        user_id: UUID,
        task_id: UUID,
    ) -> Optional[Task]:
        """
        Generate the next occurrence of a recurring task.

        This is called when a recurring task is completed. It creates a new task
        with the same properties but with an updated due date based on the recurrence pattern.

        Returns:
        - The newly created task, or None if recurrence has ended

        Requirements: 7.2, 7.3
        """
        # Get the completed task
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            return None

        # Verify task belongs to user
        if task.user_id != user_id:
            raise ValueError("Task does not belong to this user")

        # Check if task has recurrence pattern
        if not task.recurrence_pattern:
            return None

        recurrence = task.recurrence_pattern
        frequency = recurrence.get("frequency")
        interval = recurrence.get("interval", 1)
        end_date_str = recurrence.get("end_date")
        days_of_week = recurrence.get("days_of_week", [])

        # Check if recurrence has ended
        if end_date_str:
            end_date = datetime.fromisoformat(end_date_str)
            if datetime.now(timezone.utc) > end_date:
                return None

        # Calculate next due date
        if not task.due_date:
            # If no due date, use current time as base
            base_date = datetime.now(timezone.utc)
        else:
            base_date = task.due_date

        next_due_date = self._calculate_next_due_date(
            base_date=base_date,
            frequency=frequency,
            interval=interval,
            days_of_week=days_of_week,
        )

        # Check if next occurrence is after end date
        if end_date_str:
            end_date = datetime.fromisoformat(end_date_str)
            if next_due_date > end_date:
                return None

        # Create next occurrence
        task_data = TaskCreate(
            title=task.title,
            description=task.description,
            priority=task.priority,
            due_date=next_due_date,
            estimated_duration_hours=task.estimated_duration_hours,
            dependencies=task.dependencies,
            parent_task_id=task.parent_task_id,
            recurrence_pattern=task.recurrence_pattern,
        )

        next_task = await self.task_service.create_task(
            user_id=task.user_id,
            plan_id=task.plan_id,
            task_data=task_data,
        )

        return next_task

    async def update_recurring_task(
        self,
        user_id: UUID,
        task_id: UUID,
        updates: dict,
        scope: str = "this",
    ) -> Optional[Task]:
        """
        Update a recurring task.

        Parameters:
        - scope: 'this' (only this occurrence), 'future' (this and future), 'all' (all occurrences)

        For MVP, only 'this' scope is implemented.

        Requirements: 7.4
        """
        # Get the task
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            return None

        # Verify task belongs to user
        if task.user_id != user_id:
            raise ValueError("Task does not belong to this user")

        # For MVP, only support 'this' scope
        if scope not in ["this", "future", "all"]:
            raise ValueError("Scope must be 'this', 'future', or 'all'")

        if scope == "this":
            # Update only this task
            updated_task = await self.task_service.update_task(user_id, task_id, updates)
            return updated_task
        elif scope == "future":
            # TODO: Implement future scope - update this and all future occurrences
            raise NotImplementedError("Future scope not yet implemented")
        elif scope == "all":
            # TODO: Implement all scope - update all occurrences
            raise NotImplementedError("All scope not yet implemented")

    def _calculate_next_due_date(
        self,
        base_date: datetime,
        frequency: str,
        interval: int,
        days_of_week: Optional[list[int]] = None,
    ) -> datetime:
        """
        Calculate the next due date based on recurrence pattern.

        Parameters:
        - base_date: the current due date to calculate from
        - frequency: 'daily', 'weekly', 'monthly', 'yearly'
        - interval: repeat every N periods
        - days_of_week: for weekly recurrence, which days to repeat on

        Returns:
        - The next due date
        """
        if frequency == "daily":
            return base_date + timedelta(days=interval)

        elif frequency == "weekly":
            # If days_of_week specified, find next occurrence on those days
            if days_of_week:
                next_date = base_date + timedelta(days=1)
                # Find the next date that falls on one of the specified days
                while next_date.weekday() not in days_of_week:
                    next_date += timedelta(days=1)
                return next_date
            else:
                # If no specific days, just add interval weeks
                return base_date + timedelta(weeks=interval)

        elif frequency == "monthly":
            # Add interval months
            month = base_date.month + interval
            year = base_date.year
            while month > 12:
                month -= 12
                year += 1
            # Handle day overflow (e.g., Jan 31 + 1 month)
            try:
                return base_date.replace(year=year, month=month)
            except ValueError:
                # If day doesn't exist in target month, use last day of month
                if month == 12:
                    next_month = base_date.replace(year=year + 1, month=1, day=1)
                else:
                    next_month = base_date.replace(year=year, month=month + 1, day=1)
                return next_month - timedelta(days=1)

        elif frequency == "yearly":
            # Add interval years
            try:
                return base_date.replace(year=base_date.year + interval)
            except ValueError:
                # Handle leap year edge case (Feb 29)
                return base_date.replace(year=base_date.year + interval, day=28)

        else:
            raise ValueError(f"Unknown frequency: {frequency}")

    async def get_recurring_task_occurrences(
        self,
        user_id: UUID,
        task_id: UUID,
        limit: int = 10,
    ) -> list[Task]:
        """
        Get all occurrences of a recurring task.

        Returns:
        - List of tasks that are part of the same recurrence series
        """
        # Get the original task
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            return []

        # Verify task belongs to user
        if task.user_id != user_id:
            raise ValueError("Task does not belong to this user")

        # For now, return just the task itself
        # In a full implementation, we would track which tasks are part of the same series
        return [task]

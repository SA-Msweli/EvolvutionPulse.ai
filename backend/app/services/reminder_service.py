"""Reminder management service"""

from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reminder import Reminder
from app.models.task import Task
from app.repositories.reminder_repository import ReminderRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.reminder import ReminderCreate, ReminderUpdate
from app.utils.validators import sanitize_string


class ReminderService:
    """Service for reminder management operations"""

    def __init__(self, db: AsyncSession):
        """Initialize reminder service with database session"""
        self.db = db
        self.reminder_repo = ReminderRepository(db)
        self.task_repo = TaskRepository(db)

    async def create_reminder(
        self,
        user_id: UUID,
        task_id: UUID,
        reminder_data: ReminderCreate,
    ) -> Reminder:
        """
        Create a new reminder for a task.

        Validates:
        - Task exists and belongs to the user
        - Reminder time is in the future
        - Reminder time is before or at task due date (if task has due date)

        Raises:
            ValueError: If validation fails

        Requirements: 8.1, 8.2
        """
        # Get task
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            raise ValueError("Task does not exist")

        if task.user_id != user_id:
            raise ValueError("Task does not belong to this user")

        # Validate reminder time is in the future
        now = datetime.now(timezone.utc)
        if reminder_data.reminder_time <= now:
            raise ValueError("Reminder time must be in the future")

        # Validate reminder time is before or at task due date (if task has due date)
        if task.due_date and reminder_data.reminder_time > task.due_date:
            raise ValueError("Reminder time cannot be after task due date")

        # Create reminder
        reminder = await self.reminder_repo.create_reminder(
            task_id=task_id,
            user_id=user_id,
            reminder_time=reminder_data.reminder_time,
            status="pending",
        )

        return reminder

    async def get_reminder(self, user_id: UUID, reminder_id: UUID) -> Optional[Reminder]:
        """
        Get a reminder by ID.

        Validates:
        - Reminder exists
        - Reminder belongs to the user

        Raises:
            ValueError: If reminder doesn't belong to user

        Requirements: 8.1
        """
        reminder = await self.reminder_repo.get_reminder_by_id(reminder_id)
        if not reminder:
            return None

        if reminder.user_id != user_id:
            raise ValueError("Reminder does not belong to this user")

        return reminder

    async def get_task_reminders(
        self,
        user_id: UUID,
        task_id: UUID,
        skip: int = 0,
        limit: int = 20,
        status: Optional[str] = None,
    ) -> list[Reminder]:
        """
        Get all reminders for a task.

        Validates:
        - Task exists and belongs to the user

        Returns:
        - Reminders sorted by reminder time

        Requirements: 8.1
        """
        # Verify task exists and belongs to user
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            raise ValueError("Task does not exist")

        if task.user_id != user_id:
            raise ValueError("Task does not belong to this user")

        return await self.reminder_repo.get_task_reminders(
            task_id=task_id,
            skip=skip,
            limit=limit,
            status=status,
        )

    async def count_task_reminders(
        self,
        user_id: UUID,
        task_id: UUID,
        status: Optional[str] = None,
    ) -> int:
        """Count reminders for a task"""
        # Verify task exists and belongs to user
        task = await self.task_repo.get_task_by_id(task_id)
        if not task:
            raise ValueError("Task does not exist")

        if task.user_id != user_id:
            raise ValueError("Task does not belong to this user")

        return await self.reminder_repo.count_task_reminders(
            task_id=task_id,
            status=status,
        )

    async def get_user_reminders(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
        status: Optional[str] = None,
    ) -> list[Reminder]:
        """
        Get all reminders for a user.

        Returns:
        - Reminders sorted by reminder time

        Requirements: 8.1
        """
        return await self.reminder_repo.get_user_reminders(
            user_id=user_id,
            skip=skip,
            limit=limit,
            status=status,
        )

    async def count_user_reminders(
        self,
        user_id: UUID,
        status: Optional[str] = None,
    ) -> int:
        """Count reminders for a user"""
        return await self.reminder_repo.count_user_reminders(
            user_id=user_id,
            status=status,
        )

    async def send_reminder(self, user_id: UUID, reminder_id: UUID) -> Optional[Reminder]:
        """
        Send a reminder and mark it as sent.

        Validates:
        - Reminder exists and belongs to the user
        - Reminder is pending

        Raises:
            ValueError: If validation fails

        Requirements: 8.2
        """
        reminder = await self.reminder_repo.get_reminder_by_id(reminder_id)
        if not reminder:
            return None

        if reminder.user_id != user_id:
            raise ValueError("Reminder does not belong to this user")

        if reminder.status != "pending":
            raise ValueError("Reminder is not pending")

        # Update reminder status to sent
        updates = {
            "status": "sent",
        }

        reminder = await self.reminder_repo.update_reminder(reminder_id, updates)

        return reminder

    async def snooze_reminder(
        self,
        user_id: UUID,
        reminder_id: UUID,
        snooze_minutes: int = 15,
    ) -> Optional[Reminder]:
        """
        Snooze a reminder by rescheduling it.

        Validates:
        - Reminder exists and belongs to the user
        - Reminder is pending
        - Snooze duration is positive

        Raises:
            ValueError: If validation fails

        Requirements: 8.4
        """
        reminder = await self.reminder_repo.get_reminder_by_id(reminder_id)
        if not reminder:
            return None

        if reminder.user_id != user_id:
            raise ValueError("Reminder does not belong to this user")

        if reminder.status != "pending":
            raise ValueError("Reminder is not pending")

        if snooze_minutes <= 0:
            raise ValueError("Snooze duration must be positive")

        # Calculate new reminder time
        new_reminder_time = reminder.reminder_time + timedelta(minutes=snooze_minutes)

        # Get task to validate new reminder time
        task = await self.task_repo.get_task_by_id(reminder.task_id)
        if task and task.due_date and new_reminder_time > task.due_date:
            raise ValueError("Snoozed reminder time cannot be after task due date")

        # Update reminder time
        updates = {
            "reminder_time": new_reminder_time,
        }

        reminder = await self.reminder_repo.update_reminder(reminder_id, updates)

        return reminder

    async def cancel_reminder(self, user_id: UUID, reminder_id: UUID) -> bool:
        """
        Cancel a reminder by soft deleting it.

        Validates:
        - Reminder exists and belongs to the user

        Raises:
            ValueError: If reminder doesn't belong to user

        Requirements: 8.5
        """
        reminder = await self.reminder_repo.get_reminder_by_id(reminder_id)
        if not reminder:
            return False

        if reminder.user_id != user_id:
            raise ValueError("Reminder does not belong to this user")

        return await self.reminder_repo.delete_reminder(reminder_id)

    async def cancel_task_reminders(self, task_id: UUID) -> int:
        """
        Cancel all pending reminders for a task.

        This is called when a task is completed to cancel pending reminders.

        Requirements: 8.3
        """
        reminders = await self.reminder_repo.get_task_reminders(
            task_id=task_id,
            status="pending",
            limit=1000,  # Get all pending reminders
        )

        count = 0
        for reminder in reminders:
            if await self.reminder_repo.delete_reminder(reminder.id):
                count += 1

        return count

    async def get_pending_reminders(
        self,
        before_time: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Reminder]:
        """
        Get pending reminders that should be sent before a given time.

        Used by background jobs to find reminders to send.

        Requirements: 8.2
        """
        if before_time is None:
            before_time = datetime.now(timezone.utc)

        return await self.reminder_repo.get_pending_reminders(
            before_time=before_time,
            skip=skip,
            limit=limit,
        )

    async def update_reminder(
        self,
        user_id: UUID,
        reminder_id: UUID,
        reminder_data: ReminderUpdate,
    ) -> Optional[Reminder]:
        """
        Update a reminder.

        Validates:
        - Reminder exists and belongs to the user
        - Updated fields are valid

        Raises:
            ValueError: If validation fails

        Requirements: 8.1
        """
        reminder = await self.reminder_repo.get_reminder_by_id(reminder_id)
        if not reminder:
            return None

        if reminder.user_id != user_id:
            raise ValueError("Reminder does not belong to this user")

        # Prepare updates
        updates = {}

        # Validate and update reminder time
        if reminder_data.reminder_time is not None:
            now = datetime.now(timezone.utc)
            if reminder_data.reminder_time <= now:
                raise ValueError("Reminder time must be in the future")

            # Validate reminder time is before or at task due date
            task = await self.task_repo.get_task_by_id(reminder.task_id)
            if task and task.due_date and reminder_data.reminder_time > task.due_date:
                raise ValueError("Reminder time cannot be after task due date")

            updates["reminder_time"] = reminder_data.reminder_time

        # Validate and update status
        if reminder_data.status is not None:
            valid_statuses = ["pending", "sent", "snoozed", "cancelled"]
            if reminder_data.status not in valid_statuses:
                raise ValueError(f"Invalid status. Must be one of: {', '.join(valid_statuses)}")
            updates["status"] = reminder_data.status

        # Update reminder
        if updates:
            reminder = await self.reminder_repo.update_reminder(reminder_id, updates)

        return reminder

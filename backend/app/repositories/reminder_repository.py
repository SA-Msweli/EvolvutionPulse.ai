"""Reminder repository for database operations on reminders"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reminder import Reminder


class ReminderRepository:
    """Repository for reminder database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize repository with database session"""
        self.db = db

    async def create_reminder(
        self,
        task_id: UUID,
        user_id: UUID,
        reminder_time: datetime,
        status: str = "pending",
    ) -> Reminder:
        """Create a new reminder"""
        reminder = Reminder(
            task_id=task_id,
            user_id=user_id,
            reminder_time=reminder_time,
            status=status,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.db.add(reminder)
        await self.db.flush()
        return reminder

    async def get_reminder_by_id(self, reminder_id: UUID) -> Optional[Reminder]:
        """Get reminder by ID (excludes deleted reminders)"""
        stmt = select(Reminder).where(
            and_(
                Reminder.id == reminder_id,
                Reminder.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_task_reminders(
        self,
        task_id: UUID,
        skip: int = 0,
        limit: int = 20,
        status: Optional[str] = None,
    ) -> list[Reminder]:
        """Get all reminders for a task"""
        conditions = [
            Reminder.task_id == task_id,
            Reminder.deleted_at.is_(None),
        ]

        if status:
            conditions.append(Reminder.status == status)

        stmt = (
            select(Reminder)
            .where(and_(*conditions))
            .order_by(Reminder.reminder_time.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_task_reminders(
        self,
        task_id: UUID,
        status: Optional[str] = None,
    ) -> int:
        """Count reminders for a task"""
        conditions = [
            Reminder.task_id == task_id,
            Reminder.deleted_at.is_(None),
        ]

        if status:
            conditions.append(Reminder.status == status)

        stmt = select(Reminder).where(and_(*conditions))
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def get_user_reminders(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
        status: Optional[str] = None,
    ) -> list[Reminder]:
        """Get all reminders for a user"""
        conditions = [
            Reminder.user_id == user_id,
            Reminder.deleted_at.is_(None),
        ]

        if status:
            conditions.append(Reminder.status == status)

        stmt = (
            select(Reminder)
            .where(and_(*conditions))
            .order_by(Reminder.reminder_time.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_user_reminders(
        self,
        user_id: UUID,
        status: Optional[str] = None,
    ) -> int:
        """Count reminders for a user"""
        conditions = [
            Reminder.user_id == user_id,
            Reminder.deleted_at.is_(None),
        ]

        if status:
            conditions.append(Reminder.status == status)

        stmt = select(Reminder).where(and_(*conditions))
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def get_pending_reminders(
        self,
        before_time: datetime,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Reminder]:
        """Get pending reminders that should be sent before a given time"""
        stmt = (
            select(Reminder)
            .where(
                and_(
                    Reminder.status == "pending",
                    Reminder.reminder_time <= before_time,
                    Reminder.deleted_at.is_(None),
                )
            )
            .order_by(Reminder.reminder_time.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def update_reminder(
        self,
        reminder_id: UUID,
        updates: dict,
    ) -> Optional[Reminder]:
        """Update a reminder"""
        reminder = await self.get_reminder_by_id(reminder_id)
        if not reminder:
            return None

        # Update fields
        for key, value in updates.items():
            if hasattr(reminder, key):
                setattr(reminder, key, value)

        reminder.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return reminder

    async def delete_reminder(self, reminder_id: UUID) -> bool:
        """Soft delete a reminder"""
        reminder = await self.get_reminder_by_id(reminder_id)
        if not reminder:
            return False

        reminder.deleted_at = datetime.now(timezone.utc)
        reminder.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return True

    async def get_reminders_by_ids(self, reminder_ids: list[UUID]) -> list[Reminder]:
        """Get multiple reminders by IDs"""
        if not reminder_ids:
            return []

        stmt = select(Reminder).where(
            and_(
                Reminder.id.in_(reminder_ids),
                Reminder.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

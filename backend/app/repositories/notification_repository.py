"""Notification repository for database operations on notifications"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification


class NotificationRepository:
    """Repository for notification database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize repository with database session"""
        self.db = db

    async def create_notification(
        self,
        user_id: UUID,
        notification_type: str,
        title: str,
        body: str,
        channels: list[str],
        data: Optional[dict] = None,
        scheduled_for: Optional[datetime] = None,
        task_id: Optional[UUID] = None,
        task_details: Optional[dict] = None,
        action_buttons: Optional[list] = None,
        image_url: Optional[str] = None,
        deep_link: Optional[str] = None,
    ) -> Notification:
        """Create a new notification"""
        notification = Notification(
            user_id=user_id,
            type=notification_type,
            title=title,
            body=body,
            channels=channels,
            data=data or {},
            status="pending",
            scheduled_for=scheduled_for,
            delivery_status={},
            retry_count="0",
            task_id=task_id,
            task_details=task_details or {},
            action_buttons=action_buttons or [],
            image_url=image_url,
            deep_link=deep_link,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.db.add(notification)
        await self.db.flush()
        return notification

    async def get_notification_by_id(self, notification_id: UUID) -> Optional[Notification]:
        """Get notification by ID (excludes deleted notifications)"""
        stmt = select(Notification).where(
            and_(
                Notification.id == notification_id,
                Notification.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_notifications(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
        notification_type: Optional[str] = None,
        status: Optional[str] = None,
    ) -> list[Notification]:
        """Get all notifications for a user"""
        conditions = [
            Notification.user_id == user_id,
            Notification.deleted_at.is_(None),
        ]

        if notification_type:
            conditions.append(Notification.type == notification_type)

        if status:
            conditions.append(Notification.status == status)

        stmt = (
            select(Notification)
            .where(and_(*conditions))
            .order_by(Notification.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_user_notifications(
        self,
        user_id: UUID,
        notification_type: Optional[str] = None,
        status: Optional[str] = None,
    ) -> int:
        """Count notifications for a user"""
        conditions = [
            Notification.user_id == user_id,
            Notification.deleted_at.is_(None),
        ]

        if notification_type:
            conditions.append(Notification.type == notification_type)

        if status:
            conditions.append(Notification.status == status)

        stmt = select(Notification).where(and_(*conditions))
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def get_pending_notifications(
        self,
        before_time: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Notification]:
        """Get pending notifications that should be sent before a given time"""
        if before_time is None:
            before_time = datetime.now(timezone.utc)

        stmt = (
            select(Notification)
            .where(
                and_(
                    Notification.status == "pending",
                    Notification.scheduled_for.is_(None) | (Notification.scheduled_for <= before_time),
                    Notification.deleted_at.is_(None),
                )
            )
            .order_by(Notification.created_at.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def update_notification(
        self,
        notification_id: UUID,
        updates: dict,
    ) -> Optional[Notification]:
        """Update a notification"""
        notification = await self.get_notification_by_id(notification_id)
        if not notification:
            return None

        # Update fields
        for key, value in updates.items():
            if hasattr(notification, key):
                setattr(notification, key, value)

        notification.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return notification

    async def delete_notification(self, notification_id: UUID) -> bool:
        """Soft delete a notification"""
        notification = await self.get_notification_by_id(notification_id)
        if not notification:
            return False

        notification.deleted_at = datetime.now(timezone.utc)
        notification.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return True

    async def get_notifications_by_ids(self, notification_ids: list[UUID]) -> list[Notification]:
        """Get multiple notifications by IDs"""
        if not notification_ids:
            return []

        stmt = select(Notification).where(
            and_(
                Notification.id.in_(notification_ids),
                Notification.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_snoozed_notifications_ready_to_send(
        self,
        before_time: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Notification]:
        """Get snoozed notifications that should be sent before a given time"""
        if before_time is None:
            before_time = datetime.now(timezone.utc)

        stmt = (
            select(Notification)
            .where(
                and_(
                    Notification.status == "snoozed",
                    Notification.scheduled_for.isnot(None),
                    Notification.scheduled_for <= before_time,
                    Notification.deleted_at.is_(None),
                )
            )
            .order_by(Notification.scheduled_for.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_snoozed_notifications_ready_to_send(
        self,
        before_time: Optional[datetime] = None,
    ) -> int:
        """Count snoozed notifications that should be sent before a given time"""
        if before_time is None:
            before_time = datetime.now(timezone.utc)

        stmt = select(Notification).where(
            and_(
                Notification.status == "snoozed",
                Notification.scheduled_for.isnot(None),
                Notification.scheduled_for <= before_time,
                Notification.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def get_notifications_by_status(
        self,
        status: str,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Notification]:
        """Get notifications by status"""
        stmt = (
            select(Notification)
            .where(
                and_(
                    Notification.status == status,
                    Notification.deleted_at.is_(None),
                )
            )
            .order_by(Notification.created_at.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

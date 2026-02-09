"""Notification History repository for database operations on notification history"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification_history import NotificationHistory


class NotificationHistoryRepository:
    """Repository for notification history database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize repository with database session"""
        self.db = db

    async def create_history(
        self,
        notification_id: UUID,
        user_id: UUID,
        channel: str,
        delivery_status: str,
        delivered_at: Optional[datetime] = None,
        error_message: Optional[str] = None,
        retry_count: int = 0,
        metadata: Optional[dict] = None,
    ) -> NotificationHistory:
        """Create a new notification history entry"""
        history = NotificationHistory(
            notification_id=notification_id,
            user_id=user_id,
            channel=channel,
            delivery_status=delivery_status,
            delivered_at=delivered_at,
            error_message=error_message,
            retry_count=retry_count,
            metadata=metadata or {},
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.db.add(history)
        await self.db.flush()
        return history

    async def get_history_by_id(self, history_id: UUID) -> Optional[NotificationHistory]:
        """Get notification history by ID (excludes deleted history)"""
        stmt = select(NotificationHistory).where(
            and_(
                NotificationHistory.id == history_id,
                NotificationHistory.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_notification_history(
        self,
        notification_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[NotificationHistory]:
        """Get all history entries for a notification"""
        stmt = (
            select(NotificationHistory)
            .where(
                and_(
                    NotificationHistory.notification_id == notification_id,
                    NotificationHistory.deleted_at.is_(None),
                )
            )
            .order_by(NotificationHistory.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_user_history(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
        channel: Optional[str] = None,
        delivery_status: Optional[str] = None,
    ) -> list[NotificationHistory]:
        """Get all history entries for a user"""
        conditions = [
            NotificationHistory.user_id == user_id,
            NotificationHistory.deleted_at.is_(None),
        ]

        if channel:
            conditions.append(NotificationHistory.channel == channel)

        if delivery_status:
            conditions.append(NotificationHistory.delivery_status == delivery_status)

        stmt = (
            select(NotificationHistory)
            .where(and_(*conditions))
            .order_by(NotificationHistory.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_user_history(
        self,
        user_id: UUID,
        channel: Optional[str] = None,
        delivery_status: Optional[str] = None,
    ) -> int:
        """Count history entries for a user"""
        conditions = [
            NotificationHistory.user_id == user_id,
            NotificationHistory.deleted_at.is_(None),
        ]

        if channel:
            conditions.append(NotificationHistory.channel == channel)

        if delivery_status:
            conditions.append(NotificationHistory.delivery_status == delivery_status)

        stmt = select(NotificationHistory).where(and_(*conditions))
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def update_history(
        self,
        history_id: UUID,
        updates: dict,
    ) -> Optional[NotificationHistory]:
        """Update a notification history entry"""
        history = await self.get_history_by_id(history_id)
        if not history:
            return None

        # Update fields
        for key, value in updates.items():
            if hasattr(history, key):
                setattr(history, key, value)

        history.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return history

    async def delete_history(self, history_id: UUID) -> bool:
        """Soft delete a notification history entry"""
        history = await self.get_history_by_id(history_id)
        if not history:
            return False

        history.deleted_at = datetime.now(timezone.utc)
        history.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return True

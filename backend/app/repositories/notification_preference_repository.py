"""Notification Preference repository for database operations on notification preferences"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification_preference import NotificationPreference


class NotificationPreferenceRepository:
    """Repository for notification preference database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize repository with database session"""
        self.db = db

    async def create_preference(
        self,
        user_id: UUID,
        enabled: bool = True,
        channels: Optional[list[str]] = None,
        quiet_hours_start: Optional[str] = None,
        quiet_hours_end: Optional[str] = None,
        notification_types: Optional[dict] = None,
        frequency: str = "immediate",
        user_timezone: str = "UTC",
        language: str = "en",
    ) -> NotificationPreference:
        """Create a new notification preference"""
        preference = NotificationPreference(
            user_id=user_id,
            enabled=enabled,
            channels=channels or [],
            quiet_hours_start=quiet_hours_start,
            quiet_hours_end=quiet_hours_end,
            notification_types=notification_types or {},
            frequency=frequency,
            timezone=user_timezone,
            language=language,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.db.add(preference)
        await self.db.flush()
        return preference

    async def get_preference_by_user_id(self, user_id: UUID) -> Optional[NotificationPreference]:
        """Get notification preference by user ID (excludes deleted preferences)"""
        stmt = select(NotificationPreference).where(
            and_(
                NotificationPreference.user_id == user_id,
                NotificationPreference.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_preference_by_id(self, preference_id: UUID) -> Optional[NotificationPreference]:
        """Get notification preference by ID (excludes deleted preferences)"""
        stmt = select(NotificationPreference).where(
            and_(
                NotificationPreference.id == preference_id,
                NotificationPreference.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def update_preference(
        self,
        preference_id: UUID,
        updates: dict,
    ) -> Optional[NotificationPreference]:
        """Update a notification preference"""
        preference = await self.get_preference_by_id(preference_id)
        if not preference:
            return None

        # Update fields
        for key, value in updates.items():
            if hasattr(preference, key):
                setattr(preference, key, value)

        preference.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return preference

    async def delete_preference(self, preference_id: UUID) -> bool:
        """Soft delete a notification preference"""
        preference = await self.get_preference_by_id(preference_id)
        if not preference:
            return False

        preference.deleted_at = datetime.now(timezone.utc)
        preference.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return True

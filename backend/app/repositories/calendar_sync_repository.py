"""Calendar sync repository for database operations"""

from typing import Optional, List
from uuid import UUID
from datetime import datetime, timezone

from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calendar_sync import CalendarSync


class CalendarSyncRepository:
    """Repository for calendar sync database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize calendar sync repository"""
        self.db = db

    async def get_by_user_and_type(
        self,
        user_id: UUID,
        calendar_type: str,
    ) -> Optional[CalendarSync]:
        """Get calendar sync by user and calendar type"""
        query = select(CalendarSync).where(
            and_(
                CalendarSync.user_id == user_id,
                CalendarSync.calendar_type == calendar_type,
            )
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_user(self, user_id: UUID) -> List[CalendarSync]:
        """Get all calendar syncs for a user"""
        query = select(CalendarSync).where(CalendarSync.user_id == user_id)
        result = await self.db.execute(query)
        return result.scalars().all()

    async def get_enabled_syncs(self, user_id: UUID) -> List[CalendarSync]:
        """Get all enabled calendar syncs for a user"""
        query = select(CalendarSync).where(
            and_(
                CalendarSync.user_id == user_id,
                CalendarSync.enabled == True,
            )
        )
        result = await self.db.execute(query)
        return result.scalars().all()

    async def create_sync(
        self,
        user_id: UUID,
        calendar_type: str,
        enabled: bool = False,
        external_calendar_id: Optional[str] = None,
        auth_token: Optional[str] = None,
        auth_token_expiry: Optional[datetime] = None,
    ) -> CalendarSync:
        """Create a new calendar sync"""
        sync = CalendarSync(
            user_id=user_id,
            calendar_type=calendar_type,
            enabled=enabled,
            external_calendar_id=external_calendar_id,
            auth_token=auth_token,
            auth_token_expiry=auth_token_expiry,
            sync_status="pending",
        )
        self.db.add(sync)
        await self.db.flush()
        return sync

    async def update_sync_status(
        self,
        sync_id: UUID,
        status: str,
        error_message: Optional[str] = None,
        last_sync_at: Optional[datetime] = None,
    ) -> CalendarSync:
        """Update sync status"""
        sync = await self.get_by_id(sync_id)
        if sync:
            sync.sync_status = status
            sync.error_message = error_message
            if last_sync_at:
                sync.last_sync_at = last_sync_at
            await self.db.flush()
        return sync

    async def update_auth_token(
        self,
        sync_id: UUID,
        auth_token: str,
        auth_token_expiry: Optional[datetime] = None,
    ) -> CalendarSync:
        """Update authentication token"""
        sync = await self.get_by_id(sync_id)
        if sync:
            sync.auth_token = auth_token
            sync.auth_token_expiry = auth_token_expiry
            await self.db.flush()
        return sync

    async def enable_sync(self, sync_id: UUID) -> CalendarSync:
        """Enable calendar sync"""
        sync = await self.get_by_id(sync_id)
        if sync:
            sync.enabled = True
            sync.sync_status = "pending"
            await self.db.flush()
        return sync

    async def disable_sync(self, sync_id: UUID) -> CalendarSync:
        """Disable calendar sync"""
        sync = await self.get_by_id(sync_id)
        if sync:
            sync.enabled = False
            sync.sync_status = "pending"
            await self.db.flush()
        return sync

    async def get_by_id(self, sync_id: UUID) -> Optional[CalendarSync]:
        """Get calendar sync by ID"""
        query = select(CalendarSync).where(CalendarSync.id == sync_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

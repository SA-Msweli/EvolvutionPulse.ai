"""Calendar event repository for database operations"""

from typing import Optional, List
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calendar_event import CalendarEvent


class CalendarEventRepository:
    """Repository for calendar event database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize calendar event repository"""
        self.db = db

    async def get_by_task_id(self, task_id: UUID) -> Optional[CalendarEvent]:
        """Get calendar event by task ID"""
        query = select(CalendarEvent).where(CalendarEvent.task_id == task_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_external_id(self, external_event_id: str) -> Optional[CalendarEvent]:
        """Get calendar event by external event ID"""
        query = select(CalendarEvent).where(
            CalendarEvent.external_event_id == external_event_id
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_user_and_sync(
        self,
        user_id: UUID,
        calendar_sync_id: UUID,
    ) -> List[CalendarEvent]:
        """Get all calendar events for a user and sync"""
        query = select(CalendarEvent).where(
            and_(
                CalendarEvent.user_id == user_id,
                CalendarEvent.calendar_sync_id == calendar_sync_id,
            )
        )
        result = await self.db.execute(query)
        return result.scalars().all()

    async def get_by_sync_id(self, calendar_sync_id: UUID) -> List[CalendarEvent]:
        """Get all calendar events for a sync"""
        query = select(CalendarEvent).where(
            CalendarEvent.calendar_sync_id == calendar_sync_id
        )
        result = await self.db.execute(query)
        return result.scalars().all()

    async def create_event(
        self,
        task_id: UUID,
        user_id: UUID,
        calendar_sync_id: UUID,
        external_event_id: str,
        title: str,
        start_time,
        end_time,
        description: Optional[str] = None,
        color: Optional[str] = None,
        category: Optional[str] = None,
        notification_time: Optional[str] = None,
        event_metadata: Optional[dict] = None,
    ) -> CalendarEvent:
        """Create a new calendar event"""
        event = CalendarEvent(
            task_id=task_id,
            user_id=user_id,
            calendar_sync_id=calendar_sync_id,
            external_event_id=external_event_id,
            title=title,
            description=description,
            start_time=start_time,
            end_time=end_time,
            color=color,
            category=category,
            notification_time=notification_time,
            is_synced="synced",
            event_metadata=event_metadata,
        )
        self.db.add(event)
        await self.db.flush()
        return event

    async def update_event(
        self,
        event_id: UUID,
        title: Optional[str] = None,
        description: Optional[str] = None,
        start_time=None,
        end_time=None,
        color: Optional[str] = None,
        category: Optional[str] = None,
        notification_time: Optional[str] = None,
        is_synced: Optional[str] = None,
    ) -> Optional[CalendarEvent]:
        """Update a calendar event"""
        event = await self.get_by_id(event_id)
        if event:
            if title is not None:
                event.title = title
            if description is not None:
                event.description = description
            if start_time is not None:
                event.start_time = start_time
            if end_time is not None:
                event.end_time = end_time
            if color is not None:
                event.color = color
            if category is not None:
                event.category = category
            if notification_time is not None:
                event.notification_time = notification_time
            if is_synced is not None:
                event.is_synced = is_synced
            await self.db.flush()
        return event

    async def delete_event(self, event_id: UUID) -> bool:
        """Delete a calendar event"""
        event = await self.get_by_id(event_id)
        if event:
            await self.db.delete(event)
            await self.db.flush()
            return True
        return False

    async def get_by_id(self, event_id: UUID) -> Optional[CalendarEvent]:
        """Get calendar event by ID"""
        query = select(CalendarEvent).where(CalendarEvent.id == event_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

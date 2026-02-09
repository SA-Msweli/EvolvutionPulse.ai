"""Calendar event database model"""

from sqlalchemy import Column, String, Text, DateTime, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.models.base import BaseModel


class CalendarEvent(BaseModel):
    """CalendarEvent model for storing synced calendar events"""

    __tablename__ = "calendar_events"

    task_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    calendar_sync_id = Column(
        UUID(as_uuid=True),
        ForeignKey("calendar_syncs.id", ondelete="CASCADE"),
        nullable=False,
    )
    external_event_id = Column(String(255), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    start_time = Column(DateTime(timezone=True), nullable=False)
    end_time = Column(DateTime(timezone=True), nullable=False)
    color = Column(String(50), nullable=True)
    category = Column(String(100), nullable=True)
    notification_time = Column(String(50), nullable=True)
    is_synced = Column(String(50), default="synced", nullable=False)
    last_synced_at = Column(DateTime(timezone=True), nullable=True)
    event_metadata = Column(JSONB, nullable=True)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_calendar_events_task_id", "task_id"),
        Index("idx_calendar_events_user_id", "user_id"),
        Index("idx_calendar_events_calendar_sync_id", "calendar_sync_id"),
        Index("idx_calendar_events_external_event_id", "external_event_id"),
        Index("idx_calendar_events_is_synced", "is_synced"),
        Index("idx_calendar_events_start_time", "start_time"),
        Index("idx_calendar_events_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of CalendarEvent"""
        return f"<CalendarEvent(id={self.id}, task_id={self.task_id}, external_event_id={self.external_event_id})>"

"""Calendar sync database model"""

from sqlalchemy import Column, String, Boolean, DateTime, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from app.models.base import BaseModel


class CalendarSync(BaseModel):
    """CalendarSync model for storing calendar synchronization settings"""

    __tablename__ = "calendar_syncs"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    calendar_type = Column(
        String(50),
        nullable=False,
    )
    enabled = Column(Boolean, default=False, nullable=False)
    last_sync_at = Column(DateTime(timezone=True), nullable=True)
    sync_status = Column(String(50), default="pending", nullable=False)
    error_message = Column(String(500), nullable=True)
    external_calendar_id = Column(String(255), nullable=True)
    auth_token = Column(String(2000), nullable=True)
    auth_token_expiry = Column(DateTime(timezone=True), nullable=True)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_calendar_syncs_user_id", "user_id"),
        Index("idx_calendar_syncs_calendar_type", "calendar_type"),
        Index("idx_calendar_syncs_user_calendar_type", "user_id", "calendar_type", unique=True),
        Index("idx_calendar_syncs_sync_status", "sync_status"),
        Index("idx_calendar_syncs_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of CalendarSync"""
        return f"<CalendarSync(id={self.id}, user_id={self.user_id}, calendar_type={self.calendar_type})>"

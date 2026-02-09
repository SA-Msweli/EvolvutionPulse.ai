"""Notification Preferences database model"""

from sqlalchemy import Column, String, Index, ForeignKey, Boolean, Time
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from app.models.base import BaseModel


class NotificationPreference(BaseModel):
    """NotificationPreference model for storing user notification preferences"""

    __tablename__ = "notification_preferences"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    enabled = Column(Boolean(), default=True, nullable=False)
    channels = Column(
        ARRAY(String(50)),
        nullable=False,
        server_default="{}",
    )
    quiet_hours_start = Column(String(5), nullable=True)
    quiet_hours_end = Column(String(5), nullable=True)
    notification_types = Column(JSONB(), nullable=True, server_default="{}")
    frequency = Column(String(50), default="immediate", nullable=False)
    timezone = Column(String(100), default="UTC", nullable=False)
    language = Column(String(10), default="en", nullable=False)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_notification_preferences_user_id", "user_id", unique=True),
        Index("idx_notification_preferences_enabled", "enabled"),
        Index("idx_notification_preferences_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of NotificationPreference"""
        return f"<NotificationPreference(id={self.id}, user_id={self.user_id}, enabled={self.enabled})>"

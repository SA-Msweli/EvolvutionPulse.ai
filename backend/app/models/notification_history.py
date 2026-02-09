"""Notification History database model"""

from sqlalchemy import Column, String, DateTime, Index, ForeignKey, Text, Integer
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.models.base import BaseModel


class NotificationHistory(BaseModel):
    """NotificationHistory model for tracking notification delivery and interactions"""

    __tablename__ = "notification_history"

    notification_id = Column(
        UUID(as_uuid=True),
        ForeignKey("notifications.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    channel = Column(String(50), nullable=False)
    delivery_status = Column(String(50), nullable=False)
    delivered_at = Column(DateTime(timezone=True), nullable=True)
    opened_at = Column(DateTime(timezone=True), nullable=True)
    clicked_at = Column(DateTime(timezone=True), nullable=True)
    snoozed_at = Column(DateTime(timezone=True), nullable=True)
    snooze_duration_minutes = Column(Integer(), nullable=True)
    error_message = Column(Text(), nullable=True)
    retry_count = Column(Integer(), default=0, nullable=False)
    extra_metadata = Column(JSONB(), nullable=True, server_default="{}")

    # Create indexes for performance
    __table_args__ = (
        Index("idx_notification_history_notification_id", "notification_id"),
        Index("idx_notification_history_user_id", "user_id"),
        Index("idx_notification_history_channel", "channel"),
        Index("idx_notification_history_delivery_status", "delivery_status"),
        Index("idx_notification_history_created_at", "created_at"),
        Index("idx_notification_history_delivered_at", "delivered_at"),
        Index("idx_notification_history_opened_at", "opened_at"),
    )

    def __repr__(self) -> str:
        """String representation of NotificationHistory"""
        return f"<NotificationHistory(id={self.id}, notification_id={self.notification_id}, channel={self.channel}, delivery_status={self.delivery_status})>"

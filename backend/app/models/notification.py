"""Notification database model"""

from sqlalchemy import Column, String, DateTime, Index, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from app.models.base import BaseModel


class Notification(BaseModel):
    """Notification model for storing notifications"""

    __tablename__ = "notifications"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    type = Column(String(100), nullable=False)
    title = Column(String(255), nullable=False)
    body = Column(Text(), nullable=False)
    data = Column(JSONB(), nullable=True, server_default="{}")
    channels = Column(
        ARRAY(String(50)),
        nullable=False,
        server_default="{}",
    )
    status = Column(String(50), default="pending", nullable=False)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    delivery_status = Column(JSONB(), nullable=True, server_default="{}")
    retry_count = Column(String(50), default="0", nullable=False)
    scheduled_for = Column(DateTime(timezone=True), nullable=True)
    # Rich notification fields
    task_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="SET NULL"),
        nullable=True,
    )
    task_details = Column(JSONB(), nullable=True, server_default="{}")
    action_buttons = Column(JSONB(), nullable=True, server_default="[]")
    image_url = Column(String(500), nullable=True)
    deep_link = Column(String(500), nullable=True)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_notifications_user_id", "user_id"),
        Index("idx_notifications_status", "status"),
        Index("idx_notifications_type", "type"),
        Index("idx_notifications_created_at", "created_at"),
        Index("idx_notifications_sent_at", "sent_at"),
        Index("idx_notifications_scheduled_for", "scheduled_for"),
        Index("idx_notifications_task_id", "task_id"),
    )

    def __repr__(self) -> str:
        """String representation of Notification"""
        return f"<Notification(id={self.id}, user_id={self.user_id}, type={self.type}, status={self.status})>"

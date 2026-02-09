"""Reminder database model"""

from sqlalchemy import Column, String, DateTime, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from app.models.base import BaseModel


class Reminder(BaseModel):
    """Reminder model for storing task reminders"""

    __tablename__ = "reminders"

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
    reminder_time = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(50), default="pending", nullable=False)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_reminders_task_id", "task_id"),
        Index("idx_reminders_user_id", "user_id"),
        Index("idx_reminders_status", "status"),
        Index("idx_reminders_reminder_time", "reminder_time"),
        Index("idx_reminders_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of Reminder"""
        return f"<Reminder(id={self.id}, task_id={self.task_id}, status={self.status})>"

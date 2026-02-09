"""Task database model"""

from sqlalchemy import Column, String, Text, Integer, DateTime, Index, ForeignKey, Boolean
from sqlalchemy.dialects.postgresql import UUID, ARRAY, JSONB
from app.models.base import BaseModel


class Task(BaseModel):
    """Task model for storing individual tasks within plans"""

    __tablename__ = "tasks"

    plan_id = Column(
        UUID(as_uuid=True),
        ForeignKey("plans.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(50), default="pending", nullable=False)
    priority = Column(String(50), default="medium", nullable=False)
    due_date = Column(DateTime(timezone=True), nullable=True)
    estimated_duration_hours = Column(Integer, nullable=True)
    actual_duration_hours = Column(Integer, nullable=True)
    dependencies = Column(ARRAY(UUID(as_uuid=True)), nullable=True, default=[])
    parent_task_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="SET NULL"),
        nullable=True,
    )
    recurrence_pattern = Column(JSONB, nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_tasks_plan_id", "plan_id"),
        Index("idx_tasks_user_id", "user_id"),
        Index("idx_tasks_status", "status"),
        Index("idx_tasks_due_date", "due_date"),
        Index("idx_tasks_priority", "priority"),
        Index("idx_tasks_parent_task_id", "parent_task_id"),
        Index("idx_tasks_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of Task"""
        return f"<Task(id={self.id}, title={self.title}, plan_id={self.plan_id})>"

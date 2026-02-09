"""TaskShare database model"""

from sqlalchemy import Column, String, DateTime, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from app.models.base import BaseModel


class TaskShare(BaseModel):
    """TaskShare model for storing task sharing information"""

    __tablename__ = "task_shares"

    task_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    owner_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    shared_with_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    permission = Column(String(50), default="view", nullable=False)
    shared_at = Column(DateTime(timezone=True), nullable=False)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_task_shares_task_id", "task_id"),
        Index("idx_task_shares_owner_id", "owner_id"),
        Index("idx_task_shares_shared_with_id", "shared_with_id"),
        Index("idx_task_shares_permission", "permission"),
        Index("idx_task_shares_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of TaskShare"""
        return f"<TaskShare(id={self.id}, task_id={self.task_id}, permission={self.permission})>"

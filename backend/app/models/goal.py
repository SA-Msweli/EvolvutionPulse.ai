"""Goal database model"""

from sqlalchemy import Column, String, Text, DateTime, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from app.models.base import BaseModel


class Goal(BaseModel):
    """Goal model for storing user goals"""

    __tablename__ = "goals"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(50), nullable=True)
    status = Column(String(50), default="active", nullable=False)
    priority = Column(String(50), default="medium", nullable=False)
    deadline = Column(DateTime(timezone=True), nullable=True)
    parent_goal_id = Column(
        UUID(as_uuid=True),
        ForeignKey("goals.id", ondelete="SET NULL"),
        nullable=True,
    )
    tags = Column(ARRAY(String), nullable=True, default=[])
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_goals_user_id", "user_id"),
        Index("idx_goals_status", "status"),
        Index("idx_goals_category", "category"),
        Index("idx_goals_deadline", "deadline"),
        Index("idx_goals_parent_goal_id", "parent_goal_id"),
        Index("idx_goals_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of Goal"""
        return f"<Goal(id={self.id}, title={self.title}, user_id={self.user_id})>"

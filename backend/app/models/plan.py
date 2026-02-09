"""Plan database model"""

from sqlalchemy import Column, String, Text, Integer, DateTime, Index, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.models.base import BaseModel


class Plan(BaseModel):
    """Plan model for storing AI-generated plans from goals"""

    __tablename__ = "plans"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    goal_id = Column(
        UUID(as_uuid=True),
        ForeignKey("goals.id", ondelete="CASCADE"),
        nullable=False,
    )
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    tasks = Column(JSONB, nullable=False, default={})
    milestones = Column(JSONB, nullable=True, default={})
    estimated_duration_days = Column(Integer, nullable=True)
    actual_duration_days = Column(Integer, nullable=True)
    difficulty_level = Column(String(50), nullable=True)
    status = Column(String(50), default="draft", nullable=False)
    version = Column(Integer, default=1, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_plans_user_id", "user_id"),
        Index("idx_plans_goal_id", "goal_id"),
        Index("idx_plans_status", "status"),
        Index("idx_plans_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of Plan"""
        return f"<Plan(id={self.id}, title={self.title}, goal_id={self.goal_id})>"

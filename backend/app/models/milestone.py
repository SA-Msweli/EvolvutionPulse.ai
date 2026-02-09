"""Milestone database model"""

from sqlalchemy import Column, String, Integer, DateTime, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from app.models.base import BaseModel


class Milestone(BaseModel):
    """Milestone model for tracking goal achievement checkpoints"""

    __tablename__ = "milestones"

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
    plan_id = Column(
        UUID(as_uuid=True),
        ForeignKey("plans.id", ondelete="CASCADE"),
        nullable=True,
    )
    name = Column(String(255), nullable=False)
    description = Column(String(500), nullable=True)
    progress_percentage = Column(Integer, nullable=False)
    achieved_at = Column(DateTime(timezone=True), nullable=True)
    notification_sent = Column(String(50), default="pending", nullable=False)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_milestones_user_id", "user_id"),
        Index("idx_milestones_goal_id", "goal_id"),
        Index("idx_milestones_plan_id", "plan_id"),
        Index("idx_milestones_progress_percentage", "progress_percentage"),
        Index("idx_milestones_achieved_at", "achieved_at"),
        Index("idx_milestones_notification_sent", "notification_sent"),
        Index("idx_milestones_user_goal", "user_id", "goal_id"),
        Index("idx_milestones_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of Milestone"""
        return f"<Milestone(id={self.id}, goal_id={self.goal_id}, progress={self.progress_percentage}%)>"

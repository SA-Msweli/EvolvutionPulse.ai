"""Plan feedback database model"""

from sqlalchemy import Column, String, Text, Integer, DateTime, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from app.models.base import BaseModel


class PlanFeedback(BaseModel):
    """PlanFeedback model for storing user feedback on plans"""

    __tablename__ = "plan_feedback"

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
    rating = Column(Integer, nullable=True)
    comment = Column(Text, nullable=True)
    effectiveness_score = Column(Integer, nullable=True)
    completion_status = Column(String(50), nullable=True)
    time_to_complete_days = Column(Integer, nullable=True)
    helpful = Column(String(50), nullable=True)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_plan_feedback_plan_id", "plan_id"),
        Index("idx_plan_feedback_user_id", "user_id"),
        Index("idx_plan_feedback_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of PlanFeedback"""
        return f"<PlanFeedback(id={self.id}, plan_id={self.plan_id}, user_id={self.user_id})>"

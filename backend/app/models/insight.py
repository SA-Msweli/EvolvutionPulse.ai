"""Insight database model"""

from sqlalchemy import Column, String, Text, DateTime, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from app.models.base import BaseModel


class Insight(BaseModel):
    """Insight model for storing AI-generated recommendations and insights"""

    __tablename__ = "insights"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    goal_id = Column(
        UUID(as_uuid=True),
        ForeignKey("goals.id", ondelete="CASCADE"),
        nullable=True,
    )
    plan_id = Column(
        UUID(as_uuid=True),
        ForeignKey("plans.id", ondelete="CASCADE"),
        nullable=True,
    )
    type = Column(String(50), nullable=False)
    message = Column(Text, nullable=False)
    recommendation = Column(Text, nullable=True)
    opik_trace_id = Column(String(255), nullable=True)
    acknowledged = Column(String(50), default="pending", nullable=False)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_insights_user_id", "user_id"),
        Index("idx_insights_goal_id", "goal_id"),
        Index("idx_insights_plan_id", "plan_id"),
        Index("idx_insights_type", "type"),
        Index("idx_insights_acknowledged", "acknowledged"),
        Index("idx_insights_opik_trace_id", "opik_trace_id"),
        Index("idx_insights_user_goal", "user_id", "goal_id"),
        Index("idx_insights_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of Insight"""
        return f"<Insight(id={self.id}, user_id={self.user_id}, type={self.type})>"

"""Progress metric database model"""

from sqlalchemy import Column, String, Integer, Float, DateTime, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from app.models.base import BaseModel


class ProgressMetric(BaseModel):
    """Progress metric model for tracking goal and plan progress"""

    __tablename__ = "progress_metrics"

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
    progress_percentage = Column(Float, nullable=False, default=0.0)
    tasks_completed = Column(Integer, nullable=False, default=0)
    tasks_total = Column(Integer, nullable=False, default=0)
    recorded_at = Column(DateTime(timezone=True), nullable=False)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_progress_metrics_user_id", "user_id"),
        Index("idx_progress_metrics_goal_id", "goal_id"),
        Index("idx_progress_metrics_plan_id", "plan_id"),
        Index("idx_progress_metrics_recorded_at", "recorded_at"),
        Index("idx_progress_metrics_user_goal", "user_id", "goal_id"),
        Index("idx_progress_metrics_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of ProgressMetric"""
        return f"<ProgressMetric(id={self.id}, goal_id={self.goal_id}, progress={self.progress_percentage}%)>"

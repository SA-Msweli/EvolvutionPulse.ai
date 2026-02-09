"""Performance analysis database model"""

from sqlalchemy import Column, String, Text, Float, DateTime, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from app.models.base import BaseModel


class PerformanceAnalysis(BaseModel):
    """PerformanceAnalysis model for storing AI-generated performance insights"""

    __tablename__ = "performance_analysis"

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
    overall_score = Column(Float, nullable=True)
    productivity_pattern = Column(Text, nullable=True)
    success_pattern = Column(Text, nullable=True)
    failure_pattern = Column(Text, nullable=True)
    recommendations = Column(ARRAY(String), nullable=True, server_default="{}")
    strengths = Column(ARRAY(String), nullable=True, server_default="{}")
    weaknesses = Column(ARRAY(String), nullable=True, server_default="{}")
    analysis_period_start = Column(DateTime(timezone=True), nullable=True)
    analysis_period_end = Column(DateTime(timezone=True), nullable=True)
    meta_data = Column(JSONB, nullable=True, server_default="{}")

    # Create indexes for performance
    __table_args__ = (
        Index("idx_performance_analysis_user_id", "user_id"),
        Index("idx_performance_analysis_goal_id", "goal_id"),
        Index("idx_performance_analysis_plan_id", "plan_id"),
        Index("idx_performance_analysis_created_at", "created_at"),
        Index("idx_performance_analysis_overall_score", "overall_score"),
    )

    def __repr__(self) -> str:
        """String representation of PerformanceAnalysis"""
        return f"<PerformanceAnalysis(id={self.id}, user_id={self.user_id}, overall_score={self.overall_score})>"

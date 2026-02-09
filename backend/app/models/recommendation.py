"""Recommendation database model"""

from sqlalchemy import Column, String, Text, Integer, Float, DateTime, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.models.base import BaseModel


class Recommendation(BaseModel):
    """Recommendation model for storing AI-generated recommendations"""

    __tablename__ = "recommendations"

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
        nullable=True,
    )
    type = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    action = Column(String(255), nullable=True)
    context = Column(JSONB, nullable=True, server_default="{}")
    rating = Column(Integer, nullable=True)
    effectiveness_score = Column(Float, nullable=True)
    is_acted_upon = Column(String(50), nullable=True)
    acted_upon_at = Column(DateTime(timezone=True), nullable=True)
    meta_data = Column(JSONB, nullable=True, server_default="{}")

    # Create indexes for performance
    __table_args__ = (
        Index("idx_recommendation_user_id", "user_id"),
        Index("idx_recommendation_goal_id", "goal_id"),
        Index("idx_recommendation_plan_id", "plan_id"),
        Index("idx_recommendation_type", "type"),
        Index("idx_recommendation_created_at", "created_at"),
        Index("idx_recommendation_rating", "rating"),
    )

    def __repr__(self) -> str:
        """String representation of Recommendation"""
        return f"<Recommendation(id={self.id}, user_id={self.user_id}, type={self.type})>"

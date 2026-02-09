"""Coaching message database model"""

from sqlalchemy import Column, String, Text, DateTime, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.models.base import BaseModel


class CoachingMessage(BaseModel):
    """CoachingMessage model for storing AI coaching messages"""

    __tablename__ = "coaching_messages"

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
    type = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    context = Column(JSONB, nullable=True, server_default="{}")
    tone = Column(String(50), nullable=True)
    difficulty_adjustment = Column(String(50), nullable=True)
    confidence_score = Column(String(50), nullable=True)
    meta_data = Column(JSONB, nullable=True, server_default="{}")

    # Create indexes for performance
    __table_args__ = (
        Index("idx_coaching_message_user_id", "user_id"),
        Index("idx_coaching_message_goal_id", "goal_id"),
        Index("idx_coaching_message_plan_id", "plan_id"),
        Index("idx_coaching_message_type", "type"),
        Index("idx_coaching_message_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of CoachingMessage"""
        return f"<CoachingMessage(id={self.id}, user_id={self.user_id}, type={self.type})>"

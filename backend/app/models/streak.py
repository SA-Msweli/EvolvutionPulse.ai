"""Streak database model"""

from sqlalchemy import Column, Integer, DateTime, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from app.models.base import BaseModel


class Streak(BaseModel):
    """Streak model for tracking consecutive task completions"""

    __tablename__ = "streaks"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    current_streak = Column(Integer, nullable=False, default=0)
    longest_streak = Column(Integer, nullable=False, default=0)
    last_activity_date = Column(DateTime(timezone=True), nullable=True)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_streaks_user_id", "user_id", unique=True),
        Index("idx_streaks_current_streak", "current_streak"),
        Index("idx_streaks_longest_streak", "longest_streak"),
        Index("idx_streaks_last_activity_date", "last_activity_date"),
        Index("idx_streaks_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of Streak"""
        return f"<Streak(id={self.id}, user_id={self.user_id}, current={self.current_streak}, longest={self.longest_streak})>"

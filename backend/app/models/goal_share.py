"""Goal Share database model"""

from sqlalchemy import Column, String, DateTime, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from app.models.base import BaseModel


class GoalShare(BaseModel):
    """GoalShare model for storing goal sharing information"""

    __tablename__ = "goal_shares"

    goal_id = Column(
        UUID(as_uuid=True),
        ForeignKey("goals.id", ondelete="CASCADE"),
        nullable=False,
    )
    shared_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    shared_with_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
    )
    permissions = Column(String(50), nullable=False)
    share_token = Column(String(255), unique=True, nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_goal_shares_goal_id", "goal_id"),
        Index("idx_goal_shares_shared_by_user_id", "shared_by_user_id"),
        Index("idx_goal_shares_shared_with_user_id", "shared_with_user_id"),
        Index("idx_goal_shares_share_token", "share_token"),
        Index("idx_goal_shares_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of GoalShare"""
        return f"<GoalShare(id={self.id}, goal_id={self.goal_id}, permissions={self.permissions})>"

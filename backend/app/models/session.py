"""Session database model"""

from sqlalchemy import Column, String, DateTime, Text, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.models.base import BaseModel


class Session(BaseModel):
    """Session model for storing user session information"""

    __tablename__ = "sessions"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE", name="fk_sessions_user_id"),
        nullable=False,
        index=True,
    )
    token_hash = Column(String(255), nullable=False)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(Text, nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    last_activity_at = Column(DateTime(timezone=True), nullable=False)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_user_id", "user_id"),
        Index("idx_expires_at", "expires_at"),
    )

    # Relationship to User
    user = relationship("User", backref="sessions")

    def __repr__(self) -> str:
        """String representation of Session"""
        return f"<Session(id={self.id}, user_id={self.user_id})>"


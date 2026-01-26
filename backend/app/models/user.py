"""User database model"""

from sqlalchemy import Column, String, Boolean, Index
from app.models.base import BaseModel


class User(BaseModel):
    """User model for storing user account information"""

    __tablename__ = "users"

    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    name = Column(String(255), nullable=False)
    email_verified = Column(Boolean, default=False, nullable=False)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_email", "email"),
        Index("idx_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of User"""
        return f"<User(id={self.id}, email={self.email}, name={self.name})>"


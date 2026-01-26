"""Audit log database model"""

from sqlalchemy import Column, String, Index, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.models.base import BaseModel


class AuditLog(BaseModel):
    """AuditLog model for storing audit trail information"""

    __tablename__ = "audit_logs"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL", name="fk_audit_logs_user_id"),
        nullable=True,
        index=True,
    )
    action = Column(String(100), nullable=False)
    resource_type = Column(String(100), nullable=True)
    resource_id = Column(String(255), nullable=True)
    ip_address = Column(String(45), nullable=True)
    status = Column(String(50), nullable=True)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_audit_logs_user_id", "user_id"),
        Index("idx_audit_logs_created_at", "created_at"),
    )

    # Relationship to User
    user = relationship("User", backref="audit_logs")

    def __repr__(self) -> str:
        """String representation of AuditLog"""
        return f"<AuditLog(id={self.id}, action={self.action}, user_id={self.user_id})>"


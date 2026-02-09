"""Plan version database model"""

from sqlalchemy import Column, String, Text, Integer, DateTime, Index, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.models.base import BaseModel


class PlanVersion(BaseModel):
    """PlanVersion model for tracking plan versions and history"""

    __tablename__ = "plan_versions"

    plan_id = Column(
        UUID(as_uuid=True),
        ForeignKey("plans.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_number = Column(Integer, nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    tasks = Column(JSONB, nullable=False, default={})
    milestones = Column(JSONB, nullable=True, default={})
    estimated_duration_days = Column(Integer, nullable=True)
    difficulty_level = Column(String(50), nullable=True)
    status = Column(String(50), nullable=False)
    change_summary = Column(Text, nullable=True)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_plan_versions_plan_id", "plan_id"),
        Index("idx_plan_versions_version_number", "version_number"),
        Index("idx_plan_versions_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of PlanVersion"""
        return f"<PlanVersion(id={self.id}, plan_id={self.plan_id}, version={self.version_number})>"

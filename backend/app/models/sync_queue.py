"""Sync queue database model"""

from sqlalchemy import Column, String, DateTime, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.models.base import BaseModel


class SyncQueue(BaseModel):
    """SyncQueue model for storing queued sync operations"""

    __tablename__ = "sync_queue"

    user_id = Column(
        UUID(as_uuid=True),
        nullable=False,
    )
    calendar_type = Column(
        String(50),
        nullable=False,
    )
    operation_type = Column(
        String(50),
        nullable=False,
    )
    entity_type = Column(
        String(50),
        nullable=False,
    )
    entity_id = Column(
        UUID(as_uuid=True),
        nullable=False,
    )
    status = Column(String(50), default="pending", nullable=False)
    payload = Column(JSONB, nullable=True)
    error_message = Column(String(500), nullable=True)
    retry_count = Column(String(50), default="0", nullable=False)
    max_retries = Column(String(50), default="3", nullable=False)
    scheduled_at = Column(DateTime(timezone=True), nullable=True)
    processed_at = Column(DateTime(timezone=True), nullable=True)

    # Create indexes for performance
    __table_args__ = (
        Index("idx_sync_queue_user_id", "user_id"),
        Index("idx_sync_queue_calendar_type", "calendar_type"),
        Index("idx_sync_queue_status", "status"),
        Index("idx_sync_queue_operation_type", "operation_type"),
        Index("idx_sync_queue_entity_type", "entity_type"),
        Index("idx_sync_queue_entity_id", "entity_id"),
        Index("idx_sync_queue_scheduled_at", "scheduled_at"),
        Index("idx_sync_queue_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        """String representation of SyncQueue"""
        return f"<SyncQueue(id={self.id}, user_id={self.user_id}, operation_type={self.operation_type})>"

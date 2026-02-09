"""Sync queue repository for database operations"""

from typing import Optional, List
from uuid import UUID
from datetime import datetime

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sync_queue import SyncQueue


class SyncQueueRepository:
    """Repository for sync queue database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize sync queue repository"""
        self.db = db

    async def get_pending_operations(
        self,
        user_id: UUID,
        calendar_type: Optional[str] = None,
    ) -> List[SyncQueue]:
        """Get pending sync operations for a user"""
        conditions = [
            SyncQueue.user_id == user_id,
            SyncQueue.status == "pending",
        ]
        if calendar_type:
            conditions.append(SyncQueue.calendar_type == calendar_type)

        query = select(SyncQueue).where(and_(*conditions))
        result = await self.db.execute(query)
        return result.scalars().all()

    async def get_failed_operations(
        self,
        user_id: UUID,
        calendar_type: Optional[str] = None,
    ) -> List[SyncQueue]:
        """Get failed sync operations for a user"""
        conditions = [
            SyncQueue.user_id == user_id,
            SyncQueue.status == "failed",
        ]
        if calendar_type:
            conditions.append(SyncQueue.calendar_type == calendar_type)

        query = select(SyncQueue).where(and_(*conditions))
        result = await self.db.execute(query)
        return result.scalars().all()

    async def create_operation(
        self,
        user_id: UUID,
        calendar_type: str,
        operation_type: str,
        entity_type: str,
        entity_id: UUID,
        payload: Optional[dict] = None,
        scheduled_at: Optional[datetime] = None,
    ) -> SyncQueue:
        """Create a new sync queue operation"""
        operation = SyncQueue(
            user_id=user_id,
            calendar_type=calendar_type,
            operation_type=operation_type,
            entity_type=entity_type,
            entity_id=entity_id,
            status="pending",
            payload=payload,
            retry_count="0",
            max_retries="3",
            scheduled_at=scheduled_at,
        )
        self.db.add(operation)
        await self.db.flush()
        return operation

    async def update_operation_status(
        self,
        operation_id: UUID,
        status: str,
        error_message: Optional[str] = None,
        processed_at: Optional[datetime] = None,
    ) -> Optional[SyncQueue]:
        """Update sync operation status"""
        operation = await self.get_by_id(operation_id)
        if operation:
            operation.status = status
            if error_message:
                operation.error_message = error_message
            if processed_at:
                operation.processed_at = processed_at
            await self.db.flush()
        return operation

    async def increment_retry_count(self, operation_id: UUID) -> Optional[SyncQueue]:
        """Increment retry count for an operation"""
        operation = await self.get_by_id(operation_id)
        if operation:
            retry_count = int(operation.retry_count) + 1
            operation.retry_count = str(retry_count)
            await self.db.flush()
        return operation

    async def mark_as_processed(
        self,
        operation_id: UUID,
        processed_at: datetime,
    ) -> Optional[SyncQueue]:
        """Mark operation as processed"""
        operation = await self.get_by_id(operation_id)
        if operation:
            operation.status = "processed"
            operation.processed_at = processed_at
            await self.db.flush()
        return operation

    async def delete_operation(self, operation_id: UUID) -> bool:
        """Delete a sync queue operation"""
        operation = await self.get_by_id(operation_id)
        if operation:
            await self.db.delete(operation)
            await self.db.flush()
            return True
        return False

    async def get_by_id(self, operation_id: UUID) -> Optional[SyncQueue]:
        """Get sync queue operation by ID"""
        query = select(SyncQueue).where(SyncQueue.id == operation_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

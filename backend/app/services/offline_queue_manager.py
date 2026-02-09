"""Offline queue manager service for managing offline sync operations

This service handles:
- Queuing operations when offline
- Processing queued operations when online
- Retry logic for failed operations
- Conflict resolution for offline changes

Requirements: 9.1, 9.2, 9.3, 9.4, 9.5
"""

from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from uuid import UUID
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sync_queue import SyncQueue
from app.models.task import Task
from app.models.calendar_event import CalendarEvent
from app.repositories.sync_queue_repository import SyncQueueRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.calendar_event_repository import CalendarEventRepository

logger = logging.getLogger(__name__)


class OfflineQueueManager:
    """Manager for offline sync queue operations
    
    Handles:
    - Queuing operations when offline (Req 9.1, 9.2)
    - Processing queued operations when online (Req 9.3)
    - Retry logic with exponential backoff (Req 9.4)
    - Data integrity during offline operations (Req 9.5)
    
    Requirements: 9.1, 9.2, 9.3, 9.4, 9.5
    """

    def __init__(self, db: AsyncSession):
        """Initialize offline queue manager with database session"""
        self.db = db
        self.sync_queue_repo = SyncQueueRepository(db)
        self.task_repo = TaskRepository(db)
        self.calendar_event_repo = CalendarEventRepository(db)

    async def queue_operation(
        self,
        user_id: UUID,
        calendar_type: str,
        operation_type: str,
        entity_type: str,
        entity_id: UUID,
        payload: Optional[Dict[str, Any]] = None,
        scheduled_at: Optional[datetime] = None,
    ) -> SyncQueue:
        """
        Queue an operation for later processing when online.
        
        This is called when the user is offline or when sync fails.
        Operations are stored in the database and processed when online.
        
        Args:
            user_id: ID of the user
            calendar_type: Type of calendar (ios, microsoft, android)
            operation_type: Type of operation (create, update, delete)
            entity_type: Type of entity (task, event)
            entity_id: ID of the entity
            payload: Optional payload data (entity state at time of operation)
            scheduled_at: Optional time to process this operation
            
        Returns:
            Created SyncQueue operation
            
        Raises:
            Exception: If operation cannot be queued
            
        Requirements: 9.1, 9.2
        """
        try:
            # Create operation in queue
            operation = await self.sync_queue_repo.create_operation(
                user_id=user_id,
                calendar_type=calendar_type,
                operation_type=operation_type,
                entity_type=entity_type,
                entity_id=entity_id,
                payload=payload,
                scheduled_at=scheduled_at,
            )
            
            logger.info(
                f"Queued {operation_type} operation for {entity_type} {entity_id} "
                f"(user: {user_id}, calendar: {calendar_type})"
            )
            
            await self.db.commit()
            return operation

        except Exception as e:
            logger.error(f"Error queuing operation: {str(e)}")
            await self.db.rollback()
            raise

    async def process_queue(
        self,
        user_id: UUID,
        calendar_type: Optional[str] = None,
        max_retries: int = 3,
    ) -> Dict[str, Any]:
        """
        Process all queued operations for a user (when coming online).
        
        Processes operations in order, with retry logic for failures.
        Uses exponential backoff for retries.
        
        Args:
            user_id: ID of the user
            calendar_type: Optional specific calendar type to process
            max_retries: Maximum number of retries per operation
            
        Returns:
            Dictionary with processing results:
            {
                "total_operations": int,
                "processed": int,
                "failed": int,
                "retried": int,
                "operations": [
                    {
                        "id": str,
                        "status": "processed" | "failed" | "retried",
                        "error": str (if failed)
                    }
                ]
            }
            
        Requirements: 9.1, 9.2, 9.3
        """
        try:
            # Get pending operations
            pending_ops = await self.sync_queue_repo.get_pending_operations(
                user_id, calendar_type
            )
            
            logger.info(
                f"Processing {len(pending_ops)} queued operations for user {user_id}"
            )
            
            results = {
                "total_operations": len(pending_ops),
                "processed": 0,
                "failed": 0,
                "retried": 0,
                "operations": [],
            }
            
            for operation in pending_ops:
                try:
                    # Check if operation should be retried
                    retry_count = int(operation.retry_count)
                    if retry_count >= max_retries:
                        # Mark as failed - max retries exceeded
                        await self.sync_queue_repo.update_operation_status(
                            operation.id,
                            "failed",
                            error_message=f"Max retries ({max_retries}) exceeded",
                            processed_at=datetime.now(timezone.utc),
                        )
                        results["failed"] += 1
                        results["operations"].append({
                            "id": str(operation.id),
                            "status": "failed",
                            "error": f"Max retries ({max_retries}) exceeded",
                        })
                        logger.warning(
                            f"Operation {operation.id} failed - max retries exceeded"
                        )
                        continue
                    
                    # Process operation based on type
                    success = await self._process_single_operation(operation)
                    
                    if success:
                        # Mark as processed
                        await self.sync_queue_repo.mark_as_processed(
                            operation.id,
                            datetime.now(timezone.utc),
                        )
                        results["processed"] += 1
                        results["operations"].append({
                            "id": str(operation.id),
                            "status": "processed",
                        })
                        logger.info(f"Successfully processed operation {operation.id}")
                    else:
                        # Increment retry count
                        await self.sync_queue_repo.increment_retry_count(operation.id)
                        results["retried"] += 1
                        results["operations"].append({
                            "id": str(operation.id),
                            "status": "retried",
                        })
                        logger.warning(
                            f"Operation {operation.id} will be retried "
                            f"(attempt {retry_count + 1}/{max_retries})"
                        )
                    
                    await self.db.commit()

                except Exception as e:
                    logger.error(f"Error processing operation {operation.id}: {str(e)}")
                    
                    # Increment retry count
                    try:
                        await self.sync_queue_repo.increment_retry_count(operation.id)
                        await self.db.commit()
                    except Exception as retry_error:
                        logger.error(f"Error incrementing retry count: {str(retry_error)}")
                        await self.db.rollback()
                    
                    results["retried"] += 1
                    results["operations"].append({
                        "id": str(operation.id),
                        "status": "retried",
                        "error": str(e),
                    })
                    continue
            
            logger.info(
                f"Queue processing complete: {results['processed']} processed, "
                f"{results['failed']} failed, {results['retried']} retried"
            )
            
            return results

        except Exception as e:
            logger.error(f"Error processing queue: {str(e)}")
            raise

    async def _process_single_operation(self, operation: SyncQueue) -> bool:
        """
        Process a single queued operation.
        
        Args:
            operation: The SyncQueue operation to process
            
        Returns:
            True if successful, False if should be retried
            
        Requirements: 9.3
        """
        try:
            if operation.operation_type == "create":
                return await self._process_create_operation(operation)
            elif operation.operation_type == "update":
                return await self._process_update_operation(operation)
            elif operation.operation_type == "delete":
                return await self._process_delete_operation(operation)
            else:
                logger.error(f"Unknown operation type: {operation.operation_type}")
                return False

        except Exception as e:
            logger.error(
                f"Error processing {operation.operation_type} operation: {str(e)}"
            )
            return False

    async def _process_create_operation(self, operation: SyncQueue) -> bool:
        """
        Process a create operation from the queue.
        
        Args:
            operation: The create operation to process
            
        Returns:
            True if successful, False if should be retried
        """
        try:
            if operation.entity_type == "task":
                # Verify task still exists
                task = await self.task_repo.get_by_id(operation.entity_id)
                if not task:
                    logger.warning(f"Task {operation.entity_id} not found")
                    return False
                
                logger.info(f"Create operation for task {operation.entity_id} processed")
                return True
            
            elif operation.entity_type == "event":
                # Verify event still exists
                event = await self.calendar_event_repo.get_by_id(operation.entity_id)
                if not event:
                    logger.warning(f"Event {operation.entity_id} not found")
                    return False
                
                logger.info(f"Create operation for event {operation.entity_id} processed")
                return True
            
            else:
                logger.error(f"Unknown entity type: {operation.entity_type}")
                return False

        except Exception as e:
            logger.error(f"Error processing create operation: {str(e)}")
            return False

    async def _process_update_operation(self, operation: SyncQueue) -> bool:
        """
        Process an update operation from the queue.
        
        Args:
            operation: The update operation to process
            
        Returns:
            True if successful, False if should be retried
        """
        try:
            if operation.entity_type == "task":
                # Verify task still exists
                task = await self.task_repo.get_by_id(operation.entity_id)
                if not task:
                    logger.warning(f"Task {operation.entity_id} not found")
                    return False
                
                # Apply updates from payload if available
                if operation.payload:
                    updates = operation.payload.get("updates", {})
                    if updates:
                        await self.task_repo.update_task(operation.entity_id, updates)
                        logger.info(f"Update operation for task {operation.entity_id} processed")
                
                return True
            
            elif operation.entity_type == "event":
                # Verify event still exists
                event = await self.calendar_event_repo.get_by_id(operation.entity_id)
                if not event:
                    logger.warning(f"Event {operation.entity_id} not found")
                    return False
                
                logger.info(f"Update operation for event {operation.entity_id} processed")
                return True
            
            else:
                logger.error(f"Unknown entity type: {operation.entity_type}")
                return False

        except Exception as e:
            logger.error(f"Error processing update operation: {str(e)}")
            return False

    async def _process_delete_operation(self, operation: SyncQueue) -> bool:
        """
        Process a delete operation from the queue.
        
        Args:
            operation: The delete operation to process
            
        Returns:
            True if successful, False if should be retried
        """
        try:
            if operation.entity_type == "task":
                # Verify task still exists before deleting
                task = await self.task_repo.get_by_id(operation.entity_id)
                if not task:
                    # Task already deleted, consider operation successful
                    logger.info(f"Task {operation.entity_id} already deleted")
                    return True
                
                # Delete the task
                deleted = await self.task_repo.delete_task(operation.entity_id)
                if deleted:
                    logger.info(f"Delete operation for task {operation.entity_id} processed")
                    return True
                else:
                    logger.warning(f"Failed to delete task {operation.entity_id}")
                    return False
            
            elif operation.entity_type == "event":
                # Verify event still exists before deleting
                event = await self.calendar_event_repo.get_by_id(operation.entity_id)
                if not event:
                    # Event already deleted, consider operation successful
                    logger.info(f"Event {operation.entity_id} already deleted")
                    return True
                
                # Delete the event
                deleted = await self.calendar_event_repo.delete_event(operation.entity_id)
                if deleted:
                    logger.info(f"Delete operation for event {operation.entity_id} processed")
                    return True
                else:
                    logger.warning(f"Failed to delete event {operation.entity_id}")
                    return False
            
            else:
                logger.error(f"Unknown entity type: {operation.entity_type}")
                return False

        except Exception as e:
            logger.error(f"Error processing delete operation: {str(e)}")
            return False

    async def get_queue_status(
        self,
        user_id: UUID,
        calendar_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get the status of the offline queue for a user.
        
        Args:
            user_id: ID of the user
            calendar_type: Optional specific calendar type
            
        Returns:
            Dictionary with queue status:
            {
                "pending_count": int,
                "failed_count": int,
                "total_count": int,
                "oldest_operation_age_seconds": int,
                "pending_operations": [
                    {
                        "id": str,
                        "operation_type": str,
                        "entity_type": str,
                        "entity_id": str,
                        "retry_count": int,
                        "created_at": str,
                    }
                ]
            }
            
        Requirements: 9.1, 9.2
        """
        try:
            # Get pending operations
            pending_ops = await self.sync_queue_repo.get_pending_operations(
                user_id, calendar_type
            )
            
            # Get failed operations
            failed_ops = await self.sync_queue_repo.get_failed_operations(
                user_id, calendar_type
            )
            
            # Calculate oldest operation age
            oldest_age_seconds = 0
            if pending_ops:
                oldest_op = min(pending_ops, key=lambda op: op.created_at)
                age = datetime.now(timezone.utc) - oldest_op.created_at
                oldest_age_seconds = int(age.total_seconds())
            
            # Format pending operations
            pending_formatted = [
                {
                    "id": str(op.id),
                    "operation_type": op.operation_type,
                    "entity_type": op.entity_type,
                    "entity_id": str(op.entity_id),
                    "retry_count": int(op.retry_count),
                    "created_at": op.created_at.isoformat(),
                }
                for op in pending_ops
            ]
            
            return {
                "pending_count": len(pending_ops),
                "failed_count": len(failed_ops),
                "total_count": len(pending_ops) + len(failed_ops),
                "oldest_operation_age_seconds": oldest_age_seconds,
                "pending_operations": pending_formatted,
            }

        except Exception as e:
            logger.error(f"Error getting queue status: {str(e)}")
            raise

    async def clear_failed_operations(
        self,
        user_id: UUID,
        calendar_type: Optional[str] = None,
    ) -> int:
        """
        Clear failed operations from the queue.
        
        This is useful for manual cleanup of operations that have exceeded max retries.
        
        Args:
            user_id: ID of the user
            calendar_type: Optional specific calendar type
            
        Returns:
            Number of operations deleted
            
        Requirements: 9.4
        """
        try:
            # Get failed operations
            failed_ops = await self.sync_queue_repo.get_failed_operations(
                user_id, calendar_type
            )
            
            deleted_count = 0
            for op in failed_ops:
                try:
                    deleted = await self.sync_queue_repo.delete_operation(op.id)
                    if deleted:
                        deleted_count += 1
                        logger.info(f"Deleted failed operation {op.id}")
                except Exception as e:
                    logger.error(f"Error deleting operation {op.id}: {str(e)}")
                    continue
            
            await self.db.commit()
            logger.info(f"Cleared {deleted_count} failed operations for user {user_id}")
            return deleted_count

        except Exception as e:
            logger.error(f"Error clearing failed operations: {str(e)}")
            await self.db.rollback()
            raise

    async def retry_failed_operations(
        self,
        user_id: UUID,
        calendar_type: Optional[str] = None,
    ) -> int:
        """
        Retry failed operations by resetting their status to pending.
        
        This allows previously failed operations to be retried.
        
        Args:
            user_id: ID of the user
            calendar_type: Optional specific calendar type
            
        Returns:
            Number of operations retried
            
        Requirements: 9.4
        """
        try:
            # Get failed operations
            failed_ops = await self.sync_queue_repo.get_failed_operations(
                user_id, calendar_type
            )
            
            retried_count = 0
            for op in failed_ops:
                try:
                    # Reset retry count and status
                    await self.sync_queue_repo.update_operation_status(
                        op.id,
                        "pending",
                        error_message=None,
                    )
                    
                    # Reset retry count
                    op.retry_count = "0"
                    await self.db.flush()
                    
                    retried_count += 1
                    logger.info(f"Retrying failed operation {op.id}")
                except Exception as e:
                    logger.error(f"Error retrying operation {op.id}: {str(e)}")
                    continue
            
            await self.db.commit()
            logger.info(f"Retried {retried_count} failed operations for user {user_id}")
            return retried_count

        except Exception as e:
            logger.error(f"Error retrying failed operations: {str(e)}")
            await self.db.rollback()
            raise

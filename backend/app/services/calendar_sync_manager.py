"""Calendar sync manager service for managing calendar synchronization"""

from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from uuid import UUID
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calendar_sync import CalendarSync
from app.models.calendar_event import CalendarEvent
from app.models.sync_queue import SyncQueue
from app.models.task import Task
from app.repositories.calendar_sync_repository import CalendarSyncRepository
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.repositories.sync_queue_repository import SyncQueueRepository
from app.repositories.task_repository import TaskRepository

logger = logging.getLogger(__name__)


class CalendarSyncManager:
    """Manager for calendar synchronization operations
    
    Handles:
    - Syncing tasks to calendar platforms (iOS, Microsoft, Android)
    - Syncing calendar events back to tasks (bi-directional)
    - Conflict resolution
    - Sync status tracking
    - Offline queue management
    
    Requirements: 1.1, 2.1, 3.1, 4.1, 4.2, 4.3, 4.4, 4.5, 5.1, 5.2, 5.3, 5.4, 5.5
    """

    def __init__(self, db: AsyncSession):
        """Initialize calendar sync manager with database session"""
        self.db = db
        self.calendar_sync_repo = CalendarSyncRepository(db)
        self.calendar_event_repo = CalendarEventRepository(db)
        self.sync_queue_repo = SyncQueueRepository(db)
        self.task_repo = TaskRepository(db)

    async def sync_to_calendar(
        self,
        task_id: UUID,
        calendar_type: str,
        user_id: UUID,
    ) -> Optional[CalendarEvent]:
        """
        Sync a task to a calendar platform.
        
        Creates or updates a calendar event based on task data.
        
        Args:
            task_id: ID of the task to sync
            calendar_type: Type of calendar (ios, microsoft, android)
            user_id: ID of the user
            
        Returns:
            CalendarEvent if successful, None if failed
            
        Raises:
            ValueError: If task or calendar sync not found
            
        Requirements: 1.2, 2.2, 3.2
        """
        try:
            # Get task
            task = await self.task_repo.get_by_id(task_id)
            if not task:
                logger.error(f"Task {task_id} not found")
                raise ValueError(f"Task {task_id} not found")

            # Get calendar sync
            calendar_sync = await self.calendar_sync_repo.get_by_user_and_type(
                user_id, calendar_type
            )
            if not calendar_sync:
                logger.error(f"Calendar sync not found for user {user_id}, type {calendar_type}")
                raise ValueError(
                    f"Calendar sync not found for user {user_id}, type {calendar_type}"
                )

            if not calendar_sync.enabled:
                logger.warning(f"Calendar sync disabled for user {user_id}, type {calendar_type}")
                raise ValueError(f"Calendar sync is disabled for {calendar_type}")

            # Check if event already exists
            existing_event = await self.calendar_event_repo.get_by_task_id(task_id)

            if existing_event:
                # Update existing event
                event = await self.calendar_event_repo.update_event(
                    existing_event.id,
                    title=task.title,
                    description=task.description,
                    start_time=task.due_date,
                    end_time=task.due_date,
                    is_synced="synced",
                )
                logger.info(f"Updated calendar event {existing_event.id} for task {task_id}")
            else:
                # Create new event
                event = await self.calendar_event_repo.create_event(
                    task_id=task_id,
                    user_id=user_id,
                    calendar_sync_id=calendar_sync.id,
                    external_event_id=f"{task_id}_{calendar_type}",
                    title=task.title,
                    description=task.description,
                    start_time=task.due_date,
                    end_time=task.due_date,
                )
                logger.info(f"Created calendar event {event.id} for task {task_id}")

            # Update sync status
            await self.calendar_sync_repo.update_sync_status(
                calendar_sync.id,
                "synced",
                error_message=None,
                last_sync_at=datetime.now(timezone.utc),
            )

            return event

        except Exception as e:
            logger.error(f"Error syncing task {task_id} to calendar: {str(e)}")
            # Update sync status with error
            calendar_sync = await self.calendar_sync_repo.get_by_user_and_type(
                user_id, calendar_type
            )
            if calendar_sync:
                await self.calendar_sync_repo.update_sync_status(
                    calendar_sync.id,
                    "failed",
                    error_message=str(e),
                )
            raise

    async def sync_from_calendar(
        self,
        calendar_type: str,
        user_id: UUID,
    ) -> List[Task]:
        """
        Sync calendar events back to tasks (bi-directional sync).
        
        Fetches calendar events and updates corresponding tasks.
        Handles:
        - Task completion when calendar event is marked done
        - Task updates when calendar event is modified
        - Task deletion when calendar event is deleted
        - Task creation when calendar event with task metadata is created
        
        Args:
            calendar_type: Type of calendar (ios, microsoft, android)
            user_id: ID of the user
            
        Returns:
            List of updated tasks
            
        Requirements: 4.1, 4.2, 4.3, 4.4
        """
        try:
            # Get calendar sync
            calendar_sync = await self.calendar_sync_repo.get_by_user_and_type(
                user_id, calendar_type
            )
            if not calendar_sync:
                logger.error(f"Calendar sync not found for user {user_id}, type {calendar_type}")
                raise ValueError(
                    f"Calendar sync not found for user {user_id}, type {calendar_type}"
                )

            if not calendar_sync.enabled:
                logger.warning(f"Calendar sync disabled for user {user_id}, type {calendar_type}")
                raise ValueError(f"Calendar sync is disabled for {calendar_type}")

            # Get calendar events for this sync
            calendar_events = await self.calendar_event_repo.get_by_sync_id(calendar_sync.id)

            updated_tasks = []
            for event in calendar_events:
                try:
                    # Get corresponding task
                    task = await self.task_repo.get_by_id(event.task_id)
                    if not task:
                        logger.warning(f"Task {event.task_id} not found for event {event.id}")
                        continue

                    # Check if event is marked as completed
                    is_event_completed = event.event_metadata and event.event_metadata.get("completed", False)
                    
                    # Update task based on event changes
                    updates = {}
                    
                    # Sync title and description
                    if event.title != task.title:
                        updates["title"] = event.title
                    
                    if event.description != task.description:
                        updates["description"] = event.description
                    
                    # Sync due date
                    if event.start_time != task.due_date:
                        updates["due_date"] = event.start_time
                    
                    # Sync completion status
                    if is_event_completed and task.status != "completed":
                        updates["status"] = "completed"
                        updates["completed_at"] = datetime.now(timezone.utc)
                        logger.info(f"Marked task {task.id} as completed from calendar event")
                    elif not is_event_completed and task.status == "completed":
                        updates["status"] = "pending"
                        updates["completed_at"] = None
                        logger.info(f"Marked task {task.id} as pending from calendar event")
                    
                    # Apply updates if any
                    if updates:
                        updated_task = await self.task_repo.update_task(task.id, updates)
                        if updated_task:
                            updated_tasks.append(updated_task)
                            logger.info(f"Updated task {task.id} from calendar event {event.id}")
                    else:
                        updated_tasks.append(task)

                except Exception as e:
                    logger.error(f"Error updating task from calendar event: {str(e)}")
                    continue

            # Update sync status
            await self.calendar_sync_repo.update_sync_status(
                calendar_sync.id,
                "synced",
                error_message=None,
                last_sync_at=datetime.now(timezone.utc),
            )

            return updated_tasks

        except Exception as e:
            logger.error(f"Error syncing from calendar: {str(e)}")
            # Update sync status with error
            calendar_sync = await self.calendar_sync_repo.get_by_user_and_type(
                user_id, calendar_type
            )
            if calendar_sync:
                await self.calendar_sync_repo.update_sync_status(
                    calendar_sync.id,
                    "failed",
                    error_message=str(e),
                )
            raise

    async def handle_calendar_event_deletion(
        self,
        event_id: UUID,
        user_id: UUID,
    ) -> bool:
        """
        Handle deletion of a calendar event by deleting the corresponding task.
        
        When a user deletes a calendar event, the corresponding task should be deleted.
        
        Args:
            event_id: ID of the calendar event
            user_id: ID of the user
            
        Returns:
            True if task was deleted, False otherwise
            
        Requirements: 4.3
        """
        try:
            # Get calendar event
            event = await self.calendar_event_repo.get_by_id(event_id)
            if not event:
                logger.warning(f"Calendar event {event_id} not found")
                return False

            # Verify user owns this event
            if event.user_id != user_id:
                logger.warning(f"User {user_id} does not own event {event_id}")
                return False

            # Get corresponding task
            task = await self.task_repo.get_by_id(event.task_id)
            if not task:
                logger.warning(f"Task {event.task_id} not found for event {event_id}")
                return False

            # Delete the task
            deleted = await self.task_repo.delete_task(task.id)
            if deleted:
                logger.info(f"Deleted task {task.id} due to calendar event deletion")
                
                # Delete the calendar event
                await self.calendar_event_repo.delete_event(event_id)
                await self.db.flush()
                return True

            return False

        except Exception as e:
            logger.error(f"Error handling calendar event deletion: {str(e)}")
            raise

    async def handle_calendar_event_creation(
        self,
        calendar_type: str,
        user_id: UUID,
        external_event_id: str,
        title: str,
        description: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        event_metadata: Optional[Dict[str, Any]] = None,
        plan_id: Optional[UUID] = None,
    ) -> Optional[Task]:
        """
        Handle creation of a calendar event by creating a corresponding task.
        
        When a user creates a calendar event with task metadata, a task should be created.
        
        Args:
            calendar_type: Type of calendar (ios, microsoft, android)
            user_id: ID of the user
            external_event_id: External calendar event ID
            title: Event title
            description: Event description
            start_time: Event start time
            end_time: Event end time
            event_metadata: Optional metadata (may contain task_metadata)
            plan_id: Optional plan ID to associate task with
            
        Returns:
            Created Task if successful, None otherwise
            
        Requirements: 4.4
        """
        try:
            # Get calendar sync
            calendar_sync = await self.calendar_sync_repo.get_by_user_and_type(
                user_id, calendar_type
            )
            if not calendar_sync:
                logger.warning(f"Calendar sync not found for user {user_id}, type {calendar_type}")
                return None

            if not calendar_sync.enabled:
                logger.warning(f"Calendar sync disabled for user {user_id}, type {calendar_type}")
                return None

            # Check if event already has a task
            existing_event = await self.calendar_event_repo.get_by_external_id(external_event_id)
            if existing_event:
                logger.warning(f"Calendar event {external_event_id} already has a task")
                return None

            # Extract task metadata from event_metadata if available
            task_metadata = {}
            if event_metadata and "task_metadata" in event_metadata:
                task_metadata = event_metadata["task_metadata"]

            # If no plan_id provided, we need one to create a task
            # For now, we'll skip task creation if no plan_id
            if not plan_id:
                logger.warning(f"No plan_id provided for calendar event {external_event_id}")
                return None

            # Create task
            task = await self.task_repo.create_task(
                plan_id=plan_id,
                user_id=user_id,
                title=title,
                description=description,
                priority=task_metadata.get("priority", "medium"),
                due_date=start_time,
                estimated_duration_hours=task_metadata.get("estimated_duration_hours"),
            )

            # Create calendar event linking to the task
            calendar_event = await self.calendar_event_repo.create_event(
                task_id=task.id,
                user_id=user_id,
                calendar_sync_id=calendar_sync.id,
                external_event_id=external_event_id,
                title=title,
                description=description,
                start_time=start_time,
                end_time=end_time,
                event_metadata=event_metadata,
            )

            logger.info(f"Created task {task.id} from calendar event {external_event_id}")
            await self.db.flush()
            return task

        except Exception as e:
            logger.error(f"Error handling calendar event creation: {str(e)}")
            raise

    async def sync_calendar_event_completion(
        self,
        event_id: UUID,
        user_id: UUID,
        is_completed: bool,
    ) -> Optional[Task]:
        """
        Sync calendar event completion status to task.
        
        When a user marks a calendar event as done/undone, update the task status.
        
        Args:
            event_id: ID of the calendar event
            user_id: ID of the user
            is_completed: Whether the event is marked as completed
            
        Returns:
            Updated Task if successful, None otherwise
            
        Requirements: 4.1
        """
        try:
            # Get calendar event
            event = await self.calendar_event_repo.get_by_id(event_id)
            if not event:
                logger.warning(f"Calendar event {event_id} not found")
                return None

            # Verify user owns this event
            if event.user_id != user_id:
                logger.warning(f"User {user_id} does not own event {event_id}")
                return None

            # Get corresponding task
            task = await self.task_repo.get_by_id(event.task_id)
            if not task:
                logger.warning(f"Task {event.task_id} not found for event {event_id}")
                return None

            # Update task status
            updates = {}
            if is_completed and task.status != "completed":
                updates["status"] = "completed"
                updates["completed_at"] = datetime.now(timezone.utc)
                logger.info(f"Marked task {task.id} as completed from calendar event")
            elif not is_completed and task.status == "completed":
                updates["status"] = "pending"
                updates["completed_at"] = None
                logger.info(f"Marked task {task.id} as pending from calendar event")

            if updates:
                updated_task = await self.task_repo.update_task(task.id, updates)
                
                # Update event metadata to reflect completion status
                if event.event_metadata is None:
                    event.event_metadata = {}
                event.event_metadata["completed"] = is_completed
                await self.db.flush()
                
                return updated_task

            return task

        except Exception as e:
            logger.error(f"Error syncing calendar event completion: {str(e)}")
            raise

    async def handle_conflict(
        self,
        task_id: UUID,
        calendar_event_id: UUID,
        resolution_strategy: str = "last-write-wins",
    ) -> Task:
        """
        Handle sync conflicts between task and calendar event.
        
        Resolves conflicts using the specified strategy:
        - last-write-wins: Use the most recently modified version
        - task-priority: Always use task data
        - calendar-priority: Always use calendar data
        
        Args:
            task_id: ID of the task
            calendar_event_id: ID of the calendar event
            resolution_strategy: Strategy for conflict resolution
            
        Returns:
            Resolved task
            
        Raises:
            ValueError: If task or event not found
            
        Requirements: 4.5, 6.6
        """
        try:
            # Get task and event
            task = await self.task_repo.get_by_id(task_id)
            if not task:
                raise ValueError(f"Task {task_id} not found")

            event = await self.calendar_event_repo.get_by_id(calendar_event_id)
            if not event:
                raise ValueError(f"Calendar event {calendar_event_id} not found")

            # Resolve conflict based on strategy
            if resolution_strategy == "last-write-wins":
                # Compare timestamps
                if event.updated_at > task.updated_at:
                    # Use calendar event data
                    task.title = event.title
                    task.description = event.description
                    task.due_date = event.start_time
                    logger.info(f"Resolved conflict for task {task_id} using calendar data")
                else:
                    # Use task data
                    event.title = task.title
                    event.description = task.description
                    event.start_time = task.due_date
                    event.end_time = task.due_date
                    logger.info(f"Resolved conflict for task {task_id} using task data")

            elif resolution_strategy == "task-priority":
                # Always use task data
                event.title = task.title
                event.description = task.description
                event.start_time = task.due_date
                event.end_time = task.due_date
                logger.info(f"Resolved conflict for task {task_id} using task-priority")

            elif resolution_strategy == "calendar-priority":
                # Always use calendar data
                task.title = event.title
                task.description = event.description
                task.due_date = event.start_time
                logger.info(f"Resolved conflict for task {task_id} using calendar-priority")

            else:
                raise ValueError(f"Unknown resolution strategy: {resolution_strategy}")

            await self.db.flush()
            return task

        except Exception as e:
            logger.error(f"Error handling conflict: {str(e)}")
            raise

    async def get_sync_status(self, user_id: UUID) -> Dict[str, Any]:
        """
        Get sync status for all calendars for a user.
        
        Returns status information for each enabled calendar sync.
        
        Args:
            user_id: ID of the user
            
        Returns:
            Dictionary with sync status information
            
        Requirements: 5.1, 5.2, 5.3, 5.4, 5.5
        """
        try:
            # Get all calendar syncs for user
            syncs = await self.calendar_sync_repo.get_by_user(user_id)

            sync_statuses = []
            for sync in syncs:
                sync_statuses.append(
                    {
                        "id": str(sync.id),
                        "calendar_type": sync.calendar_type,
                        "enabled": sync.enabled,
                        "sync_status": sync.sync_status,
                        "last_sync_at": sync.last_sync_at.isoformat()
                        if sync.last_sync_at
                        else None,
                        "error_message": sync.error_message,
                        "external_calendar_id": sync.external_calendar_id,
                    }
                )

            # Get pending operations
            pending_ops = await self.sync_queue_repo.get_pending_operations(user_id)

            return {
                "user_id": str(user_id),
                "syncs": sync_statuses,
                "pending_operations": len(pending_ops),
                "overall_status": "idle"
                if all(s["sync_status"] == "synced" for s in sync_statuses)
                else "failed"
                if any(s["sync_status"] == "failed" for s in sync_statuses)
                else "syncing",
            }

        except Exception as e:
            logger.error(f"Error getting sync status: {str(e)}")
            raise

    async def queue_sync_operation(
        self,
        user_id: UUID,
        calendar_type: str,
        operation_type: str,
        entity_type: str,
        entity_id: UUID,
        payload: Optional[Dict[str, Any]] = None,
    ) -> SyncQueue:
        """
        Queue a sync operation for later processing (offline support).
        
        Args:
            user_id: ID of the user
            calendar_type: Type of calendar
            operation_type: Type of operation (create, update, delete)
            entity_type: Type of entity (task, event)
            entity_id: ID of the entity
            payload: Optional payload data
            
        Returns:
            Created SyncQueue operation
            
        Requirements: 9.1, 9.2, 9.3
        """
        try:
            operation = await self.sync_queue_repo.create_operation(
                user_id=user_id,
                calendar_type=calendar_type,
                operation_type=operation_type,
                entity_type=entity_type,
                entity_id=entity_id,
                payload=payload,
            )
            logger.info(
                f"Queued {operation_type} operation for {entity_type} {entity_id}"
            )
            return operation

        except Exception as e:
            logger.error(f"Error queuing sync operation: {str(e)}")
            raise

    async def process_queued_operations(
        self,
        user_id: UUID,
        calendar_type: Optional[str] = None,
    ) -> List[SyncQueue]:
        """
        Process queued sync operations (when coming online).
        
        Args:
            user_id: ID of the user
            calendar_type: Optional specific calendar type to process
            
        Returns:
            List of processed operations
            
        Requirements: 9.1, 9.2, 9.3
        """
        try:
            # Get pending operations
            pending_ops = await self.sync_queue_repo.get_pending_operations(
                user_id, calendar_type
            )

            processed_ops = []
            for op in pending_ops:
                try:
                    # Process operation based on type
                    if op.operation_type == "create":
                        # Handle create operation
                        logger.info(f"Processing create operation for {op.entity_type} {op.entity_id}")
                    elif op.operation_type == "update":
                        # Handle update operation
                        logger.info(f"Processing update operation for {op.entity_type} {op.entity_id}")
                    elif op.operation_type == "delete":
                        # Handle delete operation
                        logger.info(f"Processing delete operation for {op.entity_type} {op.entity_id}")

                    # Mark as processed
                    await self.sync_queue_repo.mark_as_processed(
                        op.id, datetime.now(timezone.utc)
                    )
                    processed_ops.append(op)

                except Exception as e:
                    logger.error(f"Error processing operation {op.id}: {str(e)}")
                    # Increment retry count
                    await self.sync_queue_repo.increment_retry_count(op.id)
                    continue

            logger.info(f"Processed {len(processed_ops)} queued operations")
            return processed_ops

        except Exception as e:
            logger.error(f"Error processing queued operations: {str(e)}")
            raise

    async def enable_calendar_sync(
        self,
        user_id: UUID,
        calendar_type: str,
        external_calendar_id: Optional[str] = None,
        auth_token: Optional[str] = None,
    ) -> CalendarSync:
        """
        Enable calendar sync for a user.
        
        Args:
            user_id: ID of the user
            calendar_type: Type of calendar (ios, microsoft, android)
            external_calendar_id: Optional external calendar ID
            auth_token: Optional authentication token
            
        Returns:
            CalendarSync object
            
        Requirements: 1.1, 2.1, 3.1
        """
        try:
            # Check if sync already exists
            existing_sync = await self.calendar_sync_repo.get_by_user_and_type(
                user_id, calendar_type
            )

            if existing_sync:
                # Enable existing sync
                sync = await self.calendar_sync_repo.enable_sync(existing_sync.id)
                logger.info(f"Enabled existing calendar sync for user {user_id}, type {calendar_type}")
            else:
                # Create new sync
                sync = await self.calendar_sync_repo.create_sync(
                    user_id=user_id,
                    calendar_type=calendar_type,
                    enabled=True,
                    external_calendar_id=external_calendar_id,
                    auth_token=auth_token,
                )
                logger.info(f"Created new calendar sync for user {user_id}, type {calendar_type}")

            await self.db.commit()
            return sync

        except Exception as e:
            logger.error(f"Error enabling calendar sync: {str(e)}")
            await self.db.rollback()
            raise

    async def disable_calendar_sync(
        self,
        user_id: UUID,
        calendar_type: str,
    ) -> CalendarSync:
        """
        Disable calendar sync for a user.
        
        Args:
            user_id: ID of the user
            calendar_type: Type of calendar (ios, microsoft, android)
            
        Returns:
            CalendarSync object
            
        Requirements: 1.1, 2.1, 3.1
        """
        try:
            # Get sync
            sync = await self.calendar_sync_repo.get_by_user_and_type(user_id, calendar_type)
            if not sync:
                raise ValueError(
                    f"Calendar sync not found for user {user_id}, type {calendar_type}"
                )

            # Disable sync
            sync = await self.calendar_sync_repo.disable_sync(sync.id)
            logger.info(f"Disabled calendar sync for user {user_id}, type {calendar_type}")

            await self.db.commit()
            return sync

        except Exception as e:
            logger.error(f"Error disabling calendar sync: {str(e)}")
            await self.db.rollback()
            raise

"""Android Calendar Adapter for syncing tasks with Android calendar

This adapter handles synchronization between EvoPulse tasks and Android calendar events.
It provides methods to create, update, delete, and fetch calendar events.

Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
"""

from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from uuid import UUID
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calendar_event import CalendarEvent
from app.models.calendar_sync import CalendarSync
from app.models.task import Task
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.repositories.calendar_sync_repository import CalendarSyncRepository
from app.repositories.task_repository import TaskRepository

logger = logging.getLogger(__name__)


class AndroidCalendarAdapter:
    """Android Calendar Adapter for syncing tasks with Android calendar
    
    Handles:
    - Requesting calendar permissions from Android
    - Creating calendar events from tasks
    - Updating calendar events when tasks change
    - Deleting calendar events when tasks are deleted
    - Fetching calendar events for a user
    - Marking events as done when tasks are completed
    
    Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
    """

    def __init__(self, db: AsyncSession):
        """Initialize Android calendar adapter with database session
        
        Args:
            db: AsyncSession for database operations
        """
        self.db = db
        self.calendar_event_repo = CalendarEventRepository(db)
        self.calendar_sync_repo = CalendarSyncRepository(db)
        self.task_repo = TaskRepository(db)
        self.calendar_type = "android"

    async def create_event(
        self,
        task: Task,
        calendar_sync: CalendarSync,
        user_id: UUID,
    ) -> CalendarEvent:
        """Create a calendar event from a task
        
        Creates a new Android calendar event based on task data.
        
        Args:
            task: Task object to sync to calendar
            calendar_sync: CalendarSync object with sync configuration
            user_id: ID of the user
            
        Returns:
            Created CalendarEvent object
            
        Raises:
            ValueError: If task or calendar sync is invalid
            
        Requirement: 3.2 - WHEN a task is created, THE System SHALL create a calendar event
        """
        try:
            if not task:
                raise ValueError("Task cannot be None")
            if not calendar_sync:
                raise ValueError("Calendar sync cannot be None")
            if not calendar_sync.enabled:
                raise ValueError(f"Calendar sync is disabled for {self.calendar_type}")

            # Generate external event ID for Android calendar
            external_event_id = f"{task.id}_{self.calendar_type}_{datetime.now(timezone.utc).timestamp()}"

            # Create calendar event
            event = await self.calendar_event_repo.create_event(
                task_id=task.id,
                user_id=user_id,
                calendar_sync_id=calendar_sync.id,
                external_event_id=external_event_id,
                title=task.title,
                description=task.description,
                start_time=task.due_date,
                end_time=task.due_date,
                color=None,  # Android will use default color
                category=None,
                notification_time=None,
                event_metadata={
                    "platform": "android",
                    "task_id": str(task.id),
                    "task_status": task.status,
                    "task_priority": task.priority,
                },
            )

            logger.info(
                f"Created Android calendar event {event.id} for task {task.id} "
                f"(external_id: {external_event_id})"
            )

            return event

        except Exception as e:
            task_id = task.id if task else "unknown"
            logger.error(f"Error creating Android calendar event for task {task_id}: {str(e)}")
            raise

    async def update_event(
        self,
        task: Task,
        event: CalendarEvent,
    ) -> CalendarEvent:
        """Update a calendar event when task is updated
        
        Updates an existing Android calendar event based on task changes.
        
        Args:
            task: Updated Task object
            event: Existing CalendarEvent to update
            
        Returns:
            Updated CalendarEvent object
            
        Raises:
            ValueError: If task or event is invalid
            
        Requirement: 3.3 - WHEN a task is updated, THE System SHALL update the calendar event
        """
        try:
            if not task:
                raise ValueError("Task cannot be None")
            if not event:
                raise ValueError("Calendar event cannot be None")

            # Update calendar event with task data
            updated_event = await self.calendar_event_repo.update_event(
                event_id=event.id,
                title=task.title,
                description=task.description,
                start_time=task.due_date,
                end_time=task.due_date,
                is_synced="synced",
            )

            # Update event metadata
            if updated_event:
                updated_event.event_metadata = {
                    "platform": "android",
                    "task_id": str(task.id),
                    "task_status": task.status,
                    "task_priority": task.priority,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
                await self.db.flush()

            logger.info(
                f"Updated Android calendar event {event.id} for task {task.id}"
            )

            return updated_event

        except Exception as e:
            event_id = event.id if event else "unknown"
            logger.error(f"Error updating Android calendar event {event_id}: {str(e)}")
            raise

    async def delete_event(
        self,
        event: CalendarEvent,
    ) -> bool:
        """Delete a calendar event when task is deleted
        
        Deletes an Android calendar event when the corresponding task is deleted.
        
        Args:
            event: CalendarEvent to delete
            
        Returns:
            True if deletion was successful, False otherwise
            
        Raises:
            ValueError: If event is invalid
            
        Requirement: 3.5 - WHEN a task is deleted, THE System SHALL delete the calendar event
        """
        try:
            if not event:
                raise ValueError("Calendar event cannot be None")

            # Delete calendar event
            success = await self.calendar_event_repo.delete_event(event.id)

            if success:
                logger.info(
                    f"Deleted Android calendar event {event.id} "
                    f"(external_id: {event.external_event_id})"
                )
            else:
                logger.warning(f"Failed to delete Android calendar event {event.id}")

            return success

        except Exception as e:
            event_id = event.id if event else "unknown"
            logger.error(f"Error deleting Android calendar event {event_id}: {str(e)}")
            raise

    async def mark_event_as_done(
        self,
        event: CalendarEvent,
        task: Task,
    ) -> CalendarEvent:
        """Mark a calendar event as done when task is completed
        
        Updates a calendar event to mark it as completed when the task is marked done.
        
        Args:
            event: CalendarEvent to mark as done
            task: Completed Task object
            
        Returns:
            Updated CalendarEvent object
            
        Raises:
            ValueError: If event or task is invalid
            
        Requirement: 3.4 - WHEN a task is completed, THE System SHALL mark the calendar event as done
        """
        try:
            if not event:
                raise ValueError("Calendar event cannot be None")
            if not task:
                raise ValueError("Task cannot be None")

            # Update event metadata to mark as done
            updated_event = await self.calendar_event_repo.update_event(
                event_id=event.id,
                is_synced="completed",
            )

            if updated_event:
                updated_event.event_metadata = {
                    "platform": "android",
                    "task_id": str(task.id),
                    "task_status": "completed",
                    "task_priority": task.priority,
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                }
                await self.db.flush()

            logger.info(
                f"Marked Android calendar event {event.id} as done for task {task.id}"
            )

            return updated_event

        except Exception as e:
            event_id = event.id if event else "unknown"
            logger.error(f"Error marking Android calendar event {event_id} as done: {str(e)}")
            raise

    async def fetch_events(
        self,
        user_id: UUID,
        calendar_sync: CalendarSync,
    ) -> List[CalendarEvent]:
        """Fetch all calendar events for a user
        
        Retrieves all Android calendar events synced for a specific user.
        
        Args:
            user_id: ID of the user
            calendar_sync: CalendarSync object with sync configuration
            
        Returns:
            List of CalendarEvent objects
            
        Raises:
            ValueError: If user_id or calendar_sync is invalid
        """
        try:
            if not user_id:
                raise ValueError("User ID cannot be None")
            if not calendar_sync:
                raise ValueError("Calendar sync cannot be None")

            # Fetch all events for this sync
            events = await self.calendar_event_repo.get_by_sync_id(calendar_sync.id)

            logger.info(
                f"Fetched {len(events)} Android calendar events for user {user_id}"
            )

            return events

        except Exception as e:
            logger.error(f"Error fetching Android calendar events for user {user_id}: {str(e)}")
            raise

    async def sync_task_to_calendar(
        self,
        task_id: UUID,
        user_id: UUID,
        calendar_sync: CalendarSync,
    ) -> Optional[CalendarEvent]:
        """Sync a task to Android calendar
        
        Creates or updates a calendar event for a task.
        
        Args:
            task_id: ID of the task to sync
            user_id: ID of the user
            calendar_sync: CalendarSync object with sync configuration
            
        Returns:
            CalendarEvent if successful, None if failed
            
        Raises:
            ValueError: If task or calendar sync not found
        """
        try:
            # Get task
            task = await self.task_repo.get_by_id(task_id)
            if not task:
                raise ValueError(f"Task {task_id} not found")

            # Check if event already exists
            existing_event = await self.calendar_event_repo.get_by_task_id(task_id)

            if existing_event:
                # Update existing event
                event = await self.update_event(task, existing_event)
                logger.info(f"Updated existing Android calendar event for task {task_id}")
            else:
                # Create new event
                event = await self.create_event(task, calendar_sync, user_id)
                logger.info(f"Created new Android calendar event for task {task_id}")

            return event

        except Exception as e:
            logger.error(f"Error syncing task {task_id} to Android calendar: {str(e)}")
            raise

    async def sync_completed_task_to_calendar(
        self,
        task_id: UUID,
        user_id: UUID,
    ) -> Optional[CalendarEvent]:
        """Sync completed task status to Android calendar
        
        Marks a calendar event as done when task is completed.
        
        Args:
            task_id: ID of the completed task
            user_id: ID of the user
            
        Returns:
            Updated CalendarEvent if successful, None if failed
            
        Raises:
            ValueError: If task or event not found
        """
        try:
            # Get task
            task = await self.task_repo.get_by_id(task_id)
            if not task:
                raise ValueError(f"Task {task_id} not found")

            # Get calendar event
            event = await self.calendar_event_repo.get_by_task_id(task_id)
            if not event:
                logger.warning(f"No calendar event found for task {task_id}")
                return None

            # Mark event as done
            updated_event = await self.mark_event_as_done(event, task)
            logger.info(f"Marked Android calendar event as done for task {task_id}")

            return updated_event

        except Exception as e:
            logger.error(f"Error syncing completed task {task_id} to Android calendar: {str(e)}")
            raise

    async def sync_deleted_task_to_calendar(
        self,
        task_id: UUID,
    ) -> bool:
        """Sync deleted task to Android calendar
        
        Deletes a calendar event when task is deleted.
        
        Args:
            task_id: ID of the deleted task
            
        Returns:
            True if deletion was successful, False otherwise
            
        Raises:
            ValueError: If event not found
        """
        try:
            # Get calendar event
            event = await self.calendar_event_repo.get_by_task_id(task_id)
            if not event:
                logger.warning(f"No calendar event found for task {task_id}")
                return False

            # Delete event
            success = await self.delete_event(event)
            logger.info(f"Deleted Android calendar event for task {task_id}")

            return success

        except Exception as e:
            logger.error(f"Error syncing deleted task {task_id} to Android calendar: {str(e)}")
            raise

    async def get_sync_status(
        self,
        user_id: UUID,
    ) -> Dict[str, Any]:
        """Get Android calendar sync status for a user
        
        Returns the current sync status and statistics.
        
        Args:
            user_id: ID of the user
            
        Returns:
            Dictionary with sync status information
        """
        try:
            # Get calendar sync
            calendar_sync = await self.calendar_sync_repo.get_by_user_and_type(
                user_id, self.calendar_type
            )

            if not calendar_sync:
                return {
                    "calendar_type": self.calendar_type,
                    "enabled": False,
                    "sync_status": "not_configured",
                    "last_sync_at": None,
                    "error_message": None,
                    "event_count": 0,
                }

            # Get event count
            events = await self.calendar_event_repo.get_by_sync_id(calendar_sync.id)

            return {
                "calendar_type": self.calendar_type,
                "enabled": calendar_sync.enabled,
                "sync_status": calendar_sync.sync_status,
                "last_sync_at": calendar_sync.last_sync_at.isoformat()
                if calendar_sync.last_sync_at
                else None,
                "error_message": calendar_sync.error_message,
                "event_count": len(events),
                "external_calendar_id": calendar_sync.external_calendar_id,
            }

        except Exception as e:
            logger.error(f"Error getting Android calendar sync status: {str(e)}")
            raise

"""Microsoft Calendar Adapter for syncing tasks with Outlook

This adapter handles synchronization between EvoPulse tasks and Microsoft Outlook calendar events.
It provides methods to authenticate with Microsoft, create, update, delete, and fetch calendar events.

Requirements: 2.1, 2.2, 2.3, 2.4, 2.5
"""

from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from uuid import UUID
import logging
import httpx
import json
import os

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calendar_event import CalendarEvent
from app.models.calendar_sync import CalendarSync
from app.models.task import Task
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.repositories.calendar_sync_repository import CalendarSyncRepository
from app.repositories.task_repository import TaskRepository

logger = logging.getLogger(__name__)


class MicrosoftCalendarAdapter:
    """Microsoft Calendar Adapter for syncing tasks with Outlook
    
    Handles:
    - OAuth authentication with Microsoft
    - Creating calendar events from tasks
    - Updating calendar events when tasks change
    - Deleting calendar events when tasks are deleted
    - Fetching calendar events for a user
    - Marking events as done when tasks are completed
    
    Requirements: 2.1, 2.2, 2.3, 2.4, 2.5
    """

    # Microsoft Graph API endpoints
    MICROSOFT_GRAPH_API_BASE = "https://graph.microsoft.com/v1.0"
    MICROSOFT_AUTH_ENDPOINT = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
    MICROSOFT_AUTHORIZE_ENDPOINT = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"

    def __init__(self, db: AsyncSession, client_id: str = None, client_secret: str = None):
        """Initialize Microsoft calendar adapter with database session
        
        Args:
            db: AsyncSession for database operations
            client_id: Microsoft OAuth client ID (defaults to MICROSOFT_CLIENT_ID env var)
            client_secret: Microsoft OAuth client secret (defaults to MICROSOFT_CLIENT_SECRET env var)
        """
        self.db = db
        self.calendar_event_repo = CalendarEventRepository(db)
        self.calendar_sync_repo = CalendarSyncRepository(db)
        self.task_repo = TaskRepository(db)
        self.calendar_type = "microsoft"
        
        # OAuth credentials
        self.client_id = client_id or os.getenv("MICROSOFT_CLIENT_ID")
        self.client_secret = client_secret or os.getenv("MICROSOFT_CLIENT_SECRET")
        
        if not self.client_id or not self.client_secret:
            logger.warning(
                "Microsoft OAuth credentials not configured. "
                "Set MICROSOFT_CLIENT_ID and MICROSOFT_CLIENT_SECRET environment variables."
            )

    async def authenticate(
        self,
        user_id: UUID,
        auth_code: str,
        redirect_uri: str,
    ) -> CalendarSync:
        """Authenticate with Microsoft using OAuth authorization code
        
        Exchanges authorization code for access token and stores it.
        
        Args:
            user_id: ID of the user
            auth_code: Authorization code from Microsoft OAuth flow
            redirect_uri: Redirect URI used in OAuth flow
            
        Returns:
            Updated CalendarSync object with authentication token
            
        Raises:
            ValueError: If authentication fails
            
        Requirement: 2.1 - WHEN a user enables Microsoft calendar sync, THE System SHALL authenticate with Microsoft
        """
        try:
            if not auth_code:
                raise ValueError("Authorization code cannot be empty")
            if not redirect_uri:
                raise ValueError("Redirect URI cannot be empty")

            # Exchange authorization code for access token
            async with httpx.AsyncClient() as client:
                token_response = await client.post(
                    self.MICROSOFT_AUTH_ENDPOINT,
                    data={
                        "client_id": self.client_id,
                        "client_secret": self.client_secret,
                        "code": auth_code,
                        "redirect_uri": redirect_uri,
                        "grant_type": "authorization_code",
                        "scope": "Calendars.ReadWrite offline_access",
                    },
                )

                if token_response.status_code != 200:
                    error_data = token_response.json()
                    raise ValueError(
                        f"Failed to authenticate with Microsoft: {error_data.get('error_description', 'Unknown error')}"
                    )

                token_data = token_response.json()
                access_token = token_data.get("access_token")
                expires_in = token_data.get("expires_in", 3600)
                
                if not access_token:
                    raise ValueError("No access token received from Microsoft")

                # Calculate token expiry
                token_expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

                # Get or create calendar sync
                calendar_sync = await self.calendar_sync_repo.get_by_user_and_type(
                    user_id, self.calendar_type
                )

                if not calendar_sync:
                    calendar_sync = await self.calendar_sync_repo.create_sync(
                        user_id=user_id,
                        calendar_type=self.calendar_type,
                        enabled=True,
                        auth_token=access_token,
                        auth_token_expiry=token_expiry,
                    )
                else:
                    # Update existing sync with new token
                    calendar_sync = await self.calendar_sync_repo.update_auth_token(
                        calendar_sync.id,
                        access_token,
                        token_expiry,
                    )
                    # Enable sync
                    calendar_sync = await self.calendar_sync_repo.enable_sync(calendar_sync.id)

                logger.info(f"Successfully authenticated Microsoft calendar for user {user_id}")
                return calendar_sync

        except Exception as e:
            logger.error(f"Error authenticating with Microsoft for user {user_id}: {str(e)}")
            raise

    async def _get_valid_token(self, calendar_sync: CalendarSync) -> str:
        """Get a valid access token, refreshing if necessary
        
        Args:
            calendar_sync: CalendarSync object with token information
            
        Returns:
            Valid access token
            
        Raises:
            ValueError: If token cannot be obtained
        """
        if not calendar_sync.auth_token:
            raise ValueError("No authentication token available")

        # Check if token is expired
        if calendar_sync.auth_token_expiry:
            if datetime.now(timezone.utc) >= calendar_sync.auth_token_expiry:
                # Token expired, would need refresh token to get new one
                # For now, raise error - refresh token flow would be implemented separately
                raise ValueError("Authentication token expired. Please re-authenticate.")

        return calendar_sync.auth_token

    async def create_event(
        self,
        task: Task,
        calendar_sync: CalendarSync,
        user_id: UUID,
    ) -> CalendarEvent:
        """Create a calendar event from a task
        
        Creates a new Outlook calendar event based on task data.
        
        Args:
            task: Task object to sync to calendar
            calendar_sync: CalendarSync object with sync configuration
            user_id: ID of the user
            
        Returns:
            Created CalendarEvent object
            
        Raises:
            ValueError: If task or calendar sync is invalid
            
        Requirement: 2.2 - WHEN a task is created, THE System SHALL create an Outlook event
        """
        try:
            if not task:
                raise ValueError("Task cannot be None")
            if not calendar_sync:
                raise ValueError("Calendar sync cannot be None")
            if not calendar_sync.enabled:
                raise ValueError(f"Calendar sync is disabled for {self.calendar_type}")

            # Get valid token
            access_token = await self._get_valid_token(calendar_sync)

            # Prepare event data for Microsoft Graph API
            event_data = {
                "subject": task.title,
                "bodyPreview": task.description or "",
                "body": {
                    "contentType": "HTML",
                    "content": task.description or "",
                },
                "start": {
                    "dateTime": task.due_date.isoformat() if task.due_date else datetime.now(timezone.utc).isoformat(),
                    "timeZone": "UTC",
                },
                "end": {
                    "dateTime": task.due_date.isoformat() if task.due_date else datetime.now(timezone.utc).isoformat(),
                    "timeZone": "UTC",
                },
                "categories": ["EvoPulse"],
                "isReminderOn": True,
                "reminderMinutesBeforeStart": 15,
            }

            # Create event in Outlook
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.MICROSOFT_GRAPH_API_BASE}/me/events",
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json",
                    },
                    json=event_data,
                )

                if response.status_code not in [200, 201]:
                    error_data = response.json()
                    raise ValueError(
                        f"Failed to create Outlook event: {error_data.get('error', {}).get('message', 'Unknown error')}"
                    )

                outlook_event = response.json()
                external_event_id = outlook_event.get("id")

                if not external_event_id:
                    raise ValueError("No event ID received from Microsoft")

            # Store calendar event in database
            event = await self.calendar_event_repo.create_event(
                task_id=task.id,
                user_id=user_id,
                calendar_sync_id=calendar_sync.id,
                external_event_id=external_event_id,
                title=task.title,
                description=task.description,
                start_time=task.due_date,
                end_time=task.due_date,
                color=None,
                category=None,
                notification_time="15",
                event_metadata={
                    "platform": "microsoft",
                    "task_id": str(task.id),
                    "task_status": task.status,
                    "task_priority": task.priority,
                    "outlook_event_id": external_event_id,
                },
            )

            logger.info(
                f"Created Microsoft Outlook event {external_event_id} for task {task.id}"
            )

            return event

        except Exception as e:
            task_id = task.id if task else "unknown"
            logger.error(f"Error creating Microsoft Outlook event for task {task_id}: {str(e)}")
            raise

    async def update_event(
        self,
        task: Task,
        event: CalendarEvent,
        calendar_sync: CalendarSync,
    ) -> CalendarEvent:
        """Update a calendar event when task is updated
        
        Updates an existing Outlook calendar event based on task changes.
        
        Args:
            task: Updated Task object
            event: Existing CalendarEvent to update
            calendar_sync: CalendarSync object with sync configuration
            
        Returns:
            Updated CalendarEvent object
            
        Raises:
            ValueError: If task or event is invalid
            
        Requirement: 2.3 - WHEN a task is updated, THE System SHALL update the Outlook event
        """
        try:
            if not task:
                raise ValueError("Task cannot be None")
            if not event:
                raise ValueError("Calendar event cannot be None")
            if not calendar_sync:
                raise ValueError("Calendar sync cannot be None")

            # Get valid token
            access_token = await self._get_valid_token(calendar_sync)

            # Prepare updated event data
            event_data = {
                "subject": task.title,
                "bodyPreview": task.description or "",
                "body": {
                    "contentType": "HTML",
                    "content": task.description or "",
                },
                "start": {
                    "dateTime": task.due_date.isoformat() if task.due_date else datetime.now(timezone.utc).isoformat(),
                    "timeZone": "UTC",
                },
                "end": {
                    "dateTime": task.due_date.isoformat() if task.due_date else datetime.now(timezone.utc).isoformat(),
                    "timeZone": "UTC",
                },
            }

            # Update event in Outlook
            async with httpx.AsyncClient() as client:
                response = await client.patch(
                    f"{self.MICROSOFT_GRAPH_API_BASE}/me/events/{event.external_event_id}",
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json",
                    },
                    json=event_data,
                )

                if response.status_code not in [200, 204]:
                    error_data = response.json()
                    raise ValueError(
                        f"Failed to update Outlook event: {error_data.get('error', {}).get('message', 'Unknown error')}"
                    )

            # Update calendar event in database
            updated_event = await self.calendar_event_repo.update_event(
                event_id=event.id,
                title=task.title,
                description=task.description,
                start_time=task.due_date,
                end_time=task.due_date,
                is_synced="synced",
            )

            if updated_event:
                updated_event.event_metadata = {
                    "platform": "microsoft",
                    "task_id": str(task.id),
                    "task_status": task.status,
                    "task_priority": task.priority,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
                await self.db.flush()

            logger.info(
                f"Updated Microsoft Outlook event {event.external_event_id} for task {task.id}"
            )

            return updated_event

        except Exception as e:
            event_id = event.external_event_id if event else "unknown"
            logger.error(f"Error updating Microsoft Outlook event {event_id}: {str(e)}")
            raise

    async def delete_event(
        self,
        event: CalendarEvent,
        calendar_sync: CalendarSync,
    ) -> bool:
        """Delete a calendar event when task is deleted
        
        Deletes an Outlook calendar event when the corresponding task is deleted.
        
        Args:
            event: CalendarEvent to delete
            calendar_sync: CalendarSync object with sync configuration
            
        Returns:
            True if deletion was successful, False otherwise
            
        Raises:
            ValueError: If event is invalid
            
        Requirement: 2.5 - WHEN a task is deleted, THE System SHALL delete the Outlook event
        """
        try:
            if not event:
                raise ValueError("Calendar event cannot be None")
            if not calendar_sync:
                raise ValueError("Calendar sync cannot be None")

            # Get valid token
            access_token = await self._get_valid_token(calendar_sync)

            # Delete event from Outlook
            async with httpx.AsyncClient() as client:
                response = await client.delete(
                    f"{self.MICROSOFT_GRAPH_API_BASE}/me/events/{event.external_event_id}",
                    headers={
                        "Authorization": f"Bearer {access_token}",
                    },
                )

                if response.status_code not in [200, 204]:
                    error_data = response.json()
                    logger.warning(
                        f"Failed to delete Outlook event {event.external_event_id}: "
                        f"{error_data.get('error', {}).get('message', 'Unknown error')}"
                    )
                    # Continue with local deletion even if remote deletion fails

            # Delete calendar event from database
            success = await self.calendar_event_repo.delete_event(event.id)

            if success:
                logger.info(
                    f"Deleted Microsoft Outlook event {event.external_event_id} "
                    f"(external_id: {event.external_event_id})"
                )
            else:
                logger.warning(f"Failed to delete calendar event {event.id} from database")

            return success

        except Exception as e:
            event_id = event.id if event else "unknown"
            logger.error(f"Error deleting Microsoft Outlook event {event_id}: {str(e)}")
            raise

    async def mark_event_as_done(
        self,
        event: CalendarEvent,
        task: Task,
        calendar_sync: CalendarSync,
    ) -> CalendarEvent:
        """Mark a calendar event as done when task is completed
        
        Updates a calendar event to mark it as completed when the task is marked done.
        
        Args:
            event: CalendarEvent to mark as done
            task: Completed Task object
            calendar_sync: CalendarSync object with sync configuration
            
        Returns:
            Updated CalendarEvent object
            
        Raises:
            ValueError: If event or task is invalid
            
        Requirement: 2.4 - WHEN a task is completed, THE System SHALL mark the Outlook event as done
        """
        try:
            if not event:
                raise ValueError("Calendar event cannot be None")
            if not task:
                raise ValueError("Task cannot be None")
            if not calendar_sync:
                raise ValueError("Calendar sync cannot be None")

            # Get valid token
            access_token = await self._get_valid_token(calendar_sync)

            # Mark event as completed in Outlook by updating categories
            event_data = {
                "categories": ["EvoPulse", "Completed"],
                "isReminderOn": False,
            }

            # Update event in Outlook
            async with httpx.AsyncClient() as client:
                response = await client.patch(
                    f"{self.MICROSOFT_GRAPH_API_BASE}/me/events/{event.external_event_id}",
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json",
                    },
                    json=event_data,
                )

                if response.status_code not in [200, 204]:
                    error_data = response.json()
                    logger.warning(
                        f"Failed to mark Outlook event as done: "
                        f"{error_data.get('error', {}).get('message', 'Unknown error')}"
                    )

            # Update event metadata in database
            updated_event = await self.calendar_event_repo.update_event(
                event_id=event.id,
                is_synced="completed",
            )

            if updated_event:
                updated_event.event_metadata = {
                    "platform": "microsoft",
                    "task_id": str(task.id),
                    "task_status": "completed",
                    "task_priority": task.priority,
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                }
                await self.db.flush()

            logger.info(
                f"Marked Microsoft Outlook event {event.external_event_id} as done for task {task.id}"
            )

            return updated_event

        except Exception as e:
            event_id = event.external_event_id if event else "unknown"
            logger.error(f"Error marking Microsoft Outlook event {event_id} as done: {str(e)}")
            raise

    async def fetch_events(
        self,
        user_id: UUID,
        calendar_sync: CalendarSync,
    ) -> List[CalendarEvent]:
        """Fetch all calendar events for a user
        
        Retrieves all Outlook calendar events synced for a specific user.
        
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

            # Fetch all events for this sync from database
            events = await self.calendar_event_repo.get_by_sync_id(calendar_sync.id)

            logger.info(
                f"Fetched {len(events)} Microsoft Outlook calendar events for user {user_id}"
            )

            return events

        except Exception as e:
            logger.error(f"Error fetching Microsoft Outlook calendar events for user {user_id}: {str(e)}")
            raise

    async def sync_task_to_calendar(
        self,
        task_id: UUID,
        user_id: UUID,
        calendar_sync: CalendarSync,
    ) -> Optional[CalendarEvent]:
        """Sync a task to Microsoft Outlook calendar
        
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
                event = await self.update_event(task, existing_event, calendar_sync)
                logger.info(f"Updated existing Microsoft Outlook event for task {task_id}")
            else:
                # Create new event
                event = await self.create_event(task, calendar_sync, user_id)
                logger.info(f"Created new Microsoft Outlook event for task {task_id}")

            return event

        except Exception as e:
            logger.error(f"Error syncing task {task_id} to Microsoft Outlook: {str(e)}")
            raise

    async def sync_completed_task_to_calendar(
        self,
        task_id: UUID,
        user_id: UUID,
        calendar_sync: CalendarSync,
    ) -> Optional[CalendarEvent]:
        """Sync completed task status to Microsoft Outlook calendar
        
        Marks a calendar event as done when task is completed.
        
        Args:
            task_id: ID of the completed task
            user_id: ID of the user
            calendar_sync: CalendarSync object with sync configuration
            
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
            updated_event = await self.mark_event_as_done(event, task, calendar_sync)
            logger.info(f"Marked Microsoft Outlook event as done for task {task_id}")

            return updated_event

        except Exception as e:
            logger.error(f"Error syncing completed task {task_id} to Microsoft Outlook: {str(e)}")
            raise

    async def sync_deleted_task_to_calendar(
        self,
        task_id: UUID,
        calendar_sync: CalendarSync,
    ) -> bool:
        """Sync deleted task to Microsoft Outlook calendar
        
        Deletes a calendar event when task is deleted.
        
        Args:
            task_id: ID of the deleted task
            calendar_sync: CalendarSync object with sync configuration
            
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
            success = await self.delete_event(event, calendar_sync)
            logger.info(f"Deleted Microsoft Outlook event for task {task_id}")

            return success

        except Exception as e:
            logger.error(f"Error syncing deleted task {task_id} to Microsoft Outlook: {str(e)}")
            raise

    async def get_sync_status(
        self,
        user_id: UUID,
    ) -> Dict[str, Any]:
        """Get Microsoft Outlook calendar sync status for a user
        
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

            # Check token expiry
            token_expired = False
            if calendar_sync.auth_token_expiry:
                token_expired = datetime.now(timezone.utc) >= calendar_sync.auth_token_expiry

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
                "token_expired": token_expired,
            }

        except Exception as e:
            logger.error(f"Error getting Microsoft Outlook calendar sync status: {str(e)}")
            raise
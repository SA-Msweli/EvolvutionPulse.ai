"""Notification management service"""

from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.models.notification_preference import NotificationPreference
from app.models.notification_history import NotificationHistory
from app.repositories.notification_repository import NotificationRepository
from app.repositories.notification_preference_repository import NotificationPreferenceRepository
from app.repositories.notification_history_repository import NotificationHistoryRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.notification import (
    NotificationCreate,
    NotificationUpdate,
    NotificationSnooze,
    NotificationPreferenceCreate,
    NotificationPreferenceUpdate,
)
from app.services.rich_notification_builder import RichNotificationBuilder
from app.services.localization_service import LocalizationService
from app.utils.logger import Logger

logger = Logger(__name__)


class NotificationManager:
    """Service for notification management operations"""

    def __init__(self, db: AsyncSession):
        """Initialize notification manager with database session"""
        self.db = db
        self.notification_repo = NotificationRepository(db)
        self.preference_repo = NotificationPreferenceRepository(db)
        self.history_repo = NotificationHistoryRepository(db)
        self.task_repo = TaskRepository(db)
        self.rich_notification_builder = RichNotificationBuilder(db)
        self.localization_service = LocalizationService(db)

    async def sendNotification(
        self,
        user_id: UUID,
        notification_data: NotificationCreate,
    ) -> Notification:
        """
        Send a notification to a user.

        Validates:
        - User preferences are respected
        - Notification data is valid
        - Channels are enabled

        Returns:
        - Created notification

        Raises:
            ValueError: If validation fails

        Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 5.1, 5.2, 5.3, 5.4, 5.5
        """
        # Get user preferences
        preferences = await self.preference_repo.get_preference_by_user_id(user_id)

        # If no preferences exist, create default ones
        if not preferences:
            preferences = await self.preference_repo.create_preference(
                user_id=user_id,
                enabled=True,
                channels=notification_data.channels or ["push"],
            )

        # Check if notifications are enabled
        if not preferences.enabled:
            raise ValueError("Notifications are disabled for this user")

        # Filter channels based on preferences
        enabled_channels = [
            ch for ch in (notification_data.channels or [])
            if ch in preferences.channels
        ]

        if not enabled_channels:
            raise ValueError("No enabled channels for this notification")

        # Create notification with all fields from NotificationCreate
        # Convert Pydantic models to dicts for JSON serialization
        task_details_dict = None
        if notification_data.task_details:
            if hasattr(notification_data.task_details, 'model_dump'):
                # Pydantic v2
                task_details_dict = notification_data.task_details.model_dump()
            elif hasattr(notification_data.task_details, 'dict'):
                # Pydantic v1
                task_details_dict = notification_data.task_details.dict()
            else:
                # Already a dict
                task_details_dict = notification_data.task_details
            
            # Convert UUID and datetime objects to strings for JSON serialization
            if task_details_dict and isinstance(task_details_dict, dict):
                for key, value in task_details_dict.items():
                    if isinstance(value, UUID):
                        task_details_dict[key] = str(value)
                    elif isinstance(value, datetime):
                        task_details_dict[key] = value.isoformat()
        
        action_buttons_list = None
        if notification_data.action_buttons:
            action_buttons_list = []
            for btn in notification_data.action_buttons:
                if hasattr(btn, 'model_dump'):
                    # Pydantic v2
                    btn_dict = btn.model_dump()
                elif hasattr(btn, 'dict'):
                    # Pydantic v1
                    btn_dict = btn.dict()
                else:
                    # Already a dict
                    btn_dict = btn
                
                # Convert UUID and datetime objects to strings for JSON serialization
                if btn_dict and isinstance(btn_dict, dict):
                    for key, value in btn_dict.items():
                        if isinstance(value, UUID):
                            btn_dict[key] = str(value)
                        elif isinstance(value, datetime):
                            btn_dict[key] = value.isoformat()
                
                action_buttons_list.append(btn_dict)
        
        # Convert datetime objects in notification_data.data dict
        data_dict = notification_data.data
        if data_dict and isinstance(data_dict, dict):
            for key, value in data_dict.items():
                if isinstance(value, datetime):
                    data_dict[key] = value.isoformat()
                elif isinstance(value, UUID):
                    data_dict[key] = str(value)
        
        notification = await self.notification_repo.create_notification(
            user_id=user_id,
            notification_type=notification_data.notification_type,
            title=notification_data.title,
            body=notification_data.body,
            channels=enabled_channels,
            data=notification_data.data,
            scheduled_for=notification_data.scheduled_for,
            task_id=notification_data.task_id,
            task_details=task_details_dict,
            action_buttons=action_buttons_list,
            image_url=notification_data.image_url,
            deep_link=notification_data.deep_link,
        )

        return notification

    async def snoozeNotification(
        self,
        user_id: UUID,
        notification_id: UUID,
        snooze_data: NotificationSnooze,
    ) -> Optional[Notification]:
        """
        Snooze a notification by rescheduling it.

        Validates:
        - Notification exists and belongs to the user
        - Snooze duration is positive
        - Notification is not already sent

        Returns:
        - Updated notification

        Raises:
            ValueError: If validation fails

        Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
        """
        notification = await self.notification_repo.get_notification_by_id(notification_id)
        if not notification:
            return None

        if notification.user_id != user_id:
            raise ValueError("Notification does not belong to this user")

        if notification.status == "sent":
            raise ValueError("Cannot snooze a notification that has already been sent")

        if snooze_data.duration_minutes <= 0:
            raise ValueError("Snooze duration must be positive")

        # Calculate new scheduled time
        now = datetime.now(timezone.utc)
        new_scheduled_for = now + timedelta(minutes=snooze_data.duration_minutes)

        # Update notification
        updates = {
            "status": "snoozed",
            "scheduled_for": new_scheduled_for,
        }

        notification = await self.notification_repo.update_notification(
            notification_id,
            updates,
        )

        return notification

    async def getNotificationHistory(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
        notification_type: Optional[str] = None,
        status: Optional[str] = None,
    ) -> list[Notification]:
        """
        Get notification history for a user.

        Returns:
        - List of notifications sorted by creation date (newest first)

        Requirements: 6.1, 6.2, 6.3, 6.4, 6.5
        """
        return await self.notification_repo.get_user_notifications(
            user_id=user_id,
            skip=skip,
            limit=limit,
            notification_type=notification_type,
            status=status,
        )

    async def countNotificationHistory(
        self,
        user_id: UUID,
        notification_type: Optional[str] = None,
        status: Optional[str] = None,
    ) -> int:
        """Count notifications for a user"""
        return await self.notification_repo.count_user_notifications(
            user_id=user_id,
            notification_type=notification_type,
            status=status,
        )

    async def updatePreferences(
        self,
        user_id: UUID,
        preferences_data: NotificationPreferenceUpdate,
    ) -> NotificationPreference:
        """
        Update notification preferences for a user.

        Validates:
        - Preference data is valid
        - Channels are valid
        - Quiet hours are valid

        Returns:
        - Updated preferences

        Raises:
            ValueError: If validation fails

        Requirements: 5.1, 5.2, 5.3, 5.4, 5.5
        """
        # Get existing preferences or create new ones
        preferences = await self.preference_repo.get_preference_by_user_id(user_id)

        if not preferences:
            # Create default preferences if they don't exist
            preferences = await self.preference_repo.create_preference(
                user_id=user_id,
            )

        # Prepare updates
        updates = {}

        # Validate and update enabled
        if preferences_data.enabled is not None:
            updates["enabled"] = preferences_data.enabled

        # Validate and update channels
        if preferences_data.channels is not None:
            valid_channels = ["push", "email", "sms", "in_app"]
            for channel in preferences_data.channels:
                if channel not in valid_channels:
                    raise ValueError(f"Invalid channel: {channel}")
            updates["channels"] = preferences_data.channels

        # Validate and update quiet hours
        if preferences_data.quiet_hours_start is not None:
            # Validate time format HH:MM
            try:
                datetime.strptime(preferences_data.quiet_hours_start, "%H:%M")
            except ValueError:
                raise ValueError("Invalid quiet_hours_start format. Use HH:MM")
            updates["quiet_hours_start"] = preferences_data.quiet_hours_start

        if preferences_data.quiet_hours_end is not None:
            # Validate time format HH:MM
            try:
                datetime.strptime(preferences_data.quiet_hours_end, "%H:%M")
            except ValueError:
                raise ValueError("Invalid quiet_hours_end format. Use HH:MM")
            updates["quiet_hours_end"] = preferences_data.quiet_hours_end

        # Validate and update notification types
        if preferences_data.notification_types is not None:
            updates["notification_types"] = preferences_data.notification_types

        # Validate and update frequency
        if preferences_data.frequency is not None:
            valid_frequencies = ["immediate", "hourly", "daily", "weekly"]
            if preferences_data.frequency not in valid_frequencies:
                raise ValueError(f"Invalid frequency. Must be one of: {', '.join(valid_frequencies)}")
            updates["frequency"] = preferences_data.frequency

        # Validate and update timezone
        if preferences_data.timezone is not None:
            is_valid_tz = await self.localization_service.validate_timezone(
                preferences_data.timezone
            )
            if not is_valid_tz:
                raise ValueError(f"Invalid timezone: {preferences_data.timezone}")
            updates["timezone"] = preferences_data.timezone

        # Validate and update language
        if preferences_data.language is not None:
            is_valid_lang = await self.localization_service.validate_language(
                preferences_data.language
            )
            if not is_valid_lang:
                raise ValueError(f"Unsupported language: {preferences_data.language}")
            updates["language"] = preferences_data.language

        # Update preferences
        if updates:
            preferences = await self.preference_repo.update_preference(
                preferences.id,
                updates,
            )

        return preferences

    async def getPreferences(
        self,
        user_id: UUID,
    ) -> Optional[NotificationPreference]:
        """
        Get notification preferences for a user.

        Returns:
        - User preferences or None if not found

        Requirements: 5.1, 5.2, 5.3, 5.4, 5.5
        """
        return await self.preference_repo.get_preference_by_user_id(user_id)

    async def createPreferences(
        self,
        user_id: UUID,
        preferences_data: NotificationPreferenceCreate,
    ) -> NotificationPreference:
        """
        Create notification preferences for a user.

        Validates:
        - User doesn't already have preferences
        - Preference data is valid

        Returns:
        - Created preferences

        Raises:
            ValueError: If validation fails

        Requirements: 5.1, 5.2, 5.3, 5.4, 5.5
        """
        # Check if preferences already exist
        existing = await self.preference_repo.get_preference_by_user_id(user_id)
        if existing:
            raise ValueError("Preferences already exist for this user")

        # Validate channels
        valid_channels = ["push", "email", "sms", "in_app"]
        for channel in preferences_data.channels:
            if channel not in valid_channels:
                raise ValueError(f"Invalid channel: {channel}")

        # Validate quiet hours if provided
        if preferences_data.quiet_hours_start:
            try:
                datetime.strptime(preferences_data.quiet_hours_start, "%H:%M")
            except ValueError:
                raise ValueError("Invalid quiet_hours_start format. Use HH:MM")

        if preferences_data.quiet_hours_end:
            try:
                datetime.strptime(preferences_data.quiet_hours_end, "%H:%M")
            except ValueError:
                raise ValueError("Invalid quiet_hours_end format. Use HH:MM")

        # Validate frequency
        valid_frequencies = ["immediate", "hourly", "daily", "weekly"]
        if preferences_data.frequency not in valid_frequencies:
            raise ValueError(f"Invalid frequency. Must be one of: {', '.join(valid_frequencies)}")

        # Validate timezone
        is_valid_tz = await self.localization_service.validate_timezone(
            preferences_data.timezone
        )
        if not is_valid_tz:
            raise ValueError(f"Invalid timezone: {preferences_data.timezone}")

        # Validate language
        is_valid_lang = await self.localization_service.validate_language(
            preferences_data.language
        )
        if not is_valid_lang:
            raise ValueError(f"Unsupported language: {preferences_data.language}")

        # Create preferences
        preferences = await self.preference_repo.create_preference(
            user_id=user_id,
            enabled=preferences_data.enabled,
            channels=preferences_data.channels,
            quiet_hours_start=preferences_data.quiet_hours_start,
            quiet_hours_end=preferences_data.quiet_hours_end,
            notification_types=preferences_data.notification_types,
            frequency=preferences_data.frequency,
            user_timezone=preferences_data.timezone,
            language=preferences_data.language,
        )

        return preferences

    async def recordNotificationHistory(
        self,
        notification_id: UUID,
        user_id: UUID,
        channel: str,
        delivery_status: str,
        delivered_at: Optional[datetime] = None,
        error_message: Optional[str] = None,
        retry_count: int = 0,
    ) -> NotificationHistory:
        """
        Record notification delivery history.

        Requirements: 6.1, 6.2, 6.3, 6.4, 6.5
        """
        history = await self.history_repo.create_history(
            notification_id=notification_id,
            user_id=user_id,
            channel=channel,
            delivery_status=delivery_status,
            delivered_at=delivered_at,
            error_message=error_message,
            retry_count=retry_count,
        )

        return history

    async def getNotificationDeliveryHistory(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
        channel: Optional[str] = None,
        delivery_status: Optional[str] = None,
    ) -> list[NotificationHistory]:
        """
        Get notification delivery history for a user.

        Requirements: 6.1, 6.2, 6.3, 6.4, 6.5
        """
        return await self.history_repo.get_user_history(
            user_id=user_id,
            skip=skip,
            limit=limit,
            channel=channel,
            delivery_status=delivery_status,
        )

    async def countNotificationDeliveryHistory(
        self,
        user_id: UUID,
        channel: Optional[str] = None,
        delivery_status: Optional[str] = None,
    ) -> int:
        """Count notification delivery history for a user"""
        return await self.history_repo.count_user_history(
            user_id=user_id,
            channel=channel,
            delivery_status=delivery_status,
        )

    async def isInQuietHours(
        self,
        user_id: UUID,
    ) -> bool:
        """
        Check if current time is within user's quiet hours.

        Returns:
        - True if in quiet hours, False otherwise

        Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
        """
        preferences = await self.preference_repo.get_preference_by_user_id(user_id)

        if not preferences or not preferences.quiet_hours_start or not preferences.quiet_hours_end:
            return False

        # Get current time in user's timezone
        now = datetime.now(timezone.utc)
        current_time = now.strftime("%H:%M")

        # Parse quiet hours
        quiet_start = preferences.quiet_hours_start
        quiet_end = preferences.quiet_hours_end

        # Check if current time is within quiet hours
        if quiet_start <= quiet_end:
            # Normal case: quiet hours don't cross midnight
            return quiet_start <= current_time <= quiet_end
        else:
            # Quiet hours cross midnight
            return current_time >= quiet_start or current_time <= quiet_end

    async def getPendingNotifications(
        self,
        before_time: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Notification]:
        """
        Get pending notifications that should be sent.

        Used by background jobs to find notifications to send.

        Requirements: 1.1, 1.2, 1.3, 1.4, 1.5
        """
        return await self.notification_repo.get_pending_notifications(
            before_time=before_time,
            skip=skip,
            limit=limit,
        )

    async def markNotificationAsSent(
        self,
        notification_id: UUID,
        delivery_status: dict,
    ) -> Optional[Notification]:
        """
        Mark a notification as sent.

        Requirements: 1.1, 1.2, 1.3, 1.4, 1.5
        """
        updates = {
            "status": "sent",
            "sent_at": datetime.now(timezone.utc),
            "delivery_status": delivery_status,
        }

        return await self.notification_repo.update_notification(
            notification_id,
            updates,
        )

    async def markNotificationAsFailed(
        self,
        notification_id: UUID,
        error_message: str,
    ) -> Optional[Notification]:
        """
        Mark a notification as failed.

        Requirements: 8.1, 8.2, 8.3, 8.4, 8.5
        """
        notification = await self.notification_repo.get_notification_by_id(notification_id)
        if not notification:
            return None

        # Increment retry count
        current_retry_count = int(notification.retry_count or 0)
        new_retry_count = current_retry_count + 1

        updates = {
            "status": "failed",
            "retry_count": str(new_retry_count),
        }

        # Update delivery status with error
        delivery_status = notification.delivery_status or {}
        for channel in notification.channels:
            delivery_status[channel] = f"failed: {error_message}"

        updates["delivery_status"] = delivery_status

        return await self.notification_repo.update_notification(
            notification_id,
            updates,
        )

    async def send_rich_task_reminder_notification(
        self,
        task_id: UUID,
        user_id: UUID,
    ) -> Optional[Notification]:
        """
        Send a rich task reminder notification with task details and action buttons.

        Args:
            task_id: ID of the task to remind about
            user_id: ID of the user

        Returns:
            Created notification or None if task not found

        Requirements: 9.1, 9.2, 9.3, 9.4, 9.5
        """
        try:
            # Build rich notification
            notification_data = await self.rich_notification_builder.build_task_reminder_notification(
                task_id=task_id,
                user_id=user_id,
            )

            if not notification_data:
                logger.warning(
                    f"Failed to build task reminder notification",
                    metadata={"task_id": str(task_id), "user_id": str(user_id)},
                )
                return None

            # Send notification
            notification = await self.sendNotification(user_id, notification_data)

            logger.info(
                f"Sent rich task reminder notification",
                metadata={
                    "notification_id": str(notification.id),
                    "task_id": str(task_id),
                    "user_id": str(user_id),
                },
            )

            return notification

        except Exception as e:
            logger.error(
                f"Failed to send rich task reminder notification",
                error=e,
                metadata={"task_id": str(task_id), "user_id": str(user_id)},
            )
            return None

    async def send_task_completion_notification(
        self,
        task_id: UUID,
        user_id: UUID,
    ) -> Optional[Notification]:
        """
        Send a task completion notification.

        Args:
            task_id: ID of the completed task
            user_id: ID of the user

        Returns:
            Created notification or None if task not found

        Requirements: 9.1, 9.2, 9.3, 9.4, 9.5
        """
        try:
            # Build notification
            notification_data = await self.rich_notification_builder.build_task_completion_notification(
                task_id=task_id,
                user_id=user_id,
            )

            if not notification_data:
                return None

            # Send notification
            notification = await self.sendNotification(user_id, notification_data)

            logger.info(
                f"Sent task completion notification",
                metadata={
                    "notification_id": str(notification.id),
                    "task_id": str(task_id),
                    "user_id": str(user_id),
                },
            )

            return notification

        except Exception as e:
            logger.error(
                f"Failed to send task completion notification",
                error=e,
                metadata={"task_id": str(task_id), "user_id": str(user_id)},
            )
            return None

    async def send_achievement_notification(
        self,
        achievement_type: str,
        user_id: UUID,
        achievement_data: Optional[dict] = None,
    ) -> Optional[Notification]:
        """
        Send an achievement notification.

        Args:
            achievement_type: Type of achievement (e.g., 'streak', 'milestone', 'goal_completed')
            user_id: ID of the user
            achievement_data: Additional achievement data

        Returns:
            Created notification

        Requirements: 9.1, 9.2, 9.3, 9.4, 9.5
        """
        try:
            # Build notification
            notification_data = await self.rich_notification_builder.build_achievement_notification(
                achievement_type=achievement_type,
                user_id=user_id,
                achievement_data=achievement_data,
            )

            # Send notification
            notification = await self.sendNotification(user_id, notification_data)

            logger.info(
                f"Sent achievement notification",
                metadata={
                    "notification_id": str(notification.id),
                    "achievement_type": achievement_type,
                    "user_id": str(user_id),
                },
            )

            return notification

        except Exception as e:
            logger.error(
                f"Failed to send achievement notification",
                error=e,
                metadata={
                    "achievement_type": achievement_type,
                    "user_id": str(user_id),
                },
            )
            return None

    async def handle_notification_action(
        self,
        user_id: UUID,
        notification_id: UUID,
        action: str,
        action_data: Optional[dict] = None,
    ) -> dict:
        """
        Handle a notification action button click.

        Args:
            user_id: ID of the user
            notification_id: ID of the notification
            action: Action to perform (e.g., 'complete_task', 'snooze_notification', 'view_task')
            action_data: Data for the action

        Returns:
            Result of the action

        Requirements: 9.1, 9.2, 9.3, 9.4, 9.5
        """
        action_data = action_data or {}

        try:
            # Get notification
            notification = await self.notification_repo.get_notification_by_id(notification_id)
            if not notification or notification.user_id != user_id:
                logger.warning(
                    f"Notification not found or doesn't belong to user",
                    metadata={
                        "notification_id": str(notification_id),
                        "user_id": str(user_id),
                    },
                )
                return {"success": False, "error": "Notification not found"}

            # Execute action
            if action == "complete_task":
                return await self._execute_complete_task_action(user_id, action_data)
            elif action == "snooze_notification":
                return await self._execute_snooze_action(user_id, notification_id, action_data)
            elif action == "view_task":
                return await self._execute_view_task_action(user_id, action_data)
            elif action == "view_plan":
                return await self._execute_view_plan_action(user_id, action_data)
            elif action == "view_next_task":
                return await self._execute_view_next_task_action(user_id, action_data)
            elif action == "view_progress":
                return await self._execute_view_progress_action(user_id, action_data)
            elif action == "share_achievement":
                return await self._execute_share_achievement_action(user_id, action_data)
            else:
                logger.warning(
                    f"Unknown notification action",
                    metadata={
                        "action": action,
                        "user_id": str(user_id),
                    },
                )
                return {"success": False, "error": f"Unknown action: {action}"}

        except Exception as e:
            logger.error(
                f"Failed to handle notification action",
                error=e,
                metadata={
                    "action": action,
                    "user_id": str(user_id),
                    "notification_id": str(notification_id),
                },
            )
            return {"success": False, "error": str(e)}

    async def _execute_complete_task_action(
        self,
        user_id: UUID,
        action_data: dict,
    ) -> dict:
        """Execute complete task action"""
        task_id = action_data.get("task_id")
        if not task_id:
            return {"success": False, "error": "task_id required"}

        try:
            from uuid import UUID as UUIDType
            task_id = UUIDType(task_id)

            # Get task
            task = await self.task_repo.get_task_by_id(task_id)
            if not task or task.user_id != user_id:
                return {"success": False, "error": "Task not found"}

            # Mark task as complete
            updates = {
                "status": "completed",
                "completed_at": datetime.now(timezone.utc),
            }
            updated_task = await self.task_repo.update_task(task_id, updates)

            logger.info(
                f"Completed task from notification action",
                metadata={
                    "task_id": str(task_id),
                    "user_id": str(user_id),
                },
            )

            return {
                "success": True,
                "action": "complete_task",
                "task_id": str(task_id),
            }

        except Exception as e:
            logger.error(
                f"Failed to complete task from notification",
                error=e,
                metadata={"user_id": str(user_id)},
            )
            return {"success": False, "error": str(e)}

    async def _execute_snooze_action(
        self,
        user_id: UUID,
        notification_id: UUID,
        action_data: dict,
    ) -> dict:
        """Execute snooze action"""
        duration_minutes = action_data.get("duration_minutes", 60)

        try:
            snooze_data = NotificationSnooze(duration_minutes=duration_minutes)
            snoozed = await self.snoozeNotification(user_id, notification_id, snooze_data)

            if not snoozed:
                return {"success": False, "error": "Failed to snooze notification"}

            logger.info(
                f"Snoozed notification from action",
                metadata={
                    "notification_id": str(notification_id),
                    "duration_minutes": duration_minutes,
                    "user_id": str(user_id),
                },
            )

            return {
                "success": True,
                "action": "snooze_notification",
                "notification_id": str(notification_id),
                "duration_minutes": duration_minutes,
            }

        except Exception as e:
            logger.error(
                f"Failed to snooze notification",
                error=e,
                metadata={"user_id": str(user_id)},
            )
            return {"success": False, "error": str(e)}

    async def _execute_view_task_action(
        self,
        user_id: UUID,
        action_data: dict,
    ) -> dict:
        """Execute view task action"""
        task_id = action_data.get("task_id")
        if not task_id:
            return {"success": False, "error": "task_id required"}

        try:
            from uuid import UUID as UUIDType
            task_id = UUIDType(task_id)

            # Get task
            task = await self.task_repo.get_task_by_id(task_id)
            if not task or task.user_id != user_id:
                return {"success": False, "error": "Task not found"}

            logger.info(
                f"Viewed task from notification action",
                metadata={
                    "task_id": str(task_id),
                    "user_id": str(user_id),
                },
            )

            return {
                "success": True,
                "action": "view_task",
                "task_id": str(task_id),
                "deep_link": f"app://tasks/{task_id}",
            }

        except Exception as e:
            logger.error(
                f"Failed to view task from notification",
                error=e,
                metadata={"user_id": str(user_id)},
            )
            return {"success": False, "error": str(e)}

    async def _execute_view_plan_action(
        self,
        user_id: UUID,
        action_data: dict,
    ) -> dict:
        """Execute view plan action"""
        plan_id = action_data.get("plan_id")
        if not plan_id:
            return {"success": False, "error": "plan_id required"}

        return {
            "success": True,
            "action": "view_plan",
            "plan_id": plan_id,
            "deep_link": f"app://plans/{plan_id}",
        }

    async def _execute_view_next_task_action(
        self,
        user_id: UUID,
        action_data: dict,
    ) -> dict:
        """Execute view next task action"""
        plan_id = action_data.get("plan_id")
        if not plan_id:
            return {"success": False, "error": "plan_id required"}

        return {
            "success": True,
            "action": "view_next_task",
            "plan_id": plan_id,
            "deep_link": f"app://plans/{plan_id}/next-task",
        }

    async def _execute_view_progress_action(
        self,
        user_id: UUID,
        action_data: dict,
    ) -> dict:
        """Execute view progress action"""
        return {
            "success": True,
            "action": "view_progress",
            "deep_link": "app://progress",
        }

    async def _execute_share_achievement_action(
        self,
        user_id: UUID,
        action_data: dict,
    ) -> dict:
        """Execute share achievement action"""
        achievement_type = action_data.get("achievement_type")

        return {
            "success": True,
            "action": "share_achievement",
            "achievement_type": achievement_type,
            "deep_link": "app://share-achievement",
        }

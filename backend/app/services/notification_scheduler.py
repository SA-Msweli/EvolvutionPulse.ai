"""Notification scheduling service

This service handles scheduling notifications respecting user preferences,
quiet hours, and frequency settings.

Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
"""

from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.repositories.notification_repository import NotificationRepository
from app.repositories.notification_preference_repository import NotificationPreferenceRepository
from app.schemas.notification import NotificationCreate

logger = logging.getLogger(__name__)


class NotificationScheduler:
    """Service for scheduling notifications with preference enforcement"""

    def __init__(self, db: AsyncSession):
        """Initialize notification scheduler with database session"""
        self.db = db
        self.notification_repo = NotificationRepository(db)
        self.preference_repo = NotificationPreferenceRepository(db)

    async def scheduleNotification(
        self,
        user_id: UUID,
        notification_data: NotificationCreate,
    ) -> Notification:
        """
        Schedule a notification respecting user preferences.

        This method:
        1. Retrieves user preferences
        2. Checks if notifications are enabled
        3. Checks if current time is in quiet hours
        4. If in quiet hours, queues the notification for later
        5. Otherwise, schedules it for immediate delivery

        Args:
            user_id: The user ID
            notification_data: The notification data to schedule

        Returns:
            The scheduled notification

        Raises:
            ValueError: If validation fails

        Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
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

        # Check if current time is in quiet hours
        in_quiet_hours = await self.checkQuietHours(user_id)

        # Determine scheduled time
        scheduled_for = None
        if in_quiet_hours:
            # Queue notification for end of quiet hours
            scheduled_for = await self._calculateQuietHoursEndTime(user_id)
            logger.info(
                f"Notification for user {user_id} scheduled for quiet hours end: {scheduled_for}"
            )
        else:
            # Schedule for immediate delivery (now)
            scheduled_for = datetime.now(timezone.utc)

        # Create notification with scheduled time
        notification = await self.notification_repo.create_notification(
            user_id=user_id,
            notification_type=notification_data.notification_type,
            title=notification_data.title,
            body=notification_data.body,
            channels=enabled_channels,
            data=notification_data.data,
            scheduled_for=scheduled_for,
        )

        return notification

    async def checkQuietHours(
        self,
        user_id: UUID,
    ) -> bool:
        """
        Check if current time is within user's quiet hours.

        This method:
        1. Retrieves user preferences
        2. Gets current time in user's timezone
        3. Compares with quiet hours settings
        4. Handles quiet hours that cross midnight

        Args:
            user_id: The user ID

        Returns:
            True if current time is in quiet hours, False otherwise

        Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
        """
        preferences = await self.preference_repo.get_preference_by_user_id(user_id)

        # If no preferences or no quiet hours set, not in quiet hours
        if not preferences or not preferences.quiet_hours_start or not preferences.quiet_hours_end:
            return False

        # Get current time in UTC
        now = datetime.now(timezone.utc)
        current_time = now.strftime("%H:%M")

        # Parse quiet hours
        quiet_start = preferences.quiet_hours_start
        quiet_end = preferences.quiet_hours_end

        # Check if current time is within quiet hours
        if quiet_start <= quiet_end:
            # Normal case: quiet hours don't cross midnight
            # Example: 22:00 to 08:00 is NOT this case
            return quiet_start <= current_time <= quiet_end
        else:
            # Quiet hours cross midnight
            # Example: 22:00 to 08:00 means 22:00-23:59 or 00:00-08:00
            return current_time >= quiet_start or current_time <= quiet_end

    async def queueNotification(
        self,
        user_id: UUID,
        notification_data: NotificationCreate,
    ) -> Notification:
        """
        Queue a notification for later delivery.

        This method:
        1. Creates a notification with status 'queued'
        2. Sets scheduled_for to a future time
        3. Stores it in the database for background processing

        Args:
            user_id: The user ID
            notification_data: The notification data to queue

        Returns:
            The queued notification

        Raises:
            ValueError: If validation fails

        Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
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

        # Calculate when to send (end of quiet hours)
        scheduled_for = await self._calculateQuietHoursEndTime(user_id)

        # Create queued notification
        notification = await self.notification_repo.create_notification(
            user_id=user_id,
            notification_type=notification_data.notification_type,
            title=notification_data.title,
            body=notification_data.body,
            channels=enabled_channels,
            data=notification_data.data,
            scheduled_for=scheduled_for,
        )

        logger.info(
            f"Notification {notification.id} queued for user {user_id} "
            f"until {scheduled_for}"
        )

        return notification

    async def _calculateQuietHoursEndTime(
        self,
        user_id: UUID,
    ) -> datetime:
        """
        Calculate when quiet hours end for a user.

        This method:
        1. Gets user preferences
        2. Parses quiet hours end time
        3. Calculates the next occurrence of that time
        4. Handles cases where quiet hours have already ended today

        Args:
            user_id: The user ID

        Returns:
            The datetime when quiet hours end

        Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
        """
        preferences = await self.preference_repo.get_preference_by_user_id(user_id)

        if not preferences or not preferences.quiet_hours_end:
            # If no quiet hours, return now
            return datetime.now(timezone.utc)

        # Parse quiet hours end time (HH:MM format)
        quiet_end = preferences.quiet_hours_end
        hour, minute = map(int, quiet_end.split(":"))

        # Get current time
        now = datetime.now(timezone.utc)

        # Create datetime for quiet hours end today
        quiet_end_today = now.replace(
            hour=hour,
            minute=minute,
            second=0,
            microsecond=0,
        )

        # If quiet hours end time has already passed today, use tomorrow's time
        if quiet_end_today <= now:
            quiet_end_today = quiet_end_today + timedelta(days=1)

        return quiet_end_today

    async def getScheduledNotifications(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Notification]:
        """
        Get scheduled notifications for a user.

        Args:
            user_id: The user ID
            skip: Number of records to skip
            limit: Maximum number of records to return

        Returns:
            List of scheduled notifications

        Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
        """
        return await self.notification_repo.get_user_notifications(
            user_id=user_id,
            skip=skip,
            limit=limit,
            status="pending",
        )

    async def countScheduledNotifications(
        self,
        user_id: UUID,
    ) -> int:
        """
        Count scheduled notifications for a user.

        Args:
            user_id: The user ID

        Returns:
            Number of scheduled notifications

        Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
        """
        return await self.notification_repo.count_user_notifications(
            user_id=user_id,
            status="pending",
        )

    async def rescheduleNotification(
        self,
        notification_id: UUID,
        user_id: UUID,
        new_scheduled_for: datetime,
    ) -> Optional[Notification]:
        """
        Reschedule a notification to a new time.

        Args:
            notification_id: The notification ID
            user_id: The user ID
            new_scheduled_for: The new scheduled time

        Returns:
            The rescheduled notification

        Raises:
            ValueError: If notification doesn't belong to user

        Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
        """
        notification = await self.notification_repo.get_notification_by_id(notification_id)

        if not notification:
            return None

        if notification.user_id != user_id:
            raise ValueError("Notification does not belong to this user")

        # Update scheduled time
        updates = {
            "scheduled_for": new_scheduled_for,
        }

        notification = await self.notification_repo.update_notification(
            notification_id,
            updates,
        )

        logger.info(
            f"Notification {notification_id} rescheduled to {new_scheduled_for}"
        )

        return notification

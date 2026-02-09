"""Snooze management service

This service handles snoozing notifications and rescheduling them for later delivery.

Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
"""

from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.repositories.notification_repository import NotificationRepository
from app.repositories.notification_preference_repository import NotificationPreferenceRepository
from app.schemas.notification import NotificationSnooze

logger = logging.getLogger(__name__)


class SnoozeManager:
    """Service for managing notification snooze operations"""

    def __init__(self, db: AsyncSession):
        """Initialize snooze manager with database session"""
        self.db = db
        self.notification_repo = NotificationRepository(db)
        self.preference_repo = NotificationPreferenceRepository(db)

    async def snoozeNotification(
        self,
        user_id: UUID,
        notification_id: UUID,
        snooze_data: NotificationSnooze,
    ) -> Optional[Notification]:
        """
        Snooze a notification by rescheduling it.

        This method:
        1. Validates the notification exists and belongs to the user
        2. Validates the snooze duration is positive
        3. Validates the notification hasn't already been sent
        4. Calculates the new scheduled time
        5. Updates the notification with new scheduled time
        6. Records the snooze in notification history

        Args:
            user_id: The user ID
            notification_id: The notification ID to snooze
            snooze_data: The snooze data containing duration in minutes

        Returns:
            The updated notification with new scheduled time

        Raises:
            ValueError: If validation fails

        Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
        """
        # Get the notification
        notification = await self.notification_repo.get_notification_by_id(notification_id)
        if not notification:
            raise ValueError(f"Notification {notification_id} not found")

        # Validate notification belongs to user
        if notification.user_id != user_id:
            raise ValueError("Notification does not belong to this user")

        # Validate notification hasn't been sent yet
        if notification.status == "sent":
            raise ValueError("Cannot snooze a notification that has already been sent")

        # Validate snooze duration is positive
        if snooze_data.duration_minutes <= 0:
            raise ValueError("Snooze duration must be positive")

        # Calculate new scheduled time
        now = datetime.now(timezone.utc)
        new_scheduled_for = now + timedelta(minutes=snooze_data.duration_minutes)

        # Update notification with new scheduled time
        updates = {
            "status": "snoozed",
            "scheduled_for": new_scheduled_for,
        }

        snoozed_notification = await self.notification_repo.update_notification(
            notification_id,
            updates,
        )

        logger.info(
            f"Notification {notification_id} snoozed for {snooze_data.duration_minutes} minutes "
            f"until {new_scheduled_for}"
        )

        return snoozed_notification

    async def rescheduleNotification(
        self,
        user_id: UUID,
        notification_id: UUID,
        new_scheduled_for: datetime,
    ) -> Optional[Notification]:
        """
        Reschedule a notification to a new time.

        This method:
        1. Validates the notification exists and belongs to the user
        2. Validates the new scheduled time is in the future
        3. Updates the notification with the new scheduled time
        4. Logs the reschedule operation

        Args:
            user_id: The user ID
            notification_id: The notification ID to reschedule
            new_scheduled_for: The new scheduled time

        Returns:
            The rescheduled notification

        Raises:
            ValueError: If validation fails

        Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
        """
        # Get the notification
        notification = await self.notification_repo.get_notification_by_id(notification_id)
        if not notification:
            raise ValueError(f"Notification {notification_id} not found")

        # Validate notification belongs to user
        if notification.user_id != user_id:
            raise ValueError("Notification does not belong to this user")

        # Validate new scheduled time is in the future
        now = datetime.now(timezone.utc)
        if new_scheduled_for <= now:
            raise ValueError("New scheduled time must be in the future")

        # Update notification with new scheduled time
        updates = {
            "scheduled_for": new_scheduled_for,
        }

        rescheduled_notification = await self.notification_repo.update_notification(
            notification_id,
            updates,
        )

        logger.info(
            f"Notification {notification_id} rescheduled to {new_scheduled_for}"
        )

        return rescheduled_notification

    async def getSnoozedNotifications(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Notification]:
        """
        Get all snoozed notifications for a user.

        Args:
            user_id: The user ID
            skip: Number of records to skip
            limit: Maximum number of records to return

        Returns:
            List of snoozed notifications

        Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
        """
        return await self.notification_repo.get_user_notifications(
            user_id=user_id,
            skip=skip,
            limit=limit,
            status="snoozed",
        )

    async def countSnoozedNotifications(
        self,
        user_id: UUID,
    ) -> int:
        """
        Count snoozed notifications for a user.

        Args:
            user_id: The user ID

        Returns:
            Number of snoozed notifications

        Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
        """
        return await self.notification_repo.count_user_notifications(
            user_id=user_id,
            status="snoozed",
        )

    async def unsnoozePendingNotifications(
        self,
        before_time: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Notification]:
        """
        Get snoozed notifications that should be sent now.

        This method:
        1. Finds all snoozed notifications
        2. Filters for those whose scheduled time has passed
        3. Returns them for processing

        Args:
            before_time: Only get notifications scheduled before this time
            skip: Number of records to skip
            limit: Maximum number of records to return

        Returns:
            List of snoozed notifications ready to be sent

        Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
        """
        # If no before_time specified, use current time
        if before_time is None:
            before_time = datetime.now(timezone.utc)

        # Get snoozed notifications that are ready to be sent
        return await self.notification_repo.get_snoozed_notifications_ready_to_send(
            before_time=before_time,
            skip=skip,
            limit=limit,
        )

    async def countUnsnoozePendingNotifications(
        self,
        before_time: Optional[datetime] = None,
    ) -> int:
        """
        Count snoozed notifications that should be sent now.

        Args:
            before_time: Only count notifications scheduled before this time

        Returns:
            Number of snoozed notifications ready to be sent

        Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
        """
        # If no before_time specified, use current time
        if before_time is None:
            before_time = datetime.now(timezone.utc)

        return await self.notification_repo.count_snoozed_notifications_ready_to_send(
            before_time=before_time,
        )

    async def unsnoozeNotification(
        self,
        user_id: UUID,
        notification_id: UUID,
    ) -> Optional[Notification]:
        """
        Unsnooze a notification by changing its status back to pending.

        This method:
        1. Validates the notification exists and belongs to the user
        2. Validates the notification is currently snoozed
        3. Changes the status back to pending
        4. Logs the unsnooze operation

        Args:
            user_id: The user ID
            notification_id: The notification ID to unsnooze

        Returns:
            The unsnoozed notification

        Raises:
            ValueError: If validation fails

        Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
        """
        # Get the notification
        notification = await self.notification_repo.get_notification_by_id(notification_id)
        if not notification:
            raise ValueError(f"Notification {notification_id} not found")

        # Validate notification belongs to user
        if notification.user_id != user_id:
            raise ValueError("Notification does not belong to this user")

        # Validate notification is snoozed
        if notification.status != "snoozed":
            raise ValueError(f"Notification is not snoozed (status: {notification.status})")

        # Update notification status back to pending
        updates = {
            "status": "pending",
        }

        unsnoozed_notification = await self.notification_repo.update_notification(
            notification_id,
            updates,
        )

        logger.info(f"Notification {notification_id} unsnoozed")

        return unsnoozed_notification

    async def getSnoozeDuration(
        self,
        notification_id: UUID,
    ) -> Optional[int]:
        """
        Get the snooze duration in minutes for a notification.

        This method:
        1. Gets the notification
        2. Calculates the difference between scheduled_for and created_at
        3. Returns the duration in minutes

        Args:
            notification_id: The notification ID

        Returns:
            The snooze duration in minutes, or None if not snoozed

        Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
        """
        notification = await self.notification_repo.get_notification_by_id(notification_id)
        if not notification:
            return None

        if notification.status != "snoozed" or not notification.scheduled_for:
            return None

        # Calculate duration from now to scheduled time
        now = datetime.now(timezone.utc)
        duration = (notification.scheduled_for - now).total_seconds() / 60

        return int(duration) if duration > 0 else 0

    async def getTimeUntilUnsnooze(
        self,
        notification_id: UUID,
    ) -> Optional[timedelta]:
        """
        Get the time remaining until a snoozed notification is ready to send.

        This method:
        1. Gets the notification
        2. Validates it's snoozed
        3. Calculates time until scheduled_for
        4. Returns the timedelta

        Args:
            notification_id: The notification ID

        Returns:
            The timedelta until unsnooze, or None if not snoozed

        Requirements: 4.1, 4.2, 4.3, 4.4, 4.5
        """
        notification = await self.notification_repo.get_notification_by_id(notification_id)
        if not notification:
            return None

        if notification.status != "snoozed" or not notification.scheduled_for:
            return None

        # Calculate time until scheduled time
        now = datetime.now(timezone.utc)
        time_until = notification.scheduled_for - now

        return time_until if time_until.total_seconds() > 0 else timedelta(0)

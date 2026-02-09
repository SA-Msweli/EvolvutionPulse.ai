"""Notification retry management service

This service handles retry logic for failed notifications with exponential backoff.

Requirements: 8.1, 8.2, 8.3, 8.4, 8.5
"""

from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID
import logging
import math

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.repositories.notification_repository import NotificationRepository
from app.repositories.notification_history_repository import NotificationHistoryRepository

logger = logging.getLogger(__name__)


class RetryManager:
    """Service for managing notification retry logic with exponential backoff"""

    # Configuration for retry behavior
    MAX_RETRIES = 5
    INITIAL_BACKOFF_SECONDS = 60  # 1 minute
    MAX_BACKOFF_SECONDS = 3600  # 1 hour
    BACKOFF_MULTIPLIER = 2  # Exponential backoff factor

    def __init__(self, db: AsyncSession):
        """Initialize retry manager with database session"""
        self.db = db
        self.notification_repo = NotificationRepository(db)
        self.history_repo = NotificationHistoryRepository(db)

    async def shouldRetry(
        self,
        notification_id: UUID,
    ) -> bool:
        """
        Determine if a notification should be retried.

        This method:
        1. Retrieves the notification
        2. Checks if retry count is below max retries
        3. Returns True if retry is possible (not checking backoff time)

        Note: The backoff time check is done in getRetryableNotifications()
        which is used to find notifications ready to retry NOW.

        A notification can be retried if:
        - It has retry_count > 0 (has been failed before)
        - It has retry_count < MAX_RETRIES (hasn't exceeded max retries)
        - It's in "failed" status (initial failure) OR "pending" status with retry_count > 0 (scheduled for retry)

        Args:
            notification_id: The notification ID

        Returns:
            True if notification can be retried, False otherwise

        Requirements: 8.1, 8.2, 8.3, 8.4, 8.5
        """
        notification = await self.notification_repo.get_notification_by_id(notification_id)

        if not notification:
            logger.warning(f"Notification {notification_id} not found for retry check")
            return False

        # Get current retry count
        current_retry_count = int(notification.retry_count or 0)

        # Check if max retries exceeded
        if current_retry_count >= self.MAX_RETRIES:
            logger.warning(
                f"Notification {notification_id} has exceeded max retries ({current_retry_count}/{self.MAX_RETRIES})"
            )
            return False

        # Check if notification is in a state that can be retried
        # "failed" = initial failure (retry_count > 0)
        # "pending" = scheduled for retry (retry_count > 0)
        # "pending" with retry_count=0 = initial state, not retryable
        if notification.status == "failed" and current_retry_count > 0:
            logger.info(
                f"Notification {notification_id} is eligible for retry "
                f"(attempt {current_retry_count + 1}/{self.MAX_RETRIES})"
            )
            return True
        
        if notification.status == "pending" and current_retry_count > 0:
            logger.info(
                f"Notification {notification_id} is eligible for retry "
                f"(attempt {current_retry_count + 1}/{self.MAX_RETRIES})"
            )
            return True

        logger.debug(f"Notification {notification_id} is not eligible for retry")
        return False

    async def getRetryableNotifications(
        self,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Notification]:
        """
        Get notifications that are ready to be retried.

        This method:
        1. Retrieves pending notifications that were scheduled for retry
        2. Filters by retry count and backoff time
        3. Returns notifications ready for retry NOW

        Note: After scheduleRetry() is called, status changes to "pending" and
        scheduled_for is set to a future time. This method finds notifications
        where scheduled_for is in the past (backoff time has elapsed).

        Args:
            skip: Number of records to skip
            limit: Maximum number of records to return

        Returns:
            List of notifications ready for retry

        Requirements: 8.1, 8.2, 8.3, 8.4, 8.5
        """
        # Get all pending notifications (these are notifications scheduled for retry)
        # Fetch a large batch to ensure we get all retryable notifications
        pending_notifications = await self.notification_repo.get_notifications_by_status(
            status="pending",
            skip=skip,
            limit=max(limit * 5, 100),  # Get more to filter, minimum 100
        )

        retryable = []
        now = datetime.now(timezone.utc)
        
        for notification in pending_notifications:
            # Only consider notifications that have been retried before
            # (retry_count > 0 means it was failed and scheduled for retry)
            if int(notification.retry_count or 0) == 0:
                continue
            
            # Check if notification can be retried (below max retries)
            if not await self.shouldRetry(notification.id):
                continue
            
            # Check if enough time has passed since last attempt (backoff time)
            # If scheduled_for is in the past, it's ready for retry
            if notification.scheduled_for and notification.scheduled_for <= now:
                retryable.append(notification)
                if len(retryable) >= limit:
                    break

        logger.info(f"Found {len(retryable)} notifications ready for retry")
        return retryable

    async def scheduleRetry(
        self,
        notification_id: UUID,
    ) -> Optional[Notification]:
        """
        Schedule a notification for retry.

        This method:
        1. Retrieves the notification
        2. Calculates next retry time using exponential backoff
        3. Updates notification status to 'pending' for retry
        4. Persists the changes

        Args:
            notification_id: The notification ID

        Returns:
            Updated notification, or None if not found

        Raises:
            ValueError: If notification cannot be retried

        Requirements: 8.1, 8.2, 8.3, 8.4, 8.5
        """
        notification = await self.notification_repo.get_notification_by_id(notification_id)

        if not notification:
            logger.warning(f"Notification {notification_id} not found for retry scheduling")
            return None

        # Check if retry is allowed
        if not await self.shouldRetry(notification_id):
            raise ValueError(f"Notification {notification_id} cannot be retried")

        # Calculate next retry time
        next_retry_time = await self._calculateNextRetryTime(notification)

        # Update notification for retry
        updates = {
            "status": "pending",
            "scheduled_for": next_retry_time,
        }

        updated_notification = await self.notification_repo.update_notification(
            notification_id,
            updates,
        )

        logger.info(
            f"Notification {notification_id} scheduled for retry at {next_retry_time} "
            f"(attempt {int(notification.retry_count or 0) + 1}/{self.MAX_RETRIES})"
        )

        return updated_notification

    async def recordRetryAttempt(
        self,
        notification_id: UUID,
        user_id: UUID,
        channel: str,
        success: bool,
        error_message: Optional[str] = None,
    ) -> None:
        """
        Record a retry attempt in notification history.

        This method:
        1. Records the retry attempt in history
        2. Updates delivery status
        3. Logs the attempt

        Args:
            notification_id: The notification ID
            user_id: The user ID
            channel: The channel used for retry
            success: Whether the retry was successful
            error_message: Error message if retry failed

        Requirements: 8.1, 8.2, 8.3, 8.4, 8.5
        """
        notification = await self.notification_repo.get_notification_by_id(notification_id)

        if not notification:
            logger.warning(f"Notification {notification_id} not found for retry recording")
            return

        retry_count = int(notification.retry_count or 0)

        # Record in history
        delivery_status = "delivered" if success else "failed"
        await self.history_repo.create_history(
            notification_id=notification_id,
            user_id=user_id,
            channel=channel,
            delivery_status=delivery_status,
            delivered_at=datetime.now(timezone.utc) if success else None,
            error_message=error_message,
            retry_count=retry_count,
        )

        logger.info(
            f"Recorded retry attempt for notification {notification_id} "
            f"on channel {channel} (attempt {retry_count + 1}): {delivery_status}"
        )

    async def markRetryExhausted(
        self,
        notification_id: UUID,
        final_error_message: str,
    ) -> Optional[Notification]:
        """
        Mark a notification as exhausted (max retries reached).

        This method:
        1. Retrieves the notification
        2. Updates status to 'failed' (permanent)
        3. Logs the exhaustion
        4. Persists the changes

        Args:
            notification_id: The notification ID
            final_error_message: The final error message

        Returns:
            Updated notification, or None if not found

        Requirements: 8.1, 8.2, 8.3, 8.4, 8.5
        """
        notification = await self.notification_repo.get_notification_by_id(notification_id)

        if not notification:
            logger.warning(f"Notification {notification_id} not found for exhaustion marking")
            return None

        retry_count = int(notification.retry_count or 0)

        # Update notification
        updates = {
            "status": "failed",
        }

        # Update delivery status with final error
        delivery_status = notification.delivery_status or {}
        for channel in notification.channels:
            delivery_status[channel] = f"failed after {retry_count} retries: {final_error_message}"

        updates["delivery_status"] = delivery_status

        updated_notification = await self.notification_repo.update_notification(
            notification_id,
            updates,
        )

        logger.error(
            f"Notification {notification_id} exhausted after {retry_count} retries. "
            f"Final error: {final_error_message}"
        )

        return updated_notification

    async def _calculateNextRetryTime(
        self,
        notification: Notification,
    ) -> datetime:
        """
        Calculate the next retry time using exponential backoff.

        This method:
        1. Gets current retry count
        2. Calculates backoff delay using exponential formula
        3. Caps backoff at maximum
        4. Returns the next retry time

        Formula: backoff = min(initial_backoff * (multiplier ^ retry_count), max_backoff)

        Args:
            notification: The notification object

        Returns:
            The datetime for next retry

        Requirements: 8.1, 8.2, 8.3, 8.4, 8.5
        """
        retry_count = int(notification.retry_count or 0)

        # Calculate exponential backoff
        backoff_seconds = self.INITIAL_BACKOFF_SECONDS * (
            self.BACKOFF_MULTIPLIER ** retry_count
        )

        # Cap at maximum backoff
        backoff_seconds = min(backoff_seconds, self.MAX_BACKOFF_SECONDS)

        # Calculate next retry time
        next_retry_time = datetime.now(timezone.utc) + timedelta(seconds=backoff_seconds)

        logger.debug(
            f"Calculated next retry time for notification {notification.id}: "
            f"backoff={backoff_seconds}s, next_retry={next_retry_time}"
        )

        return next_retry_time

    async def getRetryStats(
        self,
        user_id: Optional[UUID] = None,
    ) -> dict:
        """
        Get retry statistics.

        This method:
        1. Counts failed notifications
        2. Counts notifications by retry count
        3. Returns statistics

        Args:
            user_id: Optional user ID to filter by

        Returns:
            Dictionary with retry statistics

        Requirements: 8.1, 8.2, 8.3, 8.4, 8.5
        """
        # Get all failed notifications
        failed_notifications = await self.notification_repo.get_notifications_by_status(
            status="failed",
            skip=0,
            limit=10000,
        )

        # Filter by user if provided
        if user_id:
            failed_notifications = [
                n for n in failed_notifications if n.user_id == user_id
            ]

        # Calculate statistics
        total_failed = len(failed_notifications)
        retry_count_distribution = {}
        retryable_count = 0

        for notification in failed_notifications:
            retry_count = int(notification.retry_count or 0)
            retry_count_distribution[retry_count] = (
                retry_count_distribution.get(retry_count, 0) + 1
            )

            if await self.shouldRetry(notification.id):
                retryable_count += 1

        stats = {
            "total_failed": total_failed,
            "retryable": retryable_count,
            "exhausted": total_failed - retryable_count,
            "retry_count_distribution": retry_count_distribution,
            "max_retries": self.MAX_RETRIES,
            "initial_backoff_seconds": self.INITIAL_BACKOFF_SECONDS,
            "max_backoff_seconds": self.MAX_BACKOFF_SECONDS,
        }

        logger.info(f"Retry statistics: {stats}")
        return stats

    async def resetNotificationForRetry(
        self,
        notification_id: UUID,
    ) -> Optional[Notification]:
        """
        Reset a notification's retry count for manual retry.

        This method:
        1. Retrieves the notification
        2. Resets retry count to 0
        3. Sets status to 'pending'
        4. Persists the changes

        Args:
            notification_id: The notification ID

        Returns:
            Updated notification, or None if not found

        Requirements: 8.1, 8.2, 8.3, 8.4, 8.5
        """
        notification = await self.notification_repo.get_notification_by_id(notification_id)

        if not notification:
            logger.warning(f"Notification {notification_id} not found for retry reset")
            return None

        # Reset retry count and status
        updates = {
            "retry_count": "0",
            "status": "pending",
            "scheduled_for": datetime.now(timezone.utc),
        }

        updated_notification = await self.notification_repo.update_notification(
            notification_id,
            updates,
        )

        logger.info(f"Notification {notification_id} reset for retry")

        return updated_notification

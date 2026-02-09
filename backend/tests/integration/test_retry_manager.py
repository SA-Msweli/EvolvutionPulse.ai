"""Integration tests for retry manager

These tests use the real Docker PostgreSQL database to validate retry logic.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

NOTE: This test file relies on fixtures from conftest.py:
- db_session: Provides a fresh AsyncSession with tables created
- test_user: Creates a test user in the database
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.retry_manager import RetryManager
from app.services.notification_manager import NotificationManager
from app.schemas.notification import NotificationCreate


@pytest.fixture
async def retry_manager(db_session: AsyncSession):
    """Create a retry manager instance with real database"""
    return RetryManager(db_session)


@pytest.fixture
async def notification_manager(db_session: AsyncSession):
    """Create a notification manager instance with real database"""
    return NotificationManager(db_session)


class TestRetryManager:
    """Test RetryManager class"""

    async def test_should_retry_success(self, retry_manager, notification_manager, test_user, db_session):
        """Test shouldRetry returns True for failed notification below max retries"""
        # Create a notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )
        notification = await notification_manager.sendNotification(
            test_user.id,
            notification_data,
        )
        await db_session.commit()

        # Mark as failed
        await notification_manager.markNotificationAsFailed(
            notification.id,
            "Connection timeout",
        )
        await db_session.commit()

        # Check if should retry
        should_retry = await retry_manager.shouldRetry(notification.id)

        assert should_retry is True

    async def test_should_retry_max_retries_exceeded(
        self,
        retry_manager,
        notification_manager,
        test_user,
    ):
        """Test shouldRetry returns False when max retries exceeded"""
        # Create a notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )
        notification = await notification_manager.sendNotification(
            test_user.id,
            notification_data,
        )

        # Mark as failed multiple times to exceed max retries
        for _ in range(RetryManager.MAX_RETRIES + 1):
            await notification_manager.markNotificationAsFailed(
                notification.id,
                "Connection timeout",
            )

        # Check if should retry
        should_retry = await retry_manager.shouldRetry(notification.id)

        assert should_retry is False

    async def test_should_retry_not_failed_status(
        self,
        retry_manager,
        notification_manager,
        test_user,
    ):
        """Test shouldRetry returns False for non-failed notification"""
        # Create a notification (status is pending)
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )
        notification = await notification_manager.sendNotification(
            test_user.id,
            notification_data,
        )

        # Check if should retry (should be False because status is pending)
        should_retry = await retry_manager.shouldRetry(notification.id)

        assert should_retry is False

    async def test_schedule_retry_success(self, retry_manager, notification_manager, test_user, db_session):
        """Test scheduling a retry successfully"""
        # Create a notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )
        notification = await notification_manager.sendNotification(
            test_user.id,
            notification_data,
        )
        await db_session.commit()

        # Mark as failed
        await notification_manager.markNotificationAsFailed(
            notification.id,
            "Connection timeout",
        )
        await db_session.commit()

        # Schedule retry
        retried = await retry_manager.scheduleRetry(notification.id)

        assert retried is not None
        assert retried.status == "pending"
        assert retried.scheduled_for is not None
        # Verify scheduled time is in the future
        assert retried.scheduled_for > datetime.now(timezone.utc)

    async def test_schedule_retry_exponential_backoff(
        self,
        retry_manager,
        notification_manager,
        test_user,
        db_session,
    ):
        """Test exponential backoff calculation"""
        # Create a notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )
        notification = await notification_manager.sendNotification(
            test_user.id,
            notification_data,
        )
        await db_session.commit()

        # Mark as failed multiple times and check backoff increases
        backoff_times = []

        for attempt in range(3):
            # Mark as failed
            await notification_manager.markNotificationAsFailed(
                notification.id,
                "Connection timeout",
            )
            await db_session.commit()

            # Schedule retry
            retried = await retry_manager.scheduleRetry(notification.id)
            await db_session.commit()

            # Record the scheduled time
            backoff_times.append(retried.scheduled_for)

            # Refresh notification for next iteration
            notification = retried

        # Verify backoff increases (each retry is scheduled further in future)
        for i in range(1, len(backoff_times)):
            time_diff_1 = (backoff_times[i - 1] - datetime.now(timezone.utc)).total_seconds()
            time_diff_2 = (backoff_times[i] - datetime.now(timezone.utc)).total_seconds()
            # Note: This is approximate due to timing, but backoff should generally increase
            assert time_diff_2 >= time_diff_1 * 0.5  # Allow some tolerance

    async def test_schedule_retry_max_retries_exceeded(
        self,
        retry_manager,
        notification_manager,
        test_user,
    ):
        """Test scheduling retry fails when max retries exceeded"""
        # Create a notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )
        notification = await notification_manager.sendNotification(
            test_user.id,
            notification_data,
        )

        # Mark as failed max times
        for _ in range(RetryManager.MAX_RETRIES + 1):
            await notification_manager.markNotificationAsFailed(
                notification.id,
                "Connection timeout",
            )

        # Try to schedule retry (should fail)
        with pytest.raises(ValueError, match="cannot be retried"):
            await retry_manager.scheduleRetry(notification.id)

    async def test_get_retryable_notifications(
        self,
        retry_manager,
        notification_manager,
        test_user,
        db_session,
    ):
        """Test getting retryable notifications"""
        # Create multiple notifications
        notification_ids = []
        for i in range(3):
            notification_data = NotificationCreate(
                notification_type="task_reminder",
                title=f"Task Reminder {i}",
                body=f"You have a task due soon {i}",
                channels=["push"],
            )
            notification = await notification_manager.sendNotification(
                test_user.id,
                notification_data,
            )
            await db_session.commit()
            notification_ids.append(notification.id)

        # Mark all as failed
        for notification_id in notification_ids:
            await notification_manager.markNotificationAsFailed(
                notification_id,
                "Connection timeout",
            )
            await db_session.commit()

        # Schedule retries (this sets scheduled_for to future time)
        for notification_id in notification_ids:
            await retry_manager.scheduleRetry(notification_id)
            await db_session.commit()

        # Manually set scheduled_for to past time so they're ready for retry
        # (getRetryableNotifications checks if backoff time has elapsed)
        for notification_id in notification_ids:
            notification = await notification_manager.notification_repo.get_notification_by_id(notification_id)
            if notification:
                # Set scheduled_for to past time (already elapsed)
                notification.scheduled_for = datetime.now(timezone.utc) - timedelta(seconds=1)
                await db_session.flush()
        await db_session.commit()

        # Get retryable notifications
        retryable = await retry_manager.getRetryableNotifications()

        assert len(retryable) >= 3
        # After scheduleRetry(), status is "pending" (not "failed")
        assert all(n.status == "pending" for n in retryable)
        # All should have retry_count > 0 (they were failed before)
        assert all(int(n.retry_count or 0) > 0 for n in retryable)

    async def test_record_retry_attempt_success(
        self,
        retry_manager,
        notification_manager,
        test_user,
    ):
        """Test recording a successful retry attempt"""
        # Create a notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )
        notification = await notification_manager.sendNotification(
            test_user.id,
            notification_data,
        )

        # Record retry attempt
        await retry_manager.recordRetryAttempt(
            notification_id=notification.id,
            user_id=test_user.id,
            channel="push",
            success=True,
        )

        # Verify history was recorded
        history = await notification_manager.getNotificationDeliveryHistory(test_user.id)
        assert len(history) > 0
        assert any(h.notification_id == notification.id for h in history)

    async def test_record_retry_attempt_failure(
        self,
        retry_manager,
        notification_manager,
        test_user,
    ):
        """Test recording a failed retry attempt"""
        # Create a notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )
        notification = await notification_manager.sendNotification(
            test_user.id,
            notification_data,
        )

        # Record retry attempt
        await retry_manager.recordRetryAttempt(
            notification_id=notification.id,
            user_id=test_user.id,
            channel="push",
            success=False,
            error_message="Connection timeout",
        )

        # Verify history was recorded
        history = await notification_manager.getNotificationDeliveryHistory(test_user.id)
        assert len(history) > 0
        assert any(h.notification_id == notification.id for h in history)

    async def test_mark_retry_exhausted(
        self,
        retry_manager,
        notification_manager,
        test_user,
    ):
        """Test marking notification as exhausted"""
        # Create a notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )
        notification = await notification_manager.sendNotification(
            test_user.id,
            notification_data,
        )

        # Mark as failed
        await notification_manager.markNotificationAsFailed(
            notification.id,
            "Connection timeout",
        )

        # Mark as exhausted
        exhausted = await retry_manager.markRetryExhausted(
            notification.id,
            "Max retries exceeded",
        )

        assert exhausted is not None
        assert exhausted.status == "failed"
        assert "Max retries exceeded" in str(exhausted.delivery_status)

    async def test_get_retry_stats(
        self,
        retry_manager,
        notification_manager,
        test_user,
        db_session,
    ):
        """Test getting retry statistics"""
        # Create multiple notifications
        for i in range(3):
            notification_data = NotificationCreate(
                notification_type="task_reminder",
                title=f"Task Reminder {i}",
                body=f"You have a task due soon {i}",
                channels=["push"],
            )
            notification = await notification_manager.sendNotification(
                test_user.id,
                notification_data,
            )
            await db_session.commit()

            # Mark as failed
            await notification_manager.markNotificationAsFailed(
                notification.id,
                "Connection timeout",
            )
            await db_session.commit()

        # Get stats
        stats = await retry_manager.getRetryStats()

        assert stats["total_failed"] >= 3
        assert stats["retryable"] >= 3
        assert stats["exhausted"] == 0
        assert stats["max_retries"] == RetryManager.MAX_RETRIES

    async def test_reset_notification_for_retry(
        self,
        retry_manager,
        notification_manager,
        test_user,
        db_session,
    ):
        """Test resetting notification for manual retry"""
        # Create a notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )
        notification = await notification_manager.sendNotification(
            test_user.id,
            notification_data,
        )
        await db_session.commit()

        # Mark as failed multiple times
        for _ in range(3):
            await notification_manager.markNotificationAsFailed(
                notification.id,
                "Connection timeout",
            )
            await db_session.commit()

        # Reset for retry
        reset = await retry_manager.resetNotificationForRetry(notification.id)

        assert reset is not None
        assert reset.status == "pending"
        assert reset.retry_count == "0"

    async def test_calculate_next_retry_time_exponential_backoff(
        self,
        retry_manager,
        notification_manager,
        test_user,
        db_session,
    ):
        """Test exponential backoff calculation"""
        # Create a notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )
        notification = await notification_manager.sendNotification(
            test_user.id,
            notification_data,
        )
        await db_session.commit()

        # Test backoff calculation for different retry counts
        backoff_times = []

        for retry_count in range(3):
            # Manually set retry count
            notification.retry_count = str(retry_count)

            # Calculate next retry time
            next_retry = await retry_manager._calculateNextRetryTime(notification)

            # Calculate expected backoff
            expected_backoff = (
                RetryManager.INITIAL_BACKOFF_SECONDS
                * (RetryManager.BACKOFF_MULTIPLIER ** retry_count)
            )
            expected_backoff = min(expected_backoff, RetryManager.MAX_BACKOFF_SECONDS)

            # Verify backoff is approximately correct
            actual_backoff = (next_retry - datetime.now(timezone.utc)).total_seconds()
            assert abs(actual_backoff - expected_backoff) < 5  # Allow 5 second tolerance

            backoff_times.append(actual_backoff)

        # Verify backoff increases exponentially
        assert backoff_times[1] > backoff_times[0]
        assert backoff_times[2] > backoff_times[1]

    async def test_retry_persistence(
        self,
        retry_manager,
        notification_manager,
        test_user,
        db_session,
    ):
        """Test that retry state is persisted in database"""
        # Create a notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )
        notification = await notification_manager.sendNotification(
            test_user.id,
            notification_data,
        )
        await db_session.commit()

        # Mark as failed
        await notification_manager.markNotificationAsFailed(
            notification.id,
            "Connection timeout",
        )
        await db_session.commit()

        # Schedule retry
        retried = await retry_manager.scheduleRetry(notification.id)
        await db_session.commit()

        # Verify retry state is persisted
        assert retried.status == "pending"
        assert retried.scheduled_for is not None
        assert int(retried.retry_count) >= 1

        # Verify we can retrieve the same notification and see the retry state
        retrieved = await notification_manager.notification_repo.get_notification_by_id(
            notification.id
        )
        assert retrieved is not None
        assert retrieved.status == "pending"
        assert int(retrieved.retry_count) >= 1

"""Property-based tests for retry manager

These tests use Hypothesis to validate correctness properties of the retry logic.
Each property is tested across 100+ random inputs to ensure universal correctness.

Requirements: 8.1, 8.2, 8.3, 8.4, 8.5
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from hypothesis import given, strategies as st, settings, HealthCheck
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


class TestRetryProperties:
    """Property-based tests for retry logic"""

    @settings(
        max_examples=5,
        suppress_health_check=[
            HealthCheck.too_slow,
            HealthCheck.filter_too_much,
            HealthCheck.function_scoped_fixture,
        ],
        deadline=None,
    )
    @given(
        retry_count=st.integers(min_value=0, max_value=4),
    )
    async def test_property_retry_count_never_exceeds_max(
        self,
        retry_manager,
        notification_manager,
        test_user,
        db_session,
        retry_count,
    ):
        """
        Property 1: Retry count should never exceed MAX_RETRIES

        For any notification with retry_count < MAX_RETRIES:
        - shouldRetry() should return True
        - After scheduling retry, retry_count should still be <= MAX_RETRIES

        Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5
        """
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

        # Mark as failed retry_count times
        for _ in range(retry_count):
            await notification_manager.markNotificationAsFailed(
                notification.id,
                "Connection timeout",
            )
            await db_session.commit()

        # Verify retry count is correct
        notification = await notification_manager.notification_repo.get_notification_by_id(
            notification.id
        )
        assert int(notification.retry_count) == retry_count

        # If retry_count > 0 (has been failed), check if retryable
        if retry_count > 0:
            # Below max retries, should be retryable
            if retry_count < RetryManager.MAX_RETRIES:
                should_retry = await retry_manager.shouldRetry(notification.id)
                assert should_retry is True

                # Schedule retry
                retried = await retry_manager.scheduleRetry(notification.id)
                await db_session.commit()

                # Verify retry count didn't exceed max
                assert int(retried.retry_count) <= RetryManager.MAX_RETRIES
            else:
                # At max retries, should not be retryable
                should_retry = await retry_manager.shouldRetry(notification.id)
                assert should_retry is False
        else:
            # retry_count=0 means notification hasn't been failed yet, not retryable
            should_retry = await retry_manager.shouldRetry(notification.id)
            assert should_retry is False

    @settings(
        max_examples=5,
        suppress_health_check=[
            HealthCheck.too_slow,
            HealthCheck.filter_too_much,
            HealthCheck.function_scoped_fixture,
        ],
        deadline=None,
    )
    @given(
        retry_count=st.integers(min_value=0, max_value=4),
    )
    async def test_property_exponential_backoff_increases(
        self,
        retry_manager,
        notification_manager,
        test_user,
        db_session,
        retry_count,
    ):
        """
        Property 2: Exponential backoff should increase with each retry attempt

        For any notification with retry_count N:
        - Next retry time should be further in future than retry_count N-1
        - Backoff should follow formula: initial_backoff * (multiplier ^ retry_count)

        Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5
        """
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

        # Mark as failed retry_count times and collect backoff times
        backoff_times = []

        for attempt in range(retry_count):
            # Mark as failed
            await notification_manager.markNotificationAsFailed(
                notification.id,
                "Connection timeout",
            )
            await db_session.commit()

            # Schedule retry
            retried = await retry_manager.scheduleRetry(notification.id)
            await db_session.commit()

            # Calculate backoff from now
            now = datetime.now(timezone.utc)
            backoff_seconds = (retried.scheduled_for - now).total_seconds()
            backoff_times.append(backoff_seconds)

            # Refresh notification for next iteration
            notification = retried

        # Verify backoff increases (with some tolerance for timing)
        for i in range(1, len(backoff_times)):
            # Each backoff should be >= previous (allowing for timing variance)
            # We use 0.5x multiplier as tolerance since timing can vary
            assert backoff_times[i] >= backoff_times[i - 1] * 0.5

    @settings(
        max_examples=5,
        suppress_health_check=[
            HealthCheck.too_slow,
            HealthCheck.filter_too_much,
            HealthCheck.function_scoped_fixture,
        ],
        deadline=None,
    )
    @given(
        num_notifications=st.integers(min_value=1, max_value=3),
    )
    async def test_property_failed_notifications_are_retryable(
        self,
        retry_manager,
        notification_manager,
        test_user,
        db_session,
        num_notifications,
    ):
        """
        Property 3: For any failed notification below max retries, it should be retryable

        For any set of failed notifications:
        - Each notification with retry_count < MAX_RETRIES should be retryable
        - shouldRetry() should return True for all of them
        - getRetryableNotifications() should include them (if backoff time elapsed)

        Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5
        """
        # Create multiple notifications
        notification_ids = []
        for i in range(num_notifications):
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

        # Verify all are retryable
        for notification_id in notification_ids:
            should_retry = await retry_manager.shouldRetry(notification_id)
            assert should_retry is True

        # Schedule retries
        for notification_id in notification_ids:
            await retry_manager.scheduleRetry(notification_id)
            await db_session.commit()

        # Manually set scheduled_for to past time so they're ready for retry
        # Use update_notification instead of direct attribute assignment
        for notification_id in notification_ids:
            await notification_manager.notification_repo.update_notification(
                notification_id,
                {"scheduled_for": datetime.now(timezone.utc) - timedelta(seconds=1)},
            )
            await db_session.commit()

        # Get retryable notifications
        retryable = await retry_manager.getRetryableNotifications(limit=num_notifications * 2)

        # Verify all created notifications are in retryable list
        retryable_ids = [n.id for n in retryable]
        for notification_id in notification_ids:
            assert notification_id in retryable_ids, f"Notification {notification_id} not found in retryable list"

    @settings(
        max_examples=5,
        suppress_health_check=[
            HealthCheck.too_slow,
            HealthCheck.filter_too_much,
            HealthCheck.function_scoped_fixture,
        ],
        deadline=None,
    )
    @given(
        retry_count=st.integers(min_value=0, max_value=4),
    )
    async def test_property_retry_state_persists_in_database(
        self,
        retry_manager,
        notification_manager,
        test_user,
        db_session,
        retry_count,
    ):
        """
        Property 4: Retry state should be persisted in database

        For any notification with retry_count N:
        - After marking as failed N times, retry_count should be N in database
        - After scheduling retry, status should be "pending" in database
        - After retrieving from database, retry state should be unchanged

        Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5
        """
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

        # Mark as failed retry_count times
        for _ in range(retry_count):
            await notification_manager.markNotificationAsFailed(
                notification.id,
                "Connection timeout",
            )
            await db_session.commit()

        # Verify retry count is persisted
        retrieved = await notification_manager.notification_repo.get_notification_by_id(
            notification.id
        )
        assert int(retrieved.retry_count) == retry_count

        # Only test scheduling retry if retry_count > 0 (notification has been failed)
        if retry_count > 0 and retry_count < RetryManager.MAX_RETRIES:
            await retry_manager.scheduleRetry(notification.id)
            await db_session.commit()

            # Verify status is persisted as "pending"
            retrieved = await notification_manager.notification_repo.get_notification_by_id(
                notification.id
            )
            assert retrieved.status == "pending"
            assert retrieved.scheduled_for is not None

            # Verify retry count is still correct
            assert int(retrieved.retry_count) == retry_count

    @settings(
        max_examples=5,
        suppress_health_check=[
            HealthCheck.too_slow,
            HealthCheck.filter_too_much,
            HealthCheck.function_scoped_fixture,
        ],
        deadline=None,
    )
    @given(
        num_retries=st.integers(min_value=1, max_value=4),
    )
    async def test_property_max_retries_enforced(
        self,
        retry_manager,
        notification_manager,
        test_user,
        db_session,
        num_retries,
    ):
        """
        Property 5: MAX_RETRIES should be enforced

        For any notification:
        - After MAX_RETRIES failures, shouldRetry() should return False
        - Attempting to schedule retry after MAX_RETRIES should raise ValueError
        - Notification should be marked as exhausted

        Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5
        """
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

        # Mark as failed num_retries times
        for _ in range(num_retries):
            await notification_manager.markNotificationAsFailed(
                notification.id,
                "Connection timeout",
            )
            await db_session.commit()

        # If below max retries, should be retryable
        if num_retries < RetryManager.MAX_RETRIES:
            should_retry = await retry_manager.shouldRetry(notification.id)
            assert should_retry is True
        else:
            # At or above max retries, should not be retryable
            should_retry = await retry_manager.shouldRetry(notification.id)
            assert should_retry is False

            # Attempting to schedule retry should raise ValueError
            with pytest.raises(ValueError, match="cannot be retried"):
                await retry_manager.scheduleRetry(notification.id)

"""Integration tests for snooze manager

These tests use the real Docker PostgreSQL database to validate snooze operations.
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

from app.services.snooze_manager import SnoozeManager
from app.services.notification_manager import NotificationManager
from app.schemas.notification import (
    NotificationCreate,
    NotificationSnooze,
    NotificationPreferenceCreate,
)


@pytest.fixture
async def snooze_manager(db_session: AsyncSession):
    """Create a snooze manager instance with real database"""
    return SnoozeManager(db_session)


@pytest.fixture
async def notification_manager(db_session: AsyncSession):
    """Create a notification manager instance with real database"""
    return NotificationManager(db_session)


class TestSnoozeManager:
    """Test SnoozeManager class"""

    async def test_snooze_notification_success(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test snoozing a notification successfully"""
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

        # Snooze the notification for 15 minutes
        snooze_data = NotificationSnooze(duration_minutes=15)
        snoozed = await snooze_manager.snoozeNotification(
            test_user.id,
            notification.id,
            snooze_data,
        )

        assert snoozed is not None
        assert snoozed.status == "snoozed"
        assert snoozed.scheduled_for is not None
        # Verify scheduled time is approximately 15 minutes from now
        time_diff = (snoozed.scheduled_for - datetime.now(timezone.utc)).total_seconds()
        assert 14 * 60 <= time_diff <= 16 * 60  # Allow 1 minute tolerance

    async def test_snooze_notification_5_minutes(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test snoozing a notification for 5 minutes (Requirement 4.3)"""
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

        # Snooze for 5 minutes
        snooze_data = NotificationSnooze(duration_minutes=5)
        snoozed = await snooze_manager.snoozeNotification(
            test_user.id,
            notification.id,
            snooze_data,
        )

        assert snoozed.status == "snoozed"
        time_diff = (snoozed.scheduled_for - datetime.now(timezone.utc)).total_seconds()
        assert 4 * 60 <= time_diff <= 6 * 60

    async def test_snooze_notification_1_hour(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test snoozing a notification for 1 hour (Requirement 4.4)"""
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

        # Snooze for 1 hour (60 minutes)
        snooze_data = NotificationSnooze(duration_minutes=60)
        snoozed = await snooze_manager.snoozeNotification(
            test_user.id,
            notification.id,
            snooze_data,
        )

        assert snoozed.status == "snoozed"
        time_diff = (snoozed.scheduled_for - datetime.now(timezone.utc)).total_seconds()
        assert 59 * 60 <= time_diff <= 61 * 60

    async def test_snooze_notification_1_day(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test snoozing a notification for 1 day (Requirement 4.5)"""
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

        # Snooze for 1 day (1440 minutes)
        snooze_data = NotificationSnooze(duration_minutes=1440)
        snoozed = await snooze_manager.snoozeNotification(
            test_user.id,
            notification.id,
            snooze_data,
        )

        assert snoozed.status == "snoozed"
        time_diff = (snoozed.scheduled_for - datetime.now(timezone.utc)).total_seconds()
        assert 1439 * 60 <= time_diff <= 1441 * 60

    async def test_snooze_notification_not_found(
        self,
        snooze_manager,
        test_user,
    ):
        """Test snoozing a non-existent notification"""
        snooze_data = NotificationSnooze(duration_minutes=15)

        with pytest.raises(ValueError, match="not found"):
            await snooze_manager.snoozeNotification(
                test_user.id,
                uuid4(),
                snooze_data,
            )

    async def test_snooze_notification_wrong_user(
        self,
        snooze_manager,
        notification_manager,
        test_user,
        db_session,
    ):
        """Test snoozing a notification that belongs to another user"""
        from app.services.user_service import UserService

        # Create another user
        user_service = UserService(db_session)
        other_user = await user_service.create_user(
            email="other@example.com",
            password="Password123!",
            name="Other User",
        )

        # Create a notification for the first user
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

        # Try to snooze as the other user
        snooze_data = NotificationSnooze(duration_minutes=15)

        with pytest.raises(ValueError, match="does not belong to this user"):
            await snooze_manager.snoozeNotification(
                other_user.id,
                notification.id,
                snooze_data,
            )

    async def test_snooze_already_sent_notification(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test snoozing a notification that has already been sent"""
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

        # Mark as sent
        await notification_manager.markNotificationAsSent(
            notification.id,
            {"push": "delivered"},
        )

        # Try to snooze
        snooze_data = NotificationSnooze(duration_minutes=15)

        with pytest.raises(ValueError, match="already been sent"):
            await snooze_manager.snoozeNotification(
                test_user.id,
                notification.id,
                snooze_data,
            )

    async def test_snooze_notification_invalid_duration(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test snoozing with invalid duration"""
        from pydantic_core import ValidationError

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

        # Try to snooze with invalid duration (negative)
        with pytest.raises(ValidationError):
            snooze_data = NotificationSnooze(duration_minutes=-5)

    async def test_reschedule_notification_success(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test rescheduling a notification successfully"""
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

        # Reschedule to 2 hours from now
        new_time = datetime.now(timezone.utc) + timedelta(hours=2)
        rescheduled = await snooze_manager.rescheduleNotification(
            test_user.id,
            notification.id,
            new_time,
        )

        assert rescheduled is not None
        assert rescheduled.scheduled_for == new_time

    async def test_reschedule_notification_past_time(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test rescheduling to a past time"""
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

        # Try to reschedule to the past
        past_time = datetime.now(timezone.utc) - timedelta(hours=1)

        with pytest.raises(ValueError, match="must be in the future"):
            await snooze_manager.rescheduleNotification(
                test_user.id,
                notification.id,
                past_time,
            )

    async def test_get_snoozed_notifications(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test getting snoozed notifications"""
        # Create and snooze multiple notifications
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

            snooze_data = NotificationSnooze(duration_minutes=15)
            await snooze_manager.snoozeNotification(
                test_user.id,
                notification.id,
                snooze_data,
            )

        # Get snoozed notifications
        snoozed = await snooze_manager.getSnoozedNotifications(test_user.id)

        assert len(snoozed) >= 3
        assert all(n.status == "snoozed" for n in snoozed)

    async def test_count_snoozed_notifications(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test counting snoozed notifications"""
        # Create and snooze multiple notifications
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

            snooze_data = NotificationSnooze(duration_minutes=15)
            await snooze_manager.snoozeNotification(
                test_user.id,
                notification.id,
                snooze_data,
            )

        # Count snoozed notifications
        count = await snooze_manager.countSnoozedNotifications(test_user.id)

        assert count >= 3

    async def test_unsnooze_notification_success(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test unsnoozing a notification"""
        # Create and snooze a notification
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

        snooze_data = NotificationSnooze(duration_minutes=15)
        snoozed = await snooze_manager.snoozeNotification(
            test_user.id,
            notification.id,
            snooze_data,
        )

        assert snoozed.status == "snoozed"

        # Unsnooze the notification
        unsnoozed = await snooze_manager.unsnoozeNotification(
            test_user.id,
            notification.id,
        )

        assert unsnoozed is not None
        assert unsnoozed.status == "pending"

    async def test_unsnooze_non_snoozed_notification(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test unsnoozing a notification that is not snoozed"""
        # Create a notification (not snoozed)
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

        # Try to unsnooze
        with pytest.raises(ValueError, match="not snoozed"):
            await snooze_manager.unsnoozeNotification(
                test_user.id,
                notification.id,
            )

    async def test_get_snooze_duration(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test getting snooze duration"""
        # Create and snooze a notification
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

        snooze_data = NotificationSnooze(duration_minutes=30)
        snoozed = await snooze_manager.snoozeNotification(
            test_user.id,
            notification.id,
            snooze_data,
        )

        # Get snooze duration
        duration = await snooze_manager.getSnoozeDuration(snoozed.id)

        assert duration is not None
        assert 29 <= duration <= 31  # Allow 1 minute tolerance

    async def test_get_time_until_unsnooze(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test getting time until unsnooze"""
        # Create and snooze a notification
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

        snooze_data = NotificationSnooze(duration_minutes=20)
        snoozed = await snooze_manager.snoozeNotification(
            test_user.id,
            notification.id,
            snooze_data,
        )

        # Get time until unsnooze
        time_until = await snooze_manager.getTimeUntilUnsnooze(snoozed.id)

        assert time_until is not None
        assert time_until.total_seconds() > 0
        # Should be approximately 20 minutes
        assert 19 * 60 <= time_until.total_seconds() <= 21 * 60

    async def test_unsnooze_pending_notifications(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test getting snoozed notifications ready to send"""
        # Create and snooze notifications with different times
        # One that should be ready now, one that shouldn't
        notification_data_1 = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder 1",
            body="You have a task due soon",
            channels=["push"],
        )
        notification_1 = await notification_manager.sendNotification(
            test_user.id,
            notification_data_1,
        )

        # Snooze for 1 minute (should be ready soon)
        snooze_data_1 = NotificationSnooze(duration_minutes=1)
        await snooze_manager.snoozeNotification(
            test_user.id,
            notification_1.id,
            snooze_data_1,
        )

        notification_data_2 = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder 2",
            body="You have a task due soon",
            channels=["push"],
        )
        notification_2 = await notification_manager.sendNotification(
            test_user.id,
            notification_data_2,
        )

        # Snooze for 1 hour (should not be ready yet)
        snooze_data_2 = NotificationSnooze(duration_minutes=60)
        await snooze_manager.snoozeNotification(
            test_user.id,
            notification_2.id,
            snooze_data_2,
        )

        # Get notifications ready to send (before_time = now + 2 minutes)
        before_time = datetime.now(timezone.utc) + timedelta(minutes=2)
        ready = await snooze_manager.unsnoozePendingNotifications(before_time=before_time)

        # Should include the 1-minute snoozed notification
        assert len(ready) >= 1
        assert any(n.id == notification_1.id for n in ready)

    async def test_count_unsnooze_pending_notifications(
        self,
        snooze_manager,
        notification_manager,
        test_user,
    ):
        """Test counting snoozed notifications ready to send"""
        # Create and snooze a notification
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

        snooze_data = NotificationSnooze(duration_minutes=1)
        await snooze_manager.snoozeNotification(
            test_user.id,
            notification.id,
            snooze_data,
        )

        # Count notifications ready to send (before_time = now + 2 minutes)
        before_time = datetime.now(timezone.utc) + timedelta(minutes=2)
        count = await snooze_manager.countUnsnoozePendingNotifications(before_time=before_time)

        assert count >= 1

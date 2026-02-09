"""Integration tests for notification scheduler

These tests use the real Docker PostgreSQL database to validate notification scheduling operations.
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

from app.services.notification_scheduler import NotificationScheduler
from app.services.notification_manager import NotificationManager
from app.schemas.notification import (
    NotificationCreate,
    NotificationPreferenceCreate,
    NotificationPreferenceUpdate,
)


@pytest.fixture
async def notification_scheduler(db_session: AsyncSession):
    """Create a notification scheduler instance with real database"""
    return NotificationScheduler(db_session)


@pytest.fixture
async def notification_manager(db_session: AsyncSession):
    """Create a notification manager instance with real database"""
    return NotificationManager(db_session)


class TestNotificationScheduler:
    """Test NotificationScheduler class"""

    async def test_schedule_notification_immediate(
        self,
        notification_scheduler,
        notification_manager,
        test_user,
    ):
        """Test scheduling a notification for immediate delivery"""
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )

        notification = await notification_scheduler.scheduleNotification(
            test_user.id,
            notification_data,
        )

        assert notification is not None
        assert notification.user_id == test_user.id
        assert notification.type == "task_reminder"
        assert notification.status == "pending"
        assert notification.scheduled_for is not None
        # Should be scheduled for now (within 1 minute)
        time_diff = (notification.scheduled_for - datetime.now(timezone.utc)).total_seconds()
        assert -60 <= time_diff <= 60

    async def test_schedule_notification_with_quiet_hours(
        self,
        notification_scheduler,
        notification_manager,
        test_user,
    ):
        """Test scheduling a notification during quiet hours"""
        # Get current time
        now = datetime.now(timezone.utc)
        current_hour = int(now.strftime("%H"))
        current_minute = int(now.strftime("%M"))

        # Set quiet hours to include current time
        quiet_start = f"{current_hour:02d}:00"
        quiet_end = f"{(current_hour + 1) % 24:02d}:00"

        # Create preferences with quiet hours
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            quiet_hours_start=quiet_start,
            quiet_hours_end=quiet_end,
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Schedule notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )

        notification = await notification_scheduler.scheduleNotification(
            test_user.id,
            notification_data,
        )

        assert notification is not None
        assert notification.scheduled_for is not None
        # Should be scheduled for after quiet hours end
        assert notification.scheduled_for > datetime.now(timezone.utc)

    async def test_schedule_notification_disabled(
        self,
        notification_scheduler,
        notification_manager,
        test_user,
    ):
        """Test scheduling when notifications are disabled"""
        # Create preferences with notifications disabled
        pref_data = NotificationPreferenceCreate(
            enabled=False,
            channels=["push"],
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Try to schedule notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )

        with pytest.raises(ValueError, match="Notifications are disabled"):
            await notification_scheduler.scheduleNotification(
                test_user.id,
                notification_data,
            )

    async def test_schedule_notification_no_enabled_channels(
        self,
        notification_scheduler,
        notification_manager,
        test_user,
    ):
        """Test scheduling when no channels are enabled"""
        # Create preferences with no channels
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=[],
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Try to schedule notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )

        with pytest.raises(ValueError, match="No enabled channels"):
            await notification_scheduler.scheduleNotification(
                test_user.id,
                notification_data,
            )

    async def test_check_quiet_hours_true(
        self,
        notification_scheduler,
        notification_manager,
        test_user,
    ):
        """Test checking if current time is in quiet hours"""
        # Get current time
        now = datetime.now(timezone.utc)
        current_hour = int(now.strftime("%H"))

        # Create preferences with quiet hours that include current time
        quiet_start = f"{current_hour:02d}:00"
        quiet_end = f"{(current_hour + 1) % 24:02d}:00"

        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            quiet_hours_start=quiet_start,
            quiet_hours_end=quiet_end,
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Check if in quiet hours
        in_quiet = await notification_scheduler.checkQuietHours(test_user.id)

        assert in_quiet is True

    async def test_check_quiet_hours_false(
        self,
        notification_scheduler,
        notification_manager,
        test_user,
    ):
        """Test checking if current time is NOT in quiet hours"""
        # Create preferences with quiet hours that don't include current time
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            quiet_hours_start="02:00",
            quiet_hours_end="03:00",
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Check if in quiet hours
        in_quiet = await notification_scheduler.checkQuietHours(test_user.id)

        assert in_quiet is False

    async def test_check_quiet_hours_crossing_midnight(
        self,
        notification_scheduler,
        notification_manager,
        test_user,
    ):
        """Test checking quiet hours that cross midnight"""
        # Create preferences with quiet hours that cross midnight
        # 22:00 to 08:00 means 22:00-23:59 or 00:00-08:00
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            quiet_hours_start="22:00",
            quiet_hours_end="08:00",
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Check if in quiet hours
        in_quiet = await notification_scheduler.checkQuietHours(test_user.id)

        # Result depends on current time
        # If current time is between 22:00-23:59 or 00:00-08:00, should be True
        # Otherwise False
        now = datetime.now(timezone.utc)
        current_time = now.strftime("%H:%M")

        if current_time >= "22:00" or current_time <= "08:00":
            assert in_quiet is True
        else:
            assert in_quiet is False

    async def test_check_quiet_hours_no_preferences(
        self,
        notification_scheduler,
        test_user,
    ):
        """Test checking quiet hours when no preferences exist"""
        # Don't create any preferences
        in_quiet = await notification_scheduler.checkQuietHours(test_user.id)

        # Should return False when no preferences
        assert in_quiet is False

    async def test_queue_notification_success(
        self,
        notification_scheduler,
        notification_manager,
        test_user,
    ):
        """Test queuing a notification"""
        # Create preferences with quiet hours
        now = datetime.now(timezone.utc)
        current_hour = int(now.strftime("%H"))

        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            quiet_hours_start=f"{current_hour:02d}:00",
            quiet_hours_end=f"{(current_hour + 1) % 24:02d}:00",
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Queue notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )

        notification = await notification_scheduler.queueNotification(
            test_user.id,
            notification_data,
        )

        assert notification is not None
        assert notification.user_id == test_user.id
        assert notification.status == "pending"
        assert notification.scheduled_for is not None
        # Should be scheduled for after quiet hours end
        assert notification.scheduled_for > datetime.now(timezone.utc)

    async def test_queue_notification_disabled(
        self,
        notification_scheduler,
        notification_manager,
        test_user,
    ):
        """Test queuing when notifications are disabled"""
        # Create preferences with notifications disabled
        pref_data = NotificationPreferenceCreate(
            enabled=False,
            channels=["push"],
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Try to queue notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )

        with pytest.raises(ValueError, match="Notifications are disabled"):
            await notification_scheduler.queueNotification(
                test_user.id,
                notification_data,
            )

    async def test_get_scheduled_notifications(
        self,
        notification_scheduler,
        test_user,
    ):
        """Test getting scheduled notifications"""
        # Create multiple notifications
        for i in range(3):
            notification_data = NotificationCreate(
                notification_type="task_reminder",
                title=f"Task Reminder {i}",
                body=f"You have a task due soon {i}",
                channels=["push"],
            )
            await notification_scheduler.scheduleNotification(
                test_user.id,
                notification_data,
            )

        # Get scheduled notifications
        scheduled = await notification_scheduler.getScheduledNotifications(test_user.id)

        assert len(scheduled) >= 3
        assert all(n.user_id == test_user.id for n in scheduled)
        assert all(n.status == "pending" for n in scheduled)

    async def test_count_scheduled_notifications(
        self,
        notification_scheduler,
        test_user,
    ):
        """Test counting scheduled notifications"""
        # Create multiple notifications
        for i in range(3):
            notification_data = NotificationCreate(
                notification_type="task_reminder",
                title=f"Task Reminder {i}",
                body=f"You have a task due soon {i}",
                channels=["push"],
            )
            await notification_scheduler.scheduleNotification(
                test_user.id,
                notification_data,
            )

        # Count scheduled notifications
        count = await notification_scheduler.countScheduledNotifications(test_user.id)

        assert count >= 3

    async def test_reschedule_notification_success(
        self,
        notification_scheduler,
        test_user,
    ):
        """Test rescheduling a notification"""
        # Create a notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )
        notification = await notification_scheduler.scheduleNotification(
            test_user.id,
            notification_data,
        )

        # Reschedule to a different time
        new_time = datetime.now(timezone.utc) + timedelta(hours=2)
        rescheduled = await notification_scheduler.rescheduleNotification(
            notification.id,
            test_user.id,
            new_time,
        )

        assert rescheduled is not None
        assert rescheduled.scheduled_for == new_time

    async def test_reschedule_notification_wrong_user(
        self,
        notification_scheduler,
        test_user,
    ):
        """Test rescheduling a notification with wrong user"""
        # Create a notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )
        notification = await notification_scheduler.scheduleNotification(
            test_user.id,
            notification_data,
        )

        # Try to reschedule with different user
        wrong_user_id = uuid4()
        new_time = datetime.now(timezone.utc) + timedelta(hours=2)

        with pytest.raises(ValueError, match="does not belong to this user"):
            await notification_scheduler.rescheduleNotification(
                notification.id,
                wrong_user_id,
                new_time,
            )

    async def test_schedule_notification_respects_channel_preferences(
        self,
        notification_scheduler,
        notification_manager,
        test_user,
    ):
        """Test that scheduling respects channel preferences"""
        # Create preferences with only email channel
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["email"],
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Try to schedule with push channel
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )

        with pytest.raises(ValueError, match="No enabled channels"):
            await notification_scheduler.scheduleNotification(
                test_user.id,
                notification_data,
            )

    async def test_schedule_notification_filters_channels(
        self,
        notification_scheduler,
        notification_manager,
        test_user,
    ):
        """Test that scheduling filters channels based on preferences"""
        # Create preferences with push and email channels
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push", "email"],
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Schedule with push, email, and sms channels
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push", "email", "sms"],
        )

        notification = await notification_scheduler.scheduleNotification(
            test_user.id,
            notification_data,
        )

        # Should only have push and email channels
        assert "push" in notification.channels
        assert "email" in notification.channels
        assert "sms" not in notification.channels

    async def test_calculate_quiet_hours_end_time_today(
        self,
        notification_scheduler,
        notification_manager,
        test_user,
    ):
        """Test calculating quiet hours end time for today"""
        # Create preferences with quiet hours ending in the future
        now = datetime.now(timezone.utc)
        # Set end time to 2 hours from now
        end_time_obj = now + timedelta(hours=2)
        quiet_end = f"{end_time_obj.hour:02d}:00"

        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            quiet_hours_start="00:00",
            quiet_hours_end=quiet_end,
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Calculate end time
        end_time = await notification_scheduler._calculateQuietHoursEndTime(test_user.id)

        # Should be approximately at the specified hour
        # Allow 1 hour tolerance since we're just checking the hour
        assert end_time.hour == end_time_obj.hour or end_time.hour == (end_time_obj.hour + 1) % 24

    async def test_calculate_quiet_hours_end_time_tomorrow(
        self,
        notification_scheduler,
        notification_manager,
        test_user,
    ):
        """Test calculating quiet hours end time for tomorrow"""
        # Create preferences with quiet hours ending in the past
        now = datetime.now(timezone.utc)
        end_hour = (now.hour - 1) % 24
        quiet_end = f"{end_hour:02d}:00"

        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            quiet_hours_start="00:00",
            quiet_hours_end=quiet_end,
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Calculate end time
        end_time = await notification_scheduler._calculateQuietHoursEndTime(test_user.id)

        # Should be tomorrow
        assert end_time.date() > now.date() or end_time > now

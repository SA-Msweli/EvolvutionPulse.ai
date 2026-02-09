"""Integration tests for notification manager

These tests use the real Docker PostgreSQL database to validate notification operations.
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

from app.services.notification_manager import NotificationManager
from app.services.user_service import UserService
from app.schemas.notification import (
    NotificationCreate,
    NotificationUpdate,
    NotificationSnooze,
    NotificationPreferenceCreate,
    NotificationPreferenceUpdate,
)


@pytest.fixture
async def user_service(db_session: AsyncSession):
    """Create a user service instance with real database"""
    return UserService(db_session)


@pytest.fixture
async def notification_manager(db_session: AsyncSession):
    """Create a notification manager instance with real database"""
    return NotificationManager(db_session)


class TestNotificationManager:
    """Test NotificationManager class"""

    async def test_send_notification_success(self, notification_manager, test_user):
        """Test sending a notification successfully"""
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

        assert notification is not None
        assert notification.user_id == test_user.id
        assert notification.type == "task_reminder"
        assert notification.title == "Task Reminder"
        assert notification.body == "You have a task due soon"
        assert notification.status == "pending"
        assert "push" in notification.channels

    async def test_send_notification_with_disabled_notifications(
        self,
        notification_manager,
        test_user,
    ):
        """Test sending notification when notifications are disabled"""
        # Create preferences with notifications disabled
        pref_data = NotificationPreferenceCreate(
            enabled=False,
            channels=["push"],
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Try to send notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )

        with pytest.raises(ValueError, match="Notifications are disabled"):
            await notification_manager.sendNotification(
                test_user.id,
                notification_data,
            )

    async def test_send_notification_with_no_enabled_channels(
        self,
        notification_manager,
        test_user,
    ):
        """Test sending notification when no channels are enabled"""
        # Create preferences with no channels
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=[],
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Try to send notification
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push"],
        )

        with pytest.raises(ValueError, match="No enabled channels"):
            await notification_manager.sendNotification(
                test_user.id,
                notification_data,
            )

    async def test_snooze_notification_success(self, notification_manager, test_user):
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

        # Snooze the notification
        snooze_data = NotificationSnooze(duration_minutes=15)
        snoozed = await notification_manager.snoozeNotification(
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

    async def test_snooze_notification_invalid_duration(self, notification_manager, test_user):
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

        # Try to snooze with invalid duration
        # Pydantic validates this at schema creation time, so we expect ValidationError
        with pytest.raises(ValidationError):
            snooze_data = NotificationSnooze(duration_minutes=-5)

    async def test_get_notification_history(self, notification_manager, test_user):
        """Test getting notification history"""
        # Create multiple notifications
        for i in range(3):
            notification_data = NotificationCreate(
                notification_type="task_reminder",
                title=f"Task Reminder {i}",
                body=f"You have a task due soon {i}",
                channels=["push"],
            )
            await notification_manager.sendNotification(
                test_user.id,
                notification_data,
            )

        # Get history
        history = await notification_manager.getNotificationHistory(test_user.id)

        assert len(history) >= 3
        assert all(n.user_id == test_user.id for n in history)

    async def test_get_notification_history_with_filter(self, notification_manager, test_user):
        """Test getting notification history with type filter"""
        # Create notifications of different types
        for notification_type in ["task_reminder", "achievement", "task_reminder"]:
            notification_data = NotificationCreate(
                notification_type=notification_type,
                title="Test",
                body="Test",
                channels=["push"],
            )
            await notification_manager.sendNotification(
                test_user.id,
                notification_data,
            )

        # Get history filtered by type
        history = await notification_manager.getNotificationHistory(
            test_user.id,
            notification_type="task_reminder",
        )

        assert all(n.type == "task_reminder" for n in history)

    async def test_update_preferences_success(self, notification_manager, test_user):
        """Test updating notification preferences"""
        # Create initial preferences
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            frequency="immediate",
        )
        preferences = await notification_manager.createPreferences(test_user.id, pref_data)

        # Update preferences
        update_data = NotificationPreferenceUpdate(
            channels=["push", "email"],
            frequency="daily",
        )
        updated = await notification_manager.updatePreferences(test_user.id, update_data)

        assert updated is not None
        assert "push" in updated.channels
        assert "email" in updated.channels
        assert updated.frequency == "daily"

    async def test_update_preferences_invalid_channel(self, notification_manager, test_user):
        """Test updating preferences with invalid channel"""
        # Create initial preferences
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Try to update with invalid channel
        update_data = NotificationPreferenceUpdate(
            channels=["invalid_channel"],
        )

        with pytest.raises(ValueError, match="Invalid channel"):
            await notification_manager.updatePreferences(test_user.id, update_data)

    async def test_update_preferences_invalid_frequency(self, notification_manager, test_user):
        """Test updating preferences with invalid frequency"""
        # Create initial preferences
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Try to update with invalid frequency
        update_data = NotificationPreferenceUpdate(
            frequency="invalid_frequency",
        )

        with pytest.raises(ValueError, match="Invalid frequency"):
            await notification_manager.updatePreferences(test_user.id, update_data)

    async def test_update_preferences_invalid_quiet_hours(self, notification_manager, test_user):
        """Test updating preferences with invalid quiet hours"""
        # Create initial preferences
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Try to update with invalid quiet hours
        update_data = NotificationPreferenceUpdate(
            quiet_hours_start="25:00",  # Invalid time
        )

        with pytest.raises(ValueError, match="Invalid quiet_hours_start format"):
            await notification_manager.updatePreferences(test_user.id, update_data)

    async def test_get_preferences(self, notification_manager, test_user):
        """Test getting notification preferences"""
        # Create preferences
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push", "email"],
            frequency="daily",
        )
        created = await notification_manager.createPreferences(test_user.id, pref_data)

        # Get preferences
        retrieved = await notification_manager.getPreferences(test_user.id)

        assert retrieved is not None
        assert retrieved.id == created.id
        assert retrieved.enabled is True
        assert "push" in retrieved.channels
        assert "email" in retrieved.channels
        assert retrieved.frequency == "daily"

    async def test_is_in_quiet_hours_true(self, notification_manager, test_user):
        """Test checking if current time is in quiet hours"""
        # Get current time
        now = datetime.now(timezone.utc)
        current_hour = now.strftime("%H")
        current_minute = now.strftime("%M")

        # Create preferences with quiet hours that include current time
        quiet_start = f"{int(current_hour):02d}:00"
        quiet_end = f"{int(current_hour):02d}:59"

        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push"],
            quiet_hours_start=quiet_start,
            quiet_hours_end=quiet_end,
        )
        await notification_manager.createPreferences(test_user.id, pref_data)

        # Check if in quiet hours
        in_quiet = await notification_manager.isInQuietHours(test_user.id)

        assert in_quiet is True

    async def test_is_in_quiet_hours_false(self, notification_manager, test_user):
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
        in_quiet = await notification_manager.isInQuietHours(test_user.id)

        assert in_quiet is False

    async def test_record_notification_history(self, notification_manager, test_user):
        """Test recording notification delivery history"""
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

        # Record delivery history
        history = await notification_manager.recordNotificationHistory(
            notification_id=notification.id,
            user_id=test_user.id,
            channel="push",
            delivery_status="delivered",
            delivered_at=datetime.now(timezone.utc),
        )

        assert history is not None
        assert history.notification_id == notification.id
        assert history.channel == "push"
        assert history.delivery_status == "delivered"

    async def test_mark_notification_as_sent(self, notification_manager, test_user):
        """Test marking notification as sent"""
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
        delivery_status = {"push": "delivered"}
        sent = await notification_manager.markNotificationAsSent(
            notification.id,
            delivery_status,
        )

        assert sent is not None
        assert sent.status == "sent"
        assert sent.sent_at is not None
        assert sent.delivery_status == delivery_status

    async def test_mark_notification_as_failed(self, notification_manager, test_user):
        """Test marking notification as failed"""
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
        failed = await notification_manager.markNotificationAsFailed(
            notification.id,
            "Connection timeout",
        )

        assert failed is not None
        assert failed.status == "failed"
        assert "Connection timeout" in str(failed.delivery_status)

    async def test_get_pending_notifications(self, notification_manager, test_user):
        """Test getting pending notifications"""
        # Create notifications
        for i in range(3):
            notification_data = NotificationCreate(
                notification_type="task_reminder",
                title=f"Task Reminder {i}",
                body=f"You have a task due soon {i}",
                channels=["push"],
            )
            await notification_manager.sendNotification(
                test_user.id,
                notification_data,
            )

        # Get pending notifications
        pending = await notification_manager.getPendingNotifications()

        assert len(pending) >= 3
        assert all(n.status == "pending" for n in pending)

    async def test_count_notification_history(self, notification_manager, test_user):
        """Test counting notification history"""
        # Create notifications
        for i in range(3):
            notification_data = NotificationCreate(
                notification_type="task_reminder",
                title=f"Task Reminder {i}",
                body=f"You have a task due soon {i}",
                channels=["push"],
            )
            await notification_manager.sendNotification(
                test_user.id,
                notification_data,
            )

        # Count history
        count = await notification_manager.countNotificationHistory(test_user.id)

        assert count >= 3

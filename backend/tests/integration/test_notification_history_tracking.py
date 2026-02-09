"""Integration tests for notification history tracking

These tests use the real Docker PostgreSQL database to validate notification history operations.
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
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.notification_manager import NotificationManager
from app.schemas.notification import NotificationCreate


@pytest.fixture
async def notification_manager(db_session: AsyncSession):
    """Create a notification manager instance with real database"""
    return NotificationManager(db_session)


class TestNotificationHistoryTracking:
    """Test notification history tracking functionality"""

    async def test_record_notification_delivery_success(
        self,
        notification_manager,
        test_user,
    ):
        """Test recording successful notification delivery"""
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
        delivered_at = datetime.now(timezone.utc)
        history = await notification_manager.recordNotificationHistory(
            notification_id=notification.id,
            user_id=test_user.id,
            channel="push",
            delivery_status="delivered",
            delivered_at=delivered_at,
        )

        assert history is not None
        assert history.notification_id == notification.id
        assert history.user_id == test_user.id
        assert history.channel == "push"
        assert history.delivery_status == "delivered"
        assert history.delivered_at is not None
        assert history.error_message is None
        assert history.retry_count == 0

    async def test_record_notification_delivery_failed(
        self,
        notification_manager,
        test_user,
    ):
        """Test recording failed notification delivery"""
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

        # Record failed delivery
        error_msg = "Connection timeout"
        history = await notification_manager.recordNotificationHistory(
            notification_id=notification.id,
            user_id=test_user.id,
            channel="push",
            delivery_status="failed",
            error_message=error_msg,
            retry_count=1,
        )

        assert history is not None
        assert history.delivery_status == "failed"
        assert history.error_message == error_msg
        assert history.retry_count == 1
        assert history.delivered_at is None

    async def test_record_notification_delivery_multiple_channels(
        self,
        notification_manager,
        test_user,
    ):
        """Test recording delivery for multiple channels"""
        # Create a notification with multiple channels
        notification_data = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder",
            body="You have a task due soon",
            channels=["push", "email"],
        )
        notification = await notification_manager.sendNotification(
            test_user.id,
            notification_data,
        )

        # Record delivery for push channel
        history_push = await notification_manager.recordNotificationHistory(
            notification_id=notification.id,
            user_id=test_user.id,
            channel="push",
            delivery_status="delivered",
            delivered_at=datetime.now(timezone.utc),
        )

        # Record delivery for email channel
        history_email = await notification_manager.recordNotificationHistory(
            notification_id=notification.id,
            user_id=test_user.id,
            channel="email",
            delivery_status="delivered",
            delivered_at=datetime.now(timezone.utc),
        )

        assert history_push.channel == "push"
        assert history_email.channel == "email"
        assert history_push.notification_id == history_email.notification_id

    async def test_get_notification_delivery_history(
        self,
        notification_manager,
        test_user,
    ):
        """Test retrieving notification delivery history"""
        # Create multiple notifications and record deliveries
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

            # Record delivery
            await notification_manager.recordNotificationHistory(
                notification_id=notification.id,
                user_id=test_user.id,
                channel="push",
                delivery_status="delivered",
                delivered_at=datetime.now(timezone.utc),
            )

        # Get delivery history
        history = await notification_manager.getNotificationDeliveryHistory(
            user_id=test_user.id,
        )

        assert len(history) >= 3
        assert all(h.user_id == test_user.id for h in history)
        assert all(h.channel == "push" for h in history)

    async def test_get_notification_delivery_history_with_channel_filter(
        self,
        notification_manager,
        test_user,
    ):
        """Test retrieving delivery history with channel filter"""
        # First, set up user preferences with all channels enabled
        from app.schemas.notification import NotificationPreferenceCreate
        
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push", "email", "sms"],
            quiet_hours_start="22:00",
            quiet_hours_end="08:00",
            notification_types={"task_reminder": True, "achievement": True},
            frequency="immediate",
        )
        await notification_manager.updatePreferences(test_user.id, pref_data)
        
        # Create notifications with different channels
        for channel in ["push", "email", "push"]:
            notification_data = NotificationCreate(
                notification_type="task_reminder",
                title="Test",
                body="Test",
                channels=[channel],
            )
            notification = await notification_manager.sendNotification(
                test_user.id,
                notification_data,
            )

            # Record delivery
            await notification_manager.recordNotificationHistory(
                notification_id=notification.id,
                user_id=test_user.id,
                channel=channel,
                delivery_status="delivered",
                delivered_at=datetime.now(timezone.utc),
            )

        # Get history filtered by channel
        history = await notification_manager.getNotificationDeliveryHistory(
            user_id=test_user.id,
            channel="push",
        )

        assert all(h.channel == "push" for h in history)

    async def test_get_notification_delivery_history_with_status_filter(
        self,
        notification_manager,
        test_user,
    ):
        """Test retrieving delivery history with status filter"""
        # Create notifications with different delivery statuses
        for status in ["delivered", "failed", "delivered"]:
            notification_data = NotificationCreate(
                notification_type="task_reminder",
                title="Test",
                body="Test",
                channels=["push"],
            )
            notification = await notification_manager.sendNotification(
                test_user.id,
                notification_data,
            )

            # Record delivery
            await notification_manager.recordNotificationHistory(
                notification_id=notification.id,
                user_id=test_user.id,
                channel="push",
                delivery_status=status,
                delivered_at=datetime.now(timezone.utc) if status == "delivered" else None,
                error_message="Error" if status == "failed" else None,
            )

        # Get history filtered by status
        history = await notification_manager.getNotificationDeliveryHistory(
            user_id=test_user.id,
            delivery_status="delivered",
        )

        assert all(h.delivery_status == "delivered" for h in history)

    async def test_count_notification_delivery_history(
        self,
        notification_manager,
        test_user,
    ):
        """Test counting delivery history"""
        # Create multiple notifications and record deliveries
        for i in range(5):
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

            # Record delivery
            await notification_manager.recordNotificationHistory(
                notification_id=notification.id,
                user_id=test_user.id,
                channel="push",
                delivery_status="delivered",
                delivered_at=datetime.now(timezone.utc),
            )

        # Count history
        count = await notification_manager.countNotificationDeliveryHistory(
            user_id=test_user.id,
        )

        assert count >= 5

    async def test_count_delivery_history_with_filters(
        self,
        notification_manager,
        test_user,
    ):
        """Test counting delivery history with filters"""
        # First, set up user preferences with all channels enabled
        from app.schemas.notification import NotificationPreferenceCreate
        
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push", "email", "sms"],
            quiet_hours_start="22:00",
            quiet_hours_end="08:00",
            notification_types={"task_reminder": True, "achievement": True},
            frequency="immediate",
        )
        await notification_manager.updatePreferences(test_user.id, pref_data)
        
        # Create notifications with different channels
        for channel in ["push", "email", "push", "sms"]:
            notification_data = NotificationCreate(
                notification_type="task_reminder",
                title="Test",
                body="Test",
                channels=[channel],
            )
            notification = await notification_manager.sendNotification(
                test_user.id,
                notification_data,
            )

            # Record delivery
            await notification_manager.recordNotificationHistory(
                notification_id=notification.id,
                user_id=test_user.id,
                channel=channel,
                delivery_status="delivered",
                delivered_at=datetime.now(timezone.utc),
            )

        # Count history filtered by channel
        count = await notification_manager.countNotificationDeliveryHistory(
            user_id=test_user.id,
            channel="push",
        )

        assert count >= 2

    async def test_notification_history_tracks_retry_count(
        self,
        notification_manager,
        test_user,
    ):
        """Test that notification history tracks retry count"""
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

        # Record first failed attempt
        history1 = await notification_manager.recordNotificationHistory(
            notification_id=notification.id,
            user_id=test_user.id,
            channel="push",
            delivery_status="failed",
            error_message="Timeout",
            retry_count=1,
        )

        # Record second failed attempt
        history2 = await notification_manager.recordNotificationHistory(
            notification_id=notification.id,
            user_id=test_user.id,
            channel="push",
            delivery_status="failed",
            error_message="Timeout",
            retry_count=2,
        )

        # Record successful delivery
        history3 = await notification_manager.recordNotificationHistory(
            notification_id=notification.id,
            user_id=test_user.id,
            channel="push",
            delivery_status="delivered",
            delivered_at=datetime.now(timezone.utc),
            retry_count=2,
        )

        assert history1.retry_count == 1
        assert history2.retry_count == 2
        assert history3.retry_count == 2
        assert history3.delivery_status == "delivered"

    async def test_notification_history_pagination(
        self,
        notification_manager,
        test_user,
    ):
        """Test pagination of notification delivery history"""
        # Create 25 notifications
        for i in range(25):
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

            # Record delivery
            await notification_manager.recordNotificationHistory(
                notification_id=notification.id,
                user_id=test_user.id,
                channel="push",
                delivery_status="delivered",
                delivered_at=datetime.now(timezone.utc),
            )

        # Get first page
        page1 = await notification_manager.getNotificationDeliveryHistory(
            user_id=test_user.id,
            skip=0,
            limit=10,
        )

        # Get second page
        page2 = await notification_manager.getNotificationDeliveryHistory(
            user_id=test_user.id,
            skip=10,
            limit=10,
        )

        assert len(page1) == 10
        assert len(page2) == 10
        # Verify pages are different
        assert page1[0].id != page2[0].id

    async def test_notification_history_tracks_delivery_timestamp(
        self,
        notification_manager,
        test_user,
    ):
        """Test that notification history tracks delivery timestamp"""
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

        # Record delivery with specific timestamp
        delivered_at = datetime.now(timezone.utc)
        history = await notification_manager.recordNotificationHistory(
            notification_id=notification.id,
            user_id=test_user.id,
            channel="push",
            delivery_status="delivered",
            delivered_at=delivered_at,
        )

        assert history.delivered_at is not None
        # Allow 1 second tolerance for timestamp comparison
        time_diff = abs((history.delivered_at - delivered_at).total_seconds())
        assert time_diff < 1

    async def test_notification_history_tracks_error_message(
        self,
        notification_manager,
        test_user,
    ):
        """Test that notification history tracks error messages"""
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

        # Record failed delivery with error message
        error_msg = "Invalid device token"
        history = await notification_manager.recordNotificationHistory(
            notification_id=notification.id,
            user_id=test_user.id,
            channel="push",
            delivery_status="failed",
            error_message=error_msg,
        )

        assert history.error_message == error_msg
        assert history.delivery_status == "failed"

    async def test_notification_history_isolation_by_user(
        self,
        notification_manager,
        test_user,
        user_service,
    ):
        """Test that notification history is isolated by user"""
        # Create another user
        other_user = await user_service.create_user(
            email="other@example.com",
            password="Password123!",
            name="Other User",
        )

        # Create notification for first user
        notification_data1 = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder 1",
            body="You have a task due soon",
            channels=["push"],
        )
        notification1 = await notification_manager.sendNotification(
            test_user.id,
            notification_data1,
        )

        # Create notification for second user
        notification_data2 = NotificationCreate(
            notification_type="task_reminder",
            title="Task Reminder 2",
            body="You have a task due soon",
            channels=["push"],
        )
        notification2 = await notification_manager.sendNotification(
            other_user.id,
            notification_data2,
        )

        # Record delivery for both
        await notification_manager.recordNotificationHistory(
            notification_id=notification1.id,
            user_id=test_user.id,
            channel="push",
            delivery_status="delivered",
            delivered_at=datetime.now(timezone.utc),
        )

        await notification_manager.recordNotificationHistory(
            notification_id=notification2.id,
            user_id=other_user.id,
            channel="push",
            delivery_status="delivered",
            delivered_at=datetime.now(timezone.utc),
        )

        # Get history for first user
        history1 = await notification_manager.getNotificationDeliveryHistory(
            user_id=test_user.id,
        )

        # Get history for second user
        history2 = await notification_manager.getNotificationDeliveryHistory(
            user_id=other_user.id,
        )

        # Verify isolation
        assert all(h.user_id == test_user.id for h in history1)
        assert all(h.user_id == other_user.id for h in history2)

    async def test_notification_history_tracks_all_channels(
        self,
        notification_manager,
        test_user,
    ):
        """Test that notification history tracks all channel types"""
        # First, set up user preferences with all channels enabled
        from app.schemas.notification import NotificationPreferenceCreate
        
        pref_data = NotificationPreferenceCreate(
            enabled=True,
            channels=["push", "email", "sms", "in_app"],
            quiet_hours_start="22:00",
            quiet_hours_end="08:00",
            notification_types={"task_reminder": True, "achievement": True},
            frequency="immediate",
        )
        await notification_manager.updatePreferences(test_user.id, pref_data)
        
        channels = ["push", "email", "sms", "in_app"]

        for channel in channels:
            notification_data = NotificationCreate(
                notification_type="task_reminder",
                title="Test",
                body="Test",
                channels=[channel],
            )
            notification = await notification_manager.sendNotification(
                test_user.id,
                notification_data,
            )

            # Record delivery
            await notification_manager.recordNotificationHistory(
                notification_id=notification.id,
                user_id=test_user.id,
                channel=channel,
                delivery_status="delivered",
                delivered_at=datetime.now(timezone.utc),
            )

        # Get history for each channel
        for channel in channels:
            history = await notification_manager.getNotificationDeliveryHistory(
                user_id=test_user.id,
                channel=channel,
            )

            assert len(history) >= 1
            assert all(h.channel == channel for h in history)

    async def test_notification_history_tracks_delivery_status_types(
        self,
        notification_manager,
        test_user,
    ):
        """Test that notification history tracks different delivery status types"""
        statuses = ["delivered", "failed", "pending"]

        for status in statuses:
            notification_data = NotificationCreate(
                notification_type="task_reminder",
                title="Test",
                body="Test",
                channels=["push"],
            )
            notification = await notification_manager.sendNotification(
                test_user.id,
                notification_data,
            )

            # Record delivery
            await notification_manager.recordNotificationHistory(
                notification_id=notification.id,
                user_id=test_user.id,
                channel="push",
                delivery_status=status,
                delivered_at=datetime.now(timezone.utc) if status == "delivered" else None,
            )

        # Get history for each status
        for status in statuses:
            history = await notification_manager.getNotificationDeliveryHistory(
                user_id=test_user.id,
                delivery_status=status,
            )

            assert len(history) >= 1
            assert all(h.delivery_status == status for h in history)

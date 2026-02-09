"""Integration tests for rich notification support

These tests validate rich notification functionality including:
- Task reminder notifications with task details and action buttons
- Task completion notifications
- Achievement notifications
- Notification action handling
- Deep linking

These tests use the real Docker PostgreSQL database to validate notification operations.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

NOTE: This test file relies on fixtures from conftest.py:
- db_session: Provides a fresh AsyncSession with tables created
- test_user: Creates a test user in the database
- test_plan: Creates a test plan in the database
- test_task: Creates a test task in the database

Requirements: 9.1, 9.2, 9.3, 9.4, 9.5
"""

import pytest
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.notification_manager import NotificationManager
from app.services.rich_notification_builder import RichNotificationBuilder
from app.services.task_service import TaskService
from app.schemas.notification import (
    NotificationCreate,
    NotificationActionButton,
    TaskDetailsForNotification,
)


@pytest.fixture
async def rich_notification_builder(db_session: AsyncSession):
    """Create a rich notification builder instance with real database"""
    return RichNotificationBuilder(db_session)


@pytest.fixture
async def notification_manager(db_session: AsyncSession):
    """Create a notification manager instance with real database"""
    return NotificationManager(db_session)


@pytest.fixture
async def task_service(db_session: AsyncSession):
    """Create a task service instance with real database"""
    return TaskService(db_session)


class TestRichNotificationBuilder:
    """Test RichNotificationBuilder class"""

    async def test_build_task_reminder_notification_success(
        self,
        rich_notification_builder,
        test_user,
        test_task,
    ):
        """Test building a task reminder notification with task details and action buttons
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        notification = await rich_notification_builder.build_task_reminder_notification(
            task_id=test_task.id,
            user_id=test_user.id,
        )

        assert notification is not None
        assert notification.notification_type == "task_reminder"
        assert notification.title == f"Task Reminder: {test_task.title}"
        assert test_task.title in notification.body
        assert "push" in notification.channels
        assert "in_app" in notification.channels
        
        # Verify task details are included
        assert notification.task_details is not None
        assert notification.task_details.task_id == test_task.id
        assert notification.task_details.title == test_task.title
        assert notification.task_details.status == test_task.status
        
        # Verify action buttons are included
        assert notification.action_buttons is not None
        assert len(notification.action_buttons) >= 3
        
        # Verify action button structure
        button_ids = [btn.id for btn in notification.action_buttons]
        assert "complete" in button_ids
        assert "snooze" in button_ids
        assert "view" in button_ids
        
        # Verify action buttons have required fields
        for button in notification.action_buttons:
            assert button.id is not None
            assert button.title is not None
            assert button.action is not None
            assert button.action_data is not None
        
        # Verify deep link is included
        assert notification.deep_link is not None
        assert str(test_task.id) in notification.deep_link
        
        # Verify data includes task information
        assert notification.data is not None
        assert str(test_task.id) in str(notification.data)

    async def test_build_task_reminder_notification_task_not_found(
        self,
        rich_notification_builder,
        test_user,
    ):
        """Test building task reminder notification when task doesn't exist
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        fake_task_id = uuid4()
        
        notification = await rich_notification_builder.build_task_reminder_notification(
            task_id=fake_task_id,
            user_id=test_user.id,
        )

        assert notification is None

    async def test_build_task_reminder_notification_wrong_user(
        self,
        rich_notification_builder,
        test_user,
        test_task,
    ):
        """Test building task reminder notification for wrong user
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        wrong_user_id = uuid4()
        
        notification = await rich_notification_builder.build_task_reminder_notification(
            task_id=test_task.id,
            user_id=wrong_user_id,
        )

        assert notification is None

    async def test_build_task_completion_notification_success(
        self,
        rich_notification_builder,
        test_user,
        test_task,
    ):
        """Test building a task completion notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        notification = await rich_notification_builder.build_task_completion_notification(
            task_id=test_task.id,
            user_id=test_user.id,
        )

        assert notification is not None
        assert notification.notification_type == "task_completed"
        assert "Great Job" in notification.title
        assert test_task.title in notification.body
        
        # Verify task details are included
        assert notification.task_details is not None
        assert notification.task_details.task_id == test_task.id
        
        # Verify action buttons are included
        assert notification.action_buttons is not None
        assert len(notification.action_buttons) >= 2
        
        # Verify action button structure
        button_ids = [btn.id for btn in notification.action_buttons]
        assert "view_plan" in button_ids
        assert "next_task" in button_ids
        
        # Verify deep link includes plan ID
        assert notification.deep_link is not None
        assert str(test_task.plan_id) in notification.deep_link

    async def test_build_task_completion_notification_task_not_found(
        self,
        rich_notification_builder,
        test_user,
    ):
        """Test building task completion notification when task doesn't exist
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        fake_task_id = uuid4()
        
        notification = await rich_notification_builder.build_task_completion_notification(
            task_id=fake_task_id,
            user_id=test_user.id,
        )

        assert notification is None

    async def test_build_achievement_notification_streak_7(
        self,
        rich_notification_builder,
        test_user,
    ):
        """Test building a 7-day streak achievement notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        notification = await rich_notification_builder.build_achievement_notification(
            achievement_type="streak_7",
            user_id=test_user.id,
        )

        assert notification is not None
        assert notification.notification_type == "achievement"
        assert "7-Day Streak" in notification.title
        assert "7 days" in notification.body
        
        # Verify action buttons
        assert notification.action_buttons is not None
        assert len(notification.action_buttons) >= 2
        
        button_ids = [btn.id for btn in notification.action_buttons]
        assert "view_progress" in button_ids
        assert "share" in button_ids
        
        # Verify deep link
        assert notification.deep_link is not None
        assert "progress" in notification.deep_link

    async def test_build_achievement_notification_streak_30(
        self,
        rich_notification_builder,
        test_user,
    ):
        """Test building a 30-day streak achievement notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        notification = await rich_notification_builder.build_achievement_notification(
            achievement_type="streak_30",
            user_id=test_user.id,
        )

        assert notification is not None
        assert "30-Day Streak" in notification.title
        assert "30 days" in notification.body

    async def test_build_achievement_notification_goal_completed(
        self,
        rich_notification_builder,
        test_user,
    ):
        """Test building a goal completed achievement notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        achievement_data = {
            "goal_title": "Learn Spanish",
        }
        
        notification = await rich_notification_builder.build_achievement_notification(
            achievement_type="goal_completed",
            user_id=test_user.id,
            achievement_data=achievement_data,
        )

        assert notification is not None
        assert "Goal Completed" in notification.title
        assert "Learn Spanish" in notification.body

    async def test_build_achievement_notification_milestone_reached(
        self,
        rich_notification_builder,
        test_user,
    ):
        """Test building a milestone reached achievement notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        achievement_data = {
            "milestone_name": "Complete 50 tasks",
        }
        
        notification = await rich_notification_builder.build_achievement_notification(
            achievement_type="milestone_reached",
            user_id=test_user.id,
            achievement_data=achievement_data,
        )

        assert notification is not None
        assert "Milestone Reached" in notification.title
        assert "Complete 50 tasks" in notification.body

    async def test_build_custom_rich_notification(
        self,
        rich_notification_builder,
    ):
        """Test building a custom rich notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        action_buttons = [
            NotificationActionButton(
                id="accept",
                title="Accept",
                action="accept_invitation",
                action_data={"invitation_id": "inv-123"},
            ),
            NotificationActionButton(
                id="decline",
                title="Decline",
                action="decline_invitation",
                action_data={"invitation_id": "inv-123"},
            ),
        ]
        
        notification = rich_notification_builder.build_custom_rich_notification(
            notification_type="invitation",
            title="You're invited!",
            body="Join our community challenge",
            channels=["push", "in_app"],
            action_buttons=action_buttons,
            image_url="https://example.com/image.png",
            deep_link="app://invitations/inv-123",
            data={"invitation_id": "inv-123"},
        )

        assert notification is not None
        assert notification.notification_type == "invitation"
        assert notification.title == "You're invited!"
        assert notification.body == "Join our community challenge"
        assert "push" in notification.channels
        assert "in_app" in notification.channels
        assert notification.image_url == "https://example.com/image.png"
        assert notification.deep_link == "app://invitations/inv-123"
        assert notification.action_buttons == action_buttons
        assert notification.data["invitation_id"] == "inv-123"


class TestRichNotificationIntegration:
    """Test rich notification integration with NotificationManager"""

    async def test_send_rich_task_reminder_notification(
        self,
        notification_manager,
        test_user,
        test_task,
    ):
        """Test sending a rich task reminder notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        notification = await notification_manager.send_rich_task_reminder_notification(
            task_id=test_task.id,
            user_id=test_user.id,
        )

        assert notification is not None
        assert notification.user_id == test_user.id
        assert notification.type == "task_reminder"
        assert notification.task_id == test_task.id
        assert notification.task_details is not None
        assert notification.action_buttons is not None
        assert len(notification.action_buttons) >= 3

    async def test_send_task_completion_notification(
        self,
        notification_manager,
        test_user,
        test_task,
    ):
        """Test sending a task completion notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        notification = await notification_manager.send_task_completion_notification(
            task_id=test_task.id,
            user_id=test_user.id,
        )

        assert notification is not None
        assert notification.user_id == test_user.id
        assert notification.type == "task_completed"
        assert notification.task_id == test_task.id
        assert "Great Job" in notification.title

    async def test_send_achievement_notification(
        self,
        notification_manager,
        test_user,
    ):
        """Test sending an achievement notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        notification = await notification_manager.send_achievement_notification(
            achievement_type="streak_7",
            user_id=test_user.id,
        )

        assert notification is not None
        assert notification.user_id == test_user.id
        assert notification.type == "achievement"
        assert "7-Day Streak" in notification.title

    async def test_handle_notification_action_complete_task(
        self,
        notification_manager,
        test_user,
        test_task,
    ):
        """Test handling complete task action from notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        # Send a notification
        notification = await notification_manager.send_rich_task_reminder_notification(
            task_id=test_task.id,
            user_id=test_user.id,
        )

        # Handle complete task action
        result = await notification_manager.handle_notification_action(
            user_id=test_user.id,
            notification_id=notification.id,
            action="complete_task",
            action_data={"task_id": str(test_task.id)},
        )

        assert result["success"] is True
        assert result["action"] == "complete_task"
        assert result["task_id"] == str(test_task.id)

    async def test_handle_notification_action_snooze(
        self,
        notification_manager,
        test_user,
        test_task,
    ):
        """Test handling snooze action from notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        # Send a notification
        notification = await notification_manager.send_rich_task_reminder_notification(
            task_id=test_task.id,
            user_id=test_user.id,
        )

        # Handle snooze action
        result = await notification_manager.handle_notification_action(
            user_id=test_user.id,
            notification_id=notification.id,
            action="snooze_notification",
            action_data={"duration_minutes": 60},
        )

        assert result["success"] is True
        assert result["action"] == "snooze_notification"
        assert result["duration_minutes"] == 60

    async def test_handle_notification_action_view_task(
        self,
        notification_manager,
        test_user,
        test_task,
    ):
        """Test handling view task action from notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        # Send a notification
        notification = await notification_manager.send_rich_task_reminder_notification(
            task_id=test_task.id,
            user_id=test_user.id,
        )

        # Handle view task action
        result = await notification_manager.handle_notification_action(
            user_id=test_user.id,
            notification_id=notification.id,
            action="view_task",
            action_data={"task_id": str(test_task.id)},
        )

        assert result["success"] is True
        assert result["action"] == "view_task"
        assert "deep_link" in result

    async def test_handle_notification_action_view_progress(
        self,
        notification_manager,
        test_user,
        test_task,
    ):
        """Test handling view progress action from notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        # Send an achievement notification
        notification = await notification_manager.send_achievement_notification(
            achievement_type="streak_7",
            user_id=test_user.id,
        )

        # Handle view progress action
        result = await notification_manager.handle_notification_action(
            user_id=test_user.id,
            notification_id=notification.id,
            action="view_progress",
            action_data={},
        )

        assert result["success"] is True
        assert result["action"] == "view_progress"

    async def test_handle_notification_action_share_achievement(
        self,
        notification_manager,
        test_user,
        test_task,
    ):
        """Test handling share achievement action from notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        # Send an achievement notification
        notification = await notification_manager.send_achievement_notification(
            achievement_type="streak_7",
            user_id=test_user.id,
        )

        # Handle share achievement action
        result = await notification_manager.handle_notification_action(
            user_id=test_user.id,
            notification_id=notification.id,
            action="share_achievement",
            action_data={"achievement_type": "streak_7"},
        )

        assert result["success"] is True
        assert result["action"] == "share_achievement"

    async def test_handle_notification_action_invalid_action(
        self,
        notification_manager,
        test_user,
        test_task,
    ):
        """Test handling invalid action from notification
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        # Send a notification
        notification = await notification_manager.send_rich_task_reminder_notification(
            task_id=test_task.id,
            user_id=test_user.id,
        )

        # Handle invalid action
        result = await notification_manager.handle_notification_action(
            user_id=test_user.id,
            notification_id=notification.id,
            action="invalid_action",
            action_data={},
        )

        assert result["success"] is False
        assert "Unknown action" in result["error"]

    async def test_handle_notification_action_notification_not_found(
        self,
        notification_manager,
        test_user,
    ):
        """Test handling action when notification doesn't exist
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        fake_notification_id = uuid4()

        result = await notification_manager.handle_notification_action(
            user_id=test_user.id,
            notification_id=fake_notification_id,
            action="complete_task",
            action_data={"task_id": str(uuid4())},
        )

        assert result["success"] is False
        assert "Notification not found" in result["error"]

    async def test_rich_notification_with_multiple_channels(
        self,
        notification_manager,
        test_user,
        test_task,
    ):
        """Test rich notification is sent via multiple channels
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        notification = await notification_manager.send_rich_task_reminder_notification(
            task_id=test_task.id,
            user_id=test_user.id,
        )

        assert notification is not None
        # Verify notification includes multiple channels
        assert len(notification.channels) >= 2
        assert "push" in notification.channels
        assert "in_app" in notification.channels

    async def test_rich_notification_preserves_task_details(
        self,
        notification_manager,
        test_user,
        test_task,
    ):
        """Test rich notification preserves all task details
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        notification = await notification_manager.send_rich_task_reminder_notification(
            task_id=test_task.id,
            user_id=test_user.id,
        )

        assert notification is not None
        assert notification.task_details is not None
        
        # task_details is stored as JSONB in database, so it comes back as a dict
        task_details = notification.task_details
        if isinstance(task_details, dict):
            # Verify all task details are preserved (as dict)
            assert str(test_task.id) == task_details.get("task_id")
            assert test_task.title == task_details.get("title")
            assert test_task.description == task_details.get("description")
            assert test_task.priority == task_details.get("priority")
            assert test_task.status == task_details.get("status")
            assert test_task.estimated_duration_hours == task_details.get("estimated_duration_hours")
        else:
            # If it's a Pydantic model, verify as object attributes
            assert task_details.task_id == test_task.id
            assert task_details.title == test_task.title
            assert task_details.description == test_task.description
            assert task_details.priority == test_task.priority
            assert task_details.status == test_task.status
            assert task_details.estimated_duration_hours == test_task.estimated_duration_hours

    async def test_rich_notification_action_buttons_have_correct_structure(
        self,
        notification_manager,
        test_user,
        test_task,
    ):
        """Test rich notification action buttons have correct structure
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        notification = await notification_manager.send_rich_task_reminder_notification(
            task_id=test_task.id,
            user_id=test_user.id,
        )

        assert notification is not None
        assert notification.action_buttons is not None
        
        # action_buttons is stored as JSONB in database, so it comes back as a list of dicts
        buttons = notification.action_buttons
        
        # Verify each button has required fields
        for button in buttons:
            if isinstance(button, dict):
                # Button is a dict (from JSONB storage)
                assert 'id' in button
                assert 'title' in button
                assert 'action' in button
                assert 'action_data' in button
                
                # Verify fields are not empty
                assert button['id'] is not None
                assert button['title'] is not None
                assert button['action'] is not None
                assert button['action_data'] is not None
            else:
                # Button is a Pydantic model object
                assert hasattr(button, 'id')
                assert hasattr(button, 'title')
                assert hasattr(button, 'action')
                assert hasattr(button, 'action_data')
                
                # Verify fields are not empty
                assert button.id is not None
                assert button.title is not None
                assert button.action is not None
                assert button.action_data is not None

    async def test_rich_notification_deep_link_format(
        self,
        notification_manager,
        test_user,
        test_task,
    ):
        """Test rich notification deep link has correct format
        
        Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5
        """
        notification = await notification_manager.send_rich_task_reminder_notification(
            task_id=test_task.id,
            user_id=test_user.id,
        )

        assert notification is not None
        assert notification.deep_link is not None
        
        # Verify deep link format
        assert notification.deep_link.startswith("app://")
        assert str(test_task.id) in notification.deep_link

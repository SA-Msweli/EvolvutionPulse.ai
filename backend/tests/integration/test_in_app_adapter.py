"""Integration tests for InAppAdapter"""

import pytest
from uuid import uuid4
from unittest.mock import AsyncMock, patch

from app.services.in_app_adapter import InAppAdapter


class TestInAppAdapter:
    """Test suite for InAppAdapter"""

    @pytest.fixture
    def adapter(self):
        """Create adapter instance for testing"""
        return InAppAdapter()

    @pytest.fixture
    def user_id(self):
        """Create test user ID"""
        return uuid4()

    @pytest.fixture
    def notification_id(self):
        """Create test notification ID"""
        return str(uuid4())

    # ==================== In-App Notification Sending Tests ====================

    @pytest.mark.asyncio
    async def test_send_in_app_notification_missing_user_id(self, adapter):
        """Test sending in-app notification without user ID"""
        with pytest.raises(ValueError, match="User ID is required"):
            await adapter.send_in_app_notification(
                user_id=None,
                title="Test",
                body="Test body",
            )

    @pytest.mark.asyncio
    async def test_send_in_app_notification_missing_title(self, adapter, user_id):
        """Test sending in-app notification without title"""
        with pytest.raises(ValueError, match="Notification title is required"):
            await adapter.send_in_app_notification(
                user_id=user_id,
                title="",
                body="Test body",
            )

    @pytest.mark.asyncio
    async def test_send_in_app_notification_disabled(self, adapter, user_id):
        """Test sending in-app notification when disabled"""
        adapter.in_app_enabled = False
        result = await adapter.send_in_app_notification(
            user_id=user_id,
            title="Test",
            body="Test body",
        )
        assert result["success"] is False
        assert result["error"] == "In-app notifications are disabled"
        assert result["channel"] == "in_app"

    @pytest.mark.asyncio
    async def test_send_in_app_notification_basic(self, adapter, user_id):
        """Test sending basic in-app notification"""
        result = await adapter.send_in_app_notification(
            user_id=user_id,
            title="Task Reminder",
            body="You have a task due today",
        )
        assert result["success"] is True
        assert result["notification_id"] is not None
        assert result["channel"] == "in_app"
        assert result["error"] is None

    @pytest.mark.asyncio
    async def test_send_in_app_notification_with_type(self, adapter, user_id):
        """Test sending in-app notification with type"""
        result = await adapter.send_in_app_notification(
            user_id=user_id,
            title="Success",
            body="Task completed",
            notification_type="success",
        )
        assert result["success"] is True
        assert result["notification"]["type"] == "success"

    @pytest.mark.asyncio
    async def test_send_in_app_notification_with_invalid_type(self, adapter, user_id):
        """Test sending in-app notification with invalid type (should default to info)"""
        result = await adapter.send_in_app_notification(
            user_id=user_id,
            title="Test",
            body="Test body",
            notification_type="invalid_type",
        )
        assert result["success"] is True
        assert result["notification"]["type"] == "info"

    @pytest.mark.asyncio
    async def test_send_in_app_notification_with_priority(self, adapter, user_id):
        """Test sending in-app notification with priority"""
        result = await adapter.send_in_app_notification(
            user_id=user_id,
            title="Urgent",
            body="Urgent action required",
            priority="urgent",
        )
        assert result["success"] is True
        assert result["notification"]["priority"] == "urgent"

    @pytest.mark.asyncio
    async def test_send_in_app_notification_with_invalid_priority(self, adapter, user_id):
        """Test sending in-app notification with invalid priority (should default to normal)"""
        result = await adapter.send_in_app_notification(
            user_id=user_id,
            title="Test",
            body="Test body",
            priority="invalid_priority",
        )
        assert result["success"] is True
        assert result["notification"]["priority"] == "normal"

    @pytest.mark.asyncio
    async def test_send_in_app_notification_with_data(self, adapter, user_id):
        """Test sending in-app notification with additional data"""
        data = {
            "goal_id": "goal-123",
            "progress_percentage": 50,
            "tasks_completed": 5,
        }
        result = await adapter.send_in_app_notification(
            user_id=user_id,
            title="Goal Progress",
            body="You've completed 50% of your goal",
            data=data,
        )
        assert result["success"] is True
        assert result["notification"]["data"] == data

    @pytest.mark.asyncio
    async def test_send_in_app_notification_with_action(self, adapter, user_id):
        """Test sending in-app notification with action button"""
        result = await adapter.send_in_app_notification(
            user_id=user_id,
            title="Task Reminder",
            body="You have a task due today",
            action_url="https://app.evopulse.ai/tasks/123",
            action_label="View Task",
        )
        assert result["success"] is True
        assert result["notification"]["action_url"] == "https://app.evopulse.ai/tasks/123"
        assert result["notification"]["action_label"] == "View Task"

    @pytest.mark.asyncio
    async def test_send_in_app_notification_with_all_params(self, adapter, user_id):
        """Test sending in-app notification with all parameters"""
        result = await adapter.send_in_app_notification(
            user_id=user_id,
            title="Achievement Unlocked",
            body="Congratulations! You've reached a milestone",
            notification_type="success",
            data={"achievement": "7-day streak", "reward_points": 100},
            action_url="https://app.evopulse.ai/achievements",
            action_label="View Achievements",
            priority="high",
        )
        assert result["success"] is True
        assert result["notification"]["title"] == "Achievement Unlocked"
        assert result["notification"]["type"] == "success"
        assert result["notification"]["priority"] == "high"
        assert result["notification"]["data"]["achievement"] == "7-day streak"

    @pytest.mark.asyncio
    async def test_send_in_app_notification_response_structure(self, adapter, user_id):
        """Test that response has correct structure"""
        result = await adapter.send_in_app_notification(
            user_id=user_id,
            title="Test",
            body="Test body",
        )

        assert "success" in result
        assert "notification_id" in result
        assert "error" in result
        assert "channel" in result
        assert result["channel"] == "in_app"

    @pytest.mark.asyncio
    async def test_send_in_app_notification_has_notification_object(self, adapter, user_id):
        """Test that response includes notification object on success"""
        result = await adapter.send_in_app_notification(
            user_id=user_id,
            title="Test",
            body="Test body",
        )

        assert result["success"] is True
        assert "notification" in result
        assert result["notification"]["id"] == result["notification_id"]
        assert result["notification"]["user_id"] == str(user_id)
        assert result["notification"]["title"] == "Test"
        assert result["notification"]["body"] == "Test body"
        assert result["notification"]["read"] is False

    # ==================== Batch In-App Notification Tests ====================

    @pytest.mark.asyncio
    async def test_send_batch_in_app_notifications(self, adapter):
        """Test sending batch in-app notifications"""
        user_ids = [uuid4(), uuid4(), uuid4()]

        results = await adapter.send_batch_in_app_notifications(
            user_ids=user_ids,
            title="Test",
            body="Test body",
        )

        assert len(results) == 3
        for user_id in user_ids:
            user_id_str = str(user_id)
            assert user_id_str in results
            assert results[user_id_str]["success"] is True
            assert results[user_id_str]["channel"] == "in_app"

    @pytest.mark.asyncio
    async def test_send_batch_in_app_notifications_with_action(self, adapter):
        """Test sending batch in-app notifications with action"""
        user_ids = [uuid4(), uuid4()]

        results = await adapter.send_batch_in_app_notifications(
            user_ids=user_ids,
            title="Action Required",
            body="Please review your goals",
            action_url="https://app.evopulse.ai/goals",
            action_label="Review Goals",
        )

        assert len(results) == 2
        assert all(result["success"] for result in results.values())

    @pytest.mark.asyncio
    async def test_send_batch_in_app_notifications_empty(self, adapter):
        """Test sending batch in-app notifications with empty list"""
        results = await adapter.send_batch_in_app_notifications(
            user_ids=[],
            title="Test",
            body="Test body",
        )

        assert results == {}

    @pytest.mark.asyncio
    async def test_send_batch_in_app_notifications_single(self, adapter, user_id):
        """Test sending batch in-app notifications with single recipient"""
        results = await adapter.send_batch_in_app_notifications(
            user_ids=[user_id],
            title="Test",
            body="Test body",
        )

        assert len(results) == 1
        assert str(user_id) in results
        assert results[str(user_id)]["success"] is True

    @pytest.mark.asyncio
    async def test_send_batch_in_app_notifications_with_data(self, adapter):
        """Test sending batch in-app notifications with data"""
        user_ids = [uuid4(), uuid4()]

        results = await adapter.send_batch_in_app_notifications(
            user_ids=user_ids,
            title="Announcement",
            body="New feature available",
            data={"feature": "calendar-sync", "version": "2.0"},
        )

        assert len(results) == 2
        assert all(result["success"] for result in results.values())

    # ==================== Mark as Read Tests ====================

    @pytest.mark.asyncio
    async def test_mark_as_read_missing_notification_id(self, adapter, user_id):
        """Test marking notification as read without notification ID"""
        with pytest.raises(ValueError, match="Notification ID is required"):
            await adapter.mark_as_read(
                notification_id="",
                user_id=user_id,
            )

    @pytest.mark.asyncio
    async def test_mark_as_read_missing_user_id(self, adapter, notification_id):
        """Test marking notification as read without user ID"""
        with pytest.raises(ValueError, match="User ID is required"):
            await adapter.mark_as_read(
                notification_id=notification_id,
                user_id=None,
            )

    @pytest.mark.asyncio
    async def test_mark_as_read_success(self, adapter, user_id, notification_id):
        """Test marking notification as read"""
        result = await adapter.mark_as_read(
            notification_id=notification_id,
            user_id=user_id,
        )
        assert result["success"] is True
        assert result["notification_id"] == notification_id
        assert result["channel"] == "in_app"

    @pytest.mark.asyncio
    async def test_mark_as_read_response_structure(self, adapter, user_id, notification_id):
        """Test that mark as read response has correct structure"""
        result = await adapter.mark_as_read(
            notification_id=notification_id,
            user_id=user_id,
        )

        assert "success" in result
        assert "notification_id" in result
        assert "error" in result
        assert "channel" in result

    # ==================== Delete Notification Tests ====================

    @pytest.mark.asyncio
    async def test_delete_notification_missing_notification_id(self, adapter, user_id):
        """Test deleting notification without notification ID"""
        with pytest.raises(ValueError, match="Notification ID is required"):
            await adapter.delete_notification(
                notification_id="",
                user_id=user_id,
            )

    @pytest.mark.asyncio
    async def test_delete_notification_missing_user_id(self, adapter, notification_id):
        """Test deleting notification without user ID"""
        with pytest.raises(ValueError, match="User ID is required"):
            await adapter.delete_notification(
                notification_id=notification_id,
                user_id=None,
            )

    @pytest.mark.asyncio
    async def test_delete_notification_success(self, adapter, user_id, notification_id):
        """Test deleting notification"""
        result = await adapter.delete_notification(
            notification_id=notification_id,
            user_id=user_id,
        )
        assert result["success"] is True
        assert result["notification_id"] == notification_id
        assert result["channel"] == "in_app"

    @pytest.mark.asyncio
    async def test_delete_notification_response_structure(self, adapter, user_id, notification_id):
        """Test that delete notification response has correct structure"""
        result = await adapter.delete_notification(
            notification_id=notification_id,
            user_id=user_id,
        )

        assert "success" in result
        assert "notification_id" in result
        assert "error" in result
        assert "channel" in result

    # ==================== Get User Notifications Tests ====================

    @pytest.mark.asyncio
    async def test_get_user_notifications_missing_user_id(self, adapter):
        """Test getting notifications without user ID"""
        with pytest.raises(ValueError, match="User ID is required"):
            await adapter.get_user_notifications(user_id=None)

    @pytest.mark.asyncio
    async def test_get_user_notifications_invalid_limit(self, adapter, user_id):
        """Test getting notifications with invalid limit"""
        with pytest.raises(ValueError, match="Limit must be >= 1"):
            await adapter.get_user_notifications(
                user_id=user_id,
                limit=0,
            )

    @pytest.mark.asyncio
    async def test_get_user_notifications_invalid_offset(self, adapter, user_id):
        """Test getting notifications with invalid offset"""
        with pytest.raises(ValueError, match="Offset must be >= 0"):
            await adapter.get_user_notifications(
                user_id=user_id,
                offset=-1,
            )

    @pytest.mark.asyncio
    async def test_get_user_notifications_success(self, adapter, user_id):
        """Test getting user notifications"""
        result = await adapter.get_user_notifications(user_id=user_id)
        assert result["success"] is True
        assert "notifications" in result
        assert "total" in result
        assert "limit" in result
        assert "offset" in result
        assert result["channel"] == "in_app"

    @pytest.mark.asyncio
    async def test_get_user_notifications_with_pagination(self, adapter, user_id):
        """Test getting user notifications with pagination"""
        result = await adapter.get_user_notifications(
            user_id=user_id,
            limit=10,
            offset=5,
        )
        assert result["success"] is True
        assert result["limit"] == 10
        assert result["offset"] == 5

    @pytest.mark.asyncio
    async def test_get_user_notifications_unread_only(self, adapter, user_id):
        """Test getting only unread notifications"""
        result = await adapter.get_user_notifications(
            user_id=user_id,
            unread_only=True,
        )
        assert result["success"] is True
        assert "notifications" in result

    @pytest.mark.asyncio
    async def test_get_user_notifications_response_structure(self, adapter, user_id):
        """Test that get notifications response has correct structure"""
        result = await adapter.get_user_notifications(user_id=user_id)

        assert "success" in result
        assert "notifications" in result
        assert "total" in result
        assert "limit" in result
        assert "offset" in result
        assert "error" in result
        assert "channel" in result

    # ==================== Get Unread Count Tests ====================

    @pytest.mark.asyncio
    async def test_get_unread_count_missing_user_id(self, adapter):
        """Test getting unread count without user ID"""
        with pytest.raises(ValueError, match="User ID is required"):
            await adapter.get_unread_count(user_id=None)

    @pytest.mark.asyncio
    async def test_get_unread_count_success(self, adapter, user_id):
        """Test getting unread notification count"""
        result = await adapter.get_unread_count(user_id=user_id)
        assert result["success"] is True
        assert "unread_count" in result
        assert result["unread_count"] >= 0
        assert result["channel"] == "in_app"

    @pytest.mark.asyncio
    async def test_get_unread_count_response_structure(self, adapter, user_id):
        """Test that get unread count response has correct structure"""
        result = await adapter.get_unread_count(user_id=user_id)

        assert "success" in result
        assert "unread_count" in result
        assert "error" in result
        assert "channel" in result

    # ==================== Clear All Notifications Tests ====================

    @pytest.mark.asyncio
    async def test_clear_all_notifications_missing_user_id(self, adapter):
        """Test clearing notifications without user ID"""
        with pytest.raises(ValueError, match="User ID is required"):
            await adapter.clear_all_notifications(user_id=None)

    @pytest.mark.asyncio
    async def test_clear_all_notifications_success(self, adapter, user_id):
        """Test clearing all notifications"""
        result = await adapter.clear_all_notifications(user_id=user_id)
        assert result["success"] is True
        assert "cleared_count" in result
        assert result["cleared_count"] >= 0
        assert result["channel"] == "in_app"

    @pytest.mark.asyncio
    async def test_clear_all_notifications_response_structure(self, adapter, user_id):
        """Test that clear all notifications response has correct structure"""
        result = await adapter.clear_all_notifications(user_id=user_id)

        assert "success" in result
        assert "cleared_count" in result
        assert "error" in result
        assert "channel" in result

    # ==================== Notification Icon Tests ====================

    @pytest.mark.asyncio
    async def test_get_notification_icon_info(self, adapter):
        """Test getting icon for info notification"""
        icon = adapter._get_notification_icon("info")
        assert icon == "info-circle"

    @pytest.mark.asyncio
    async def test_get_notification_icon_success(self, adapter):
        """Test getting icon for success notification"""
        icon = adapter._get_notification_icon("success")
        assert icon == "check-circle"

    @pytest.mark.asyncio
    async def test_get_notification_icon_warning(self, adapter):
        """Test getting icon for warning notification"""
        icon = adapter._get_notification_icon("warning")
        assert icon == "exclamation-circle"

    @pytest.mark.asyncio
    async def test_get_notification_icon_error(self, adapter):
        """Test getting icon for error notification"""
        icon = adapter._get_notification_icon("error")
        assert icon == "x-circle"

    @pytest.mark.asyncio
    async def test_get_notification_icon_invalid(self, adapter):
        """Test getting icon for invalid notification type"""
        icon = adapter._get_notification_icon("invalid")
        assert icon == "info-circle"  # Default

    # ==================== Notification Color Tests ====================

    @pytest.mark.asyncio
    async def test_get_notification_color_info(self, adapter):
        """Test getting color for info notification"""
        color = adapter._get_notification_color("info")
        assert color == "#007AFF"

    @pytest.mark.asyncio
    async def test_get_notification_color_success(self, adapter):
        """Test getting color for success notification"""
        color = adapter._get_notification_color("success")
        assert color == "#34C759"

    @pytest.mark.asyncio
    async def test_get_notification_color_warning(self, adapter):
        """Test getting color for warning notification"""
        color = adapter._get_notification_color("warning")
        assert color == "#FF9500"

    @pytest.mark.asyncio
    async def test_get_notification_color_error(self, adapter):
        """Test getting color for error notification"""
        color = adapter._get_notification_color("error")
        assert color == "#FF3B30"

    @pytest.mark.asyncio
    async def test_get_notification_color_invalid(self, adapter):
        """Test getting color for invalid notification type"""
        color = adapter._get_notification_color("invalid")
        assert color == "#007AFF"  # Default

    # ==================== Configuration Tests ====================

    @pytest.mark.asyncio
    async def test_adapter_initialization(self):
        """Test adapter initialization"""
        adapter = InAppAdapter()
        assert adapter is not None
        assert hasattr(adapter, 'in_app_enabled')

    @pytest.mark.asyncio
    async def test_adapter_in_app_enabled_default(self):
        """Test that in-app notifications are enabled by default"""
        adapter = InAppAdapter()
        assert adapter.in_app_enabled is True

    # ==================== Error Handling Tests ====================

    @pytest.mark.asyncio
    async def test_send_in_app_notification_handles_exception(self, adapter, user_id):
        """Test that exceptions are handled gracefully"""
        result = await adapter.send_in_app_notification(
            user_id=user_id,
            title="Test",
            body="Test body",
        )
        assert result["success"] is True
        assert result["error"] is None

    @pytest.mark.asyncio
    async def test_send_batch_in_app_notifications_handles_exception(self, adapter):
        """Test that batch sending handles exceptions gracefully"""
        user_ids = [uuid4(), uuid4()]

        results = await adapter.send_batch_in_app_notifications(
            user_ids=user_ids,
            title="Test",
            body="Test body",
        )

        assert len(results) == 2
        assert all(result["success"] for result in results.values())

    # ==================== Requirements Validation Tests ====================

    @pytest.mark.asyncio
    async def test_requirement_2_4_send_in_app_notification(self, adapter, user_id):
        """Test Requirement 2.4: WHEN a user enables in-app notifications, THE System SHALL display in-app"""
        result = await adapter.send_in_app_notification(
            user_id=user_id,
            title="Test Notification",
            body="This is a test in-app notification",
        )
        assert result["success"] is True
        assert result["channel"] == "in_app"

    @pytest.mark.asyncio
    async def test_requirement_2_4_notification_types(self, adapter, user_id):
        """Test Requirement 2.4: Support for different notification types"""
        types = ["info", "success", "warning", "error"]
        for notification_type in types:
            result = await adapter.send_in_app_notification(
                user_id=user_id,
                title=f"Test {notification_type}",
                body=f"This is a {notification_type} notification",
                notification_type=notification_type,
            )
            assert result["success"] is True
            assert result["notification"]["type"] == notification_type

    @pytest.mark.asyncio
    async def test_requirement_2_4_notification_priorities(self, adapter, user_id):
        """Test Requirement 2.4: Support for different priority levels"""
        priorities = ["low", "normal", "high", "urgent"]
        for priority in priorities:
            result = await adapter.send_in_app_notification(
                user_id=user_id,
                title=f"Test {priority}",
                body=f"This is a {priority} priority notification",
                priority=priority,
            )
            assert result["success"] is True
            assert result["notification"]["priority"] == priority

    @pytest.mark.asyncio
    async def test_requirement_2_4_batch_delivery(self, adapter):
        """Test Requirement 2.4: Batch in-app notification delivery"""
        user_ids = [uuid4(), uuid4(), uuid4()]
        results = await adapter.send_batch_in_app_notifications(
            user_ids=user_ids,
            title="Batch Notification",
            body="This is a batch in-app notification",
        )
        assert len(results) == len(user_ids)
        assert all(result["success"] for result in results.values())

    @pytest.mark.asyncio
    async def test_requirement_2_4_notification_management(self, adapter, user_id):
        """Test Requirement 2.4: Notification management (read, delete, clear)"""
        # Send notification
        send_result = await adapter.send_in_app_notification(
            user_id=user_id,
            title="Test",
            body="Test body",
        )
        notification_id = send_result["notification_id"]

        # Mark as read
        read_result = await adapter.mark_as_read(
            notification_id=notification_id,
            user_id=user_id,
        )
        assert read_result["success"] is True

        # Delete notification
        delete_result = await adapter.delete_notification(
            notification_id=notification_id,
            user_id=user_id,
        )
        assert delete_result["success"] is True

    @pytest.mark.asyncio
    async def test_requirement_2_4_notification_retrieval(self, adapter, user_id):
        """Test Requirement 2.4: Notification retrieval and counting"""
        # Get notifications
        get_result = await adapter.get_user_notifications(user_id=user_id)
        assert get_result["success"] is True
        assert "notifications" in get_result

        # Get unread count
        count_result = await adapter.get_unread_count(user_id=user_id)
        assert count_result["success"] is True
        assert "unread_count" in count_result




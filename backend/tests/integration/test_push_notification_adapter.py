"""Integration tests for PushNotificationAdapter"""

import pytest
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.push_notification_adapter import PushNotificationAdapter


class TestPushNotificationAdapter:
    """Test suite for PushNotificationAdapter"""

    @pytest.fixture
    def adapter(self):
        """Create adapter instance for testing"""
        return PushNotificationAdapter()

    @pytest.fixture
    def user_id(self):
        """Create test user ID"""
        return uuid4()

    @pytest.fixture
    def android_device_token(self):
        """Create test Android device token"""
        return "f" * 152  # FCM tokens are typically 152+ characters

    @pytest.fixture
    def ios_device_token(self):
        """Create test iOS device token"""
        return "a" * 64  # iOS tokens are 64 hex characters

    # ==================== Device Token Validation Tests ====================

    @pytest.mark.asyncio
    async def test_validate_device_token_valid_ios(self, adapter, ios_device_token):
        """Test validation of valid iOS device token"""
        result = await adapter.validate_device_token(ios_device_token, "ios")
        assert result is True

    @pytest.mark.asyncio
    async def test_validate_device_token_valid_ios_with_spaces(self, adapter):
        """Test validation of iOS device token with spaces"""
        token = "a" * 32 + " " + "a" * 32
        result = await adapter.validate_device_token(token, "ios")
        assert result is True

    @pytest.mark.asyncio
    async def test_validate_device_token_valid_ios_with_dashes(self, adapter):
        """Test validation of iOS device token with dashes"""
        token = "a" * 16 + "-" + "a" * 16 + "-" + "a" * 16 + "-" + "a" * 16
        result = await adapter.validate_device_token(token, "ios")
        assert result is True

    @pytest.mark.asyncio
    async def test_validate_device_token_invalid_ios_too_short(self, adapter):
        """Test validation of iOS device token that's too short"""
        token = "a" * 32
        result = await adapter.validate_device_token(token, "ios")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_device_token_invalid_ios_non_hex(self, adapter):
        """Test validation of iOS device token with non-hex characters"""
        token = "g" * 64
        result = await adapter.validate_device_token(token, "ios")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_device_token_valid_android(self, adapter, android_device_token):
        """Test validation of valid Android device token"""
        result = await adapter.validate_device_token(android_device_token, "android")
        assert result is True

    @pytest.mark.asyncio
    async def test_validate_device_token_invalid_android_too_short(self, adapter):
        """Test validation of Android device token that's too short"""
        token = "f" * 50
        result = await adapter.validate_device_token(token, "android")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_device_token_empty(self, adapter):
        """Test validation of empty device token"""
        result = await adapter.validate_device_token("", "ios")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_device_token_invalid_platform(self, adapter, ios_device_token):
        """Test validation with invalid platform"""
        result = await adapter.validate_device_token(ios_device_token, "invalid")
        assert result is False

    # ==================== Push Notification Sending Tests ====================

    @pytest.mark.asyncio
    async def test_send_push_notification_invalid_platform(self, adapter, user_id, ios_device_token):
        """Test sending push notification with invalid platform"""
        with pytest.raises(ValueError, match="Invalid platform"):
            await adapter.send_push_notification(
                user_id=user_id,
                device_token=ios_device_token,
                platform="invalid",
                title="Test",
                body="Test body",
            )

    @pytest.mark.asyncio
    async def test_send_push_notification_missing_device_token(self, adapter, user_id):
        """Test sending push notification without device token"""
        with pytest.raises(ValueError, match="Device token is required"):
            await adapter.send_push_notification(
                user_id=user_id,
                device_token="",
                platform="ios",
                title="Test",
                body="Test body",
            )

    @pytest.mark.asyncio
    async def test_send_push_notification_fcm_not_configured(self, adapter, user_id, android_device_token):
        """Test sending FCM notification when not configured"""
        adapter.fcm_enabled = False
        result = await adapter.send_push_notification(
            user_id=user_id,
            device_token=android_device_token,
            platform="android",
            title="Test",
            body="Test body",
        )
        assert result["success"] is False
        assert result["error"] == "FCM not configured"
        assert result["platform"] == "android"

    @pytest.mark.asyncio
    async def test_send_push_notification_apns_not_configured(self, adapter, user_id, ios_device_token):
        """Test sending APNs notification when not configured"""
        adapter.apns_enabled = False
        result = await adapter.send_push_notification(
            user_id=user_id,
            device_token=ios_device_token,
            platform="ios",
            title="Test",
            body="Test body",
        )
        assert result["success"] is False
        assert result["error"] == "APNs not configured"
        assert result["platform"] == "ios"

    @pytest.mark.asyncio
    async def test_send_push_notification_with_data(self, adapter, user_id, ios_device_token):
        """Test sending push notification with additional data"""
        adapter.apns_enabled = False
        result = await adapter.send_push_notification(
            user_id=user_id,
            device_token=ios_device_token,
            platform="ios",
            title="Test",
            body="Test body",
            data={"task_id": "123", "action": "complete"},
        )
        assert result["success"] is False
        assert result["platform"] == "ios"

    @pytest.mark.asyncio
    async def test_send_push_notification_with_badge(self, adapter, user_id, ios_device_token):
        """Test sending iOS push notification with badge"""
        adapter.apns_enabled = False
        result = await adapter.send_push_notification(
            user_id=user_id,
            device_token=ios_device_token,
            platform="ios",
            title="Test",
            body="Test body",
            badge=5,
        )
        assert result["success"] is False
        assert result["platform"] == "ios"

    @pytest.mark.asyncio
    async def test_send_push_notification_with_custom_sound(self, adapter, user_id, ios_device_token):
        """Test sending push notification with custom sound"""
        adapter.apns_enabled = False
        result = await adapter.send_push_notification(
            user_id=user_id,
            device_token=ios_device_token,
            platform="ios",
            title="Test",
            body="Test body",
            sound="notification.wav",
        )
        assert result["success"] is False
        assert result["platform"] == "ios"

    # ==================== Batch Notification Tests ====================

    @pytest.mark.asyncio
    async def test_send_batch_push_notifications(self, adapter, user_id, ios_device_token, android_device_token):
        """Test sending batch push notifications to multiple devices"""
        adapter.fcm_enabled = False
        adapter.apns_enabled = False

        device_tokens = {
            "ios": ios_device_token,
            "android": android_device_token,
        }

        results = await adapter.send_batch_push_notifications(
            user_id=user_id,
            device_tokens=device_tokens,
            title="Test",
            body="Test body",
        )

        assert "ios" in results
        assert "android" in results
        assert results["ios"]["success"] is False
        assert results["android"]["success"] is False

    @pytest.mark.asyncio
    async def test_send_batch_push_notifications_with_data(self, adapter, user_id, ios_device_token, android_device_token):
        """Test sending batch push notifications with data"""
        adapter.fcm_enabled = False
        adapter.apns_enabled = False

        device_tokens = {
            "ios": ios_device_token,
            "android": android_device_token,
        }

        data = {"task_id": "123", "action": "complete"}

        results = await adapter.send_batch_push_notifications(
            user_id=user_id,
            device_tokens=device_tokens,
            title="Test",
            body="Test body",
            data=data,
        )

        assert len(results) == 2
        assert all(not result["success"] for result in results.values())

    @pytest.mark.asyncio
    async def test_send_batch_push_notifications_empty(self, adapter, user_id):
        """Test sending batch push notifications with empty device tokens"""
        results = await adapter.send_batch_push_notifications(
            user_id=user_id,
            device_tokens={},
            title="Test",
            body="Test body",
        )

        assert results == {}

    @pytest.mark.asyncio
    async def test_send_batch_push_notifications_invalid_platform(self, adapter, user_id, ios_device_token):
        """Test sending batch push notifications with invalid platform"""
        device_tokens = {
            "invalid": ios_device_token,
        }

        results = await adapter.send_batch_push_notifications(
            user_id=user_id,
            device_tokens=device_tokens,
            title="Test",
            body="Test body",
        )

        # Invalid platforms should be skipped
        assert "invalid" not in results

    # ==================== Error Handling Tests ====================

    @pytest.mark.asyncio
    async def test_send_push_notification_handles_exception(self, adapter, user_id, ios_device_token):
        """Test that exceptions are handled gracefully"""
        adapter.apns_enabled = False
        result = await adapter.send_push_notification(
            user_id=user_id,
            device_token=ios_device_token,
            platform="ios",
            title="Test",
            body="Test body",
        )
        assert result["success"] is False
        assert result["error"] is not None

    @pytest.mark.asyncio
    async def test_send_push_notification_returns_correct_structure(self, adapter, user_id, ios_device_token):
        """Test that response has correct structure"""
        adapter.apns_enabled = False
        result = await adapter.send_push_notification(
            user_id=user_id,
            device_token=ios_device_token,
            platform="ios",
            title="Test",
            body="Test body",
        )

        assert "success" in result
        assert "message_id" in result
        assert "error" in result
        assert "platform" in result

    # ==================== Configuration Tests ====================

    @pytest.mark.asyncio
    async def test_adapter_initialization(self):
        """Test adapter initialization with default settings"""
        adapter = PushNotificationAdapter()
        assert adapter is not None
        assert hasattr(adapter, 'fcm_enabled')
        assert hasattr(adapter, 'apns_enabled')

    @pytest.mark.asyncio
    async def test_adapter_fcm_configuration(self):
        """Test adapter FCM configuration"""
        adapter = PushNotificationAdapter()
        assert hasattr(adapter, 'fcm_api_key')
        assert hasattr(adapter, 'fcm_enabled')

    @pytest.mark.asyncio
    async def test_adapter_apns_configuration(self):
        """Test adapter APNs configuration"""
        adapter = PushNotificationAdapter()
        assert hasattr(adapter, 'apns_key_id')
        assert hasattr(adapter, 'apns_team_id')
        assert hasattr(adapter, 'apns_bundle_id')
        assert hasattr(adapter, 'apns_key_path')
        assert hasattr(adapter, 'apns_enabled')


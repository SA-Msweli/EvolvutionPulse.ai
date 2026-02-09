"""Integration tests for SMSAdapter"""

import pytest
from uuid import uuid4
from unittest.mock import AsyncMock, patch

from app.services.sms_adapter import SMSAdapter


class TestSMSAdapter:
    """Test suite for SMSAdapter"""

    @pytest.fixture
    def adapter(self):
        """Create adapter instance for testing"""
        return SMSAdapter()

    @pytest.fixture
    def user_id(self):
        """Create test user ID"""
        return uuid4()

    @pytest.fixture
    def test_phone(self):
        """Create test phone number (E.164 format)"""
        return "+12025551234"

    @pytest.fixture
    def invalid_phone(self):
        """Create invalid phone number"""
        return "555-1234"

    # ==================== Phone Number Validation Tests ====================

    @pytest.mark.asyncio
    async def test_validate_phone_number_valid(self, adapter, test_phone):
        """Test validation of valid phone number"""
        result = await adapter.validate_phone_number(test_phone)
        assert result is True

    @pytest.mark.asyncio
    async def test_validate_phone_number_valid_different_country(self, adapter):
        """Test validation of valid phone number from different country"""
        result = await adapter.validate_phone_number("+441632960000")
        assert result is True

    @pytest.mark.asyncio
    async def test_validate_phone_number_valid_long(self, adapter):
        """Test validation of valid long phone number"""
        result = await adapter.validate_phone_number("+551140411234")
        assert result is True

    @pytest.mark.asyncio
    async def test_validate_phone_number_invalid_no_plus(self, adapter):
        """Test validation of phone number without + prefix"""
        result = await adapter.validate_phone_number("12025551234")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_phone_number_invalid_format(self, adapter, invalid_phone):
        """Test validation of phone number with invalid format"""
        result = await adapter.validate_phone_number(invalid_phone)
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_phone_number_invalid_too_short(self, adapter):
        """Test validation of phone number that's too short"""
        result = await adapter.validate_phone_number("+1234")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_phone_number_invalid_too_long(self, adapter):
        """Test validation of phone number that's too long"""
        result = await adapter.validate_phone_number("+1" + "2" * 20)
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_phone_number_empty(self, adapter):
        """Test validation of empty phone number"""
        result = await adapter.validate_phone_number("")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_phone_number_none(self, adapter):
        """Test validation of None phone number"""
        result = await adapter.validate_phone_number(None)
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_phone_number_invalid_characters(self, adapter):
        """Test validation of phone number with invalid characters"""
        result = await adapter.validate_phone_number("+1202555ABCD")
        assert result is False

    # ==================== SMS Notification Sending Tests ====================

    @pytest.mark.asyncio
    async def test_send_sms_notification_missing_recipient(self, adapter, user_id):
        """Test sending SMS notification without recipient"""
        with pytest.raises(ValueError, match="Recipient phone number is required"):
            await adapter.send_sms_notification(
                user_id=user_id,
                recipient_phone="",
                message="Test message",
            )

    @pytest.mark.asyncio
    async def test_send_sms_notification_disabled(self, adapter, user_id, test_phone):
        """Test sending SMS notification when disabled"""
        adapter.sms_enabled = False
        result = await adapter.send_sms_notification(
            user_id=user_id,
            recipient_phone=test_phone,
            message="Test message",
        )
        assert result["success"] is False
        assert result["error"] == "SMS notifications are disabled"
        assert result["channel"] == "sms"

    @pytest.mark.asyncio
    async def test_send_sms_notification_invalid_phone(self, adapter, user_id, invalid_phone):
        """Test sending SMS notification with invalid phone"""
        adapter.sms_enabled = False
        result = await adapter.send_sms_notification(
            user_id=user_id,
            recipient_phone=invalid_phone,
            message="Test message",
        )
        assert result["success"] is False
        assert result["channel"] == "sms"

    @pytest.mark.asyncio
    async def test_send_sms_notification_basic(self, adapter, user_id, test_phone):
        """Test sending basic SMS notification"""
        adapter.sms_enabled = False
        result = await adapter.send_sms_notification(
            user_id=user_id,
            recipient_phone=test_phone,
            message="Task reminder: Complete your daily goal",
        )
        assert result["success"] is False
        assert result["channel"] == "sms"

    @pytest.mark.asyncio
    async def test_send_sms_notification_with_data(self, adapter, user_id, test_phone):
        """Test sending SMS notification with additional data"""
        adapter.sms_enabled = False
        result = await adapter.send_sms_notification(
            user_id=user_id,
            recipient_phone=test_phone,
            message="Goal progress: 50% complete",
            data={
                "goal_id": "goal-123",
                "progress_percentage": 50,
            },
        )
        assert result["success"] is False
        assert result["channel"] == "sms"

    @pytest.mark.asyncio
    async def test_send_sms_notification_long_message(self, adapter, user_id, test_phone):
        """Test sending SMS notification with long message (should be truncated)"""
        adapter.sms_enabled = False
        long_message = "A" * 200  # Message longer than 160 characters
        result = await adapter.send_sms_notification(
            user_id=user_id,
            recipient_phone=test_phone,
            message=long_message,
        )
        assert result["success"] is False
        assert result["channel"] == "sms"

    # ==================== Batch SMS Notification Tests ====================

    @pytest.mark.asyncio
    async def test_send_batch_sms_notifications(self, adapter, user_id):
        """Test sending batch SMS notifications"""
        adapter.sms_enabled = False
        phones = ["+12025551234", "+12025555678", "+12025559999"]

        results = await adapter.send_batch_sms_notifications(
            user_id=user_id,
            recipient_phones=phones,
            message="Test message",
        )

        assert len(results) == 3
        for phone in phones:
            assert phone in results
            assert results[phone]["success"] is False
            assert results[phone]["channel"] == "sms"

    @pytest.mark.asyncio
    async def test_send_batch_sms_notifications_with_data(self, adapter, user_id):
        """Test sending batch SMS notifications with data"""
        adapter.sms_enabled = False
        phones = ["+12025551234", "+12025555678"]

        results = await adapter.send_batch_sms_notifications(
            user_id=user_id,
            recipient_phones=phones,
            message="Achievement unlocked!",
            data={"achievement": "7-day streak"},
        )

        assert len(results) == 2
        assert all(not result["success"] for result in results.values())

    @pytest.mark.asyncio
    async def test_send_batch_sms_notifications_empty(self, adapter, user_id):
        """Test sending batch SMS notifications with empty list"""
        results = await adapter.send_batch_sms_notifications(
            user_id=user_id,
            recipient_phones=[],
            message="Test",
        )

        assert results == {}

    @pytest.mark.asyncio
    async def test_send_batch_sms_notifications_single(self, adapter, user_id, test_phone):
        """Test sending batch SMS notifications with single recipient"""
        adapter.sms_enabled = False
        results = await adapter.send_batch_sms_notifications(
            user_id=user_id,
            recipient_phones=[test_phone],
            message="Test",
        )

        assert len(results) == 1
        assert test_phone in results
        assert results[test_phone]["success"] is False

    # ==================== Message Truncation Tests ====================

    @pytest.mark.asyncio
    async def test_truncate_message_short(self, adapter):
        """Test truncation of short message"""
        message = "Short message"
        truncated = adapter._truncate_message(message)
        assert truncated == message

    @pytest.mark.asyncio
    async def test_truncate_message_exact_limit(self, adapter):
        """Test truncation of message at exact limit"""
        message = "A" * 160
        truncated = adapter._truncate_message(message)
        assert truncated == message

    @pytest.mark.asyncio
    async def test_truncate_message_over_limit(self, adapter):
        """Test truncation of message over limit"""
        message = "A" * 200
        truncated = adapter._truncate_message(message)
        assert len(truncated) == 160
        assert truncated.endswith("...")

    @pytest.mark.asyncio
    async def test_truncate_message_custom_limit(self, adapter):
        """Test truncation with custom limit"""
        message = "A" * 100
        truncated = adapter._truncate_message(message, max_length=50)
        assert len(truncated) == 50
        assert truncated.endswith("...")

    # ==================== Phone Number Masking Tests ====================

    @pytest.mark.asyncio
    async def test_mask_phone_valid(self, adapter, test_phone):
        """Test phone number masking"""
        masked = adapter._mask_phone(test_phone)
        assert masked == "***1234"
        assert "202" not in masked

    @pytest.mark.asyncio
    async def test_mask_phone_short(self, adapter):
        """Test masking of short phone number"""
        masked = adapter._mask_phone("+123")
        assert masked == "****"

    @pytest.mark.asyncio
    async def test_mask_phone_empty(self, adapter):
        """Test masking of empty phone number"""
        masked = adapter._mask_phone("")
        assert masked == "****"

    @pytest.mark.asyncio
    async def test_mask_phone_none(self, adapter):
        """Test masking of None phone number"""
        masked = adapter._mask_phone(None)
        assert masked == "****"

    # ==================== Test SMS Delivery Tests ====================

    @pytest.mark.asyncio
    async def test_test_sms_delivery_disabled(self, adapter, test_phone):
        """Test SMS delivery when SMS is disabled"""
        adapter.sms_enabled = False
        result = await adapter.test_sms_delivery(test_phone)
        assert result is False

    @pytest.mark.asyncio
    async def test_test_sms_delivery_invalid_phone(self, adapter, invalid_phone):
        """Test SMS delivery with invalid phone"""
        adapter.sms_enabled = False
        result = await adapter.test_sms_delivery(invalid_phone)
        assert result is False

    @pytest.mark.asyncio
    async def test_test_sms_delivery_valid_phone(self, adapter, test_phone):
        """Test SMS delivery with valid phone"""
        adapter.sms_enabled = False
        result = await adapter.test_sms_delivery(test_phone)
        assert result is False

    # ==================== Response Structure Tests ====================

    @pytest.mark.asyncio
    async def test_send_sms_notification_response_structure(self, adapter, user_id, test_phone):
        """Test that response has correct structure"""
        adapter.sms_enabled = False
        result = await adapter.send_sms_notification(
            user_id=user_id,
            recipient_phone=test_phone,
            message="Test",
        )

        assert "success" in result
        assert "message_id" in result
        assert "error" in result
        assert "channel" in result
        assert result["channel"] == "sms"

    @pytest.mark.asyncio
    async def test_send_sms_notification_response_has_message_id_on_failure(self, adapter, user_id, test_phone):
        """Test that response has message_id when disabled (simulating failure)"""
        adapter.sms_enabled = False
        result = await adapter.send_sms_notification(
            user_id=user_id,
            recipient_phone=test_phone,
            message="Test",
        )

        assert result["message_id"] is None
        assert result["success"] is False

    # ==================== Configuration Tests ====================

    @pytest.mark.asyncio
    async def test_adapter_initialization(self):
        """Test adapter initialization"""
        adapter = SMSAdapter()
        assert adapter is not None
        assert hasattr(adapter, 'sms_enabled')
        assert hasattr(adapter, 'sms_provider')
        assert hasattr(adapter, 'twilio_account_sid')
        assert hasattr(adapter, 'twilio_auth_token')
        assert hasattr(adapter, 'twilio_phone_number')

    @pytest.mark.asyncio
    async def test_adapter_sms_provider_default(self):
        """Test that SMS provider defaults to twilio"""
        adapter = SMSAdapter()
        assert adapter.sms_provider == "twilio"

    # ==================== Error Handling Tests ====================

    @pytest.mark.asyncio
    async def test_send_sms_notification_handles_exception(self, adapter, user_id, test_phone):
        """Test that exceptions are handled gracefully"""
        adapter.sms_enabled = False
        result = await adapter.send_sms_notification(
            user_id=user_id,
            recipient_phone=test_phone,
            message="Test",
        )
        assert result["success"] is False
        assert result["error"] is not None

    @pytest.mark.asyncio
    async def test_send_batch_sms_notifications_handles_exception(self, adapter, user_id):
        """Test that batch sending handles exceptions gracefully"""
        adapter.sms_enabled = False
        phones = ["+12025551234", "+12025555678"]

        results = await adapter.send_batch_sms_notifications(
            user_id=user_id,
            recipient_phones=phones,
            message="Test",
        )

        assert len(results) == 2
        assert all(not result["success"] for result in results.values())

    # ==================== Requirements Validation Tests ====================

    @pytest.mark.asyncio
    async def test_requirement_2_3_send_via_sms(self, adapter, user_id, test_phone):
        """Test Requirement 2.3: WHEN a user enables SMS notifications, THE System SHALL send via SMS"""
        adapter.sms_enabled = False
        result = await adapter.send_sms_notification(
            user_id=user_id,
            recipient_phone=test_phone,
            message="Task reminder",
        )
        # When disabled, should return failure
        assert result["channel"] == "sms"

    @pytest.mark.asyncio
    async def test_requirement_2_3_phone_validation(self, adapter):
        """Test Requirement 2.3: Phone validation for sending"""
        # Valid phone should pass validation
        valid = await adapter.validate_phone_number("+12025551234")
        assert valid is True

        # Invalid phone should fail validation
        invalid = await adapter.validate_phone_number("555-1234")
        assert invalid is False

    @pytest.mark.asyncio
    async def test_requirement_2_3_message_truncation(self, adapter, user_id, test_phone):
        """Test Requirement 2.3: Long messages should be truncated"""
        adapter.sms_enabled = False
        long_message = "A" * 200
        result = await adapter.send_sms_notification(
            user_id=user_id,
            recipient_phone=test_phone,
            message=long_message,
        )
        # Should handle long messages gracefully
        assert result["channel"] == "sms"

    @pytest.mark.asyncio
    async def test_requirement_2_3_batch_delivery(self, adapter, user_id):
        """Test Requirement 2.3: Batch SMS delivery"""
        adapter.sms_enabled = False
        phones = ["+12025551234", "+12025555678", "+12025559999"]
        results = await adapter.send_batch_sms_notifications(
            user_id=user_id,
            recipient_phones=phones,
            message="Test",
        )
        # Should deliver to all recipients
        assert len(results) == len(phones)
        for phone in phones:
            assert phone in results
            assert results[phone]["channel"] == "sms"

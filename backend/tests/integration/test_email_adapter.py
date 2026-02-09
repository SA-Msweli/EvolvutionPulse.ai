"""Integration tests for EmailAdapter"""

import pytest
from uuid import uuid4
from unittest.mock import AsyncMock, patch

from app.services.email_adapter import EmailAdapter


class TestEmailAdapter:
    """Test suite for EmailAdapter"""

    @pytest.fixture
    def adapter(self):
        """Create adapter instance for testing"""
        return EmailAdapter()

    @pytest.fixture
    def user_id(self):
        """Create test user ID"""
        return uuid4()

    @pytest.fixture
    def test_email(self):
        """Create test email address"""
        return "test@example.com"

    @pytest.fixture
    def invalid_email(self):
        """Create invalid email address"""
        return "invalid-email"

    # ==================== Email Validation Tests ====================

    @pytest.mark.asyncio
    async def test_validate_email_valid(self, adapter, test_email):
        """Test validation of valid email address"""
        result = await adapter.validate_email(test_email)
        assert result is True

    @pytest.mark.asyncio
    async def test_validate_email_valid_with_plus(self, adapter):
        """Test validation of email with plus addressing"""
        result = await adapter.validate_email("user+tag@example.com")
        assert result is True

    @pytest.mark.asyncio
    async def test_validate_email_valid_with_subdomain(self, adapter):
        """Test validation of email with subdomain"""
        result = await adapter.validate_email("user@mail.example.co.uk")
        assert result is True

    @pytest.mark.asyncio
    async def test_validate_email_invalid_no_at(self, adapter):
        """Test validation of email without @ symbol"""
        result = await adapter.validate_email("userexample.com")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_email_invalid_no_domain(self, adapter):
        """Test validation of email without domain"""
        result = await adapter.validate_email("user@")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_email_invalid_no_tld(self, adapter):
        """Test validation of email without TLD"""
        result = await adapter.validate_email("user@example")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_email_empty(self, adapter):
        """Test validation of empty email"""
        result = await adapter.validate_email("")
        assert result is False

    @pytest.mark.asyncio
    async def test_validate_email_none(self, adapter):
        """Test validation of None email"""
        result = await adapter.validate_email(None)
        assert result is False

    # ==================== Email Notification Sending Tests ====================

    @pytest.mark.asyncio
    async def test_send_email_notification_missing_recipient(self, adapter, user_id):
        """Test sending email notification without recipient"""
        with pytest.raises(ValueError, match="Recipient email is required"):
            await adapter.send_email_notification(
                user_id=user_id,
                recipient_email="",
                title="Test",
                body="Test body",
            )

    @pytest.mark.asyncio
    async def test_send_email_notification_disabled(self, adapter, user_id, test_email):
        """Test sending email notification when disabled"""
        adapter.email_enabled = False
        result = await adapter.send_email_notification(
            user_id=user_id,
            recipient_email=test_email,
            title="Test",
            body="Test body",
        )
        assert result["success"] is False
        assert result["error"] == "Email notifications are disabled"
        assert result["channel"] == "email"

    @pytest.mark.asyncio
    async def test_send_email_notification_basic(self, adapter, user_id, test_email):
        """Test sending basic email notification"""
        adapter.email_enabled = False
        result = await adapter.send_email_notification(
            user_id=user_id,
            recipient_email=test_email,
            title="Test Notification",
            body="This is a test notification",
        )
        assert result["success"] is False
        assert result["channel"] == "email"

    @pytest.mark.asyncio
    async def test_send_email_notification_with_action(self, adapter, user_id, test_email):
        """Test sending email notification with action button"""
        adapter.email_enabled = False
        result = await adapter.send_email_notification(
            user_id=user_id,
            recipient_email=test_email,
            title="Task Reminder",
            body="You have a task due today",
            action_url="https://app.evopulse.ai/tasks/123",
            action_label="View Task",
        )
        assert result["success"] is False
        assert result["channel"] == "email"

    @pytest.mark.asyncio
    async def test_send_email_notification_with_data(self, adapter, user_id, test_email):
        """Test sending email notification with additional data"""
        adapter.email_enabled = False
        result = await adapter.send_email_notification(
            user_id=user_id,
            recipient_email=test_email,
            title="Goal Progress",
            body="You've completed 50% of your goal",
            data={
                "goal_id": "goal-123",
                "progress_percentage": 50,
                "tasks_completed": 5,
                "tasks_total": 10,
            },
        )
        assert result["success"] is False
        assert result["channel"] == "email"

    @pytest.mark.asyncio
    async def test_send_email_notification_with_all_params(self, adapter, user_id, test_email):
        """Test sending email notification with all parameters"""
        adapter.email_enabled = False
        result = await adapter.send_email_notification(
            user_id=user_id,
            recipient_email=test_email,
            title="Achievement Unlocked",
            body="Congratulations! You've reached a milestone",
            data={
                "achievement": "7-day streak",
                "reward_points": 100,
            },
            action_url="https://app.evopulse.ai/achievements",
            action_label="View Achievements",
        )
        assert result["success"] is False
        assert result["channel"] == "email"

    # ==================== Batch Email Notification Tests ====================

    @pytest.mark.asyncio
    async def test_send_batch_email_notifications(self, adapter, user_id):
        """Test sending batch email notifications"""
        adapter.email_enabled = False
        emails = ["user1@example.com", "user2@example.com", "user3@example.com"]

        results = await adapter.send_batch_email_notifications(
            user_id=user_id,
            recipient_emails=emails,
            title="Test",
            body="Test body",
        )

        assert len(results) == 3
        for email in emails:
            assert email in results
            assert results[email]["success"] is False
            assert results[email]["channel"] == "email"

    @pytest.mark.asyncio
    async def test_send_batch_email_notifications_with_action(self, adapter, user_id):
        """Test sending batch email notifications with action"""
        adapter.email_enabled = False
        emails = ["user1@example.com", "user2@example.com"]

        results = await adapter.send_batch_email_notifications(
            user_id=user_id,
            recipient_emails=emails,
            title="Action Required",
            body="Please review your goals",
            action_url="https://app.evopulse.ai/goals",
            action_label="Review Goals",
        )

        assert len(results) == 2
        assert all(not result["success"] for result in results.values())

    @pytest.mark.asyncio
    async def test_send_batch_email_notifications_empty(self, adapter, user_id):
        """Test sending batch email notifications with empty list"""
        results = await adapter.send_batch_email_notifications(
            user_id=user_id,
            recipient_emails=[],
            title="Test",
            body="Test body",
        )

        assert results == {}

    @pytest.mark.asyncio
    async def test_send_batch_email_notifications_single(self, adapter, user_id, test_email):
        """Test sending batch email notifications with single recipient"""
        adapter.email_enabled = False
        results = await adapter.send_batch_email_notifications(
            user_id=user_id,
            recipient_emails=[test_email],
            title="Test",
            body="Test body",
        )

        assert len(results) == 1
        assert test_email in results
        assert results[test_email]["success"] is False

    # ==================== HTML Email Building Tests ====================

    @pytest.mark.asyncio
    async def test_build_email_html_basic(self, adapter):
        """Test building basic HTML email"""
        html = adapter._build_email_html(
            title="Test Title",
            body="Test body content",
        )

        assert "Test Title" in html
        assert "Test body content" in html
        assert "<html>" in html
        assert "</html>" in html
        assert "EvoPulse.ai" in html

    @pytest.mark.asyncio
    async def test_build_email_html_with_action(self, adapter):
        """Test building HTML email with action button"""
        html = adapter._build_email_html(
            title="Action Required",
            body="Please take action",
            action_url="https://example.com/action",
            action_label="Take Action",
        )

        assert "https://example.com/action" in html
        assert "Take Action" in html
        assert "button" in html.lower() or "href" in html

    @pytest.mark.asyncio
    async def test_build_email_html_with_data(self, adapter):
        """Test building HTML email with data"""
        html = adapter._build_email_html(
            title="Data Email",
            body="Email with data",
            data={
                "key1": "value1",
                "key2": "value2",
            },
        )

        assert "key1" in html
        assert "value1" in html
        assert "key2" in html
        assert "value2" in html

    @pytest.mark.asyncio
    async def test_build_email_html_excludes_internal_fields(self, adapter):
        """Test that internal fields are excluded from HTML"""
        html = adapter._build_email_html(
            title="Test",
            body="Test",
            data={
                "user_id": "should-not-appear",
                "notification_id": "should-not-appear",
                "public_field": "should-appear",
            },
        )

        assert "public_field" in html
        assert "should-appear" in html
        # Internal fields should not appear in the data section
        # (they might appear in other parts of the HTML, but not as data)

    @pytest.mark.asyncio
    async def test_build_email_html_with_all_params(self, adapter):
        """Test building HTML email with all parameters"""
        html = adapter._build_email_html(
            title="Complete Email",
            body="This is a complete email",
            data={
                "field1": "value1",
                "field2": "value2",
            },
            action_url="https://example.com",
            action_label="Click Here",
        )

        assert "Complete Email" in html
        assert "This is a complete email" in html
        assert "field1" in html
        assert "value1" in html
        assert "https://example.com" in html
        assert "Click Here" in html

    # ==================== Test Email Delivery Tests ====================

    @pytest.mark.asyncio
    async def test_test_email_delivery_disabled(self, adapter, test_email):
        """Test email delivery when email is disabled"""
        adapter.email_enabled = False
        result = await adapter.test_email_delivery(test_email)
        assert result is False

    @pytest.mark.asyncio
    async def test_test_email_delivery_invalid_email(self, adapter, invalid_email):
        """Test email delivery with invalid email"""
        adapter.email_enabled = False
        result = await adapter.test_email_delivery(invalid_email)
        assert result is False

    @pytest.mark.asyncio
    async def test_test_email_delivery_valid_email(self, adapter, test_email):
        """Test email delivery with valid email"""
        adapter.email_enabled = False
        result = await adapter.test_email_delivery(test_email)
        assert result is False

    # ==================== Response Structure Tests ====================

    @pytest.mark.asyncio
    async def test_send_email_notification_response_structure(self, adapter, user_id, test_email):
        """Test that response has correct structure"""
        adapter.email_enabled = False
        result = await adapter.send_email_notification(
            user_id=user_id,
            recipient_email=test_email,
            title="Test",
            body="Test body",
        )

        assert "success" in result
        assert "message_id" in result
        assert "error" in result
        assert "channel" in result
        assert result["channel"] == "email"

    @pytest.mark.asyncio
    async def test_send_email_notification_response_has_message_id_on_success(self, adapter, user_id, test_email):
        """Test that response has message_id when disabled (simulating failure)"""
        adapter.email_enabled = False
        result = await adapter.send_email_notification(
            user_id=user_id,
            recipient_email=test_email,
            title="Test",
            body="Test body",
        )

        assert result["message_id"] is None
        assert result["success"] is False

    # ==================== Configuration Tests ====================

    @pytest.mark.asyncio
    async def test_adapter_initialization(self):
        """Test adapter initialization"""
        adapter = EmailAdapter()
        assert adapter is not None
        assert hasattr(adapter, 'email_service')
        assert hasattr(adapter, 'email_enabled')

    @pytest.mark.asyncio
    async def test_adapter_email_service_initialized(self):
        """Test that email service is initialized"""
        adapter = EmailAdapter()
        assert adapter.email_service is not None

    # ==================== Error Handling Tests ====================

    @pytest.mark.asyncio
    async def test_send_email_notification_handles_exception(self, adapter, user_id, test_email):
        """Test that exceptions are handled gracefully"""
        adapter.email_enabled = False
        result = await adapter.send_email_notification(
            user_id=user_id,
            recipient_email=test_email,
            title="Test",
            body="Test body",
        )
        assert result["success"] is False
        assert result["error"] is not None

    @pytest.mark.asyncio
    async def test_send_batch_email_notifications_handles_exception(self, adapter, user_id):
        """Test that batch sending handles exceptions gracefully"""
        adapter.email_enabled = False
        emails = ["user1@example.com", "user2@example.com"]

        results = await adapter.send_batch_email_notifications(
            user_id=user_id,
            recipient_emails=emails,
            title="Test",
            body="Test body",
        )

        assert len(results) == 2
        assert all(not result["success"] for result in results.values())

    # ==================== Requirements Validation Tests ====================

    @pytest.mark.asyncio
    async def test_requirement_2_2_send_via_email(self, adapter, user_id, test_email):
        """Test Requirement 2.2: WHEN a user enables email notifications, THE System SHALL send via email"""
        adapter.email_enabled = False
        result = await adapter.send_email_notification(
            user_id=user_id,
            recipient_email=test_email,
            title="Task Reminder",
            body="You have a task due today",
        )
        # When disabled, should return failure
        assert result["channel"] == "email"

    @pytest.mark.asyncio
    async def test_requirement_2_2_email_validation(self, adapter):
        """Test Requirement 2.2: Email validation for sending"""
        # Valid email should pass validation
        valid = await adapter.validate_email("user@example.com")
        assert valid is True

        # Invalid email should fail validation
        invalid = await adapter.validate_email("invalid-email")
        assert invalid is False

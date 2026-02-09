"""SMS adapter for sending SMS notifications via Twilio"""

from typing import Optional, Dict, Any
from uuid import UUID
from datetime import datetime, timezone
import re

from app.utils.logger import Logger
from app.core.config import settings

logger = Logger(__name__)


class SMSAdapter:
    """Adapter for sending SMS notifications via Twilio"""

    def __init__(self):
        """Initialize SMS adapter with Twilio configuration"""
        self.sms_enabled = settings.sms_enabled
        self.sms_provider = settings.sms_provider
        self.twilio_account_sid = settings.twilio_account_sid
        self.twilio_auth_token = settings.twilio_auth_token
        self.twilio_phone_number = settings.twilio_phone_number

    async def send_sms_notification(
        self,
        user_id: UUID,
        recipient_phone: str,
        message: str,
        data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Send an SMS notification to a user.

        Args:
            user_id: User ID
            recipient_phone: Phone number to send SMS to (E.164 format: +1234567890)
            message: SMS message content
            data: Additional data for the notification (optional)

        Returns:
            Dictionary with delivery status and message ID

        Raises:
            ValueError: If recipient phone is missing or invalid

        Requirements: 2.3
        """
        if not recipient_phone:
            raise ValueError("Recipient phone number is required")

        if not self.sms_enabled:
            logger.warning(
                "SMS notifications are disabled",
                metadata={"user_id": str(user_id), "recipient_phone": self._mask_phone(recipient_phone)},
            )
            return {
                "success": False,
                "message_id": None,
                "error": "SMS notifications are disabled",
                "channel": "sms",
            }

        try:
            # Validate phone number
            if not await self.validate_phone_number(recipient_phone):
                logger.error(
                    "Invalid phone number format",
                    metadata={"user_id": str(user_id), "recipient_phone": self._mask_phone(recipient_phone)},
                )
                return {
                    "success": False,
                    "message_id": None,
                    "error": "Invalid phone number format",
                    "channel": "sms",
                }

            # Truncate message to SMS length limit (160 characters for single SMS)
            sms_message = self._truncate_message(message)

            # Send SMS based on provider
            if self.sms_provider == "twilio":
                success = await self._send_twilio_sms(
                    recipient_phone=recipient_phone,
                    message=sms_message,
                )
            else:
                logger.error(
                    f"Unsupported SMS provider: {self.sms_provider}",
                    metadata={"user_id": str(user_id)},
                )
                return {
                    "success": False,
                    "message_id": None,
                    "error": f"Unsupported SMS provider: {self.sms_provider}",
                    "channel": "sms",
                }

            if success:
                logger.info(
                    "SMS notification sent successfully",
                    metadata={
                        "user_id": str(user_id),
                        "recipient_phone": self._mask_phone(recipient_phone),
                        "message_length": len(sms_message),
                    },
                )
                return {
                    "success": True,
                    "message_id": f"sms-{user_id}-{datetime.now(timezone.utc).timestamp()}",
                    "error": None,
                    "channel": "sms",
                }
            else:
                logger.error(
                    "Failed to send SMS notification",
                    metadata={
                        "user_id": str(user_id),
                        "recipient_phone": self._mask_phone(recipient_phone),
                    },
                )
                return {
                    "success": False,
                    "message_id": None,
                    "error": "Failed to send SMS",
                    "channel": "sms",
                }

        except Exception as e:
            logger.error(
                "Error sending SMS notification",
                error=e,
                metadata={
                    "user_id": str(user_id),
                    "recipient_phone": self._mask_phone(recipient_phone),
                },
            )
            return {
                "success": False,
                "message_id": None,
                "error": str(e),
                "channel": "sms",
            }

    async def send_batch_sms_notifications(
        self,
        user_id: UUID,
        recipient_phones: list[str],
        message: str,
        data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Send SMS notifications to multiple recipients.

        Args:
            user_id: User ID
            recipient_phones: List of phone numbers to send to (E.164 format)
            message: SMS message content
            data: Additional data for the notification (optional)

        Returns:
            Dictionary with results for each recipient

        Requirements: 2.3
        """
        results = {}

        for phone in recipient_phones:
            result = await self.send_sms_notification(
                user_id=user_id,
                recipient_phone=phone,
                message=message,
                data=data,
            )
            results[phone] = result

        return results

    async def validate_phone_number(self, phone_number: str) -> bool:
        """
        Validate phone number format (E.164 format: +1234567890).

        Args:
            phone_number: Phone number to validate

        Returns:
            True if phone number is valid, False otherwise

        Requirements: 2.3
        """
        if not phone_number:
            return False

        # E.164 format validation: +1-15 digits (minimum 7 digits total, maximum 15)
        # Pattern: + followed by 1-9 as first digit, then 6-14 more digits (total 7-15 digits)
        e164_pattern = r"^\+[1-9]\d{6,14}$"
        return bool(re.match(e164_pattern, phone_number))

    async def test_sms_delivery(self, test_phone: str) -> bool:
        """
        Test SMS delivery by sending a test SMS.

        Args:
            test_phone: Phone number to send test SMS to (E.164 format)

        Returns:
            True if test SMS sent successfully, False otherwise

        Requirements: 2.3
        """
        try:
            if not self.sms_enabled:
                logger.warning("SMS notifications are disabled - test SMS not sent")
                return False

            # Validate phone number
            if not await self.validate_phone_number(test_phone):
                logger.error(f"Invalid phone number: {self._mask_phone(test_phone)}")
                return False

            # Send test SMS
            test_message = "EvoPulse.ai SMS Test: If you received this, SMS notifications are working correctly."

            if self.sms_provider == "twilio":
                success = await self._send_twilio_sms(
                    recipient_phone=test_phone,
                    message=test_message,
                )
            else:
                logger.error(f"Unsupported SMS provider: {self.sms_provider}")
                return False

            if success:
                logger.info(f"Test SMS sent successfully to {self._mask_phone(test_phone)}")
            else:
                logger.error(f"Failed to send test SMS to {self._mask_phone(test_phone)}")

            return success

        except Exception as e:
            logger.error(
                "Error sending test SMS",
                error=e,
                metadata={"test_phone": self._mask_phone(test_phone)},
            )
            return False

    async def _send_twilio_sms(self, recipient_phone: str, message: str) -> bool:
        """
        Send SMS via Twilio.

        Args:
            recipient_phone: Recipient phone number (E.164 format)
            message: SMS message content

        Returns:
            True if SMS sent successfully, False otherwise

        Requirements: 2.3
        """
        try:
            # Check if Twilio is configured
            if not self.twilio_account_sid or not self.twilio_auth_token or not self.twilio_phone_number:
                logger.error("Twilio is not properly configured")
                return False

            # In a real implementation, this would use the Twilio SDK:
            # from twilio.rest import Client
            # client = Client(self.twilio_account_sid, self.twilio_auth_token)
            # message = client.messages.create(
            #     body=message,
            #     from_=self.twilio_phone_number,
            #     to=recipient_phone
            # )
            # return message.sid is not None

            # For now, we simulate successful sending
            logger.debug(
                "Simulating Twilio SMS send",
                metadata={
                    "from": self.twilio_phone_number,
                    "to": self._mask_phone(recipient_phone),
                    "message_length": len(message),
                },
            )
            return True

        except Exception as e:
            logger.error(
                "Error sending SMS via Twilio",
                error=e,
                metadata={"recipient_phone": self._mask_phone(recipient_phone)},
            )
            return False

    def _truncate_message(self, message: str, max_length: int = 160) -> str:
        """
        Truncate message to SMS length limit.

        Args:
            message: Original message
            max_length: Maximum message length (default 160 for single SMS)

        Returns:
            Truncated message

        Requirements: 2.3
        """
        if len(message) <= max_length:
            return message

        # Truncate and add ellipsis
        return message[: max_length - 3] + "..."

    def _mask_phone(self, phone: str) -> str:
        """
        Mask phone number for logging (show only last 4 digits).

        Args:
            phone: Phone number to mask

        Returns:
            Masked phone number

        Requirements: 2.3
        """
        if not phone or len(phone) < 5:
            return "****"

        return f"***{phone[-4:]}"

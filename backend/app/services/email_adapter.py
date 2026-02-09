"""Email adapter for sending email notifications"""

from typing import Optional, Dict, Any
from uuid import UUID
from datetime import datetime, timezone

from app.utils.logger import Logger
from app.core.config import settings
from app.services.email_service import EmailService

logger = Logger(__name__)


class EmailAdapter:
    """Adapter for sending email notifications"""

    def __init__(self):
        """Initialize email adapter with email service"""
        self.email_service = EmailService()
        self.email_enabled = settings.email_enabled

    async def send_email_notification(
        self,
        user_id: UUID,
        recipient_email: str,
        title: str,
        body: str,
        data: Optional[Dict[str, Any]] = None,
        action_url: Optional[str] = None,
        action_label: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Send an email notification to a user.

        Args:
            user_id: User ID
            recipient_email: Email address to send to
            title: Notification title (used as email subject)
            body: Notification body (used as email content)
            data: Additional data for the notification
            action_url: URL for action button (optional)
            action_label: Label for action button (optional)

        Returns:
            Dictionary with delivery status and message ID

        Raises:
            ValueError: If recipient email is missing or invalid

        Requirements: 2.2
        """
        if not recipient_email:
            raise ValueError("Recipient email is required")

        if not self.email_enabled:
            logger.warning(
                "Email notifications are disabled",
                metadata={"user_id": str(user_id), "recipient_email": recipient_email},
            )
            return {
                "success": False,
                "message_id": None,
                "error": "Email notifications are disabled",
                "channel": "email",
            }

        try:
            # Build email content
            html_body = self._build_email_html(
                title=title,
                body=body,
                data=data,
                action_url=action_url,
                action_label=action_label,
            )

            # Send email
            success = await self.email_service._send_email(
                to_email=recipient_email,
                subject=title,
                html_body=html_body,
            )

            if success:
                logger.info(
                    "Email notification sent successfully",
                    metadata={
                        "user_id": str(user_id),
                        "recipient_email": recipient_email,
                        "title": title,
                    },
                )
                return {
                    "success": True,
                    "message_id": f"email-{user_id}-{datetime.now(timezone.utc).timestamp()}",
                    "error": None,
                    "channel": "email",
                }
            else:
                logger.error(
                    "Failed to send email notification",
                    metadata={
                        "user_id": str(user_id),
                        "recipient_email": recipient_email,
                        "title": title,
                    },
                )
                return {
                    "success": False,
                    "message_id": None,
                    "error": "Failed to send email",
                    "channel": "email",
                }

        except Exception as e:
            logger.error(
                "Error sending email notification",
                error=e,
                metadata={
                    "user_id": str(user_id),
                    "recipient_email": recipient_email,
                    "title": title,
                },
            )
            return {
                "success": False,
                "message_id": None,
                "error": str(e),
                "channel": "email",
            }

    async def send_batch_email_notifications(
        self,
        user_id: UUID,
        recipient_emails: list[str],
        title: str,
        body: str,
        data: Optional[Dict[str, Any]] = None,
        action_url: Optional[str] = None,
        action_label: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Send email notifications to multiple recipients.

        Args:
            user_id: User ID
            recipient_emails: List of email addresses to send to
            title: Notification title
            body: Notification body
            data: Additional data for the notification
            action_url: URL for action button (optional)
            action_label: Label for action button (optional)

        Returns:
            Dictionary with results for each recipient

        Requirements: 2.2
        """
        results = {}

        for email in recipient_emails:
            result = await self.send_email_notification(
                user_id=user_id,
                recipient_email=email,
                title=title,
                body=body,
                data=data,
                action_url=action_url,
                action_label=action_label,
            )
            results[email] = result

        return results

    def _build_email_html(
        self,
        title: str,
        body: str,
        data: Optional[Dict[str, Any]] = None,
        action_url: Optional[str] = None,
        action_label: Optional[str] = None,
    ) -> str:
        """
        Build HTML email content.

        Args:
            title: Email title/subject
            body: Email body content
            data: Additional data (used for context)
            action_url: URL for action button
            action_label: Label for action button

        Returns:
            HTML email content

        Requirements: 2.2
        """
        # Build action button HTML if provided
        action_button_html = ""
        if action_url and action_label:
            action_button_html = f"""
            <div style="margin-top: 20px; text-align: center;">
                <a href="{action_url}" style="
                    display: inline-block;
                    padding: 10px 20px;
                    background-color: #007AFF;
                    color: white;
                    text-decoration: none;
                    border-radius: 5px;
                    font-weight: bold;
                ">{action_label}</a>
            </div>
            """

        # Build additional data HTML if provided
        data_html = ""
        if data:
            data_html = "<div style='margin-top: 20px; font-size: 12px; color: #666;'>"
            for key, value in data.items():
                if key not in ["user_id", "notification_id"]:  # Skip internal fields
                    data_html += f"<p><strong>{key}:</strong> {value}</p>"
            data_html += "</div>"

        # Build complete HTML
        html_body = f"""
        <html>
            <head>
                <style>
                    body {{
                        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                        line-height: 1.6;
                        color: #333;
                    }}
                    .container {{
                        max-width: 600px;
                        margin: 0 auto;
                        padding: 20px;
                        background-color: #f9f9f9;
                        border-radius: 8px;
                    }}
                    .header {{
                        border-bottom: 2px solid #007AFF;
                        padding-bottom: 10px;
                        margin-bottom: 20px;
                    }}
                    .content {{
                        background-color: white;
                        padding: 20px;
                        border-radius: 5px;
                        margin-bottom: 20px;
                    }}
                    .footer {{
                        font-size: 12px;
                        color: #999;
                        text-align: center;
                        margin-top: 20px;
                    }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">
                        <h2 style="margin: 0; color: #007AFF;">{title}</h2>
                    </div>
                    <div class="content">
                        <p>{body}</p>
                        {action_button_html}
                        {data_html}
                    </div>
                    <div class="footer">
                        <p>This is an automated notification from EvoPulse.ai</p>
                        <p>You can manage your notification preferences in your account settings.</p>
                    </div>
                </div>
            </body>
        </html>
        """

        return html_body

    async def validate_email(self, email: str) -> bool:
        """
        Validate email address format.

        Args:
            email: Email address to validate

        Returns:
            True if email is valid, False otherwise

        Requirements: 2.2
        """
        if not email:
            return False

        # Basic email validation
        import re
        email_pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
        return bool(re.match(email_pattern, email))

    async def test_email_delivery(self, test_email: str) -> bool:
        """
        Test email delivery by sending a test email.

        Args:
            test_email: Email address to send test to

        Returns:
            True if test email sent successfully, False otherwise

        Requirements: 2.2
        """
        try:
            if not self.email_enabled:
                logger.warning("Email notifications are disabled - test email not sent")
                return False

            # Validate email
            if not await self.validate_email(test_email):
                logger.error(f"Invalid email address: {test_email}")
                return False

            # Send test email
            html_body = """
            <html>
                <body>
                    <h2>EvoPulse.ai Email Test</h2>
                    <p>This is a test email to verify that email notifications are working correctly.</p>
                    <p>If you received this email, your email notifications are configured properly.</p>
                </body>
            </html>
            """

            success = await self.email_service._send_email(
                to_email=test_email,
                subject="EvoPulse.ai Email Test",
                html_body=html_body,
            )

            if success:
                logger.info(f"Test email sent successfully to {test_email}")
            else:
                logger.error(f"Failed to send test email to {test_email}")

            return success

        except Exception as e:
            logger.error(
                "Error sending test email",
                error=e,
                metadata={"test_email": test_email},
            )
            return False

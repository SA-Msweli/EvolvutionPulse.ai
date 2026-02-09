"""Email service for sending emails"""

import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from uuid import UUID
from app.utils.logger import Logger
from app.core.config import settings

logger = Logger(__name__)


class EmailService:
    """Service for sending emails"""

    def __init__(self):
        """Initialize email service with SMTP configuration"""
        self.smtp_host = settings.smtp_host
        self.smtp_port = settings.smtp_port
        self.smtp_user = settings.smtp_user
        self.smtp_password = settings.smtp_password
        self.email_from = settings.email_from
        self.email_enabled = settings.email_enabled

    async def send_verification_email(self, user_id: UUID, email: str, verification_token: str) -> bool:
        """Send verification email to user"""
        try:
            if not self.email_enabled:
                logger.info(
                    f"Email sending disabled - verification email not sent to {email}",
                    metadata={"user_id": str(user_id)},
                )
                return True

            # Create verification link
            verification_link = f"{settings.api_base_url}/api/v1/auth/verify-email?token={verification_token}"

            # Create email content
            subject = "Verify Your EvoPulse.ai Email"
            html_body = f"""
            <html>
                <body>
                    <h2>Welcome to EvoPulse.ai!</h2>
                    <p>Please verify your email address by clicking the link below:</p>
                    <p><a href="{verification_link}">Verify Email</a></p>
                    <p>Or copy and paste this link in your browser:</p>
                    <p>{verification_link}</p>
                    <p>This link will expire in 24 hours.</p>
                </body>
            </html>
            """

            # Send email
            success = await self._send_email(email, subject, html_body)

            if success:
                logger.info(
                    f"Verification email sent to {email}",
                    metadata={"user_id": str(user_id)},
                )
            else:
                logger.error(
                    f"Failed to send verification email to {email}",
                    metadata={"user_id": str(user_id)},
                )

            return success

        except Exception as e:
            logger.error(
                "Failed to send verification email",
                error=e,
                metadata={"user_id": str(user_id), "email": email},
            )
            return False

    async def send_password_reset_email(self, email: str, reset_token: str) -> bool:
        """Send password reset email"""
        try:
            if not self.email_enabled:
                logger.info(f"Email sending disabled - password reset email not sent to {email}")
                return True

            # Create reset link
            reset_link = f"{settings.api_base_url}/api/v1/auth/reset-password?token={reset_token}"

            # Create email content
            subject = "Reset Your EvoPulse.ai Password"
            html_body = f"""
            <html>
                <body>
                    <h2>Password Reset Request</h2>
                    <p>Click the link below to reset your password:</p>
                    <p><a href="{reset_link}">Reset Password</a></p>
                    <p>Or copy and paste this link in your browser:</p>
                    <p>{reset_link}</p>
                    <p>This link will expire in 1 hour.</p>
                    <p>If you didn't request this, please ignore this email.</p>
                </body>
            </html>
            """

            # Send email
            success = await self._send_email(email, subject, html_body)

            if success:
                logger.info(f"Password reset email sent to {email}")
            else:
                logger.error(f"Failed to send password reset email to {email}")

            return success

        except Exception as e:
            logger.error(
                "Failed to send password reset email",
                error=e,
                metadata={"email": email},
            )
            return False

    async def send_notification_email(
        self,
        email: str,
        subject: str,
        body: str,
    ) -> bool:
        """Send notification email"""
        try:
            if not self.email_enabled:
                logger.info(f"Email sending disabled - notification email not sent to {email}")
                return True

            # Send email
            success = await self._send_email(email, subject, body)

            if success:
                logger.info(f"Notification email sent to {email}")
            else:
                logger.error(f"Failed to send notification email to {email}")

            return success

        except Exception as e:
            logger.error(
                "Failed to send notification email",
                error=e,
                metadata={"email": email, "subject": subject},
            )
            return False

    async def _send_email(self, to_email: str, subject: str, html_body: str) -> bool:
        """Internal method to send email via SMTP"""
        try:
            # Create message
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = self.email_from
            msg["To"] = to_email

            # Attach HTML body
            msg.attach(MIMEText(html_body, "html"))

            # Send email via SMTP
            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_user, self.smtp_password)
                server.send_message(msg)

            return True

        except Exception as e:
            logger.error(
                f"SMTP error sending email to {to_email}: {e}",
                error=e,
            )
            return False

"""Push notification adapter for Firebase Cloud Messaging and Apple Push Notification"""

import os
from typing import Optional, Dict, Any
from uuid import UUID
from datetime import datetime, timezone

from app.utils.logger import Logger
from app.core.config import settings

logger = Logger(__name__)


class PushNotificationAdapter:
    """Adapter for sending push notifications via FCM and APNs"""

    def __init__(self):
        """Initialize push notification adapter with Firebase and APNs configuration"""
        self.fcm_enabled = settings.fcm_enabled if hasattr(settings, 'fcm_enabled') else False
        self.apns_enabled = settings.apns_enabled if hasattr(settings, 'apns_enabled') else False
        self.fcm_api_key = settings.fcm_api_key if hasattr(settings, 'fcm_api_key') else None
        self.apns_key_id = settings.apns_key_id if hasattr(settings, 'apns_key_id') else None
        self.apns_team_id = settings.apns_team_id if hasattr(settings, 'apns_team_id') else None
        self.apns_bundle_id = settings.apns_bundle_id if hasattr(settings, 'apns_bundle_id') else None
        self.apns_key_path = settings.apns_key_path if hasattr(settings, 'apns_key_path') else None

    async def send_push_notification(
        self,
        user_id: UUID,
        device_token: str,
        platform: str,
        title: str,
        body: str,
        data: Optional[Dict[str, Any]] = None,
        badge: Optional[int] = None,
        sound: str = "default",
    ) -> Dict[str, Any]:
        """
        Send a push notification to a device.

        Args:
            user_id: User ID
            device_token: Device token for the target device
            platform: Platform type ('ios' or 'android')
            title: Notification title
            body: Notification body
            data: Additional data to send with notification
            badge: Badge count for iOS
            sound: Sound to play (default or custom)

        Returns:
            Dictionary with delivery status and message ID

        Raises:
            ValueError: If platform is invalid or device token is missing
            RuntimeError: If push service is not configured

        Requirements: 2.1
        """
        if not device_token:
            raise ValueError("Device token is required")

        if platform not in ["ios", "android"]:
            raise ValueError(f"Invalid platform: {platform}. Must be 'ios' or 'android'")

        try:
            if platform == "android":
                return await self._send_fcm_notification(
                    user_id=user_id,
                    device_token=device_token,
                    title=title,
                    body=body,
                    data=data,
                    sound=sound,
                )
            else:  # ios
                return await self._send_apns_notification(
                    user_id=user_id,
                    device_token=device_token,
                    title=title,
                    body=body,
                    data=data,
                    badge=badge,
                    sound=sound,
                )

        except Exception as e:
            logger.error(
                f"Failed to send push notification to {platform} device",
                error=e,
                metadata={
                    "user_id": str(user_id),
                    "platform": platform,
                    "device_token": device_token[:20] + "..." if len(device_token) > 20 else device_token,
                },
            )
            return {
                "success": False,
                "message_id": None,
                "error": str(e),
                "platform": platform,
            }

    async def _send_fcm_notification(
        self,
        user_id: UUID,
        device_token: str,
        title: str,
        body: str,
        data: Optional[Dict[str, Any]] = None,
        sound: str = "default",
    ) -> Dict[str, Any]:
        """
        Send notification via Firebase Cloud Messaging (Android).

        Requirements: 2.1
        """
        if not self.fcm_enabled or not self.fcm_api_key:
            logger.warning(
                "FCM is not configured - push notification not sent",
                metadata={"user_id": str(user_id)},
            )
            return {
                "success": False,
                "message_id": None,
                "error": "FCM not configured",
                "platform": "android",
            }

        try:
            # Import firebase_admin here to avoid hard dependency
            try:
                import firebase_admin
                from firebase_admin import credentials, messaging
            except ImportError:
                logger.error(
                    "firebase_admin not installed - cannot send FCM notifications",
                    metadata={"user_id": str(user_id)},
                )
                return {
                    "success": False,
                    "message_id": None,
                    "error": "firebase_admin not installed",
                    "platform": "android",
                }

            # Initialize Firebase if not already done
            if not firebase_admin._apps:
                try:
                    cred = credentials.Certificate(self.fcm_api_key)
                    firebase_admin.initialize_app(cred)
                except Exception as e:
                    logger.error(
                        "Failed to initialize Firebase",
                        error=e,
                        metadata={"user_id": str(user_id)},
                    )
                    return {
                        "success": False,
                        "message_id": None,
                        "error": f"Firebase initialization failed: {str(e)}",
                        "platform": "android",
                    }

            # Build notification
            notification = messaging.Notification(
                title=title,
                body=body,
            )

            # Build message
            message = messaging.Message(
                notification=notification,
                data=data or {},
                token=device_token,
                android=messaging.AndroidConfig(
                    priority="high",
                    notification=messaging.AndroidNotification(
                        sound=sound,
                        click_action="FLUTTER_NOTIFICATION_CLICK",
                    ),
                ),
            )

            # Send message
            response = messaging.send(message)

            logger.info(
                f"FCM notification sent successfully",
                metadata={
                    "user_id": str(user_id),
                    "message_id": response,
                },
            )

            return {
                "success": True,
                "message_id": response,
                "error": None,
                "platform": "android",
            }

        except Exception as e:
            logger.error(
                "Failed to send FCM notification",
                error=e,
                metadata={"user_id": str(user_id)},
            )
            return {
                "success": False,
                "message_id": None,
                "error": str(e),
                "platform": "android",
            }

    async def _send_apns_notification(
        self,
        user_id: UUID,
        device_token: str,
        title: str,
        body: str,
        data: Optional[Dict[str, Any]] = None,
        badge: Optional[int] = None,
        sound: str = "default",
    ) -> Dict[str, Any]:
        """
        Send notification via Apple Push Notification service (iOS).

        Requirements: 2.1
        """
        if not self.apns_enabled or not self.apns_key_path:
            logger.warning(
                "APNs is not configured - push notification not sent",
                metadata={"user_id": str(user_id)},
            )
            return {
                "success": False,
                "message_id": None,
                "error": "APNs not configured",
                "platform": "ios",
            }

        try:
            # Import apns2 here to avoid hard dependency
            try:
                from apns2.client import APNsClient
                from apns2.payload import Payload
            except ImportError:
                logger.error(
                    "apns2 not installed - cannot send APNs notifications",
                    metadata={"user_id": str(user_id)},
                )
                return {
                    "success": False,
                    "message_id": None,
                    "error": "apns2 not installed",
                    "platform": "ios",
                }

            # Check if APNs key file exists
            if not os.path.exists(self.apns_key_path):
                logger.error(
                    f"APNs key file not found at {self.apns_key_path}",
                    metadata={"user_id": str(user_id)},
                )
                return {
                    "success": False,
                    "message_id": None,
                    "error": f"APNs key file not found",
                    "platform": "ios",
                }

            # Create APNs client
            client = APNsClient(
                certificate=self.apns_key_path,
                use_sandbox=not settings.production_mode if hasattr(settings, 'production_mode') else True,
            )

            # Build payload
            payload = Payload(
                alert={
                    "title": title,
                    "body": body,
                },
                sound=sound,
                badge=badge,
                custom=data or {},
            )

            # Send notification
            token_hex = device_token.replace(" ", "").replace("-", "")
            client.send_notification(
                token_hex=token_hex,
                notification=payload,
            )

            logger.info(
                f"APNs notification sent successfully",
                metadata={
                    "user_id": str(user_id),
                    "device_token": device_token[:20] + "..." if len(device_token) > 20 else device_token,
                },
            )

            return {
                "success": True,
                "message_id": token_hex,
                "error": None,
                "platform": "ios",
            }

        except Exception as e:
            logger.error(
                "Failed to send APNs notification",
                error=e,
                metadata={"user_id": str(user_id)},
            )
            return {
                "success": False,
                "message_id": None,
                "error": str(e),
                "platform": "ios",
            }

    async def send_batch_push_notifications(
        self,
        user_id: UUID,
        device_tokens: Dict[str, str],
        title: str,
        body: str,
        data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Send push notifications to multiple devices.

        Args:
            user_id: User ID
            device_tokens: Dictionary mapping platform to device token
                          e.g., {"ios": "token1", "android": "token2"}
            title: Notification title
            body: Notification body
            data: Additional data to send with notification

        Returns:
            Dictionary with results for each platform

        Requirements: 2.1
        """
        results = {}

        for platform, token in device_tokens.items():
            if platform in ["ios", "android"]:
                result = await self.send_push_notification(
                    user_id=user_id,
                    device_token=token,
                    platform=platform,
                    title=title,
                    body=body,
                    data=data,
                )
                results[platform] = result

        return results

    async def validate_device_token(
        self,
        device_token: str,
        platform: str,
    ) -> bool:
        """
        Validate a device token format.

        Args:
            device_token: Device token to validate
            platform: Platform type ('ios' or 'android')

        Returns:
            True if token is valid, False otherwise

        Requirements: 2.1
        """
        if not device_token:
            return False

        if platform == "ios":
            # iOS tokens are typically 64 hex characters
            token_clean = device_token.replace(" ", "").replace("-", "")
            return len(token_clean) == 64 and all(c in "0123456789abcdefABCDEF" for c in token_clean)
        elif platform == "android":
            # Android FCM tokens are typically 152+ characters
            return len(device_token) >= 100
        else:
            return False


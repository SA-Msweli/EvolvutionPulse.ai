"""In-app adapter for displaying in-app notifications"""

from typing import Optional, Dict, Any
from uuid import UUID, uuid4
from datetime import datetime, timezone

from app.utils.logger import Logger
from app.core.config import settings

logger = Logger(__name__)


class InAppAdapter:
    """Adapter for displaying in-app notifications"""

    def __init__(self):
        """Initialize in-app adapter"""
        self.in_app_enabled = settings.in_app_enabled if hasattr(settings, 'in_app_enabled') else True

    async def send_in_app_notification(
        self,
        user_id: UUID,
        title: str,
        body: str,
        notification_type: str = "info",
        data: Optional[Dict[str, Any]] = None,
        action_url: Optional[str] = None,
        action_label: Optional[str] = None,
        priority: str = "normal",
    ) -> Dict[str, Any]:
        """
        Create an in-app notification for a user.

        Args:
            user_id: User ID
            title: Notification title
            body: Notification body
            notification_type: Type of notification (info, success, warning, error)
            data: Additional data for the notification
            action_url: URL for action button (optional)
            action_label: Label for action button (optional)
            priority: Priority level (low, normal, high, urgent)

        Returns:
            Dictionary with delivery status and notification ID

        Raises:
            ValueError: If user_id or title is missing

        Requirements: 2.4
        """
        if not user_id:
            raise ValueError("User ID is required")

        if not title:
            raise ValueError("Notification title is required")

        if not self.in_app_enabled:
            logger.warning(
                "In-app notifications are disabled",
                metadata={"user_id": str(user_id), "title": title},
            )
            return {
                "success": False,
                "notification_id": None,
                "error": "In-app notifications are disabled",
                "channel": "in_app",
            }

        try:
            # Validate notification type
            valid_types = ["info", "success", "warning", "error"]
            if notification_type not in valid_types:
                logger.warning(
                    f"Invalid notification type: {notification_type}, using 'info'",
                    metadata={"user_id": str(user_id)},
                )
                notification_type = "info"

            # Validate priority
            valid_priorities = ["low", "normal", "high", "urgent"]
            if priority not in valid_priorities:
                logger.warning(
                    f"Invalid priority: {priority}, using 'normal'",
                    metadata={"user_id": str(user_id)},
                )
                priority = "normal"

            # Generate notification ID
            notification_id = str(uuid4())

            # Create notification object
            notification = {
                "id": notification_id,
                "user_id": str(user_id),
                "title": title,
                "body": body,
                "type": notification_type,
                "priority": priority,
                "data": data or {},
                "action_url": action_url,
                "action_label": action_label,
                "read": False,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "expires_at": None,  # In-app notifications don't expire by default
            }

            # In a real implementation, this would save to database
            # For now, we simulate successful creation
            logger.info(
                "In-app notification created successfully",
                metadata={
                    "user_id": str(user_id),
                    "notification_id": notification_id,
                    "title": title,
                    "type": notification_type,
                    "priority": priority,
                },
            )

            return {
                "success": True,
                "notification_id": notification_id,
                "error": None,
                "channel": "in_app",
                "notification": notification,
            }

        except Exception as e:
            logger.error(
                "Error creating in-app notification",
                error=e,
                metadata={
                    "user_id": str(user_id),
                    "title": title,
                },
            )
            return {
                "success": False,
                "notification_id": None,
                "error": str(e),
                "channel": "in_app",
            }

    async def send_batch_in_app_notifications(
        self,
        user_ids: list[UUID],
        title: str,
        body: str,
        notification_type: str = "info",
        data: Optional[Dict[str, Any]] = None,
        action_url: Optional[str] = None,
        action_label: Optional[str] = None,
        priority: str = "normal",
    ) -> Dict[str, Any]:
        """
        Create in-app notifications for multiple users.

        Args:
            user_ids: List of user IDs
            title: Notification title
            body: Notification body
            notification_type: Type of notification
            data: Additional data for the notification
            action_url: URL for action button (optional)
            action_label: Label for action button (optional)
            priority: Priority level

        Returns:
            Dictionary with results for each user

        Requirements: 2.4
        """
        results = {}

        for user_id in user_ids:
            result = await self.send_in_app_notification(
                user_id=user_id,
                title=title,
                body=body,
                notification_type=notification_type,
                data=data,
                action_url=action_url,
                action_label=action_label,
                priority=priority,
            )
            results[str(user_id)] = result

        return results

    async def mark_as_read(self, notification_id: str, user_id: UUID) -> Dict[str, Any]:
        """
        Mark an in-app notification as read.

        Args:
            notification_id: Notification ID
            user_id: User ID (for authorization)

        Returns:
            Dictionary with update status

        Requirements: 2.4
        """
        if not notification_id:
            raise ValueError("Notification ID is required")

        if not user_id:
            raise ValueError("User ID is required")

        try:
            # In a real implementation, this would update the database
            logger.info(
                "In-app notification marked as read",
                metadata={
                    "notification_id": notification_id,
                    "user_id": str(user_id),
                },
            )

            return {
                "success": True,
                "notification_id": notification_id,
                "error": None,
                "channel": "in_app",
            }

        except Exception as e:
            logger.error(
                "Error marking notification as read",
                error=e,
                metadata={
                    "notification_id": notification_id,
                    "user_id": str(user_id),
                },
            )
            return {
                "success": False,
                "notification_id": notification_id,
                "error": str(e),
                "channel": "in_app",
            }

    async def delete_notification(self, notification_id: str, user_id: UUID) -> Dict[str, Any]:
        """
        Delete an in-app notification.

        Args:
            notification_id: Notification ID
            user_id: User ID (for authorization)

        Returns:
            Dictionary with deletion status

        Requirements: 2.4
        """
        if not notification_id:
            raise ValueError("Notification ID is required")

        if not user_id:
            raise ValueError("User ID is required")

        try:
            # In a real implementation, this would delete from database
            logger.info(
                "In-app notification deleted",
                metadata={
                    "notification_id": notification_id,
                    "user_id": str(user_id),
                },
            )

            return {
                "success": True,
                "notification_id": notification_id,
                "error": None,
                "channel": "in_app",
            }

        except Exception as e:
            logger.error(
                "Error deleting notification",
                error=e,
                metadata={
                    "notification_id": notification_id,
                    "user_id": str(user_id),
                },
            )
            return {
                "success": False,
                "notification_id": notification_id,
                "error": str(e),
                "channel": "in_app",
            }

    async def get_user_notifications(
        self,
        user_id: UUID,
        limit: int = 50,
        offset: int = 0,
        unread_only: bool = False,
    ) -> Dict[str, Any]:
        """
        Get in-app notifications for a user.

        Args:
            user_id: User ID
            limit: Maximum number of notifications to return
            offset: Offset for pagination
            unread_only: If True, return only unread notifications

        Returns:
            Dictionary with notifications list

        Requirements: 2.4
        """
        if not user_id:
            raise ValueError("User ID is required")

        if limit < 1:
            raise ValueError("Limit must be >= 1")

        if offset < 0:
            raise ValueError("Offset must be >= 0")

        try:
            # In a real implementation, this would query the database
            logger.info(
                "Retrieved in-app notifications for user",
                metadata={
                    "user_id": str(user_id),
                    "limit": limit,
                    "offset": offset,
                    "unread_only": unread_only,
                },
            )

            return {
                "success": True,
                "notifications": [],
                "total": 0,
                "limit": limit,
                "offset": offset,
                "error": None,
                "channel": "in_app",
            }

        except Exception as e:
            logger.error(
                "Error retrieving notifications",
                error=e,
                metadata={
                    "user_id": str(user_id),
                },
            )
            return {
                "success": False,
                "notifications": [],
                "total": 0,
                "error": str(e),
                "channel": "in_app",
            }

    async def get_unread_count(self, user_id: UUID) -> Dict[str, Any]:
        """
        Get count of unread in-app notifications for a user.

        Args:
            user_id: User ID

        Returns:
            Dictionary with unread count

        Requirements: 2.4
        """
        if not user_id:
            raise ValueError("User ID is required")

        try:
            # In a real implementation, this would query the database
            logger.info(
                "Retrieved unread notification count for user",
                metadata={
                    "user_id": str(user_id),
                },
            )

            return {
                "success": True,
                "unread_count": 0,
                "error": None,
                "channel": "in_app",
            }

        except Exception as e:
            logger.error(
                "Error retrieving unread count",
                error=e,
                metadata={
                    "user_id": str(user_id),
                },
            )
            return {
                "success": False,
                "unread_count": 0,
                "error": str(e),
                "channel": "in_app",
            }

    async def clear_all_notifications(self, user_id: UUID) -> Dict[str, Any]:
        """
        Clear all in-app notifications for a user.

        Args:
            user_id: User ID

        Returns:
            Dictionary with clear status

        Requirements: 2.4
        """
        if not user_id:
            raise ValueError("User ID is required")

        try:
            # In a real implementation, this would delete from database
            logger.info(
                "Cleared all in-app notifications for user",
                metadata={
                    "user_id": str(user_id),
                },
            )

            return {
                "success": True,
                "cleared_count": 0,
                "error": None,
                "channel": "in_app",
            }

        except Exception as e:
            logger.error(
                "Error clearing notifications",
                error=e,
                metadata={
                    "user_id": str(user_id),
                },
            )
            return {
                "success": False,
                "cleared_count": 0,
                "error": str(e),
                "channel": "in_app",
            }

    def _get_notification_icon(self, notification_type: str) -> str:
        """
        Get icon for notification type.

        Args:
            notification_type: Type of notification

        Returns:
            Icon identifier

        Requirements: 2.4
        """
        icons = {
            "info": "info-circle",
            "success": "check-circle",
            "warning": "exclamation-circle",
            "error": "x-circle",
        }
        return icons.get(notification_type, "info-circle")

    def _get_notification_color(self, notification_type: str) -> str:
        """
        Get color for notification type.

        Args:
            notification_type: Type of notification

        Returns:
            Color code

        Requirements: 2.4
        """
        colors = {
            "info": "#007AFF",      # Blue
            "success": "#34C759",   # Green
            "warning": "#FF9500",   # Orange
            "error": "#FF3B30",     # Red
        }
        return colors.get(notification_type, "#007AFF")

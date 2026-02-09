"""Rich notification builder service for creating rich notifications with actions and task details"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task import Task
from app.repositories.task_repository import TaskRepository
from app.schemas.notification import (
    NotificationCreate,
    NotificationActionButton,
    TaskDetailsForNotification,
)
from app.utils.logger import Logger

logger = Logger(__name__)


class RichNotificationBuilder:
    """Service for building rich notifications with actions and task details"""

    def __init__(self, db: AsyncSession):
        """Initialize rich notification builder with database session"""
        self.db = db
        self.task_repo = TaskRepository(db)

    async def build_task_reminder_notification(
        self,
        task_id: UUID,
        user_id: UUID,
    ) -> Optional[NotificationCreate]:
        """
        Build a rich task reminder notification with task details and action buttons.

        Args:
            task_id: ID of the task to remind about
            user_id: ID of the user

        Returns:
            NotificationCreate with task details and action buttons, or None if task not found

        Requirements: 9.1, 9.2, 9.3, 9.4, 9.5
        """
        try:
            # Fetch task details
            task = await self.task_repo.get_task_by_id(task_id)
            if not task or task.user_id != user_id:
                logger.warning(
                    f"Task not found or doesn't belong to user",
                    metadata={"task_id": str(task_id), "user_id": str(user_id)},
                )
                return None

            # Build task details
            task_details = TaskDetailsForNotification(
                task_id=task.id,
                title=task.title,
                description=task.description,
                due_date=task.due_date,
                priority=task.priority,
                estimated_duration_hours=task.estimated_duration_hours,
                status=task.status,
            )

            # Build action buttons
            action_buttons = [
                NotificationActionButton(
                    id="complete",
                    title="Mark Complete",
                    action="complete_task",
                    action_data={"task_id": str(task.id)},
                ),
                NotificationActionButton(
                    id="snooze",
                    title="Snooze 1 Hour",
                    action="snooze_notification",
                    action_data={"duration_minutes": 60},
                ),
                NotificationActionButton(
                    id="view",
                    title="View Task",
                    action="view_task",
                    action_data={"task_id": str(task.id)},
                ),
            ]

            # Build notification
            notification = NotificationCreate(
                notification_type="task_reminder",
                title=f"Task Reminder: {task.title}",
                body=f"Your task '{task.title}' is due soon",
                channels=["push", "in_app"],
                task_id=task.id,
                task_details=task_details,
                action_buttons=action_buttons,
                deep_link=f"app://tasks/{task.id}",
                data={
                    "task_id": str(task.id),
                    "plan_id": str(task.plan_id),
                    "priority": task.priority,
                },
            )

            logger.info(
                f"Built task reminder notification",
                metadata={
                    "task_id": str(task.id),
                    "user_id": str(user_id),
                    "action_buttons_count": len(action_buttons),
                },
            )

            return notification

        except Exception as e:
            logger.error(
                f"Failed to build task reminder notification",
                error=e,
                metadata={"task_id": str(task_id), "user_id": str(user_id)},
            )
            return None

    async def build_task_completion_notification(
        self,
        task_id: UUID,
        user_id: UUID,
    ) -> Optional[NotificationCreate]:
        """
        Build a rich task completion notification.

        Args:
            task_id: ID of the completed task
            user_id: ID of the user

        Returns:
            NotificationCreate with task details and action buttons

        Requirements: 9.1, 9.2, 9.3, 9.4, 9.5
        """
        try:
            # Fetch task details
            task = await self.task_repo.get_task_by_id(task_id)
            if not task or task.user_id != user_id:
                return None

            # Build task details
            task_details = TaskDetailsForNotification(
                task_id=task.id,
                title=task.title,
                description=task.description,
                due_date=task.due_date,
                priority=task.priority,
                estimated_duration_hours=task.estimated_duration_hours,
                status=task.status,
            )

            # Build action buttons
            action_buttons = [
                NotificationActionButton(
                    id="view_plan",
                    title="View Plan",
                    action="view_plan",
                    action_data={"plan_id": str(task.plan_id)},
                ),
                NotificationActionButton(
                    id="next_task",
                    title="Next Task",
                    action="view_next_task",
                    action_data={"plan_id": str(task.plan_id)},
                ),
            ]

            # Build notification
            notification = NotificationCreate(
                notification_type="task_completed",
                title="Great Job! 🎉",
                body=f"You completed '{task.title}'",
                channels=["push", "in_app"],
                task_id=task.id,
                task_details=task_details,
                action_buttons=action_buttons,
                deep_link=f"app://plans/{task.plan_id}",
                data={
                    "task_id": str(task.id),
                    "plan_id": str(task.plan_id),
                },
            )

            logger.info(
                f"Built task completion notification",
                metadata={"task_id": str(task.id), "user_id": str(user_id)},
            )

            return notification

        except Exception as e:
            logger.error(
                f"Failed to build task completion notification",
                error=e,
                metadata={"task_id": str(task_id), "user_id": str(user_id)},
            )
            return None

    async def build_achievement_notification(
        self,
        achievement_type: str,
        user_id: UUID,
        achievement_data: Optional[dict] = None,
    ) -> NotificationCreate:
        """
        Build a rich achievement notification.

        Args:
            achievement_type: Type of achievement (e.g., 'streak', 'milestone', 'goal_completed')
            user_id: ID of the user
            achievement_data: Additional achievement data

        Returns:
            NotificationCreate with achievement details and action buttons

        Requirements: 9.1, 9.2, 9.3, 9.4, 9.5
        """
        achievement_data = achievement_data or {}

        # Define achievement messages and emojis
        achievement_messages = {
            "streak_7": {
                "title": "7-Day Streak! 🔥",
                "body": "You've completed tasks for 7 days in a row!",
            },
            "streak_30": {
                "title": "30-Day Streak! 🚀",
                "body": "Amazing! 30 days of consistent progress!",
            },
            "goal_completed": {
                "title": "Goal Completed! 🎯",
                "body": f"You completed the goal: {achievement_data.get('goal_title', 'Your Goal')}",
            },
            "milestone_reached": {
                "title": "Milestone Reached! 🏆",
                "body": f"You've reached: {achievement_data.get('milestone_name', 'a milestone')}",
            },
        }

        message = achievement_messages.get(
            achievement_type,
            {
                "title": "Achievement Unlocked! ⭐",
                "body": "You've achieved something great!",
            },
        )

        # Build action buttons
        action_buttons = [
            NotificationActionButton(
                id="view_progress",
                title="View Progress",
                action="view_progress",
                action_data={},
            ),
            NotificationActionButton(
                id="share",
                title="Share Achievement",
                action="share_achievement",
                action_data={"achievement_type": achievement_type},
            ),
        ]

        # Build notification
        notification = NotificationCreate(
            notification_type="achievement",
            title=message["title"],
            body=message["body"],
            channels=["push", "in_app"],
            action_buttons=action_buttons,
            deep_link="app://progress",
            data={
                "achievement_type": achievement_type,
                **achievement_data,
            },
        )

        logger.info(
            f"Built achievement notification",
            metadata={
                "achievement_type": achievement_type,
                "user_id": str(user_id),
            },
        )

        return notification

    def build_custom_rich_notification(
        self,
        notification_type: str,
        title: str,
        body: str,
        channels: list[str],
        action_buttons: Optional[list[NotificationActionButton]] = None,
        image_url: Optional[str] = None,
        deep_link: Optional[str] = None,
        data: Optional[dict] = None,
    ) -> NotificationCreate:
        """
        Build a custom rich notification with provided parameters.

        Args:
            notification_type: Type of notification
            title: Notification title
            body: Notification body
            channels: Channels to send via
            action_buttons: List of action buttons
            image_url: URL of image for rich notification
            deep_link: Deep link for notification action
            data: Additional data

        Returns:
            NotificationCreate with provided parameters

        Requirements: 9.1, 9.2, 9.3, 9.4, 9.5
        """
        notification = NotificationCreate(
            notification_type=notification_type,
            title=title,
            body=body,
            channels=channels,
            action_buttons=action_buttons or [],
            image_url=image_url,
            deep_link=deep_link,
            data=data or {},
        )

        logger.info(
            f"Built custom rich notification",
            metadata={
                "notification_type": notification_type,
                "action_buttons_count": len(action_buttons or []),
            },
        )

        return notification

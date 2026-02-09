"""Notification schemas for API requests and responses"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class NotificationActionButton(BaseModel):
    """Schema for notification action button"""

    id: str = Field(..., description="Button ID")
    title: str = Field(..., description="Button title")
    action: str = Field(..., description="Action to perform (e.g., 'complete', 'snooze', 'view')")
    action_data: Optional[dict] = Field(None, description="Data for the action")


class TaskDetailsForNotification(BaseModel):
    """Schema for task details in notification"""

    task_id: UUID = Field(..., description="Task ID")
    title: str = Field(..., description="Task title")
    description: Optional[str] = Field(None, description="Task description")
    due_date: Optional[datetime] = Field(None, description="Task due date")
    priority: Optional[str] = Field(None, description="Task priority")
    estimated_duration_hours: Optional[int] = Field(None, description="Estimated duration in hours")
    status: str = Field(..., description="Task status")


class NotificationCreate(BaseModel):
    """Schema for creating a notification"""

    notification_type: str = Field(..., description="Type of notification")
    title: str = Field(..., description="Notification title")
    body: str = Field(..., description="Notification body")
    channels: list[str] = Field(default_factory=list, description="Channels to send via")
    data: Optional[dict] = Field(None, description="Additional notification data")
    scheduled_for: Optional[datetime] = Field(None, description="When to send the notification")
    # Rich notification fields
    task_id: Optional[UUID] = Field(None, description="Associated task ID")
    task_details: Optional[TaskDetailsForNotification] = Field(None, description="Task details for rich notification")
    action_buttons: Optional[list[NotificationActionButton]] = Field(None, description="Action buttons")
    image_url: Optional[str] = Field(None, description="Image URL for rich notification")
    deep_link: Optional[str] = Field(None, description="Deep link for notification action")


class NotificationUpdate(BaseModel):
    """Schema for updating a notification"""

    status: Optional[str] = Field(None, description="New notification status")
    delivery_status: Optional[dict] = Field(None, description="Delivery status by channel")


class NotificationSnooze(BaseModel):
    """Schema for snoozing a notification"""

    duration_minutes: int = Field(..., description="Duration to snooze in minutes", ge=1)


class NotificationResponse(BaseModel):
    """Schema for notification response"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Notification ID")
    user_id: UUID = Field(..., description="User ID")
    type: str = Field(..., description="Notification type")
    title: str = Field(..., description="Notification title")
    body: str = Field(..., description="Notification body")
    channels: list[str] = Field(..., description="Channels")
    status: str = Field(..., description="Notification status")
    sent_at: Optional[datetime] = Field(None, description="When notification was sent")
    delivery_status: dict = Field(..., description="Delivery status by channel")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    # Rich notification fields
    task_id: Optional[UUID] = Field(None, description="Associated task ID")
    task_details: Optional[dict] = Field(None, description="Task details")
    action_buttons: Optional[list[dict]] = Field(None, description="Action buttons")
    image_url: Optional[str] = Field(None, description="Image URL")
    deep_link: Optional[str] = Field(None, description="Deep link")


class NotificationPreferenceCreate(BaseModel):
    """Schema for creating notification preferences"""

    enabled: bool = Field(default=True, description="Enable notifications")
    channels: list[str] = Field(default_factory=list, description="Enabled channels")
    quiet_hours_start: Optional[str] = Field(None, description="Quiet hours start time (HH:MM)")
    quiet_hours_end: Optional[str] = Field(None, description="Quiet hours end time (HH:MM)")
    notification_types: Optional[dict] = Field(None, description="Notification type preferences")
    frequency: str = Field(default="immediate", description="Notification frequency")
    timezone: str = Field(default="UTC", description="User timezone")
    language: str = Field(default="en", description="Notification language")


class NotificationPreferenceUpdate(BaseModel):
    """Schema for updating notification preferences"""

    enabled: Optional[bool] = Field(None, description="Enable notifications")
    channels: Optional[list[str]] = Field(None, description="Enabled channels")
    quiet_hours_start: Optional[str] = Field(None, description="Quiet hours start time (HH:MM)")
    quiet_hours_end: Optional[str] = Field(None, description="Quiet hours end time (HH:MM)")
    notification_types: Optional[dict] = Field(None, description="Notification type preferences")
    frequency: Optional[str] = Field(None, description="Notification frequency")
    timezone: Optional[str] = Field(None, description="User timezone")
    language: Optional[str] = Field(None, description="Notification language")


class NotificationPreferenceResponse(BaseModel):
    """Schema for notification preference response"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Preference ID")
    user_id: UUID = Field(..., description="User ID")
    enabled: bool = Field(..., description="Notifications enabled")
    channels: list[str] = Field(..., description="Enabled channels")
    quiet_hours_start: Optional[str] = Field(None, description="Quiet hours start time")
    quiet_hours_end: Optional[str] = Field(None, description="Quiet hours end time")
    notification_types: dict = Field(..., description="Notification type preferences")
    frequency: str = Field(..., description="Notification frequency")
    timezone: str = Field(..., description="User timezone")
    language: str = Field(..., description="Notification language")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class NotificationHistoryResponse(BaseModel):
    """Schema for notification history response"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="History ID")
    notification_id: UUID = Field(..., description="Notification ID")
    user_id: UUID = Field(..., description="User ID")
    channel: str = Field(..., description="Channel used")
    delivery_status: str = Field(..., description="Delivery status")
    delivered_at: Optional[datetime] = Field(None, description="When delivered")
    opened_at: Optional[datetime] = Field(None, description="When opened")
    clicked_at: Optional[datetime] = Field(None, description="When clicked")
    snoozed_at: Optional[datetime] = Field(None, description="When snoozed")
    snooze_duration_minutes: Optional[int] = Field(None, description="Snooze duration")
    error_message: Optional[str] = Field(None, description="Error message if failed")
    retry_count: int = Field(..., description="Number of retries")
    created_at: datetime = Field(..., description="Creation timestamp")

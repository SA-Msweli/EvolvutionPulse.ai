"""Reminder schemas for API requests and responses"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReminderCreate(BaseModel):
    """Schema for creating a reminder"""

    reminder_time: datetime = Field(..., description="Time when reminder should be sent")


class ReminderUpdate(BaseModel):
    """Schema for updating a reminder"""

    reminder_time: Optional[datetime] = Field(None, description="New reminder time")
    status: Optional[str] = Field(None, description="New reminder status")


class ReminderResponse(BaseModel):
    """Schema for reminder response"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Reminder ID")
    task_id: UUID = Field(..., description="Task ID")
    user_id: UUID = Field(..., description="User ID")
    reminder_time: datetime = Field(..., description="Reminder time")
    status: str = Field(..., description="Reminder status")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

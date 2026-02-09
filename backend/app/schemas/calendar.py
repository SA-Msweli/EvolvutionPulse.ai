"""Calendar sync schemas for request/response validation"""

from typing import Optional, List
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field


class CalendarSyncStatus(BaseModel):
    """Calendar sync status response"""

    id: UUID
    user_id: UUID
    calendar_type: str
    enabled: bool
    last_sync_at: Optional[datetime] = None
    sync_status: str
    error_message: Optional[str] = None
    external_calendar_id: Optional[str] = None

    class Config:
        from_attributes = True


class CalendarEventResponse(BaseModel):
    """Calendar event response"""

    id: UUID
    task_id: UUID
    user_id: UUID
    calendar_sync_id: UUID
    external_event_id: str
    title: str
    description: Optional[str] = None
    start_time: datetime
    end_time: datetime
    color: Optional[str] = None
    category: Optional[str] = None
    notification_time: Optional[str] = None
    is_synced: str
    last_synced_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class SyncStatusResponse(BaseModel):
    """Sync status for all calendars"""

    user_id: UUID
    syncs: List[CalendarSyncStatus]
    last_sync_time: Optional[datetime] = None
    overall_status: str = Field(default="idle", description="idle, syncing, or failed")


class EnableCalendarSyncRequest(BaseModel):
    """Request to enable calendar sync"""

    calendar_type: str = Field(..., description="ios, microsoft, or android")
    external_calendar_id: Optional[str] = None
    auth_token: Optional[str] = None


class DisableCalendarSyncRequest(BaseModel):
    """Request to disable calendar sync"""

    calendar_type: str = Field(..., description="ios, microsoft, or android")


class ManualSyncRequest(BaseModel):
    """Request to trigger manual sync"""

    calendar_type: Optional[str] = Field(None, description="Specific calendar type or all")


class ConflictResolutionRequest(BaseModel):
    """Request for conflict resolution"""

    task_id: UUID
    calendar_event_id: UUID
    resolution_strategy: str = Field(
        default="last-write-wins",
        description="last-write-wins, task-priority, or calendar-priority",
    )

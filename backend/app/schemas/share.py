"""Goal share request/response schemas"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ShareCreate(BaseModel):
    """Schema for creating a goal share"""

    permissions: str = Field("read", description="Permission level: read or read-write")
    shared_with_user_id: Optional[UUID] = Field(None, description="Optional user ID to share with")
    expires_in_days: Optional[int] = Field(None, description="Optional number of days until share expires")


class ShareResponse(BaseModel):
    """Schema for share response"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    goal_id: UUID
    shared_by_user_id: UUID
    shared_with_user_id: Optional[UUID]
    permissions: str
    share_token: str
    expires_at: Optional[datetime]
    created_at: datetime


class SharedGoalResponse(BaseModel):
    """Schema for accessing a shared goal"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: Optional[str]
    category: Optional[str]
    status: str
    priority: str
    deadline: Optional[datetime]
    tags: list[str]
    created_at: datetime
    updated_at: datetime

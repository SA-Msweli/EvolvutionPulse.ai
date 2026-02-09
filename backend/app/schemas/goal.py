"""Goal request/response schemas"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class GoalCreate(BaseModel):
    """Schema for creating a goal"""

    title: str = Field(..., min_length=3, max_length=255, description="Goal title")
    description: Optional[str] = Field(None, max_length=5000, description="Goal description")
    category: Optional[str] = Field(None, max_length=50, description="Goal category")
    priority: str = Field("medium", description="Goal priority: high, medium, low")
    deadline: Optional[datetime] = Field(None, description="Goal deadline")
    parent_goal_id: Optional[UUID] = Field(None, description="Parent goal ID for hierarchical goals")
    tags: Optional[list[str]] = Field(None, description="Tags for goal organization")

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, v: str) -> str:
        """Validate priority is one of allowed values"""
        if v not in ("high", "medium", "low"):
            raise ValueError("Priority must be 'high', 'medium', or 'low'")
        return v

    @field_validator("deadline")
    @classmethod
    def validate_deadline(cls, v: Optional[datetime]) -> Optional[datetime]:
        """Validate deadline is not in the past"""
        if v and v < datetime.now(v.tzinfo or None):
            raise ValueError("Deadline cannot be in the past")
        return v


class GoalUpdate(BaseModel):
    """Schema for updating a goal"""

    title: Optional[str] = Field(None, min_length=3, max_length=255, description="Goal title")
    description: Optional[str] = Field(None, max_length=5000, description="Goal description")
    category: Optional[str] = Field(None, max_length=50, description="Goal category")
    status: Optional[str] = Field(None, description="Goal status: active, completed, archived, abandoned")
    priority: Optional[str] = Field(None, description="Goal priority: high, medium, low")
    deadline: Optional[datetime] = Field(None, description="Goal deadline")
    parent_goal_id: Optional[UUID] = Field(None, description="Parent goal ID")
    tags: Optional[list[str]] = Field(None, description="Tags for goal organization")
    completed_at: Optional[datetime] = Field(None, description="Completion timestamp")

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, v: Optional[str]) -> Optional[str]:
        """Validate priority is one of allowed values"""
        if v and v not in ("high", "medium", "low"):
            raise ValueError("Priority must be 'high', 'medium', or 'low'")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: Optional[str]) -> Optional[str]:
        """Validate status is one of allowed values"""
        if v and v not in ("active", "completed", "archived", "abandoned"):
            raise ValueError("Status must be 'active', 'completed', 'archived', or 'abandoned'")
        return v

    @field_validator("deadline")
    @classmethod
    def validate_deadline(cls, v: Optional[datetime]) -> Optional[datetime]:
        """Validate deadline is not in the past"""
        if v and v < datetime.now(v.tzinfo or None):
            raise ValueError("Deadline cannot be in the past")
        return v


class GoalResponse(BaseModel):
    """Schema for goal response"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    title: str
    description: Optional[str]
    category: Optional[str]
    status: str
    priority: str
    deadline: Optional[datetime]
    parent_goal_id: Optional[UUID]
    tags: list[str]
    completed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime]


class GoalListResponse(BaseModel):
    """Schema for goal list response"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    category: Optional[str]
    status: str
    priority: str
    deadline: Optional[datetime]
    created_at: datetime


class GoalHierarchyResponse(BaseModel):
    """Schema for goal hierarchy response"""

    model_config = ConfigDict(from_attributes=True)

    goal: GoalResponse
    parent_chain: list[GoalResponse]
    children: list[GoalResponse]

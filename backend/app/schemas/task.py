"""Task request/response schemas"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TaskCreate(BaseModel):
    """Schema for creating a task"""

    title: str = Field(..., min_length=1, max_length=255, description="Task title")
    description: Optional[str] = Field(None, max_length=5000, description="Task description")
    priority: str = Field("medium", description="Task priority: high, medium, low")
    due_date: Optional[datetime] = Field(None, description="Task due date")
    estimated_duration_hours: Optional[int] = Field(None, ge=0, description="Estimated duration in hours")
    dependencies: Optional[list[UUID]] = Field(None, description="Task dependencies (task IDs)")
    parent_task_id: Optional[UUID] = Field(None, description="Parent task ID for subtasks")
    recurrence_pattern: Optional[dict] = Field(None, description="Recurrence pattern for recurring tasks")

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, v: str) -> str:
        """Validate priority is one of allowed values"""
        if v not in ("high", "medium", "low"):
            raise ValueError("Priority must be 'high', 'medium', or 'low'")
        return v

    @field_validator("due_date")
    @classmethod
    def validate_due_date(cls, v: Optional[datetime]) -> Optional[datetime]:
        """Validate due date is not in the past"""
        if v and v < datetime.now(v.tzinfo or None):
            raise ValueError("Due date cannot be in the past")
        return v


class TaskUpdate(BaseModel):
    """Schema for updating a task"""

    title: Optional[str] = Field(None, min_length=1, max_length=255, description="Task title")
    description: Optional[str] = Field(None, max_length=5000, description="Task description")
    status: Optional[str] = Field(None, description="Task status: pending, in_progress, completed, skipped")
    priority: Optional[str] = Field(None, description="Task priority: high, medium, low")
    due_date: Optional[datetime] = Field(None, description="Task due date")
    estimated_duration_hours: Optional[int] = Field(None, ge=0, description="Estimated duration in hours")
    actual_duration_hours: Optional[int] = Field(None, ge=0, description="Actual duration in hours")
    dependencies: Optional[list[UUID]] = Field(None, description="Task dependencies")
    parent_task_id: Optional[UUID] = Field(None, description="Parent task ID")
    recurrence_pattern: Optional[dict] = Field(None, description="Recurrence pattern")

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
        if v and v not in ("pending", "in_progress", "completed", "skipped"):
            raise ValueError("Status must be 'pending', 'in_progress', 'completed', or 'skipped'")
        return v

    @field_validator("due_date")
    @classmethod
    def validate_due_date(cls, v: Optional[datetime]) -> Optional[datetime]:
        """Validate due date is not in the past"""
        if v and v < datetime.now(v.tzinfo or None):
            raise ValueError("Due date cannot be in the past")
        return v


class TaskResponse(BaseModel):
    """Schema for task response"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    plan_id: UUID
    user_id: UUID
    title: str
    description: Optional[str]
    status: str
    priority: str
    due_date: Optional[datetime]
    estimated_duration_hours: Optional[int]
    actual_duration_hours: Optional[int]
    dependencies: Optional[list[UUID]]
    parent_task_id: Optional[UUID]
    recurrence_pattern: Optional[dict]
    completed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime]


class TaskListResponse(BaseModel):
    """Schema for task list response"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    plan_id: UUID
    title: str
    status: str
    priority: str
    due_date: Optional[datetime]
    estimated_duration_hours: Optional[int]
    created_at: datetime


class TaskShareCreate(BaseModel):
    """Schema for creating a task share"""

    shared_with_id: UUID = Field(..., description="User ID to share task with")
    permission: str = Field("view", description="Permission level: view or edit")

    @field_validator("permission")
    @classmethod
    def validate_permission(cls, v: str) -> str:
        """Validate permission is one of allowed values"""
        if v not in ("view", "edit"):
            raise ValueError("Permission must be 'view' or 'edit'")
        return v


class TaskShareResponse(BaseModel):
    """Schema for task share response"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_id: UUID
    owner_id: UUID
    shared_with_id: UUID
    permission: str
    shared_at: datetime
    created_at: datetime


class TaskShareUpdatePermission(BaseModel):
    """Schema for updating task share permission"""

    permission: str = Field(..., description="New permission level: view or edit")

    @field_validator("permission")
    @classmethod
    def validate_permission(cls, v: str) -> str:
        """Validate permission is one of allowed values"""
        if v not in ("view", "edit"):
            raise ValueError("Permission must be 'view' or 'edit'")
        return v

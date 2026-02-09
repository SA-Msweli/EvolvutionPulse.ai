"""Plan request/response schemas"""

from datetime import datetime
from typing import Optional, Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TaskSchema(BaseModel):
    """Schema for a task within a plan"""

    title: str = Field(..., min_length=1, max_length=255, description="Task title")
    description: Optional[str] = Field(None, max_length=5000, description="Task description")
    order: int = Field(..., ge=0, description="Task order in plan")
    estimated_duration_days: Optional[int] = Field(None, ge=1, description="Estimated duration in days")
    status: str = Field("pending", description="Task status: pending, in_progress, completed")
    priority: Optional[str] = Field(None, description="Task priority: high, medium, low")
    dependencies: Optional[list[str]] = Field(None, description="IDs of dependent tasks")

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        """Validate task status"""
        if v not in ("pending", "in_progress", "completed"):
            raise ValueError("Status must be 'pending', 'in_progress', or 'completed'")
        return v


class MilestoneSchema(BaseModel):
    """Schema for a milestone within a plan"""

    title: str = Field(..., min_length=1, max_length=255, description="Milestone title")
    description: Optional[str] = Field(None, max_length=5000, description="Milestone description")
    target_date: Optional[datetime] = Field(None, description="Target date for milestone")
    completed_at: Optional[datetime] = Field(None, description="Completion timestamp")


class PlanCreate(BaseModel):
    """Schema for creating a plan"""

    title: str = Field(..., min_length=3, max_length=255, description="Plan title")
    description: Optional[str] = Field(None, max_length=5000, description="Plan description")
    tasks: Optional[list[TaskSchema]] = Field(None, description="List of tasks")
    milestones: Optional[list[MilestoneSchema]] = Field(None, description="List of milestones")
    estimated_duration_days: Optional[int] = Field(None, ge=1, description="Estimated duration in days")
    difficulty_level: str = Field("medium", description="Difficulty level: easy, medium, hard")
    status: str = Field("draft", description="Plan status: draft, active, completed, abandoned")

    @field_validator("difficulty_level")
    @classmethod
    def validate_difficulty(cls, v: str) -> str:
        """Validate difficulty level"""
        if v not in ("easy", "medium", "hard"):
            raise ValueError("Difficulty level must be 'easy', 'medium', or 'hard'")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        """Validate plan status"""
        if v not in ("draft", "active", "completed", "abandoned"):
            raise ValueError("Status must be 'draft', 'active', 'completed', or 'abandoned'")
        return v


class PlanUpdate(BaseModel):
    """Schema for updating a plan"""

    title: Optional[str] = Field(None, min_length=3, max_length=255, description="Plan title")
    description: Optional[str] = Field(None, max_length=5000, description="Plan description")
    tasks: Optional[list[TaskSchema]] = Field(None, description="List of tasks")
    milestones: Optional[list[MilestoneSchema]] = Field(None, description="List of milestones")
    estimated_duration_days: Optional[int] = Field(None, ge=1, description="Estimated duration in days")
    actual_duration_days: Optional[int] = Field(None, ge=0, description="Actual duration in days")
    difficulty_level: Optional[str] = Field(None, description="Difficulty level: easy, medium, hard")
    status: Optional[str] = Field(None, description="Plan status: draft, active, completed, abandoned")
    completed_at: Optional[datetime] = Field(None, description="Completion timestamp")

    @field_validator("difficulty_level")
    @classmethod
    def validate_difficulty(cls, v: Optional[str]) -> Optional[str]:
        """Validate difficulty level"""
        if v and v not in ("easy", "medium", "hard"):
            raise ValueError("Difficulty level must be 'easy', 'medium', or 'hard'")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: Optional[str]) -> Optional[str]:
        """Validate plan status"""
        if v and v not in ("draft", "active", "completed", "abandoned"):
            raise ValueError("Status must be 'draft', 'active', 'completed', or 'abandoned'")
        return v


class PlanResponse(BaseModel):
    """Schema for plan response"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    goal_id: UUID
    title: str
    description: Optional[str]
    tasks: dict[str, Any]
    milestones: Optional[dict[str, Any]]
    estimated_duration_days: Optional[int]
    actual_duration_days: Optional[int]
    difficulty_level: Optional[str]
    status: str
    version: int
    completed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime]


class PlanListResponse(BaseModel):
    """Schema for plan list response"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    goal_id: UUID
    title: str
    status: str
    difficulty_level: Optional[str]
    estimated_duration_days: Optional[int]
    version: int
    created_at: datetime


class PlanVersionResponse(BaseModel):
    """Schema for plan version response"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    plan_id: UUID
    version_number: int
    title: str
    description: Optional[str]
    tasks: dict[str, Any]
    milestones: Optional[dict[str, Any]]
    estimated_duration_days: Optional[int]
    difficulty_level: Optional[str]
    status: str
    change_summary: Optional[str]
    created_at: datetime
    updated_at: datetime


class GeneratePlanRequest(BaseModel):
    """Schema for generating a plan from a goal"""

    goal_id: UUID = Field(..., description="ID of the goal")
    duration_days: Optional[int] = Field(90, ge=1, description="Estimated duration in days")
    difficulty: Optional[str] = Field("medium", description="Difficulty level: easy, medium, hard")

    @field_validator("difficulty")
    @classmethod
    def validate_difficulty(cls, v: Optional[str]) -> Optional[str]:
        """Validate difficulty level"""
        if v and v not in ("easy", "medium", "hard"):
            raise ValueError("Difficulty level must be 'easy', 'medium', or 'hard'")
        return v


class RegeneratePlanRequest(BaseModel):
    """Schema for regenerating a plan"""

    goal_id: UUID = Field(..., description="ID of the goal")
    preserve_customizations: bool = Field(False, description="Whether to preserve customizations from previous plan")

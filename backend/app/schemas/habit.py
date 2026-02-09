"""Habit request/response schemas"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class HabitStatsResponse(BaseModel):
    """Schema for habit statistics response"""

    model_config = ConfigDict(from_attributes=True)

    user_id: str = Field(..., description="User ID")
    total_habits: int = Field(..., ge=0, description="Total number of recurring tasks")
    active_streaks: int = Field(..., ge=0, description="Number of active streaks")
    milestones_reached: int = Field(..., ge=0, description="Number of milestones reached")
    habits: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of habit details with streaks and milestones"
    )


class HabitGuidanceResponse(BaseModel):
    """Schema for habit guidance response"""

    model_config = ConfigDict(from_attributes=True)

    success: bool = Field(..., description="Whether guidance was generated successfully")
    guidance: str = Field(..., description="Habit formation guidance message")
    coaching_message_id: str = Field(..., description="ID of the coaching message")
    task_id: str = Field(..., description="ID of the task")


class StreakEncouragementResponse(BaseModel):
    """Schema for streak encouragement response"""

    model_config = ConfigDict(from_attributes=True)

    success: bool = Field(..., description="Whether encouragement was generated successfully")
    encouragement: str = Field(..., description="Streak encouragement message")
    coaching_message_id: str = Field(..., description="ID of the coaching message")
    current_streak: int = Field(..., ge=0, description="Current streak count")


class RecoveryGuidanceResponse(BaseModel):
    """Schema for recovery guidance response"""

    model_config = ConfigDict(from_attributes=True)

    success: bool = Field(..., description="Whether recovery guidance was generated successfully")
    recovery_guidance: str = Field(..., description="Recovery guidance message")
    coaching_message_id: str = Field(..., description="ID of the coaching message")
    previous_streak: int = Field(..., ge=0, description="The streak that was broken")


class MilestoneCelebrationResponse(BaseModel):
    """Schema for milestone celebration response"""

    model_config = ConfigDict(from_attributes=True)

    success: bool = Field(..., description="Whether celebration was generated successfully")
    celebration: str = Field(..., description="Milestone celebration message")
    coaching_message_id: str = Field(..., description="ID of the coaching message")
    milestone_type: str = Field(..., description="Type of milestone: 30_days, 66_days, or custom")
    milestone_name: str = Field(..., description="Name of the milestone")
    days_completed: int = Field(..., ge=0, description="Number of days completed")


class HabitDetail(BaseModel):
    """Schema for individual habit detail"""

    model_config = ConfigDict(from_attributes=True)

    task_id: str = Field(..., description="Task ID")
    task_title: str = Field(..., description="Task title")
    current_streak: int = Field(..., ge=0, description="Current streak count")
    milestone_reached: Optional[str] = Field(
        None,
        description="Milestone reached: 30_days, 66_days, or None"
    )
    recurrence_pattern: Optional[Dict[str, Any]] = Field(
        None,
        description="Recurrence pattern"
    )

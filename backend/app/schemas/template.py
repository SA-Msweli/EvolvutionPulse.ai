"""Template request/response schemas"""

from typing import Optional, Any, List
from pydantic import BaseModel, ConfigDict, Field, field_validator


class TemplateTaskSchema(BaseModel):
    """Schema for a task within a template"""

    title: str = Field(..., min_length=1, max_length=255, description="Task title")
    description: Optional[str] = Field(None, max_length=5000, description="Task description")
    order: int = Field(..., ge=0, description="Task order in template")
    estimated_duration_days: Optional[int] = Field(None, ge=1, description="Estimated duration in days")
    priority: Optional[str] = Field(None, description="Task priority: high, medium, low")
    dependencies: Optional[List[str]] = Field(None, description="Task dependencies")


class TemplateMilestoneSchema(BaseModel):
    """Schema for a milestone within a template"""

    title: str = Field(..., min_length=1, max_length=255, description="Milestone title")
    description: Optional[str] = Field(None, max_length=5000, description="Milestone description")
    target_date: Optional[str] = Field(None, description="Target date for milestone")


class TemplateResponse(BaseModel):
    """Schema for template response"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    category: str
    name: str
    description: str
    tasks: List[TemplateTaskSchema]
    milestones: Optional[List[TemplateMilestoneSchema]]
    estimated_duration_days: int
    difficulty_level: str
    usage_count: int
    effectiveness_score: float
    created_at: str


class TemplateListResponse(BaseModel):
    """Schema for template list response"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    category: str
    name: str
    description: str
    estimated_duration_days: int
    difficulty_level: str
    usage_count: int
    effectiveness_score: float


class CreateTemplateRequest(BaseModel):
    """Schema for creating a custom template"""

    category: str = Field(..., min_length=1, max_length=50, description="Template category")
    name: str = Field(..., min_length=3, max_length=255, description="Template name")
    description: str = Field(..., min_length=10, max_length=5000, description="Template description")
    tasks: List[TemplateTaskSchema] = Field(..., min_length=1, description="List of tasks")
    milestones: Optional[List[TemplateMilestoneSchema]] = Field(None, description="List of milestones")
    estimated_duration_days: Optional[int] = Field(None, ge=1, description="Estimated duration in days")
    difficulty_level: str = Field("medium", description="Difficulty level: easy, medium, hard")

    @field_validator("difficulty_level")
    @classmethod
    def validate_difficulty(cls, v: str) -> str:
        """Validate difficulty level"""
        if v not in ("easy", "medium", "hard"):
            raise ValueError("Difficulty level must be 'easy', 'medium', or 'hard'")
        return v


class PersonalizeTemplateRequest(BaseModel):
    """Schema for personalizing a template"""

    template_id: str = Field(..., description="ID of template to personalize")
    duration_multiplier: Optional[float] = Field(1.0, ge=0.5, le=2.0, description="Duration multiplier (0.5-2.0)")
    difficulty_adjustment: Optional[str] = Field(None, description="Adjusted difficulty: easy, medium, hard")
    skip_tasks: Optional[List[str]] = Field(None, description="Task titles to skip")
    add_tasks: Optional[List[TemplateTaskSchema]] = Field(None, description="Additional tasks to add")
    reorder_tasks: Optional[List[str]] = Field(None, description="Custom task ordering by title")

    @field_validator("difficulty_adjustment")
    @classmethod
    def validate_difficulty(cls, v: Optional[str]) -> Optional[str]:
        """Validate difficulty level"""
        if v and v not in ("easy", "medium", "hard"):
            raise ValueError("Difficulty level must be 'easy', 'medium', or 'hard'")
        return v

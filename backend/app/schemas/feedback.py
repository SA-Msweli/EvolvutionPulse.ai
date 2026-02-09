"""Feedback schemas for API requests and responses"""

from typing import Optional, Literal
from datetime import datetime
from pydantic import BaseModel, Field

FeedbackType = Literal["rating", "binary", "text"]


class FeedbackRecordRequest(BaseModel):
    """Request schema for recording feedback"""

    trace_id: str = Field(..., description="ID of the trace to record feedback for")
    feedback_type: FeedbackType = Field(
        ..., description="Type of feedback: rating (1-5), binary (0/1), or text"
    )
    value: Optional[int | str | bool] = Field(
        default=None, description="Feedback value (depends on feedback_type)"
    )
    comment: Optional[str] = Field(
        default=None, description="Optional comment or explanation"
    )


class PlanFeedbackRequest(BaseModel):
    """Request schema for recording plan feedback"""

    plan_id: str = Field(..., description="ID of the plan")
    trace_id: str = Field(..., description="ID of the trace that generated the plan")
    rating: int = Field(..., ge=1, le=5, description="Rating from 1-5")
    comment: Optional[str] = Field(default=None, description="Optional comment")


class RecommendationFeedbackRequest(BaseModel):
    """Request schema for recording recommendation feedback"""

    recommendation_id: str = Field(..., description="ID of the recommendation")
    trace_id: str = Field(
        ..., description="ID of the trace that generated the recommendation"
    )
    helpful: bool = Field(..., description="Whether the recommendation was helpful")
    reason: Optional[str] = Field(default=None, description="Optional reason")


class CoachingFeedbackRequest(BaseModel):
    """Request schema for recording coaching feedback"""

    coaching_id: str = Field(..., description="ID of the coaching recommendation")
    trace_id: str = Field(
        ..., description="ID of the trace that generated the coaching"
    )
    rating: int = Field(..., ge=1, le=5, description="Rating from 1-5")
    comment: Optional[str] = Field(default=None, description="Optional comment")


class FeedbackResponse(BaseModel):
    """Response schema for feedback operations"""

    success: bool = Field(..., description="Whether the operation was successful")
    message: str = Field(..., description="Operation message")
    trace_id: Optional[str] = Field(default=None, description="ID of the trace")
    feedback_type: Optional[str] = Field(default=None, description="Type of feedback")


class FeedbackListResponse(BaseModel):
    """Response schema for retrieving feedback"""

    trace_id: str = Field(..., description="ID of the trace")
    feedback_count: int = Field(..., description="Number of feedback records")
    feedback: list[dict] = Field(default_factory=list, description="List of feedback records")


class RecommendationEffectivenessRequest(BaseModel):
    """Request schema for tracking recommendation effectiveness"""

    recommendation_id: str = Field(..., description="ID of the recommendation")
    rating: int = Field(..., ge=1, le=5, description="Rating from 1-5")
    acted_upon: bool = Field(default=False, description="Whether user acted on the recommendation")
    outcome: Optional[str] = Field(default=None, description="Optional outcome description")


class EffectivenessDataResponse(BaseModel):
    """Response schema for effectiveness data"""

    success: bool = Field(..., description="Whether the operation was successful")
    training_data: list[dict] = Field(default_factory=list, description="Training data for model retraining")
    metrics: dict = Field(default_factory=dict, description="Aggregate metrics")


class GoalCompletionAnalysisResponse(BaseModel):
    """Response schema for goal completion analysis"""

    success: bool = Field(..., description="Whether the operation was successful")
    analysis: dict = Field(..., description="Analysis results")


class LowPerformingRecommendationsResponse(BaseModel):
    """Response schema for low-performing recommendations"""

    success: bool = Field(..., description="Whether the operation was successful")
    low_performing_recommendations: list[dict] = Field(
        default_factory=list, description="List of low-performing recommendations"
    )
    count: int = Field(default=0, description="Number of low-performing recommendations")

"""Feedback collection API endpoints"""

from typing import Dict, Any, Optional
from uuid import UUID
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import JSONResponse

from app.utils.response import generate_request_id, success_response, error_response, list_response
from app.services.feedback_collector import FeedbackCollector, get_feedback_collector
from app.services.feedback_effectiveness_tracker import FeedbackEffectivenessTracker
from app.schemas.feedback import (
    FeedbackRecordRequest,
    PlanFeedbackRequest,
    RecommendationFeedbackRequest,
    CoachingFeedbackRequest,
    RecommendationEffectivenessRequest,
    FeedbackResponse,
    FeedbackListResponse,
    EffectivenessDataResponse,
    GoalCompletionAnalysisResponse,
    LowPerformingRecommendationsResponse,
)
from app.utils.database import db_manager

router = APIRouter()


@router.post("/", response_model=dict)
async def record_feedback(
    request: FeedbackRecordRequest,
    feedback_collector: FeedbackCollector = Depends(get_feedback_collector),
):
    """
    Record feedback for a trace

    **Requirements: 7.1, 7.2, 7.3**

    Args:
        request: Feedback record request with trace_id, feedback_type, value, and optional comment

    Returns:
        FeedbackResponse: Success/failure status and message

    Example:
        ```json
        {
            "trace_id": "trace-uuid",
            "feedback_type": "rating",
            "value": 4,
            "comment": "Good plan but could be more detailed"
        }
        ```
    """
    request_id = generate_request_id()

    try:
        # Record feedback
        success = feedback_collector.record_feedback(
            trace_id=request.trace_id,
            feedback_type=request.feedback_type,
            value=request.value,
            comment=request.comment,
        )

        if success:
            return success_response(
                data={
                    "success": True,
                    "message": "Feedback recorded successfully",
                    "trace_id": request.trace_id,
                    "feedback_type": request.feedback_type,
                },
                request_id=request_id,
            ).model_dump()
        else:
            return JSONResponse(
                status_code=500,
                content=error_response(
                    code="FEEDBACK_RECORDING_FAILED",
                    message="Failed to record feedback",
                    request_id=request_id,
                    details={"trace_id": request.trace_id},
                ).model_dump(),
            )

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content=error_response(
                code="INTERNAL_ERROR",
                message=f"Failed to record feedback: {str(e)}",
                request_id=request_id,
            ).model_dump(),
        )


@router.get("/{trace_id}", response_model=dict)
async def get_feedback(
    trace_id: str,
    feedback_collector: FeedbackCollector = Depends(get_feedback_collector),
):
    """
    Retrieve feedback for a trace

    **Requirements: 7.1, 7.2**

    Args:
        trace_id: ID of the trace to retrieve feedback for

    Returns:
        FeedbackListResponse: List of feedback records for the trace

    Example:
        ```json
        {
            "trace_id": "trace-uuid",
            "feedback_count": 2,
            "feedback": [
                {
                    "feedback_type": "rating",
                    "value": 4,
                    "comment": "Good plan"
                }
            ]
        }
        ```
    """
    request_id = generate_request_id()

    try:
        # Retrieve feedback
        feedback_list = feedback_collector.get_feedback(trace_id=trace_id)

        if feedback_list is None:
            # If retrieval is not supported or failed, return empty list
            feedback_list = []

        return success_response(
            data={
                "trace_id": trace_id,
                "feedback_count": len(feedback_list),
                "feedback": feedback_list,
            },
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content=error_response(
                code="INTERNAL_ERROR",
                message=f"Failed to retrieve feedback: {str(e)}",
                request_id=request_id,
            ).model_dump(),
        )


@router.post("/plan", response_model=dict)
async def record_plan_feedback(
    request: PlanFeedbackRequest,
    feedback_collector: FeedbackCollector = Depends(get_feedback_collector),
):
    """
    Record feedback on a generated plan

    **Requirements: 7.1, 7.2, 7.3**

    Args:
        request: Plan feedback request with plan_id, trace_id, rating, and optional comment

    Returns:
        FeedbackResponse: Success/failure status and message

    Example:
        ```json
        {
            "plan_id": "plan-uuid",
            "trace_id": "trace-uuid",
            "rating": 4,
            "comment": "Good plan but could be more detailed"
        }
        ```
    """
    request_id = generate_request_id()

    try:
        # Record plan feedback
        success = feedback_collector.record_plan_feedback(
            plan_id=request.plan_id,
            trace_id=request.trace_id,
            rating=request.rating,
            comment=request.comment,
        )

        if success:
            return success_response(
                data={
                    "success": True,
                    "message": "Plan feedback recorded successfully",
                    "trace_id": request.trace_id,
                    "feedback_type": "rating",
                },
                request_id=request_id,
            ).model_dump()
        else:
            return JSONResponse(
                status_code=500,
                content=error_response(
                    code="FEEDBACK_RECORDING_FAILED",
                    message="Failed to record plan feedback",
                    request_id=request_id,
                    details={"plan_id": request.plan_id},
                ).model_dump(),
            )

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content=error_response(
                code="INTERNAL_ERROR",
                message=f"Failed to record plan feedback: {str(e)}",
                request_id=request_id,
            ).model_dump(),
        )


@router.post("/recommendation", response_model=dict)
async def record_recommendation_feedback(
    request: RecommendationFeedbackRequest,
    feedback_collector: FeedbackCollector = Depends(get_feedback_collector),
):
    """
    Record feedback on a recommendation

    **Requirements: 7.1, 7.2, 7.3**

    Args:
        request: Recommendation feedback request with recommendation_id, trace_id, helpful, and optional reason

    Returns:
        FeedbackResponse: Success/failure status and message

    Example:
        ```json
        {
            "recommendation_id": "rec-uuid",
            "trace_id": "trace-uuid",
            "helpful": true,
            "reason": "This recommendation helped me stay on track"
        }
        ```
    """
    request_id = generate_request_id()

    try:
        # Record recommendation feedback
        success = feedback_collector.record_recommendation_feedback(
            recommendation_id=request.recommendation_id,
            trace_id=request.trace_id,
            helpful=request.helpful,
            reason=request.reason,
        )

        if success:
            return success_response(
                data={
                    "success": True,
                    "message": "Recommendation feedback recorded successfully",
                    "trace_id": request.trace_id,
                    "feedback_type": "binary",
                },
                request_id=request_id,
            ).model_dump()
        else:
            return JSONResponse(
                status_code=500,
                content=error_response(
                    code="FEEDBACK_RECORDING_FAILED",
                    message="Failed to record recommendation feedback",
                    request_id=request_id,
                    details={"recommendation_id": request.recommendation_id},
                ).model_dump(),
            )

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content=error_response(
                code="INTERNAL_ERROR",
                message=f"Failed to record recommendation feedback: {str(e)}",
                request_id=request_id,
            ).model_dump(),
        )


@router.post("/coaching", response_model=dict)
async def record_coaching_feedback(
    request: CoachingFeedbackRequest,
    feedback_collector: FeedbackCollector = Depends(get_feedback_collector),
):
    """
    Record feedback on a coaching recommendation

    **Requirements: 7.1, 7.2, 7.3**

    Args:
        request: Coaching feedback request with coaching_id, trace_id, rating, and optional comment

    Returns:
        FeedbackResponse: Success/failure status and message

    Example:
        ```json
        {
            "coaching_id": "coaching-uuid",
            "trace_id": "trace-uuid",
            "rating": 5,
            "comment": "Excellent coaching advice"
        }
        ```
    """
    request_id = generate_request_id()

    try:
        # Record coaching feedback
        success = feedback_collector.record_coaching_feedback(
            coaching_id=request.coaching_id,
            trace_id=request.trace_id,
            rating=request.rating,
            comment=request.comment,
        )

        if success:
            return success_response(
                data={
                    "success": True,
                    "message": "Coaching feedback recorded successfully",
                    "trace_id": request.trace_id,
                    "feedback_type": "rating",
                },
                request_id=request_id,
            ).model_dump()
        else:
            return JSONResponse(
                status_code=500,
                content=error_response(
                    code="FEEDBACK_RECORDING_FAILED",
                    message="Failed to record coaching feedback",
                    request_id=request_id,
                    details={"coaching_id": request.coaching_id},
                ).model_dump(),
            )

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content=error_response(
                code="INTERNAL_ERROR",
                message=f"Failed to record coaching feedback: {str(e)}",
                request_id=request_id,
            ).model_dump(),
        )


@router.post("/recommendations/{recommendation_id}/effectiveness", response_model=dict)
async def track_recommendation_effectiveness(
    recommendation_id: str,
    request: RecommendationEffectivenessRequest,
):
    """
    Track the effectiveness of a recommendation

    **Requirements: 3.3**

    Args:
        recommendation_id: ID of the recommendation
        request: Effectiveness tracking request with rating, acted_upon, and optional outcome

    Returns:
        EffectivenessDataResponse: Success/failure status and effectiveness score

    Example:
        ```json
        {
            "rating": 4,
            "acted_upon": true,
            "outcome": "Successfully completed the task"
        }
        ```
    """
    request_id = generate_request_id()

    try:
        # Get database session
        async with db_manager.get_session() as db:
            tracker = FeedbackEffectivenessTracker(db)
            
            # Track effectiveness
            result = await tracker.track_recommendation_effectiveness(
                recommendation_id=UUID(recommendation_id),
                user_id=UUID("00000000-0000-0000-0000-000000000000"),  # TODO: Get from auth context
                rating=request.rating,
                acted_upon=request.acted_upon,
                outcome=request.outcome,
            )
            
            if result.get("success"):
                return success_response(
                    data=result,
                    request_id=request_id,
                ).model_dump()
            else:
                return JSONResponse(
                    status_code=400,
                    content=error_response(
                        code="EFFECTIVENESS_TRACKING_FAILED",
                        message=result.get("message", "Failed to track effectiveness"),
                        request_id=request_id,
                    ).model_dump(),
                )

    except ValueError as e:
        return JSONResponse(
            status_code=400,
            content=error_response(
                code="INVALID_REQUEST",
                message=f"Invalid recommendation ID: {str(e)}",
                request_id=request_id,
            ).model_dump(),
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content=error_response(
                code="INTERNAL_ERROR",
                message=f"Failed to track effectiveness: {str(e)}",
                request_id=request_id,
            ).model_dump(),
        )


@router.get("/recommendations/effectiveness-data", response_model=dict)
async def get_effectiveness_data(
    recommendation_type: Optional[str] = Query(None, description="Filter by recommendation type"),
    min_rating: int = Query(1, ge=1, le=5, description="Minimum rating to include"),
    max_rating: int = Query(5, ge=1, le=5, description="Maximum rating to include"),
    days_back: int = Query(30, ge=1, description="Number of days to look back"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of records"),
):
    """
    Get recommendation effectiveness data for model retraining

    **Requirements: 3.4**

    Args:
        recommendation_type: Optional filter by recommendation type
        min_rating: Minimum rating to include (1-5)
        max_rating: Maximum rating to include (1-5)
        days_back: Number of days to look back
        limit: Maximum number of records to return

    Returns:
        EffectivenessDataResponse: Training data and aggregate metrics

    Example:
        ```
        GET /api/v1/feedback/recommendations/effectiveness-data?recommendation_type=difficulty_adjustment&days_back=30&limit=100
        ```
    """
    request_id = generate_request_id()

    try:
        # Get database session
        async with db_manager.get_session() as db:
            tracker = FeedbackEffectivenessTracker(db)
            
            # Get effectiveness data
            result = await tracker.get_recommendation_effectiveness_data(
                recommendation_type=recommendation_type,
                min_rating=min_rating,
                max_rating=max_rating,
                days_back=days_back,
                limit=limit,
            )
            
            if result.get("success"):
                return success_response(
                    data=result,
                    request_id=request_id,
                ).model_dump()
            else:
                return JSONResponse(
                    status_code=400,
                    content=error_response(
                        code="DATA_RETRIEVAL_FAILED",
                        message=result.get("message", "Failed to retrieve data"),
                        request_id=request_id,
                    ).model_dump(),
                )

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content=error_response(
                code="INTERNAL_ERROR",
                message=f"Failed to retrieve effectiveness data: {str(e)}",
                request_id=request_id,
            ).model_dump(),
        )


@router.get("/goals/{goal_id}/completion-analysis", response_model=dict)
async def analyze_goal_completion(
    goal_id: str,
    completion_status: str = Query(..., description="Status of completion: completed, abandoned, in_progress"),
    time_to_complete_days: int = Query(..., ge=0, description="Actual time to complete in days"),
):
    """
    Analyze feedback when a goal is completed

    **Requirements: 3.5**

    Args:
        goal_id: ID of the goal
        completion_status: Status of completion (completed, abandoned, in_progress)
        time_to_complete_days: Actual time to complete in days

    Returns:
        GoalCompletionAnalysisResponse: Analysis results with success factors and improvement areas

    Example:
        ```
        GET /api/v1/feedback/goals/goal-uuid/completion-analysis?completion_status=completed&time_to_complete_days=45
        ```
    """
    request_id = generate_request_id()

    try:
        # Get database session
        async with db_manager.get_session() as db:
            tracker = FeedbackEffectivenessTracker(db)
            
            # Analyze goal completion
            result = await tracker.analyze_goal_completion_feedback(
                goal_id=UUID(goal_id),
                user_id=UUID("00000000-0000-0000-0000-000000000000"),  # TODO: Get from auth context
                completion_status=completion_status,
                time_to_complete_days=time_to_complete_days,
            )
            
            if result.get("success"):
                return success_response(
                    data=result,
                    request_id=request_id,
                ).model_dump()
            else:
                return JSONResponse(
                    status_code=400,
                    content=error_response(
                        code="ANALYSIS_FAILED",
                        message=result.get("message", "Failed to analyze goal completion"),
                        request_id=request_id,
                    ).model_dump(),
                )

    except ValueError as e:
        return JSONResponse(
            status_code=400,
            content=error_response(
                code="INVALID_REQUEST",
                message=f"Invalid goal ID: {str(e)}",
                request_id=request_id,
            ).model_dump(),
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content=error_response(
                code="INTERNAL_ERROR",
                message=f"Failed to analyze goal completion: {str(e)}",
                request_id=request_id,
            ).model_dump(),
        )


@router.get("/recommendations/low-performing", response_model=dict)
async def get_low_performing_recommendations(
    effectiveness_threshold: float = Query(0.3, ge=0.0, le=1.0, description="Effectiveness threshold"),
    limit: int = Query(50, ge=1, le=1000, description="Maximum number of records"),
):
    """
    Get low-performing recommendations for improvement

    **Requirements: 3.4**

    Args:
        effectiveness_threshold: Threshold below which recommendations are considered low-performing (0.0-1.0)
        limit: Maximum number of records to return

    Returns:
        LowPerformingRecommendationsResponse: List of low-performing recommendations

    Example:
        ```
        GET /api/v1/feedback/recommendations/low-performing?effectiveness_threshold=0.3&limit=50
        ```
    """
    request_id = generate_request_id()

    try:
        # Get database session
        async with db_manager.get_session() as db:
            tracker = FeedbackEffectivenessTracker(db)
            
            # Get low-performing recommendations
            result = await tracker.get_low_performing_recommendations(
                effectiveness_threshold=effectiveness_threshold,
                limit=limit,
            )
            
            if result.get("success"):
                return success_response(
                    data=result,
                    request_id=request_id,
                ).model_dump()
            else:
                return JSONResponse(
                    status_code=400,
                    content=error_response(
                        code="DATA_RETRIEVAL_FAILED",
                        message=result.get("message", "Failed to retrieve recommendations"),
                        request_id=request_id,
                    ).model_dump(),
                )

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content=error_response(
                code="INTERNAL_ERROR",
                message=f"Failed to retrieve low-performing recommendations: {str(e)}",
                request_id=request_id,
            ).model_dump(),
        )


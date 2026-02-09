"""Recommendations API endpoints"""

from typing import Optional
from uuid import UUID
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import JSONResponse

from app.utils.response import generate_request_id, success_response, error_response
from app.utils.database import db_manager
from app.utils.auth import get_current_user
from app.models.user import User
from app.services.recommendation_engine import RecommendationEngine
from app.services.feedback_effectiveness_tracker import FeedbackEffectivenessTracker
from app.core.gemini_client import GeminiClient
from app.utils.logger import Logger

logger = Logger(__name__)
router = APIRouter()


@router.get("", response_model=dict)
async def list_recommendations(
    goal_id: Optional[str] = Query(None, description="Filter by goal ID"),
    recommendation_type: Optional[str] = Query(None, description="Filter by recommendation type"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    db=Depends(db_manager.get_session),
    current_user: User = Depends(get_current_user),
):
    """
    List recommendations for the user

    **Requirements: 2.1, 2.2, 2.3, 2.4, 2.5**

    Args:
        goal_id: Optional goal ID to filter recommendations
        recommendation_type: Optional recommendation type to filter
        page: Page number (1-indexed)
        page_size: Items per page (1-100)
        current_user: Current authenticated user

    Returns:
        Paginated list of recommendations

    Example:
        ```
        GET /api/v1/recommendations?goal_id=goal-uuid&page=1&page_size=20
        ```
    """
    request_id = generate_request_id()

    try:
        # Initialize recommendation engine
        gemini_client = GeminiClient()
        rec_engine = RecommendationEngine(db, gemini_client)

        # Get recommendations (implementation depends on service)
        # For now, return empty list as placeholder
        recommendations = []

        logger.info(
            "Recommendations listed successfully",
            metadata={
                "user_id": str(current_user.id),
                "recommendation_count": len(recommendations),
            },
        )

        return success_response(
            data=recommendations,
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        logger.error(
            "Failed to list recommendations",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to list recommendations",
                request_id=request_id,
            ).model_dump(),
        )


@router.get("/{recommendation_id}", response_model=dict)
async def get_recommendation(
    recommendation_id: str,
    db=Depends(db_manager.get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Get a specific recommendation

    **Requirements: 2.1, 2.2, 2.3, 2.4, 2.5**

    Args:
        recommendation_id: ID of the recommendation
        current_user: Current authenticated user

    Returns:
        Recommendation details

    Example:
        ```
        GET /api/v1/recommendations/rec-uuid
        ```
    """
    request_id = generate_request_id()

    try:
        # Initialize recommendation engine
        gemini_client = GeminiClient()
        rec_engine = RecommendationEngine(db, gemini_client)

        # Get recommendation (implementation depends on service)
        # For now, return placeholder
        recommendation = {
            "id": recommendation_id,
            "type": "schedule_adjustment",
            "message": "Consider adjusting your schedule",
            "action": "adjust_schedule",
        }

        logger.info(
            "Recommendation retrieved successfully",
            metadata={
                "user_id": str(current_user.id),
                "recommendation_id": recommendation_id,
            },
        )

        return success_response(
            data=recommendation,
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        logger.error(
            "Failed to get recommendation",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get recommendation",
                request_id=request_id,
            ).model_dump(),
        )


@router.post("/{recommendation_id}/rate", response_model=dict)
async def rate_recommendation(
    recommendation_id: str,
    rating: int = Query(..., ge=1, le=5, description="Rating from 1 to 5"),
    db=Depends(db_manager.get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Rate a recommendation

    **Requirements: 2.5, 3.2**

    Args:
        recommendation_id: ID of the recommendation to rate
        rating: Rating from 1 to 5
        current_user: Current authenticated user

    Returns:
        Success status and updated recommendation

    Example:
        ```
        POST /api/v1/recommendations/rec-uuid/rate?rating=4
        ```
    """
    request_id = generate_request_id()

    try:
        # Initialize recommendation engine
        gemini_client = GeminiClient()
        rec_engine = RecommendationEngine(db, gemini_client)

        # Rate recommendation
        await rec_engine.rate_recommendation(
            recommendation_id=recommendation_id,
            rating=rating,
        )

        logger.info(
            "Recommendation rated successfully",
            metadata={
                "user_id": str(current_user.id),
                "recommendation_id": recommendation_id,
                "rating": rating,
            },
        )

        return success_response(
            data={
                "success": True,
                "message": "Recommendation rated successfully",
                "recommendation_id": recommendation_id,
                "rating": rating,
            },
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        logger.warning(
            "Invalid rating",
            metadata={
                "user_id": str(current_user.id),
                "error": str(e),
            },
        )
        raise HTTPException(
            status_code=400,
            detail=error_response(
                code="VALIDATION_ERROR",
                message=str(e),
                request_id=request_id,
            ).model_dump(),
        )
    except Exception as e:
        logger.error(
            "Failed to rate recommendation",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to rate recommendation",
                request_id=request_id,
            ).model_dump(),
        )


@router.post("/{recommendation_id}/effectiveness", response_model=dict)
async def track_effectiveness(
    recommendation_id: str,
    rating: int = Query(..., ge=1, le=5, description="Effectiveness rating"),
    acted_upon: bool = Query(..., description="Whether the recommendation was acted upon"),
    outcome: Optional[str] = Query(None, description="Outcome of acting on the recommendation"),
    db=Depends(db_manager.get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Track the effectiveness of a recommendation

    **Requirements: 3.3, 3.4**

    Args:
        recommendation_id: ID of the recommendation
        rating: Effectiveness rating from 1 to 5
        acted_upon: Whether the recommendation was acted upon
        outcome: Optional description of the outcome
        current_user: Current authenticated user

    Returns:
        Success status and effectiveness score

    Example:
        ```
        POST /api/v1/recommendations/rec-uuid/effectiveness?rating=4&acted_upon=true
        ```
    """
    request_id = generate_request_id()

    try:
        # Initialize effectiveness tracker
        tracker = FeedbackEffectivenessTracker(db)

        # Track effectiveness
        result = await tracker.track_recommendation_effectiveness(
            recommendation_id=UUID(recommendation_id),
            user_id=current_user.id,
            rating=rating,
            acted_upon=acted_upon,
            outcome=outcome,
        )

        logger.info(
            "Recommendation effectiveness tracked successfully",
            metadata={
                "user_id": str(current_user.id),
                "recommendation_id": recommendation_id,
                "rating": rating,
            },
        )

        return success_response(
            data=result,
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        logger.warning(
            "Invalid effectiveness tracking request",
            metadata={
                "user_id": str(current_user.id),
                "error": str(e),
            },
        )
        raise HTTPException(
            status_code=400,
            detail=error_response(
                code="VALIDATION_ERROR",
                message=str(e),
                request_id=request_id,
            ).model_dump(),
        )
    except Exception as e:
        logger.error(
            "Failed to track effectiveness",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to track effectiveness",
                request_id=request_id,
            ).model_dump(),
        )


@router.get("/effectiveness-data", response_model=dict)
async def get_effectiveness_data(
    recommendation_type: Optional[str] = Query(None, description="Filter by recommendation type"),
    min_rating: int = Query(1, ge=1, le=5, description="Minimum rating"),
    max_rating: int = Query(5, ge=1, le=5, description="Maximum rating"),
    days_back: int = Query(30, ge=1, description="Number of days to look back"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of records"),
    db=Depends(db_manager.get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Get recommendation effectiveness data for model retraining

    **Requirements: 3.4, 10.1, 10.2**

    Args:
        recommendation_type: Optional filter by recommendation type
        min_rating: Minimum rating to include (1-5)
        max_rating: Maximum rating to include (1-5)
        days_back: Number of days to look back
        limit: Maximum number of records to return
        current_user: Current authenticated user

    Returns:
        Training data and aggregate metrics

    Example:
        ```
        GET /api/v1/recommendations/effectiveness-data?recommendation_type=difficulty_adjustment&days_back=30
        ```
    """
    request_id = generate_request_id()

    try:
        # Initialize effectiveness tracker
        tracker = FeedbackEffectivenessTracker(db)

        # Get effectiveness data
        result = await tracker.get_recommendation_effectiveness_data(
            recommendation_type=recommendation_type,
            min_rating=min_rating,
            max_rating=max_rating,
            days_back=days_back,
            limit=limit,
        )

        logger.info(
            "Effectiveness data retrieved successfully",
            metadata={
                "user_id": str(current_user.id),
                "recommendation_type": recommendation_type,
            },
        )

        return success_response(
            data=result,
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        logger.error(
            "Failed to get effectiveness data",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get effectiveness data",
                request_id=request_id,
            ).model_dump(),
        )


@router.get("/low-performing", response_model=dict)
async def get_low_performing(
    effectiveness_threshold: float = Query(0.3, ge=0.0, le=1.0, description="Effectiveness threshold"),
    limit: int = Query(50, ge=1, le=1000, description="Maximum number of records"),
    db=Depends(db_manager.get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Get low-performing recommendations for improvement

    **Requirements: 3.4, 10.3**

    Args:
        effectiveness_threshold: Threshold below which recommendations are considered low-performing
        limit: Maximum number of records to return
        current_user: Current authenticated user

    Returns:
        List of low-performing recommendations

    Example:
        ```
        GET /api/v1/recommendations/low-performing?effectiveness_threshold=0.3&limit=50
        ```
    """
    request_id = generate_request_id()

    try:
        # Initialize effectiveness tracker
        tracker = FeedbackEffectivenessTracker(db)

        # Get low-performing recommendations
        result = await tracker.get_low_performing_recommendations(
            effectiveness_threshold=effectiveness_threshold,
            limit=limit,
        )

        logger.info(
            "Low-performing recommendations retrieved successfully",
            metadata={
                "user_id": str(current_user.id),
                "threshold": effectiveness_threshold,
            },
        )

        return success_response(
            data=result,
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        logger.error(
            "Failed to get low-performing recommendations",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get low-performing recommendations",
                request_id=request_id,
            ).model_dump(),
        )

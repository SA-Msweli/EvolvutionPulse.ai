"""Coaching API endpoints"""

from typing import Optional
from uuid import UUID
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import JSONResponse

from app.utils.response import generate_request_id, success_response, error_response
from app.utils.database import db_manager
from app.utils.auth import get_current_user
from app.models.user import User
from app.services.coaching_agent import CoachingAgent
from app.services.recommendation_engine import RecommendationEngine
from app.services.goal_refiner import GoalRefiner
from app.services.performance_analytics import PerformanceAnalytics
from app.core.gemini_client import GeminiClient
from app.utils.logger import Logger

logger = Logger(__name__)
router = APIRouter()


@router.get("/recommendations", response_model=dict)
async def get_recommendations(
    goal_id: Optional[str] = Query(None, description="Filter by goal ID"),
    limit: int = Query(5, ge=1, le=20, description="Maximum number of recommendations"),
    db=Depends(db_manager.get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Get personalized recommendations for the user

    **Requirements: 2.1, 2.2, 2.3, 2.4, 2.5**

    Args:
        goal_id: Optional goal ID to filter recommendations
        limit: Maximum number of recommendations to return (1-20)
        current_user: Current authenticated user

    Returns:
        List of personalized recommendations with type, message, and action

    Example:
        ```
        GET /api/v1/coaching/recommendations?goal_id=goal-uuid&limit=5
        ```
    """
    request_id = generate_request_id()

    try:
        # Initialize recommendation engine
        gemini_client = GeminiClient()
        rec_engine = RecommendationEngine(db, gemini_client)

        # Generate recommendations
        recommendations = await rec_engine.generate_recommendations(
            user_id=str(current_user.id),
            limit=limit,
        )

        # Format response
        rec_data = []
        for rec in recommendations:
            rec_data.append({
                "id": str(rec.id),
                "type": rec.type,
                "message": rec.message,
                "action": rec.action,
                "rating": rec.rating,
                "effectiveness_score": rec.effectiveness_score,
                "created_at": rec.created_at.isoformat() if rec.created_at else None,
            })

        logger.info(
            "Recommendations retrieved successfully",
            metadata={
                "user_id": str(current_user.id),
                "recommendation_count": len(rec_data),
            },
        )

        return success_response(
            data=rec_data,
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        logger.error(
            "Failed to get recommendations",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get recommendations",
                request_id=request_id,
            ).model_dump(),
        )


@router.post("/recommendations/{recommendation_id}/rate", response_model=dict)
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
        POST /api/v1/coaching/recommendations/rec-uuid/rate?rating=4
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


@router.get("/analysis", response_model=dict)
async def get_performance_analysis(
    goal_id: Optional[str] = Query(None, description="Filter by goal ID"),
    db=Depends(db_manager.get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Get AI-powered performance analysis

    **Requirements: 6.1, 6.2, 6.3, 6.4, 6.5**

    Args:
        goal_id: Optional goal ID to filter analysis
        current_user: Current authenticated user

    Returns:
        Performance analysis with overall score, patterns, and recommendations

    Example:
        ```
        GET /api/v1/coaching/analysis?goal_id=goal-uuid
        ```
    """
    request_id = generate_request_id()

    try:
        # Initialize performance analytics
        gemini_client = GeminiClient()
        analytics = PerformanceAnalytics(db, gemini_client)

        # Analyze performance
        analysis = await analytics.analyze_performance(
            user_id=str(current_user.id),
            goal_id=goal_id,
        )

        logger.info(
            "Performance analysis retrieved successfully",
            metadata={
                "user_id": str(current_user.id),
                "goal_id": goal_id,
            },
        )

        return success_response(
            data={
                "overall_score": analysis.get("overall_score"),
                "productivity_pattern": analysis.get("productivity_pattern"),
                "success_pattern": analysis.get("success_pattern"),
                "failure_pattern": analysis.get("failure_pattern"),
                "recommendations": analysis.get("recommendations", []),
                "strengths": analysis.get("strengths", []),
                "weaknesses": analysis.get("weaknesses", []),
            },
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        logger.error(
            "Failed to get performance analysis",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get performance analysis",
                request_id=request_id,
            ).model_dump(),
        )


@router.post("/coaching", response_model=dict)
async def provide_coaching(
    goal_id: Optional[str] = Query(None, description="Goal ID for context"),
    context: str = Query(..., description="Context for coaching request"),
    db=Depends(db_manager.get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Get contextual coaching from the AI coach

    **Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 8.1, 8.2, 8.3, 8.4, 8.5**

    Args:
        goal_id: Optional goal ID for context
        context: Context for the coaching request (e.g., "procrastinating", "overwhelmed")
        current_user: Current authenticated user

    Returns:
        Coaching message with advice and motivation

    Example:
        ```
        POST /api/v1/coaching/coaching?context=procrastinating&goal_id=goal-uuid
        ```
    """
    request_id = generate_request_id()

    try:
        # Initialize coaching agent
        gemini_client = GeminiClient()
        coach = CoachingAgent(gemini_client, db)

        # Provide coaching
        coaching_msg = await coach.provideCoaching(
            user_id=str(current_user.id),
            context=context,
            goal_id=goal_id,
        )

        logger.info(
            "Coaching provided successfully",
            metadata={
                "user_id": str(current_user.id),
                "context": context,
                "goal_id": goal_id,
            },
        )

        return success_response(
            data={
                "id": str(coaching_msg.get("id")),
                "type": coaching_msg.get("type"),
                "message": coaching_msg.get("message"),
                "tone": coaching_msg.get("tone"),
                "difficulty_adjustment": coaching_msg.get("difficulty_adjustment"),
                "confidence_score": coaching_msg.get("confidence_score"),
            },
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        logger.warning(
            "Invalid coaching request",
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
            "Failed to provide coaching",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to provide coaching",
                request_id=request_id,
            ).model_dump(),
        )


@router.post("/motivation", response_model=dict)
async def get_motivation(
    situation: Optional[str] = Query(None, description="Current situation for motivation"),
    db=Depends(db_manager.get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Get motivational support from the AI coach

    **Requirements: 4.1, 4.2, 4.3, 4.4, 4.5**

    Args:
        situation: Optional description of current situation
        current_user: Current authenticated user

    Returns:
        Motivational message with encouragement

    Example:
        ```
        POST /api/v1/coaching/motivation?situation=struggling
        ```
    """
    request_id = generate_request_id()

    try:
        # Initialize coaching agent
        gemini_client = GeminiClient()
        coach = CoachingAgent(gemini_client, db)

        # Provide motivation
        motivation_msg = await coach.provideMotivation(
            user_id=str(current_user.id),
            situation=situation,
        )

        logger.info(
            "Motivation provided successfully",
            metadata={
                "user_id": str(current_user.id),
                "situation": situation,
            },
        )

        return success_response(
            data={
                "id": str(motivation_msg.get("id")),
                "type": motivation_msg.get("type"),
                "message": motivation_msg.get("message"),
                "tone": motivation_msg.get("tone"),
            },
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        logger.error(
            "Failed to provide motivation",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to provide motivation",
                request_id=request_id,
            ).model_dump(),
        )

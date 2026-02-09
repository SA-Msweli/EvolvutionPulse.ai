"""Analytics API routes"""

from uuid import UUID
from datetime import datetime, timedelta, UTC
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.services.analytics_engine import AnalyticsEngine
from app.services.insight_generator import InsightGenerator
from app.services.performance_analytics import PerformanceAnalytics
from app.core.gemini_client import GeminiClient
from app.utils.response import (
    generate_request_id,
    success_response,
    error_response,
)
from app.utils.logger import Logger

logger = Logger(__name__)

router = APIRouter(tags=["analytics"])


@router.get(
    "/time-based",
    status_code=200,
    summary="Get time-based analytics",
    description="Get analytics for tasks completed per day, week, or month",
    response_model=dict,
)
async def get_time_based_analytics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    period: str = Query("month", description="Period: day, week, or month"),
    start_date: Optional[datetime] = Query(None, description="Start date for filtering"),
    end_date: Optional[datetime] = Query(None, description="End date for filtering"),
):
    """
    Get time-based analytics.

    Requirements: 4.1, 4.2, 4.3, 4.4, 4.5

    - Show tasks completed per day/week/month
    - Show average task completion time
    - Show trends over time
    """
    request_id = generate_request_id()

    try:
        # Create analytics engine
        engine = AnalyticsEngine(db)

        # Get time-based analytics
        analytics = await engine.get_time_based_analytics(
            user_id=current_user.id,
            period=period,
            start_date=start_date,
            end_date=end_date,
        )

        # Log analytics retrieval
        logger.info(
            "Time-based analytics retrieved",
            metadata={
                "period": period,
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return success_response(
            data=analytics,
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Time-based analytics retrieval failed",
            metadata={
                "period": period,
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=400,
            detail=error_response(
                code="VALIDATION_ERROR",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to get time-based analytics",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get time-based analytics",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/category",
    status_code=200,
    summary="Get category analytics",
    description="Get analytics by goal category",
    response_model=dict,
)
async def get_category_analytics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    start_date: Optional[datetime] = Query(None, description="Start date for filtering"),
    end_date: Optional[datetime] = Query(None, description="End date for filtering"),
):
    """
    Get category analytics.

    Requirements: 5.1, 5.2, 5.3, 5.4, 5.5

    - Show progress by category
    - Show success rate by category
    - Show time spent per category
    - Show task count per category
    """
    request_id = generate_request_id()

    try:
        # Create analytics engine
        engine = AnalyticsEngine(db)

        # Get category analytics
        analytics = await engine.get_category_analytics(
            user_id=current_user.id,
            start_date=start_date,
            end_date=end_date,
        )

        # Log analytics retrieval
        logger.info(
            "Category analytics retrieved",
            metadata={
                "categories_count": len(analytics),
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return success_response(
            data={"categories": analytics},
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to get category analytics",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get category analytics",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/comparative",
    status_code=200,
    summary="Get comparative analytics",
    description="Compare progress across time periods",
    response_model=dict,
)
async def get_comparative_analytics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    period1_start: Optional[datetime] = Query(None, description="First period start date"),
    period1_end: Optional[datetime] = Query(None, description="First period end date"),
    period2_start: Optional[datetime] = Query(None, description="Second period start date"),
    period2_end: Optional[datetime] = Query(None, description="Second period end date"),
):
    """
    Get comparative analytics.

    Requirements: 9.1, 9.2, 9.3, 9.4, 9.5

    - Show progress vs previous period
    - Show success rate vs previous period
    - Show productivity vs previous period
    - Highlight improvements
    - Highlight areas needing attention
    """
    request_id = generate_request_id()

    try:
        # Create analytics engine
        engine = AnalyticsEngine(db)

        # Get comparative analytics
        analytics = await engine.get_comparative_analytics(
            user_id=current_user.id,
            period1_start=period1_start,
            period1_end=period1_end,
            period2_start=period2_start,
            period2_end=period2_end,
        )

        # Log analytics retrieval
        logger.info(
            "Comparative analytics retrieved",
            metadata={
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return success_response(
            data=analytics,
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Comparative analytics retrieval failed",
            metadata={
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=400,
            detail=error_response(
                code="VALIDATION_ERROR",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to get comparative analytics",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get comparative analytics",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/insights",
    status_code=200,
    summary="Get AI insights",
    description="Get AI-powered insights and recommendations",
    response_model=dict,
)
async def get_insights(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    limit: int = Query(5, ge=1, le=20, description="Number of insights to return"),
):
    """
    Get AI insights.

    Requirements: 6.1, 6.2, 6.3, 6.4, 6.5

    - Provide recommendations based on patterns
    - Suggest adjusting plan difficulty
    - Suggest more ambitious goals
    - Suggest goal refinement
    - Track insights with Opik
    """
    request_id = generate_request_id()

    try:
        # Create insight generator
        generator = InsightGenerator(db)

        # Generate insights
        insights = await generator.generate_insights(
            user_id=current_user.id,
            limit=limit,
        )

        # Log insights generation
        logger.info(
            "Insights generated",
            metadata={
                "insights_count": len(insights),
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return success_response(
            data={"insights": insights},
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to generate insights",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to generate insights",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/performance",
    status_code=200,
    summary="Get performance analysis",
    description="Get AI-powered performance analysis with patterns and insights",
    response_model=dict,
)
async def get_performance_analysis(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    goal_id: Optional[str] = Query(None, description="Optional goal ID to analyze"),
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
):
    """
    Get performance analysis.

    Requirements: 6.1, 6.2, 6.3, 6.4, 6.5

    - Provide AI-generated insights
    - Identify productivity patterns
    - Identify success patterns
    - Identify failure patterns
    - Track analytics with Opik
    """
    request_id = generate_request_id()

    try:
        # Create performance analytics service
        gemini_client = GeminiClient()
        analytics = PerformanceAnalytics(db, gemini_client)

        # Generate performance analysis
        analysis = await analytics.analyze_performance(
            user_id=str(current_user.id),
            goal_id=goal_id,
            days=days,
        )

        # Log analysis generation
        logger.info(
            "Performance analysis generated",
            metadata={
                "goal_id": goal_id,
                "days": days,
                "user_id": str(current_user.id),
                "overall_score": analysis.get("overall_score"),
            },
        )

        # Return response
        return success_response(
            data=analysis,
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Performance analysis failed",
            metadata={
                "goal_id": goal_id,
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=400,
            detail=error_response(
                code="VALIDATION_ERROR",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to generate performance analysis",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to generate performance analysis",
                request_id=request_id,
            ).model_dump(),
        )

"""Goal refinement and analysis API endpoints"""

from typing import Optional
from uuid import UUID
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import JSONResponse

from app.utils.response import generate_request_id, success_response, error_response
from app.utils.database import db_manager
from app.utils.auth import get_current_user
from app.models.user import User
from app.models.goal import Goal
from app.services.goal_refiner import GoalRefiner
from app.services.performance_analytics import PerformanceAnalytics
from app.core.gemini_client import GeminiClient
from app.utils.logger import Logger

logger = Logger(__name__)
router = APIRouter()


@router.post("/refinements", response_model=dict)
async def suggest_refinements(
    goal_id: str = Query(..., description="Goal ID to refine"),
    db=Depends(db_manager.get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Get goal refinement suggestions

    **Requirements: 5.1, 5.2, 5.3, 5.4, 5.5**

    Args:
        goal_id: ID of the goal to refine
        current_user: Current authenticated user

    Returns:
        List of refinement suggestions

    Example:
        ```
        POST /api/v1/analysis/refinements?goal_id=goal-uuid
        ```
    """
    request_id = generate_request_id()

    try:
        # Get goal from database
        goal = await db.query(Goal).filter(
            Goal.id == UUID(goal_id),
            Goal.user_id == current_user.id,
        ).first()

        if not goal:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Goal not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Initialize goal refiner
        gemini_client = GeminiClient()
        refiner = GoalRefiner(gemini_client, db)

        # Get refinement suggestions
        refinements = await refiner.suggestRefinements(goal)

        logger.info(
            "Goal refinements suggested successfully",
            metadata={
                "user_id": str(current_user.id),
                "goal_id": goal_id,
                "refinement_count": len(refinements),
            },
        )

        return success_response(
            data={
                "goal_id": goal_id,
                "refinements": refinements,
            },
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        logger.warning(
            "Invalid goal ID",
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
            "Failed to suggest refinements",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to suggest refinements",
                request_id=request_id,
            ).model_dump(),
        )


@router.post("/alignment-check", response_model=dict)
async def check_goal_alignment(
    goal_ids: list[str] = Query(..., description="List of goal IDs to check alignment"),
    db=Depends(db_manager.get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Check alignment between multiple goals

    **Requirements: 9.1, 9.2, 9.3, 9.4, 9.5**

    Args:
        goal_ids: List of goal IDs to check for alignment
        current_user: Current authenticated user

    Returns:
        Alignment analysis with conflicts and synergies

    Example:
        ```
        POST /api/v1/analysis/alignment-check?goal_ids=goal1-uuid&goal_ids=goal2-uuid
        ```
    """
    request_id = generate_request_id()

    try:
        # Get goals from database
        goals = []
        for goal_id in goal_ids:
            try:
                goal = db.query(Goal).filter(
                    Goal.id == UUID(goal_id),
                    Goal.user_id == current_user.id,
                ).first()
                if goal:
                    goals.append(goal)
            except Exception:
                continue

        if not goals:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="No goals found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Initialize goal refiner
        gemini_client = GeminiClient()
        refiner = GoalRefiner(gemini_client, db)

        # Check alignment
        alignment_issues = await refiner.checkAlignment(goals)

        logger.info(
            "Goal alignment checked successfully",
            metadata={
                "user_id": str(current_user.id),
                "goal_count": len(goals),
                "issue_count": len(alignment_issues),
            },
        )

        return success_response(
            data={
                "goal_ids": goal_ids,
                "alignment_issues": alignment_issues,
                "synergies": [],  # Placeholder for synergies
            },
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        logger.warning(
            "Invalid goal IDs",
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
            "Failed to check alignment",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to check alignment",
                request_id=request_id,
            ).model_dump(),
        )


@router.post("/breakdown", response_model=dict)
async def suggest_breakdown(
    goal_id: str = Query(..., description="Goal ID to break down"),
    db=Depends(db_manager.get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Get goal breakdown suggestions

    **Requirements: 5.2, 5.3**

    Args:
        goal_id: ID of the goal to break down
        current_user: Current authenticated user

    Returns:
        Suggested sub-goals for breaking down the main goal

    Example:
        ```
        POST /api/v1/analysis/breakdown?goal_id=goal-uuid
        ```
    """
    request_id = generate_request_id()

    try:
        # Get goal from database
        goal = db.query(Goal).filter(
            Goal.id == UUID(goal_id),
            Goal.user_id == current_user.id,
        ).first()

        if not goal:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Goal not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Initialize goal refiner
        gemini_client = GeminiClient()
        refiner = GoalRefiner(gemini_client, db)

        # Get breakdown suggestions
        breakdown = await refiner.suggestBreakdown(goal)

        logger.info(
            "Goal breakdown suggested successfully",
            metadata={
                "user_id": str(current_user.id),
                "goal_id": goal_id,
                "sub_goal_count": len(breakdown),
            },
        )

        return success_response(
            data={
                "goal_id": goal_id,
                "sub_goals": breakdown,
            },
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        logger.warning(
            "Invalid goal ID",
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
            "Failed to suggest breakdown",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to suggest breakdown",
                request_id=request_id,
            ).model_dump(),
        )


@router.get("/performance-insights", response_model=dict)
async def get_performance_insights(
    goal_id: Optional[str] = Query(None, description="Filter by goal ID"),
    time_period: str = Query("30d", description="Time period: 7d, 30d, 90d, all"),
    db=Depends(db_manager.get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Get AI-powered performance insights

    **Requirements: 6.1, 6.2, 6.3, 6.4, 6.5**

    Args:
        goal_id: Optional goal ID to filter insights
        time_period: Time period for analysis (7d, 30d, 90d, all)
        current_user: Current authenticated user

    Returns:
        Performance insights with patterns and recommendations

    Example:
        ```
        GET /api/v1/analysis/performance-insights?goal_id=goal-uuid&time_period=30d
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
            "Performance insights retrieved successfully",
            metadata={
                "user_id": str(current_user.id),
                "goal_id": goal_id,
                "time_period": time_period,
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
                "time_period": time_period,
            },
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        logger.error(
            "Failed to get performance insights",
            error=e,
            metadata={"user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get performance insights",
                request_id=request_id,
            ).model_dump(),
        )

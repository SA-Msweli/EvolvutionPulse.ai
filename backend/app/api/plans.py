"""Plans API routes"""

from uuid import UUID
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.gemini_client import GeminiClient
from app.models.user import User
from app.schemas.plan import (
    PlanCreate,
    PlanUpdate,
    PlanResponse,
    PlanListResponse,
    PlanVersionResponse,
    GeneratePlanRequest,
    RegeneratePlanRequest,
)
from app.services.plan_service import PlanService
from app.services.export_service import ExportService
from app.services.feedback_collector import FeedbackCollector
from app.utils.response import (
    generate_request_id,
    success_response,
    error_response,
    list_response,
)
from app.utils.logger import Logger

logger = Logger(__name__)

router = APIRouter(tags=["plans"])


@router.post(
    "",
    status_code=201,
    summary="Generate a plan from a goal",
    description="Generate an AI-powered plan from a goal with Opik tracking",
    response_model=dict,
)
async def generate_plan(
    goal_id: UUID,
    request_data: GeneratePlanRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Generate a plan from a goal.

    Requirements: 1.1, 1.2, 1.3, 1.4, 1.5

    - Call AI model with goal details
    - Structure plan with tasks and milestones
    - Store plan with unique ID and timestamp
    - Include estimated duration
    - Include difficulty level assessment
    - Track with Opik
    """
    request_id = generate_request_id()

    try:
        # Verify goal_id matches request
        if request_data.goal_id != goal_id:
            raise HTTPException(
                status_code=400,
                detail=error_response(
                    code="VALIDATION_ERROR",
                    message="Goal ID in path does not match request body",
                    request_id=request_id,
                ).model_dump(),
            )

        # Get goal details from database
        from app.repositories.goal_repository import GoalRepository
        goal_repo = GoalRepository(db)
        goal = await goal_repo.get_goal_by_id(goal_id)

        if not goal:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Goal not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Verify goal belongs to user
        if goal.user_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail=error_response(
                    code="FORBIDDEN",
                    message="Goal does not belong to current user",
                    request_id=request_id,
                ).model_dump(),
            )

        # Create plan service
        gemini_client = GeminiClient(api_key="")  # API key from config
        plan_service = PlanService(gemini_client, db)

        # Generate plan with Opik tracking
        plan = await plan_service.generate_plan(
            goal_id=str(goal_id),
            user_id=str(current_user.id),
            goal_title=goal.title,
            goal_description=goal.description or "",
            duration_days=request_data.duration_days or 90,
            difficulty=request_data.difficulty or "medium",
        )

        # Log successful generation
        logger.info(
            "Plan generated successfully",
            metadata={
                "plan_id": plan.get("id"),
                "goal_id": str(goal_id),
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return success_response(
            data=plan,
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Plan generation validation failed",
            metadata={
                "goal_id": str(goal_id),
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
            "Plan generation failed",
            error=e,
            metadata={
                "goal_id": str(goal_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to generate plan",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/{plan_id}",
    status_code=200,
    summary="Get plan details",
    description="Get detailed information about a specific plan",
    response_model=dict,
)
async def get_plan(
    plan_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get plan details.

    Requirements: 1.1

    - Return plan details
    - Verify plan belongs to user
    """
    request_id = generate_request_id()

    try:
        # Create plan service
        gemini_client = GeminiClient(api_key="")
        plan_service = PlanService(gemini_client, db)

        # Get plan
        plan = await plan_service.get_plan(
            user_id=current_user.id,
            plan_id=plan_id,
        )

        if not plan:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Plan not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Convert to response
        plan_response = PlanResponse.model_validate(plan)

        # Return response
        return success_response(
            data=plan_response.model_dump(),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Authorization error
        error_msg = str(e)
        logger.warning(
            "Plan access denied",
            metadata={
                "plan_id": str(plan_id),
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=403,
            detail=error_response(
                code="FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to get plan",
            error=e,
            metadata={
                "plan_id": str(plan_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get plan",
                request_id=request_id,
            ).model_dump(),
        )


@router.put(
    "/{plan_id}",
    status_code=200,
    summary="Update a plan",
    description="Update an existing plan with customizations",
    response_model=dict,
)
async def update_plan(
    plan_id: UUID,
    plan_data: PlanUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Update a plan.

    Requirements: 2.1, 2.2, 2.3, 2.4, 2.5

    - Allow adjusting task duration
    - Allow reordering tasks
    - Allow adding or removing tasks
    - Allow adjusting difficulty level
    - Save customizations
    """
    request_id = generate_request_id()

    try:
        # Create plan service
        gemini_client = GeminiClient(api_key="")
        plan_service = PlanService(gemini_client, db)

        # Update plan
        plan = await plan_service.update_plan(
            user_id=current_user.id,
            plan_id=plan_id,
            updates=plan_data.model_dump(exclude_unset=True),
        )

        if not plan:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Plan not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Log successful update
        logger.info(
            "Plan updated successfully",
            metadata={
                "plan_id": str(plan.id),
                "user_id": str(current_user.id),
            },
        )

        # Convert to response
        plan_response = PlanResponse.model_validate(plan)

        # Return response
        return success_response(
            data=plan_response.model_dump(),
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation or authorization error
        error_msg = str(e)
        logger.warning(
            "Plan update failed",
            metadata={
                "plan_id": str(plan_id),
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=400 if "validation" in error_msg.lower() else 403,
            detail=error_response(
                code="VALIDATION_ERROR" if "validation" in error_msg.lower() else "FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to update plan",
            error=e,
            metadata={
                "plan_id": str(plan_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to update plan",
                request_id=request_id,
            ).model_dump(),
        )


@router.post(
    "/{plan_id}/regenerate",
    status_code=201,
    summary="Regenerate a plan",
    description="Generate a new plan for the same goal",
    response_model=dict,
)
async def regenerate_plan(
    plan_id: UUID,
    request_data: RegeneratePlanRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Regenerate a plan.

    Requirements: 4.1, 4.2, 4.3, 4.4, 4.5

    - Generate new plan for same goal
    - Preserve original plan
    - Allow switching between plans
    - Mark as active
    - Track all versions
    """
    request_id = generate_request_id()

    try:
        # Get existing plan to verify ownership
        from app.repositories.plan_repository import PlanRepository
        plan_repo = PlanRepository(db)
        existing_plan = await plan_repo.get_plan_by_id(plan_id)

        if not existing_plan:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Plan not found",
                    request_id=request_id,
                ).model_dump(),
            )

        if existing_plan.user_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail=error_response(
                    code="FORBIDDEN",
                    message="Plan does not belong to current user",
                    request_id=request_id,
                ).model_dump(),
            )

        # Get goal details
        from app.repositories.goal_repository import GoalRepository
        goal_repo = GoalRepository(db)
        goal = await goal_repo.get_goal_by_id(existing_plan.goal_id)

        if not goal:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Goal not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Create plan service
        gemini_client = GeminiClient(api_key="")
        plan_service = PlanService(gemini_client, db)

        # Regenerate plan
        new_plan = await plan_service.regenerate_plan(
            user_id=current_user.id,
            goal_id=existing_plan.goal_id,
            goal_title=goal.title,
            goal_description=goal.description or "",
            duration_days=existing_plan.estimated_duration_days or 90,
            difficulty=existing_plan.difficulty_level or "medium",
            preserve_customizations=request_data.preserve_customizations,
        )

        # Log successful regeneration
        logger.info(
            "Plan regenerated successfully",
            metadata={
                "original_plan_id": str(plan_id),
                "new_plan_id": new_plan.get("id"),
                "goal_id": str(existing_plan.goal_id),
                "user_id": str(current_user.id),
            },
        )

        # Return response
        return success_response(
            data=new_plan,
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Plan regeneration validation failed",
            metadata={
                "plan_id": str(plan_id),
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
            "Failed to regenerate plan",
            error=e,
            metadata={
                "plan_id": str(plan_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to regenerate plan",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/{plan_id}/versions",
    status_code=200,
    summary="Get plan versions",
    description="Get all versions of a plan with version history",
    response_model=dict,
)
async def get_plan_versions(
    plan_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
):
    """
    Get plan versions.

    Requirements: 7.1, 7.2, 7.3, 7.4, 7.5

    - Show all versions
    - Preserve previous versions
    - Support pagination
    - Highlight differences
    - Allow reverting to previous version
    """
    request_id = generate_request_id()

    try:
        # Create plan service
        gemini_client = GeminiClient(api_key="")
        plan_service = PlanService(gemini_client, db)

        # Calculate skip
        skip = (page - 1) * page_size

        # Get plan versions
        versions = await plan_service.get_plan_versions(
            user_id=current_user.id,
            plan_id=plan_id,
            skip=skip,
            limit=page_size,
        )

        if not versions:
            # Check if plan exists
            plan = await plan_service.get_plan(current_user.id, plan_id)
            if not plan:
                raise HTTPException(
                    status_code=404,
                    detail=error_response(
                        code="RESOURCE_NOT_FOUND",
                        message="Plan not found",
                        request_id=request_id,
                    ).model_dump(),
                )

        # Convert to response
        versions_data = [
            PlanVersionResponse.model_validate(v).model_dump() for v in versions
        ]

        # Get total count
        from app.repositories.plan_repository import PlanRepository
        plan_repo = PlanRepository(db)
        total = await plan_repo.count_plan_versions(plan_id)

        # Return response
        return list_response(
            data=versions_data,
            request_id=request_id,
            page=page,
            page_size=page_size,
            total=total,
        ).model_dump()

    except ValueError as e:
        # Authorization error
        error_msg = str(e)
        logger.warning(
            "Plan versions access denied",
            metadata={
                "plan_id": str(plan_id),
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=403,
            detail=error_response(
                code="FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to get plan versions",
            error=e,
            metadata={
                "plan_id": str(plan_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get plan versions",
                request_id=request_id,
            ).model_dump(),
        )


@router.post(
    "/{plan_id}/export",
    status_code=200,
    summary="Export a plan",
    description="Export plan in PDF, JSON, or CSV format",
)
async def export_plan(
    plan_id: UUID,
    format: str = Query("json", description="Export format: pdf, json, csv"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Export a plan.

    Requirements: 10.1, 10.2, 10.3, 10.4, 10.5

    - Support PDF format
    - Support JSON format
    - Support CSV format
    - Include all details and metadata
    - Preserve formatting and structure
    """
    request_id = generate_request_id()

    try:
        # Create plan service
        gemini_client = GeminiClient(api_key="")
        plan_service = PlanService(gemini_client, db)

        # Get plan
        plan = await plan_service.get_plan(
            user_id=current_user.id,
            plan_id=plan_id,
        )

        if not plan:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Plan not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Convert plan to dict for export
        plan_dict = {
            "id": str(plan.id),
            "goal_id": str(plan.goal_id),
            "user_id": str(plan.user_id),
            "title": plan.title,
            "description": plan.description,
            "tasks": plan.tasks,
            "milestones": plan.milestones,
            "estimated_duration_days": plan.estimated_duration_days,
            "difficulty_level": plan.difficulty_level,
            "status": plan.status,
            "version": plan.version,
            "created_at": plan.created_at.isoformat() if plan.created_at else None,
            "updated_at": plan.updated_at.isoformat() if plan.updated_at else None,
        }

        # Export plan
        export_service = ExportService()
        exported_data = export_service.export_plan(plan_dict, format)

        # Get filename
        filename = export_service.get_export_filename(plan_dict, format)

        # Log successful export
        logger.info(
            "Plan exported successfully",
            metadata={
                "plan_id": str(plan_id),
                "format": format,
                "user_id": str(current_user.id),
            },
        )

        # Return response based on format
        if format.lower() == "pdf":
            return FileResponse(
                path=None,
                media_type="application/pdf",
                filename=filename,
                content=exported_data,
            )
        elif format.lower() == "json":
            return StreamingResponse(
                iter([exported_data]),
                media_type="application/json",
                headers={"Content-Disposition": f"attachment; filename={filename}"},
            )
        elif format.lower() == "csv":
            return StreamingResponse(
                iter([exported_data]),
                media_type="text/csv",
                headers={"Content-Disposition": f"attachment; filename={filename}"},
            )
        else:
            raise ValueError(f"Unsupported export format: {format}")

    except ValueError as e:
        # Validation or authorization error
        error_msg = str(e)
        logger.warning(
            "Plan export failed",
            metadata={
                "plan_id": str(plan_id),
                "format": format,
                "user_id": str(current_user.id),
                "error": error_msg,
            },
        )
        raise HTTPException(
            status_code=400 if "unsupported" in error_msg.lower() else 403,
            detail=error_response(
                code="VALIDATION_ERROR" if "unsupported" in error_msg.lower() else "FORBIDDEN",
                message=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to export plan",
            error=e,
            metadata={
                "plan_id": str(plan_id),
                "format": format,
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to export plan",
                request_id=request_id,
            ).model_dump(),
        )



@router.post(
    "/{plan_id}/feedback",
    status_code=201,
    summary="Submit feedback on a plan",
    description="Record user feedback on a generated plan",
    response_model=dict,
)
async def submit_plan_feedback(
    plan_id: UUID,
    feedback_data: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Submit feedback on a plan.

    Requirements: 9.1, 9.2

    - Record user rating (1-5)
    - Record optional comment
    - Track effectiveness
    - Store feedback for analysis
    """
    request_id = generate_request_id()

    try:
        # Validate feedback data
        rating = feedback_data.get("rating")
        comment = feedback_data.get("comment")
        trace_id = feedback_data.get("trace_id")

        if not rating or not isinstance(rating, int) or rating < 1 or rating > 5:
            raise ValueError("Rating must be an integer between 1 and 5")

        # Create plan service
        gemini_client = GeminiClient(api_key="")
        plan_service = PlanService(gemini_client, db)

        # Verify plan exists and belongs to user
        plan = await plan_service.get_plan(
            user_id=current_user.id,
            plan_id=plan_id,
        )

        if not plan:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Plan not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Create feedback collector
        from app.services.feedback_collector import FeedbackCollector
        feedback_collector = FeedbackCollector(db)

        # Record feedback
        success = await feedback_collector.record_plan_feedback(
            plan_id=plan_id,
            user_id=current_user.id,
            trace_id=trace_id or str(plan_id),
            rating=rating,
            comment=comment,
        )

        if not success:
            logger.warning(
                "Failed to record plan feedback",
                metadata={
                    "plan_id": str(plan_id),
                    "user_id": str(current_user.id),
                },
            )

        # Log successful feedback submission
        logger.info(
            "Plan feedback submitted successfully",
            metadata={
                "plan_id": str(plan_id),
                "user_id": str(current_user.id),
                "rating": rating,
            },
        )

        # Return response
        return success_response(
            data={
                "success": True,
                "message": "Feedback submitted successfully",
                "plan_id": str(plan_id),
                "rating": rating,
            },
            request_id=request_id,
        ).model_dump()

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Plan feedback validation failed",
            metadata={
                "plan_id": str(plan_id),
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

    except HTTPException:
        raise
    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to submit plan feedback",
            error=e,
            metadata={
                "plan_id": str(plan_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to submit feedback",
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/{plan_id}/feedback",
    status_code=200,
    summary="Get plan feedback",
    description="Retrieve feedback for a specific plan",
    response_model=dict,
)
async def get_plan_feedback(
    plan_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
):
    """
    Get plan feedback.

    Requirements: 9.3, 9.4, 9.5

    - Return all feedback for plan
    - Include ratings and comments
    - Support pagination
    - Calculate average rating
    - Track effectiveness metrics
    """
    request_id = generate_request_id()

    try:
        # Create plan service
        gemini_client = GeminiClient(api_key="")
        plan_service = PlanService(gemini_client, db)

        # Verify plan exists and belongs to user
        plan = await plan_service.get_plan(
            user_id=current_user.id,
            plan_id=plan_id,
        )

        if not plan:
            raise HTTPException(
                status_code=404,
                detail=error_response(
                    code="RESOURCE_NOT_FOUND",
                    message="Plan not found",
                    request_id=request_id,
                ).model_dump(),
            )

        # Create feedback collector
        from app.services.feedback_collector import FeedbackCollector
        feedback_collector = FeedbackCollector(db)

        # Calculate skip
        skip = (page - 1) * page_size

        # Get plan feedback
        feedback_data = await feedback_collector.get_plan_feedback(
            plan_id=plan_id,
            skip=skip,
            limit=page_size,
        )

        if not feedback_data:
            # Return empty feedback
            feedback_data = {
                "plan_id": str(plan_id),
                "total_count": 0,
                "average_rating": 0.0,
                "effectiveness_score": 0.0,
                "feedback": [],
            }

        # Log successful retrieval
        logger.info(
            "Plan feedback retrieved successfully",
            metadata={
                "plan_id": str(plan_id),
                "user_id": str(current_user.id),
                "feedback_count": feedback_data.get("total_count", 0),
            },
        )

        # Return response with pagination
        return list_response(
            data=feedback_data.get("feedback", []),
            request_id=request_id,
            page=page,
            page_size=page_size,
            total=feedback_data.get("total_count", 0),
            metadata={
                "average_rating": feedback_data.get("average_rating", 0.0),
                "effectiveness_score": feedback_data.get("effectiveness_score", 0.0),
            },
        ).model_dump()

    except HTTPException:
        raise
    except Exception as e:
        # Unexpected error
        logger.error(
            "Failed to get plan feedback",
            error=e,
            metadata={
                "plan_id": str(plan_id),
                "user_id": str(current_user.id),
            },
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get feedback",
                request_id=request_id,
            ).model_dump(),
        )

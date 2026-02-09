"""Export API routes for analytics and plans"""

from uuid import UUID
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.services.export_service import ExportService
from app.services.analytics_engine import AnalyticsEngine
from app.services.plan_service import PlanService
from app.utils.response import (
    generate_request_id,
    success_response,
    error_response,
)
from app.utils.logger import Logger

logger = Logger(__name__)

router = APIRouter(tags=["export"])


@router.post(
    "/analytics",
    status_code=200,
    summary="Export analytics",
    description="Export analytics in PDF, CSV, or JSON format",
    response_model=dict,
)
async def export_analytics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    format: str = Query("json", description="Export format: pdf, csv, or json"),
):
    """
    Export analytics.

    Requirements: 8.1, 8.2, 8.3, 8.4, 8.5

    - Support PDF format
    - Support CSV format
    - Support JSON format
    - Include all metrics and insights
    - Preserve formatting
    """
    request_id = generate_request_id()

    try:
        # Normalize format to lowercase for case-insensitive comparison
        format = format.lower()
        
        # Validate format
        if format not in ("pdf", "csv", "json"):
            raise ValueError("Format must be 'pdf', 'csv', or 'json'")

        # Create analytics engine
        engine = AnalyticsEngine(db)

        # Get analytics data
        analytics = await engine.get_time_based_analytics(
            user_id=current_user.id,
            period="month",
        )

        # Get category analytics
        category_analytics = await engine.get_category_analytics(
            user_id=current_user.id,
        )

        # Combine analytics
        combined_analytics = {
            "time_based": analytics,
            "category": category_analytics,
        }

        # Create export service
        export_service = ExportService()

        # Export based on format
        if format == "json":
            exported_data = export_service.export_to_json(combined_analytics)
            filename = f"analytics_{current_user.id}.json"
            media_type = "application/json"

        elif format == "csv":
            exported_data = export_service.export_to_csv(combined_analytics)
            filename = f"analytics_{current_user.id}.csv"
            media_type = "text/csv"

        elif format == "pdf":
            exported_data = export_service.export_to_pdf(combined_analytics)
            filename = f"analytics_{current_user.id}.pdf"
            media_type = "application/pdf"

        # Log export
        logger.info(
            "Analytics exported",
            metadata={
                "format": format,
                "filename": filename,
                "user_id": str(current_user.id),
            },
        )

        # Return file as streaming response
        return StreamingResponse(
            iter([exported_data]),
            media_type=media_type,
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Analytics export validation failed",
            metadata={
                "format": format,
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
            "Failed to export analytics",
            error=e,
            metadata={"format": format, "user_id": str(current_user.id)},
        )
        raise HTTPException(
            status_code=500,
            detail=error_response(
                code="INTERNAL_ERROR",
                message="Failed to export analytics",
                request_id=request_id,
            ).model_dump(),
        )


@router.post(
    "/plans/{plan_id}",
    status_code=200,
    summary="Export plan",
    description="Export a plan in PDF, CSV, or JSON format",
    response_model=dict,
)
async def export_plan(
    plan_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    format: str = Query("json", description="Export format: pdf, csv, or json"),
):
    """
    Export plan.

    Requirements: 8.1, 8.2, 8.3, 8.4, 8.5

    - Support PDF format
    - Support CSV format
    - Support JSON format
    - Include all plan details
    - Preserve formatting
    """
    request_id = generate_request_id()

    try:
        # Normalize format to lowercase for case-insensitive comparison
        format = format.lower()
        
        # Validate format
        if format not in ("pdf", "csv", "json"):
            raise ValueError("Format must be 'pdf', 'csv', or 'json'")

        # Create plan service
        plan_service = PlanService(None, db)

        # Get plan
        plan = await plan_service.get_plan(
            plan_id=plan_id,
            user_id=current_user.id,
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

        # Convert plan to dict
        plan_dict = {
            "id": str(plan.id),
            "goal_id": str(plan.goal_id),
            "title": plan.title,
            "description": plan.description,
            "tasks": plan.tasks or [],
            "milestones": plan.milestones or [],
            "estimated_duration_days": plan.estimated_duration_days,
            "difficulty_level": plan.difficulty_level,
            "created_at": plan.created_at.isoformat() if plan.created_at else None,
        }

        # Create export service
        export_service = ExportService()

        # Export based on format
        if format == "json":
            exported_data = export_service.export_to_json(plan_dict)
            filename = f"plan_{plan_id}.json"
            media_type = "application/json"

        elif format == "csv":
            exported_data = export_service.export_to_csv(plan_dict)
            filename = f"plan_{plan_id}.csv"
            media_type = "text/csv"

        elif format == "pdf":
            exported_data = export_service.export_to_pdf(plan_dict)
            filename = f"plan_{plan_id}.pdf"
            media_type = "application/pdf"

        # Log export
        logger.info(
            "Plan exported",
            metadata={
                "plan_id": str(plan_id),
                "format": format,
                "filename": filename,
                "user_id": str(current_user.id),
            },
        )

        # Return file as streaming response
        return StreamingResponse(
            iter([exported_data]),
            media_type=media_type,
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    except HTTPException:
        # Re-raise HTTPException without catching it
        raise

    except ValueError as e:
        # Validation error
        error_msg = str(e)
        logger.warning(
            "Plan export validation failed",
            metadata={
                "plan_id": str(plan_id),
                "format": format,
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

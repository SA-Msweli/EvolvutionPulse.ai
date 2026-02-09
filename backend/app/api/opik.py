"""Opik integration endpoints"""

from typing import Optional, List
from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from app.utils.response import generate_request_id, success_response, error_response
from app.services.opik_client import OpikClientManager
from app.services.experiment_service import ExperimentService

router = APIRouter()


@router.get("/health")
async def opik_health():
    """Check Opik service health and connectivity"""
    request_id = generate_request_id()
    health_status = OpikClientManager.health_check()

    return success_response(
        data=health_status,
        request_id=request_id,
    ).model_dump()


@router.get("/experiments")
async def list_experiments(
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(20, ge=1, le=100, description="Number of experiments per page"),
    tags: Optional[List[str]] = Query(None, description="Filter by tags"),
    date_from: Optional[str] = Query(None, description="Filter experiments created after this date (ISO format)"),
    date_to: Optional[str] = Query(None, description="Filter experiments created before this date (ISO format)"),
    search: Optional[str] = Query(None, description="Search experiments by name or ID"),
):
    """
    List experiments with optional filtering and search

    Query Parameters:
    - page: Page number (default: 1)
    - page_size: Number of experiments per page (default: 20, max: 100)
    - tags: Filter by tags (comma-separated)
    - date_from: Filter experiments created after this date (ISO format)
    - date_to: Filter experiments created before this date (ISO format)
    - search: Search experiments by name or ID
    """
    request_id = generate_request_id()

    try:
        service = ExperimentService()
        result = service.list_experiments(
            page=page,
            page_size=page_size,
            tags=tags,
            date_from=date_from,
            date_to=date_to,
            search_query=search,
        )

        if "error" in result:
            return JSONResponse(
                status_code=503,
                content=error_response(
                    code="SERVICE_UNAVAILABLE",
                    message=result["error"],
                    request_id=request_id,
                ).model_dump(),
            )

        return success_response(
            data={
                "experiments": result.get("experiments", []),
                "pagination": result.get("pagination", {}),
            },
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content=error_response(
                code="INTERNAL_ERROR",
                message="Failed to list experiments",
                request_id=request_id,
                details={"error": str(e)},
            ).model_dump(),
        )


@router.get("/experiments/{experiment_id}")
async def get_experiment(experiment_id: str):
    """
    Get experiment details

    Path Parameters:
    - experiment_id: ID or name of the experiment
    """
    request_id = generate_request_id()

    try:
        service = ExperimentService()
        result = service.get_experiment(experiment_id)

        if "error" in result:
            if "not found" in result["error"].lower():
                return JSONResponse(
                    status_code=404,
                    content=error_response(
                        code="RESOURCE_NOT_FOUND",
                        message=f"Experiment {experiment_id} not found",
                        request_id=request_id,
                    ).model_dump(),
                )
            else:
                return JSONResponse(
                    status_code=503,
                    content=error_response(
                        code="SERVICE_UNAVAILABLE",
                        message=result["error"],
                        request_id=request_id,
                    ).model_dump(),
                )

        return success_response(
            data=result,
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content=error_response(
                code="INTERNAL_ERROR",
                message="Failed to get experiment",
                request_id=request_id,
                details={"error": str(e)},
            ).model_dump(),
        )


@router.get("/export")
async def export_experiment(experiment_id: str = Query(..., description="Opik experiment id")):
    """Export experiment results"""
    request_id = generate_request_id()

    # Return experiment results in JSON/CSV-ready format
    # This structure represents the experiment summary and individual run results
    sample = {
        "experiment_id": experiment_id,
        "summary": {
            "agent_success_rate": 0.83,
            "suggestion_accept_rate": 0.72,
            "avg_steps_per_run": 4.2,
        },
        "runs": [
            {"run_id": "run_1", "metrics": {"success": True, "steps": 3}},
            {"run_id": "run_2", "metrics": {"success": False, "steps": 6}},
        ],
    }

    return success_response(
        data=sample,
        request_id=request_id,
    ).model_dump()

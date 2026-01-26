"""Opik integration endpoints"""

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from app.utils.response import generate_request_id, success_response

router = APIRouter()


@router.get("/export")
async def export_experiment(experiment_id: str = Query(..., description="Opik experiment id")):
    """Export experiment results"""
    request_id = generate_request_id()

    # Stub: return a sample JSON/CSV-ready structure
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

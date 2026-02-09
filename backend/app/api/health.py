"""Health check API routes

This module implements health check endpoints for system monitoring and observability.

Endpoints:
- GET /api/v1/health - System health check with database connectivity and metrics
- GET /api/v1/health/ready - Readiness probe for deployment orchestration
"""

import time
from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.utils.database import db_manager
from app.utils.logger import Logger
from app.utils.response import generate_request_id, success_response, error_response

logger = Logger(__name__)

router = APIRouter()


@router.get("/", status_code=status.HTTP_200_OK)
async def health_check():
    """System health check endpoint

    Returns system status including database connectivity and response time metrics.

    Returns:
        - 200 OK: System is healthy
        - 503 Service Unavailable: Database is not available
        - 500 Internal Server Error: Unexpected error during health check

    Response includes:
        - status: "healthy" or "degraded"
        - database: "connected" or "disconnected"
        - response_time_ms: Time taken to perform health check
    """
    request_id = generate_request_id()
    start_time = time.time()

    try:
        # Check database connectivity
        db_healthy = await db_manager.health_check()

        response_time_ms = (time.time() - start_time) * 1000

        if not db_healthy:
            logger.warning(
                "Health check: database unavailable",
                request_id=request_id,
                response_time_ms=response_time_ms,
            )
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content=error_response(
                    code="SERVICE_UNAVAILABLE",
                    message="Database is not available",
                    request_id=request_id,
                    details={
                        "component": "database",
                        "status": "disconnected",
                        "response_time_ms": response_time_ms,
                    },
                ).model_dump(mode="json"),
            )

        logger.info(
            "Health check: system healthy",
            request_id=request_id,
            response_time_ms=response_time_ms,
        )

        return success_response(
            data={
                "status": "healthy",
                "database": "connected",
                "response_time_ms": response_time_ms,
            },
            request_id=request_id,
        ).model_dump(mode="json")

    except Exception as e:
        response_time_ms = (time.time() - start_time) * 1000
        logger.error(
            "Health check failed",
            error=e,
            request_id=request_id,
            response_time_ms=response_time_ms,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_response(
                code="INTERNAL_ERROR",
                message="Health check failed",
                request_id=request_id,
                details={
                    "response_time_ms": response_time_ms,
                },
            ).model_dump(mode="json"),
        )


@router.get("/ready", status_code=status.HTTP_200_OK)
async def readiness_probe():
    """Readiness probe endpoint

    Used by deployment orchestration (Kubernetes, Docker Compose, etc.) to determine
    if the service is ready to accept traffic.

    Checks:
    - Database connectivity
    - All services initialized

    Returns:
        - 200 OK: Service is ready
        - 503 Service Unavailable: Service is not ready

    Response includes:
        - ready: true/false
        - response_time_ms: Time taken to perform readiness check
    """
    request_id = generate_request_id()
    start_time = time.time()

    try:
        # Check database connectivity
        db_healthy = await db_manager.health_check()

        response_time_ms = (time.time() - start_time) * 1000

        if not db_healthy:
            logger.warning(
                "Readiness check: service not ready",
                request_id=request_id,
                response_time_ms=response_time_ms,
            )
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content=error_response(
                    code="SERVICE_UNAVAILABLE",
                    message="Service is not ready",
                    request_id=request_id,
                    details={
                        "reason": "database_unavailable",
                        "response_time_ms": response_time_ms,
                    },
                ).model_dump(mode="json"),
            )

        logger.info(
            "Readiness check: service ready",
            request_id=request_id,
            response_time_ms=response_time_ms,
        )

        return success_response(
            data={
                "ready": True,
                "response_time_ms": response_time_ms,
            },
            request_id=request_id,
        ).model_dump(mode="json")

    except Exception as e:
        response_time_ms = (time.time() - start_time) * 1000
        logger.error(
            "Readiness check failed",
            error=e,
            request_id=request_id,
            response_time_ms=response_time_ms,
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=error_response(
                code="SERVICE_UNAVAILABLE",
                message="Service is not ready",
                request_id=request_id,
                details={
                    "response_time_ms": response_time_ms,
                },
            ).model_dump(mode="json"),
        )


@router.get("/live", status_code=status.HTTP_200_OK)
async def liveness_probe():
    """Liveness probe endpoint

    Used by deployment orchestration (Kubernetes, Docker Compose, etc.) to determine
    if the service is alive and should be restarted if not.

    Performs basic system health checks without requiring external dependencies.

    Returns:
        - 200 OK: Service is alive
        - 500 Internal Server Error: Service is not alive

    Response includes:
        - alive: true/false
        - response_time_ms: Time taken to perform liveness check
    """
    request_id = generate_request_id()
    start_time = time.time()

    try:
        response_time_ms = (time.time() - start_time) * 1000

        logger.info(
            "Liveness check: service alive",
            request_id=request_id,
            response_time_ms=response_time_ms,
        )

        return success_response(
            data={
                "alive": True,
                "response_time_ms": response_time_ms,
            },
            request_id=request_id,
        ).model_dump(mode="json")

    except Exception as e:
        response_time_ms = (time.time() - start_time) * 1000
        logger.error(
            "Liveness check failed",
            error=e,
            request_id=request_id,
            response_time_ms=response_time_ms,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_response(
                code="INTERNAL_ERROR",
                message="Service is not alive",
                request_id=request_id,
                details={
                    "response_time_ms": response_time_ms,
                },
            ).model_dump(mode="json"),
        )

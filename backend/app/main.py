"""Main FastAPI application"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.gemini_client import GeminiClient
from app.utils.database import db_manager
from app.utils.logger import Logger
from app.utils.response import generate_request_id, success_response, error_response
from app.api import opik

logger = Logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager"""
    # Startup
    logger.info("Starting EvoPulse.ai Backend")

    # Validate configuration
    config_errors = settings.validate_on_startup()
    if config_errors:
        for error in config_errors:
            logger.error(f"Configuration error: {error}")
        raise RuntimeError("Configuration validation failed")

    # Initialize database
    await db_manager.initialize()

    logger.info("Application startup complete")

    yield

    # Shutdown
    logger.info("Shutting down EvoPulse.ai Backend")
    await db_manager.close()
    logger.info("Application shutdown complete")


# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=settings.cors_allow_methods,
    allow_headers=settings.cors_allow_headers,
)

# Initialize Gemini client
gemini = GeminiClient(api_key=settings.gemini_api_key)

# Include routers
app.include_router(opik.router, prefix="/api/v1/opik", tags=["opik"])


@app.get("/api/v1/health")
async def health():
    """System health check endpoint"""
    request_id = generate_request_id()

    try:
        db_healthy = await db_manager.health_check()

        if not db_healthy:
            return JSONResponse(
                status_code=503,
                content=error_response(
                    code="SERVICE_UNAVAILABLE",
                    message="Database is not available",
                    request_id=request_id,
                ).model_dump(),
            )

        return success_response(
            data={"status": "healthy", "database": "connected"},
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        logger.error("Health check failed", error=e, request_id=request_id)
        return JSONResponse(
            status_code=500,
            content=error_response(
                code="INTERNAL_ERROR",
                message="Health check failed",
                request_id=request_id,
            ).model_dump(),
        )


@app.get("/api/v1/health/ready")
async def readiness():
    """Readiness probe endpoint"""
    request_id = generate_request_id()

    try:
        db_healthy = await db_manager.health_check()

        if not db_healthy:
            return JSONResponse(
                status_code=503,
                content=error_response(
                    code="SERVICE_UNAVAILABLE",
                    message="Service is not ready",
                    request_id=request_id,
                ).model_dump(),
            )

        return success_response(
            data={"ready": True},
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        logger.error("Readiness check failed", error=e, request_id=request_id)
        return JSONResponse(
            status_code=503,
            content=error_response(
                code="SERVICE_UNAVAILABLE",
                message="Service is not ready",
                request_id=request_id,
            ).model_dump(),
        )


@app.post("/api/v1/agent/run")
async def agent_run(payload: dict):
    """Run agent with given prompt (stub)"""
    request_id = generate_request_id()

    try:
        prompt = payload.get("prompt", "")
        if not prompt:
            return JSONResponse(
                status_code=400,
                content=error_response(
                    code="VALIDATION_ERROR",
                    message="Prompt is required",
                    request_id=request_id,
                    details={"field": "prompt", "reason": "required"},
                ).model_dump(),
            )

        res = await gemini.generate(prompt)
        return success_response(
            data={"result": res},
            request_id=request_id,
        ).model_dump()

    except Exception as e:
        logger.error("Agent run failed", error=e, request_id=request_id)
        return JSONResponse(
            status_code=500,
            content=error_response(
                code="INTERNAL_ERROR",
                message="Agent run failed",
                request_id=request_id,
            ).model_dump(),
        )

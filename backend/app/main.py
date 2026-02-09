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
from app.middleware.request_logger import RequestLoggingMiddleware
from app.middleware.response_wrapper import ResponseWrapperMiddleware
from app.middleware.error_handler import register_error_handlers
from app.middleware.csrf_protection import CSRFProtectionMiddleware
from app.middleware.input_sanitizer import InputSanitizationMiddleware
from app.middleware.rate_limiter import RateLimitingMiddleware
from app.services.opik_client import OpikClientManager
from app.services.sync_scheduler import get_sync_scheduler
from app.api import opik, auth, users, health, feedback, goals, plans, templates, tasks, progress, analytics, milestones, export, calendar, notifications, habits, coaching, recommendations, goal_refinement

logger = Logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager"""
    # Startup
    logger.info("Starting EvoPulse.ai Backend")

    # Validate configuration on startup
    try:
        settings.validate_and_raise()
    except RuntimeError as e:
        logger.error(f"Configuration validation failed: {str(e)}")
        raise

    # Initialize database
    await db_manager.initialize()

    # Initialize Opik client
    if settings.opik_enabled:
        try:
            opik_manager = OpikClientManager()
            if OpikClientManager.is_available():
                logger.info("Opik client initialized successfully")
            else:
                logger.warning("Opik client initialization failed - tracing disabled")
        except Exception as e:
            logger.warning(f"Failed to initialize Opik client: {e}")

    # Initialize and start sync scheduler
    try:
        scheduler = get_sync_scheduler()
        # Start scheduler as a background task
        import asyncio
        asyncio.create_task(scheduler.start())
        logger.info("Sync scheduler started")
    except Exception as e:
        logger.warning(f"Failed to start sync scheduler: {e}")

    logger.info("Application startup complete")

    yield

    # Shutdown
    logger.info("Shutting down EvoPulse.ai Backend")
    
    # Stop sync scheduler
    try:
        scheduler = get_sync_scheduler()
        await scheduler.stop()
        logger.info("Sync scheduler stopped")
    except Exception as e:
        logger.warning(f"Error stopping sync scheduler: {e}")
    
    await db_manager.close()
    logger.info("Application shutdown complete")


# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

# Register error handlers (must be before middleware)
register_error_handlers(app)

# Add response wrapper middleware (must be early to wrap all responses)
app.add_middleware(ResponseWrapperMiddleware)

# Add rate limiting middleware (must be early to enforce limits)
app.add_middleware(RateLimitingMiddleware)

# Add input sanitization middleware (must be early)
app.add_middleware(InputSanitizationMiddleware)

# Add CSRF protection middleware (must be before CORS)
app.add_middleware(CSRFProtectionMiddleware)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=settings.cors_allow_methods,
    allow_headers=settings.cors_allow_headers,
)

# Add request logging middleware
app.add_middleware(RequestLoggingMiddleware)

# Initialize Gemini client lazily (deferred to first use)
# This avoids import-time failures when GEMINI_API_KEY is not set
# The client will be initialized on first request that needs it
_gemini_client = None

def get_gemini_client() -> GeminiClient:
    """Get or initialize the Gemini client lazily"""
    global _gemini_client
    if _gemini_client is None:
        try:
            _gemini_client = GeminiClient(api_key=settings.gemini_api_key)
        except ValueError as e:
            logger.warning(f"Failed to initialize Gemini client: {e}")
            # Return a dummy client that will fail gracefully on use
            _gemini_client = None
    return _gemini_client

# Include routers
app.include_router(opik.router, prefix="/api/v1/opik", tags=["opik"])
app.include_router(auth.router, prefix="/api/v1/auth", tags=["authentication"])
app.include_router(users.router, prefix="/api/v1/users", tags=["users"])
app.include_router(health.router, prefix="/api/v1/health", tags=["health"])
app.include_router(feedback.router, prefix="/api/v1/feedback", tags=["feedback"])
app.include_router(goals.router, prefix="/api/v1/goals", tags=["goals"])
app.include_router(plans.router, prefix="/api/v1/plans", tags=["plans"])
app.include_router(templates.router, prefix="/api/v1/templates", tags=["templates"])
app.include_router(tasks.router, prefix="/api/v1/tasks", tags=["tasks"])
app.include_router(progress.router, prefix="/api/v1/progress", tags=["progress"])
app.include_router(analytics.router, prefix="/api/v1/analytics", tags=["analytics"])
app.include_router(milestones.router, prefix="/api/v1/milestones", tags=["milestones"])
app.include_router(export.router, prefix="/api/v1/export", tags=["export"])
app.include_router(calendar.router, prefix="/api/v1/calendar", tags=["calendar"])
app.include_router(notifications.router, prefix="/api/v1/notifications", tags=["notifications"])
app.include_router(habits.router, prefix="/api/v1/habits", tags=["habits"])
app.include_router(coaching.router, prefix="/api/v1/coaching", tags=["coaching"])
app.include_router(recommendations.router, prefix="/api/v1/recommendations", tags=["recommendations"])
app.include_router(goal_refinement.router, prefix="/api/v1/analysis", tags=["analysis"])




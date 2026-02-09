"""Input sanitization middleware"""

import json
from typing import Any, Dict
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from app.utils.sanitizer import InputSanitizer
from app.utils.logger import Logger

logger = Logger(__name__)


class InputSanitizationMiddleware(BaseHTTPMiddleware):
    """Middleware for input sanitization"""

    # Endpoints that should skip sanitization (e.g., file uploads)
    SKIP_SANITIZATION_PATHS = [
        "/api/v1/health",
        "/docs",
        "/redoc",
        "/openapi.json",
    ]

    async def dispatch(self, request: Request, call_next) -> Response:
        """Process request and sanitize inputs"""

        # Skip sanitization for certain paths
        if any(request.url.path.startswith(path) for path in self.SKIP_SANITIZATION_PATHS):
            return await call_next(request)

        # Sanitize query parameters
        if request.query_params:
            try:
                sanitized_params = {}
                for key, value in request.query_params.items():
                    sanitized_key = InputSanitizer.sanitize_string(key, max_length=255)
                    sanitized_value = InputSanitizer.sanitize_string(value, max_length=1000)
                    sanitized_params[sanitized_key] = sanitized_value

                # Store sanitized params in request state
                request.state.sanitized_query_params = sanitized_params
            except Exception as e:
                logger.error(
                    "Error sanitizing query parameters",
                    error=e,
                    metadata={"path": request.url.path},
                )

        # Sanitize request body for JSON requests
        if request.method in ["POST", "PUT", "PATCH"]:
            content_type = request.headers.get("content-type", "")

            if "application/json" in content_type:
                try:
                    body = await request.body()

                    if body:
                        data = json.loads(body)
                        sanitized_data = InputSanitizer.sanitize_dict(data)

                        # Store sanitized data in request state
                        request.state.sanitized_body = sanitized_data

                        # Replace request body with sanitized version
                        async def receive():
                            return {
                                "type": "http.request",
                                "body": json.dumps(sanitized_data).encode(),
                            }

                        request._receive = receive
                except json.JSONDecodeError:
                    logger.warning(
                        "Invalid JSON in request body",
                        metadata={"path": request.url.path},
                    )
                except Exception as e:
                    logger.error(
                        "Error sanitizing request body",
                        error=e,
                        metadata={"path": request.url.path},
                    )

        # Process request
        response = await call_next(request)
        return response


def get_sanitized_query_params(request: Request) -> Dict[str, Any]:
    """Get sanitized query parameters from request"""
    return getattr(request.state, "sanitized_query_params", {})


def get_sanitized_body(request: Request) -> Dict[str, Any]:
    """Get sanitized request body from request"""
    return getattr(request.state, "sanitized_body", {})

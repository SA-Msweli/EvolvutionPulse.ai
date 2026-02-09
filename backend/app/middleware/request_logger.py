"""Request logging middleware"""

import time
from typing import Callable

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from app.utils.logger import Logger
from app.utils.response import generate_request_id

logger = Logger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for logging all incoming requests and responses"""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Log request and response with timing information"""
        # Generate request ID
        request_id = generate_request_id()

        # Store request ID in request state for later use
        request.state.request_id = request_id

        # Record start time
        start_time = time.time()

        # Extract request information
        method = request.method
        path = request.url.path
        query_string = request.url.query
        client_host = request.client.host if request.client else "unknown"
        user_agent = request.headers.get("user-agent", "unknown")

        # Log incoming request
        logger.info(
            f"Incoming request: {method} {path}",
            request_id=request_id,
            method=method,
            path=path,
            query_string=query_string,
            client_host=client_host,
            user_agent=user_agent,
        )

        # Process request
        try:
            response = await call_next(request)
        except Exception as e:
            # Log error and re-raise
            duration_ms = (time.time() - start_time) * 1000
            logger.error(
                f"Request failed: {method} {path}",
                error=e,
                request_id=request_id,
                method=method,
                path=path,
                duration_ms=duration_ms,
                client_host=client_host,
            )
            raise

        # Calculate response time
        duration_ms = (time.time() - start_time) * 1000
        status_code = response.status_code

        # Log response
        logger.info(
            f"Request completed: {method} {path} {status_code}",
            request_id=request_id,
            method=method,
            path=path,
            status_code=status_code,
            duration_ms=duration_ms,
            client_host=client_host,
        )

        # Add request ID to response headers
        response.headers["X-Request-ID"] = request_id

        return response

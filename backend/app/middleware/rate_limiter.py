"""Rate limiting middleware for API requests

Implements per-user rate limiting with 100 requests per minute limit.
Tracks requests by user ID (authenticated) or IP address (unauthenticated).
"""

import time
from typing import Dict, Tuple
from collections import defaultdict
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from fastapi import status

from app.utils.logger import Logger
from app.utils.response import error_response

logger = Logger(__name__)


class RateLimiter:
    """Rate limiter for tracking and enforcing request limits
    
    Tracks requests per user ID or IP address.
    Limit: 100 requests per minute.
    """
    
    def __init__(self, requests_per_minute: int = 100):
        """Initialize rate limiter
        
        Args:
            requests_per_minute: Maximum requests allowed per minute (default: 100)
        """
        self.requests_per_minute = requests_per_minute
        self.window_seconds = 60
        
        # Track requests: {identifier: [(timestamp, request_count), ...]}
        self.request_history: Dict[str, list] = defaultdict(list)
    
    def get_identifier(self, request: Request) -> str:
        """Get unique identifier for rate limiting
        
        Uses user ID if authenticated, otherwise uses IP address.
        
        Args:
            request: The HTTP request
            
        Returns:
            Unique identifier (user_id or IP address)
        """
        # Try to get user ID from request state (set by auth middleware)
        if hasattr(request.state, "user_id") and request.state.user_id:
            return f"user:{request.state.user_id}"
        
        # Fall back to IP address
        client_host = request.client.host if request.client else "unknown"
        return f"ip:{client_host}"
    
    def is_rate_limited(self, identifier: str) -> Tuple[bool, int, int]:
        """Check if identifier has exceeded rate limit
        
        Args:
            identifier: Unique identifier (user_id or IP address)
            
        Returns:
            Tuple of (is_limited, remaining_requests, reset_time_unix)
        """
        current_time = time.time()
        window_start = current_time - self.window_seconds
        
        # Clean up old requests outside the window
        if identifier in self.request_history:
            self.request_history[identifier] = [
                ts for ts in self.request_history[identifier]
                if ts > window_start
            ]
        
        # Count requests in current window
        request_count = len(self.request_history[identifier])
        
        # Calculate remaining requests
        remaining = max(0, self.requests_per_minute - request_count)
        
        # Calculate reset time (when oldest request in window expires)
        if self.request_history[identifier]:
            oldest_request = self.request_history[identifier][0]
            reset_time = int(oldest_request + self.window_seconds)
        else:
            reset_time = int(current_time + self.window_seconds)
        
        # Check if rate limited
        is_limited = request_count >= self.requests_per_minute
        
        return is_limited, remaining, reset_time
    
    def record_request(self, identifier: str) -> None:
        """Record a request for the identifier
        
        Args:
            identifier: Unique identifier (user_id or IP address)
        """
        current_time = time.time()
        self.request_history[identifier].append(current_time)
    
    def cleanup_old_entries(self) -> None:
        """Clean up old entries to prevent memory leaks
        
        Removes identifiers that have no requests in the current window.
        """
        current_time = time.time()
        window_start = current_time - self.window_seconds
        
        # Remove identifiers with no recent requests
        identifiers_to_remove = []
        for identifier, timestamps in self.request_history.items():
            # Keep only recent timestamps
            recent = [ts for ts in timestamps if ts > window_start]
            if not recent:
                identifiers_to_remove.append(identifier)
        
        for identifier in identifiers_to_remove:
            del self.request_history[identifier]


# Global rate limiter instance
_rate_limiter = RateLimiter(requests_per_minute=100)


class RateLimitingMiddleware(BaseHTTPMiddleware):
    """Middleware for enforcing rate limits on API requests
    
    Implements per-user rate limiting with 100 requests per minute.
    Adds rate limit headers to all responses.
    Returns 429 Too Many Requests when limit is exceeded.
    """
    
    def __init__(self, app, requests_per_minute: int = 100):
        """Initialize rate limiting middleware
        
        Args:
            app: The FastAPI application
            requests_per_minute: Maximum requests allowed per minute (default: 100)
        """
        super().__init__(app)
        self.rate_limiter = RateLimiter(requests_per_minute=requests_per_minute)
    
    async def dispatch(self, request: Request, call_next):
        """Process request and enforce rate limits
        
        Args:
            request: The HTTP request
            call_next: The next middleware/handler
            
        Returns:
            Response with rate limit headers, or 429 if rate limited
        """
        # Skip rate limiting for health check endpoints (internal monitoring)
        if request.url.path.startswith("/api/v1/health") or request.url.path.startswith("/api/v1/opik/health"):
            response = await call_next(request)
            return response
        
        # Get identifier for rate limiting
        identifier = self.rate_limiter.get_identifier(request)
        
        # Check if rate limited
        is_limited, remaining, reset_time = self.rate_limiter.is_rate_limited(identifier)
        
        # If rate limited, return 429
        if is_limited:
            logger.warning(
                f"Rate limit exceeded for {identifier}",
                request_id=getattr(request.state, "request_id", None),
            )
            
            response = JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content=error_response(
                    code="RATE_LIMIT_EXCEEDED",
                    message="Too many requests. Please try again later.",
                    request_id=getattr(request.state, "request_id", None),
                ).model_dump(mode='json'),
            )
            
            # Add rate limit headers
            response.headers["X-RateLimit-Limit"] = str(self.rate_limiter.requests_per_minute)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            response.headers["X-RateLimit-Reset"] = str(reset_time)
            response.headers["Retry-After"] = str(reset_time - int(time.time()))
            
            return response
        
        # Record this request
        self.rate_limiter.record_request(identifier)
        
        # Get updated remaining count
        _, remaining, reset_time = self.rate_limiter.is_rate_limited(identifier)
        
        # Process request
        response = await call_next(request)
        
        # Add rate limit headers to response
        response.headers["X-RateLimit-Limit"] = str(self.rate_limiter.requests_per_minute)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(reset_time)
        
        # Periodically clean up old entries
        if len(self.rate_limiter.request_history) % 100 == 0:
            self.rate_limiter.cleanup_old_entries()
        
        return response

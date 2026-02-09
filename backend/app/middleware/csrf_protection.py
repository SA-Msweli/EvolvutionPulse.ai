"""CSRF protection middleware"""

import secrets
import hashlib
from typing import Optional
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from app.utils.logger import Logger

logger = Logger(__name__)

# CSRF token header name
CSRF_TOKEN_HEADER = "X-CSRF-Token"
CSRF_TOKEN_COOKIE = "csrf_token"

# Methods that require CSRF protection
PROTECTED_METHODS = {"POST", "PUT", "DELETE", "PATCH"}


class CSRFProtectionMiddleware(BaseHTTPMiddleware):
    """Middleware for CSRF protection"""

    async def dispatch(self, request: Request, call_next) -> Response:
        """Process request and validate CSRF token for state-changing operations"""

        # Generate CSRF token for GET requests
        if request.method == "GET":
            # Check if token already exists in cookies
            csrf_token = request.cookies.get(CSRF_TOKEN_COOKIE)

            if not csrf_token:
                # Generate new token
                csrf_token = self._generate_csrf_token()

            # Process request
            response = await call_next(request)

            # Set CSRF token in cookie (httpOnly=False so JS can read it)
            response.set_cookie(
                CSRF_TOKEN_COOKIE,
                csrf_token,
                max_age=3600,  # 1 hour
                httponly=False,  # Allow JS to read for form submission
                secure=True,  # HTTPS only
                samesite="strict",  # Prevent cross-site cookie sending
            )

            return response

        # Validate CSRF token for state-changing operations
        if request.method in PROTECTED_METHODS:
            # Skip CSRF validation for certain endpoints
            if self._should_skip_csrf(request.url.path):
                return await call_next(request)

            # Get CSRF token from request
            csrf_token_from_request = request.headers.get(CSRF_TOKEN_HEADER)
            csrf_token_from_cookie = request.cookies.get(CSRF_TOKEN_COOKIE)

            # Validate tokens
            if not csrf_token_from_request or not csrf_token_from_cookie:
                logger.warning(
                    "CSRF token missing",
                    metadata={
                        "method": request.method,
                        "path": request.url.path,
                        "has_header": bool(csrf_token_from_request),
                        "has_cookie": bool(csrf_token_from_cookie),
                    },
                )
                raise HTTPException(
                    status_code=403,
                    detail={
                        "success": False,
                        "error": {
                            "code": "CSRF_TOKEN_MISSING",
                            "message": "CSRF token is missing",
                        },
                    },
                )

            # Verify tokens match
            if not self._verify_csrf_token(csrf_token_from_request, csrf_token_from_cookie):
                logger.warning(
                    "CSRF token validation failed",
                    metadata={
                        "method": request.method,
                        "path": request.url.path,
                    },
                )
                raise HTTPException(
                    status_code=403,
                    detail={
                        "success": False,
                        "error": {
                            "code": "CSRF_TOKEN_INVALID",
                            "message": "CSRF token is invalid",
                        },
                    },
                )

        # Process request
        response = await call_next(request)
        return response

    @staticmethod
    def _generate_csrf_token() -> str:
        """Generate a new CSRF token"""
        return secrets.token_urlsafe(32)

    @staticmethod
    def _verify_csrf_token(token_from_request: str, token_from_cookie: str) -> bool:
        """Verify CSRF token from request matches cookie"""
        # Use constant-time comparison to prevent timing attacks
        return secrets.compare_digest(token_from_request, token_from_cookie)

    @staticmethod
    def _should_skip_csrf(path: str) -> bool:
        """Check if path should skip CSRF validation"""
        # Skip CSRF for authentication endpoints (they use JWT)
        # Skip CSRF for API endpoints that use JWT authentication
        # Skip CSRF for health check endpoints
        skip_paths = [
            "/api/v1/auth/login",
            "/api/v1/auth/register",
            "/api/v1/auth/refresh",
            "/api/v1/auth/logout",
            "/api/v1/auth/verify-email",
            "/api/v1/health",
            # API endpoints protected by JWT (not vulnerable to CSRF)
            "/api/v1/export/",
            "/api/v1/goals/",
            "/api/v1/plans/",
            "/api/v1/tasks/",
            "/api/v1/progress/",
            "/api/v1/analytics/",
            "/api/v1/milestones/",
            "/api/v1/users/",
            "/api/v1/calendar/",
            "/api/v1/experiments/",
            "/api/v1/feedback/",
            "/api/v1/metrics/",
            "/api/v1/opik/",
            "/api/v1/notifications/",
        ]

        return any(path.startswith(skip_path) for skip_path in skip_paths)


def generate_csrf_token() -> str:
    """Generate a CSRF token for use in forms"""
    return CSRFProtectionMiddleware._generate_csrf_token()

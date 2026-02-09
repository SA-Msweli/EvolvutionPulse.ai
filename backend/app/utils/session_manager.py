"""Secure session management utilities"""

from typing import Optional
from fastapi import Request, Response
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.utils.logger import Logger

logger = Logger(__name__)

# Session cookie configuration
SESSION_COOKIE_NAME = "session_id"
SESSION_COOKIE_MAX_AGE = 24 * 60 * 60  # 24 hours
SESSION_COOKIE_PATH = "/"
SESSION_COOKIE_DOMAIN = None  # Use default (current domain)
SESSION_COOKIE_SECURE = True  # HTTPS only
SESSION_COOKIE_HTTPONLY = True  # Not accessible from JavaScript
SESSION_COOKIE_SAMESITE = "strict"  # Prevent cross-site cookie sending


class SessionManager:
    """Manage secure session cookies"""

    @staticmethod
    def set_session_cookie(
        response: Response,
        session_id: str,
        max_age: Optional[int] = None,
    ) -> None:
        """
        Set a secure session cookie on the response.

        Uses httpOnly flag to prevent JavaScript access, secure flag for HTTPS,
        and SameSite=Strict to prevent CSRF attacks.

        Args:
            response: FastAPI Response object
            session_id: Session ID to store
            max_age: Cookie max age in seconds (optional)
        """
        if max_age is None:
            max_age = SESSION_COOKIE_MAX_AGE

        # Determine secure flag based on environment
        secure = SESSION_COOKIE_SECURE
        if settings.environment == "development":
            secure = False  # Allow HTTP in development

        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=session_id,
            max_age=max_age,
            expires=datetime.now(timezone.utc) + timedelta(seconds=max_age),
            path=SESSION_COOKIE_PATH,
            domain=SESSION_COOKIE_DOMAIN,
            secure=secure,
            httponly=SESSION_COOKIE_HTTPONLY,
            samesite=SESSION_COOKIE_SAMESITE,
        )

        logger.debug(
            "Session cookie set",
            metadata={
                "max_age": max_age,
                "secure": secure,
                "httponly": SESSION_COOKIE_HTTPONLY,
                "samesite": SESSION_COOKIE_SAMESITE,
            },
        )

    @staticmethod
    def clear_session_cookie(response: Response) -> None:
        """
        Clear the session cookie from the response.

        Args:
            response: FastAPI Response object
        """
        response.delete_cookie(
            key=SESSION_COOKIE_NAME,
            path=SESSION_COOKIE_PATH,
            domain=SESSION_COOKIE_DOMAIN,
            secure=SESSION_COOKIE_SECURE,
            httponly=SESSION_COOKIE_HTTPONLY,
            samesite=SESSION_COOKIE_SAMESITE,
        )

        logger.debug("Session cookie cleared")

    @staticmethod
    def get_session_id(request: Request) -> Optional[str]:
        """
        Get session ID from request cookies.

        Args:
            request: FastAPI Request object

        Returns:
            Session ID or None if not found
        """
        return request.cookies.get(SESSION_COOKIE_NAME)

    @staticmethod
    def validate_session_cookie(request: Request) -> bool:
        """
        Validate that session cookie is present and valid.

        Args:
            request: FastAPI Request object

        Returns:
            True if session cookie is valid, False otherwise
        """
        session_id = SessionManager.get_session_id(request)

        if not session_id:
            return False

        # Validate session ID format (should be non-empty string)
        if not isinstance(session_id, str) or len(session_id) == 0:
            return False

        return True


class SecureSessionMiddleware:
    """Middleware for secure session management"""

    @staticmethod
    def configure_session_security(request: Request) -> None:
        """
        Configure session security settings for the request.

        Args:
            request: FastAPI Request object
        """
        # Check if connection is secure (HTTPS)
        is_secure = request.url.scheme == "https"

        # In production, HTTPS should be required
        if settings.environment == "production" and not is_secure:
            logger.warning(
                "Insecure connection in production",
                metadata={
                    "scheme": request.url.scheme,
                    "client": request.client.host if request.client else None,
                },
            )

        # Store security info in request state
        request.state.is_secure = is_secure
        request.state.session_secure = is_secure or settings.environment == "development"

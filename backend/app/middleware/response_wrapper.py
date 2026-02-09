"""Response formatting middleware

This middleware wraps all API responses in the standard ApiResponse format,
ensuring consistent response structure across all endpoints.

Requirements: 4.1, 4.2, 4.3, 4.4
- Wraps all responses in ApiResponse format
- Includes request_id and api_version
- Includes timestamp
- Maintains proper HTTP status codes
"""

import json
from typing import Callable

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response, JSONResponse

from app.utils.logger import Logger
from app.utils.response import generate_request_id, create_metadata
from app.schemas.response import ApiResponse, ApiErrorDetail

logger = Logger(__name__)


class ResponseWrapperMiddleware(BaseHTTPMiddleware):
    """Middleware for wrapping all responses in ApiResponse format"""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Wrap response in ApiResponse format"""
        # Get or generate request ID
        request_id = getattr(request.state, "request_id", None)
        if not request_id:
            request_id = generate_request_id()
            request.state.request_id = request_id

        # Call the next middleware/endpoint
        response = await call_next(request)

        # Skip wrapping for non-JSON responses (e.g., file downloads, redirects)
        if not self._should_wrap_response(response):
            response.headers["X-Request-ID"] = request_id
            return response

        # Read response body
        body = b""
        async for chunk in response.body_iterator:
            body += chunk

        # Parse response body
        try:
            response_data = json.loads(body) if body else None
        except json.JSONDecodeError:
            response_data = None

        # Check if response is already wrapped
        if self._is_already_wrapped(response_data):
            # Just add request ID header and return
            new_response = JSONResponse(
                status_code=response.status_code,
                content=response_data,
            )
            # Copy headers from original response
            for header_name, header_value in response.headers.items():
                if header_name.lower() not in ["content-length", "content-encoding"]:
                    new_response.headers[header_name] = header_value
            new_response.headers["X-Request-ID"] = request_id
            return new_response

        # Wrap response in ApiResponse format
        wrapped_response = self._wrap_response(
            data=response_data,
            status_code=response.status_code,
            request_id=request_id,
        )

        # Create new response with wrapped data
        new_response = JSONResponse(
            status_code=response.status_code,
            content=wrapped_response,
        )

        # Copy headers from original response
        for header_name, header_value in response.headers.items():
            if header_name.lower() not in ["content-length", "content-encoding"]:
                new_response.headers[header_name] = header_value

        # Add request ID header
        new_response.headers["X-Request-ID"] = request_id

        return new_response

    def _should_wrap_response(self, response: Response) -> bool:
        """Check if response should be wrapped

        Don't wrap:
        - Non-JSON responses (file downloads, etc.)
        - Redirects
        - 204 No Content
        """
        # Check content type
        content_type = response.headers.get("content-type", "")
        if "application/json" not in content_type:
            return False

        # Don't wrap 204 No Content
        if response.status_code == 204:
            return False

        return True

    def _is_already_wrapped(self, response_data: dict | list | None) -> bool:
        """Check if response is already in ApiResponse format

        A response is considered already wrapped if it has the expected
        structure with success, data, error, and metadata fields.
        """
        if not isinstance(response_data, dict):
            return False

        # Check for the required fields of ApiResponse
        required_fields = {"success", "data", "error", "metadata"}
        response_fields = set(response_data.keys())

        # If all required fields are present, it's already wrapped
        if required_fields.issubset(response_fields):
            # Also check that metadata has the expected structure
            metadata = response_data.get("metadata")
            if isinstance(metadata, dict):
                metadata_fields = {"request_id", "api_version", "timestamp"}
                if metadata_fields.issubset(set(metadata.keys())):
                    return True

        return False

    def _wrap_response(
        self,
        data: dict | list | None,
        status_code: int,
        request_id: str,
    ) -> dict:
        """Wrap response data in ApiResponse format

        Args:
            data: Response data to wrap
            status_code: HTTP status code
            request_id: Request ID for tracing

        Returns:
            Wrapped response as dictionary
        """
        # Determine if response is successful
        is_success = 200 <= status_code < 300

        # Create metadata
        metadata = create_metadata(request_id)

        if is_success:
            # Success response
            wrapped = {
                "success": True,
                "data": data,
                "error": None,
                "metadata": json.loads(metadata.model_dump_json()),
            }
        else:
            # Error response - try to extract error details if present
            error_detail = None
            if isinstance(data, dict) and "error" in data:
                # Error is already in the response
                error_detail = data.get("error")
                data = data.get("data")
            else:
                # Create generic error detail
                error_detail = {
                    "code": f"HTTP_{status_code}",
                    "message": self._get_status_message(status_code),
                    "details": None,
                }

            wrapped = {
                "success": False,
                "data": data,
                "error": error_detail,
                "metadata": json.loads(metadata.model_dump_json()),
            }

        return wrapped

    def _get_status_message(self, status_code: int) -> str:
        """Get human-readable message for HTTP status code

        Args:
            status_code: HTTP status code

        Returns:
            Human-readable message
        """
        messages = {
            400: "Bad Request",
            401: "Unauthorized",
            403: "Forbidden",
            404: "Not Found",
            409: "Conflict",
            429: "Too Many Requests",
            500: "Internal Server Error",
            502: "Bad Gateway",
            503: "Service Unavailable",
        }
        return messages.get(status_code, f"HTTP {status_code}")

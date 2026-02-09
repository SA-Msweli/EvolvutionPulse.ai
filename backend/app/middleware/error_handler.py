"""Error handling middleware for consistent error responses

This module provides exception handlers for different error types and ensures
all errors are returned in a consistent format with proper HTTP status codes.

Requirements: 7.1, 7.2, 7.3, 7.4, 7.5
"""

from typing import Any, Optional
from fastapi import FastAPI, Request, status, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
import json

from app.utils.response import error_response, generate_request_id
from app.utils.logger import Logger

logger = Logger(__name__)


class ValidationErrorDetail:
    """Helper to extract validation error details"""

    @staticmethod
    def extract_field_errors(errors: list[dict[str, Any]]) -> dict[str, Any]:
        """Extract field-level errors from Pydantic validation errors

        Args:
            errors: List of error dictionaries from Pydantic

        Returns:
            Dictionary mapping field names to error details
        """
        field_errors = {}

        for error in errors:
            # Get the field name from the location tuple
            loc = error.get("loc", ())
            if loc and len(loc) > 0:
                field_name = str(loc[0])
                error_type = error.get("type", "unknown")
                error_msg = error.get("msg", "Invalid value")

                field_errors[field_name] = {
                    "reason": error_type,
                    "message": error_msg,
                }

        return field_errors


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Handle Pydantic validation errors

    Requirements: 7.2, 7.3
    - Returns 400 Bad Request
    - Includes field-level error details
    """
    request_id = generate_request_id()

    # Extract field-level errors
    field_errors = ValidationErrorDetail.extract_field_errors(exc.errors())

    logger.warning(
        "Validation error",
        request_id=request_id,
        path=str(request.url.path),
        method=request.method,
        error_count=len(exc.errors()),
    )

    response_obj = error_response(
        code="VALIDATION_ERROR",
        message="Request validation failed",
        request_id=request_id,
        details=field_errors,
    )

    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=json.loads(response_obj.model_dump_json()),
    )


async def generic_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Handle unexpected exceptions

    Requirements: 7.5
    - Returns 500 Internal Server Error
    - Logs full error for debugging
    - Includes request ID for tracing
    """
    request_id = generate_request_id()

    logger.error(
        "Unexpected error",
        error=exc,
        request_id=request_id,
        path=str(request.url.path),
        method=request.method,
    )

    response_obj = error_response(
        code="INTERNAL_ERROR",
        message="An unexpected error occurred",
        request_id=request_id,
    )

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=json.loads(response_obj.model_dump_json()),
    )


async def http_exception_handler(
    request: Request,
    exc: HTTPException,
) -> JSONResponse:
    """Handle HTTPException with proper error response format

    Requirements: 7.1, 7.4
    - Returns the status code from HTTPException
    - Wraps detail in proper error response format if needed
    - Includes request ID for tracing
    """
    request_id = generate_request_id()

    # If detail is already a dict with our error format, use it as-is
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        # Already formatted by our error_response function
        content = exc.detail
        # Ensure metadata has ISO format timestamp
        if content.get("metadata") and content["metadata"].get("timestamp"):
            if not isinstance(content["metadata"]["timestamp"], str):
                content["metadata"]["timestamp"] = content["metadata"]["timestamp"].isoformat()
    else:
        # Create error response for other HTTPExceptions
        response_obj = error_response(
            code="HTTP_ERROR",
            message=str(exc.detail) if exc.detail else "An error occurred",
            request_id=request_id,
        )
        content = json.loads(response_obj.model_dump_json())

    return JSONResponse(
        status_code=exc.status_code,
        content=content,
    )


def register_error_handlers(app: FastAPI) -> None:
    """Register all error handlers with the FastAPI app

    Args:
        app: FastAPI application instance
    """
    app.add_exception_handler(
        HTTPException,
        http_exception_handler,
    )
    app.add_exception_handler(
        RequestValidationError,
        validation_exception_handler,
    )
    app.add_exception_handler(
        Exception,
        generic_exception_handler,
    )

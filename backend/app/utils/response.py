"""Response formatting utilities"""

import uuid
from datetime import datetime, timezone
from typing import Any, Optional, TypeVar

from app.schemas.response import (
    ApiErrorDetail,
    ApiMetadata,
    ApiResponse,
    ApiListResponse,
    PaginationMetadata,
)
from app.core.config import settings

T = TypeVar("T")


def generate_request_id() -> str:
    """Generate a unique request ID"""
    return f"req-{uuid.uuid4().hex[:12]}"


def create_metadata(request_id: str) -> ApiMetadata:
    """Create API response metadata"""
    return ApiMetadata(
        request_id=request_id,
        api_version=settings.api_version,
        timestamp=datetime.now(timezone.utc),
    )


def success_response(
    data: T,
    request_id: str,
    status_code: int = 200,
) -> ApiResponse[T]:
    """Create a successful API response"""
    return ApiResponse(
        success=True,
        data=data,
        error=None,
        metadata=create_metadata(request_id),
    )


def error_response(
    code: str,
    message: str,
    request_id: str,
    details: Optional[dict[str, Any]] = None,
) -> ApiResponse[None]:
    """Create an error API response"""
    return ApiResponse(
        success=False,
        data=None,
        error=ApiErrorDetail(
            code=code,
            message=message,
            details=details,
        ),
        metadata=create_metadata(request_id),
    )


def list_response(
    data: list[T],
    request_id: str,
    page: int = 1,
    page_size: int = 20,
    total: Optional[int] = None,
) -> ApiListResponse[T]:
    """Create a list API response with pagination"""
    total_items = total if total is not None else len(data)
    total_pages = (total_items + page_size - 1) // page_size

    return ApiListResponse(
        success=True,
        data=data,
        error=None,
        metadata=create_metadata(request_id),
        pagination=PaginationMetadata(
            page=page,
            page_size=page_size,
            total=total_items,
            total_pages=total_pages,
        ),
    )

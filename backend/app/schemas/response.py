"""API response schemas"""

from typing import Any, Generic, Optional, TypeVar
from datetime import datetime
from pydantic import BaseModel, Field

T = TypeVar("T")


class ApiErrorDetail(BaseModel):
    """Error detail information"""

    code: str = Field(..., description="Error code for programmatic handling")
    message: str = Field(..., description="Human-readable error message")
    details: Optional[dict[str, Any]] = Field(
        default=None, description="Additional error details"
    )


class ApiMetadata(BaseModel):
    """API response metadata"""

    request_id: str = Field(..., description="Unique request identifier")
    api_version: str = Field(..., description="API version")
    timestamp: datetime = Field(..., description="Response timestamp in UTC")


class PaginationMetadata(BaseModel):
    """Pagination metadata for list responses"""

    page: int = Field(..., description="Current page number (1-indexed)")
    page_size: int = Field(..., description="Items per page")
    total: int = Field(..., description="Total number of items")
    total_pages: int = Field(..., description="Total number of pages")


class ApiResponse(BaseModel, Generic[T]):
    """Standard API response wrapper"""

    success: bool = Field(..., description="Whether the request was successful")
    data: Optional[T] = Field(default=None, description="Response data")
    error: Optional[ApiErrorDetail] = Field(default=None, description="Error details")
    metadata: ApiMetadata = Field(..., description="Response metadata")


class ApiListResponse(BaseModel, Generic[T]):
    """Standard API list response wrapper"""

    success: bool = Field(..., description="Whether the request was successful")
    data: list[T] = Field(default_factory=list, description="List of items")
    error: Optional[ApiErrorDetail] = Field(default=None, description="Error details")
    metadata: ApiMetadata = Field(..., description="Response metadata")
    pagination: Optional[PaginationMetadata] = Field(
        default=None, description="Pagination information"
    )

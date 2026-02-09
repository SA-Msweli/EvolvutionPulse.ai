"""User request/response schemas"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, EmailStr


class UserProfileResponse(BaseModel):
    """User profile response"""

    id: str = Field(..., description="User ID")
    email: str = Field(..., description="User email")
    name: str = Field(..., description="User full name")
    email_verified: bool = Field(..., description="Whether email is verified")
    created_at: datetime = Field(..., description="Account creation timestamp")


class UpdateUserRequest(BaseModel):
    """Update user profile request"""

    name: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="User full name",
    )
    email: Optional[EmailStr] = Field(
        default=None,
        description="User email address",
    )

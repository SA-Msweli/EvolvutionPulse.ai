"""Authentication request/response schemas"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, EmailStr


class RegisterRequest(BaseModel):
    """User registration request"""

    email: EmailStr = Field(..., description="User email address")
    password: str = Field(
        ...,
        min_length=8,
        description="User password (min 8 chars, 1 uppercase, 1 lowercase, 1 number)",
    )
    name: str = Field(..., min_length=1, max_length=255, description="User full name")


class LoginRequest(BaseModel):
    """User login request"""

    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., description="User password")


class RefreshTokenRequest(BaseModel):
    """Token refresh request"""

    refresh_token: str = Field(..., description="Refresh token")


class VerifyEmailRequest(BaseModel):
    """Email verification request"""

    token: str = Field(..., description="Email verification token")


class AuthTokenResponse(BaseModel):
    """Authentication token response"""

    access_token: str = Field(..., description="JWT access token")
    token_type: str = Field(default="Bearer", description="Token type")
    expires_in: int = Field(..., description="Token expiration time in seconds")
    refresh_token: Optional[str] = Field(default=None, description="JWT refresh token (optional)")


class UserResponse(BaseModel):
    """User profile response"""

    id: str = Field(..., description="User ID")
    email: str = Field(..., description="User email")
    name: str = Field(..., description="User full name")
    email_verified: bool = Field(..., description="Whether email is verified")
    created_at: datetime = Field(..., description="Account creation timestamp")


class RegisterResponse(BaseModel):
    """User registration response"""

    user: UserResponse = Field(..., description="Created user")
    auth_token: AuthTokenResponse = Field(..., description="Authentication token")

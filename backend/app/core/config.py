"""Application configuration management"""

import os
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field, validator


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    # Application
    app_name: str = Field(default="EvoPulse.ai Backend", env="APP_NAME")
    app_version: str = Field(default="0.1.0", env="APP_VERSION")
    environment: str = Field(default="development", env="ENVIRONMENT")
    debug: bool = Field(default=True, env="DEBUG")

    # API
    api_version: str = Field(default="v1", env="API_VERSION")
    api_base_url: str = Field(default="http://localhost:8000", env="API_BASE_URL")

    # Server
    host: str = Field(default="0.0.0.0", env="HOST")
    port: int = Field(default=8000, env="PORT")

    # Database
    database_url: str = Field(
        default="postgresql://user:password@localhost:5432/evopulse",
        env="DATABASE_URL",
    )
    database_pool_size: int = Field(default=20, env="DATABASE_POOL_SIZE")
    database_max_overflow: int = Field(default=10, env="DATABASE_MAX_OVERFLOW")
    database_pool_recycle: int = Field(default=3600, env="DATABASE_POOL_RECYCLE")

    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0", env="REDIS_URL")

    # JWT
    jwt_secret_key: str = Field(
        default="your-secret-key-change-in-production", env="JWT_SECRET_KEY"
    )
    jwt_algorithm: str = Field(default="HS256", env="JWT_ALGORITHM")
    jwt_access_token_expire_minutes: int = Field(
        default=1440, env="JWT_ACCESS_TOKEN_EXPIRE_MINUTES"  # 24 hours
    )
    jwt_refresh_token_expire_days: int = Field(
        default=7, env="JWT_REFRESH_TOKEN_EXPIRE_DAYS"
    )

    # Security
    bcrypt_rounds: int = Field(default=12, env="BCRYPT_ROUNDS")
    cors_origins: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:8000"],
        env="CORS_ORIGINS",
    )
    cors_allow_credentials: bool = Field(default=True, env="CORS_ALLOW_CREDENTIALS")
    cors_allow_methods: list[str] = Field(
        default=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        env="CORS_ALLOW_METHODS",
    )
    cors_allow_headers: list[str] = Field(
        default=["*"], env="CORS_ALLOW_HEADERS"
    )

    # Rate Limiting
    rate_limit_enabled: bool = Field(default=True, env="RATE_LIMIT_ENABLED")
    rate_limit_requests_per_minute: int = Field(
        default=100, env="RATE_LIMIT_REQUESTS_PER_MINUTE"
    )

    # Gemini
    gemini_api_key: Optional[str] = Field(default=None, env="GEMINI_API_KEY")

    # Opik
    opik_enabled: bool = Field(default=False, env="OPIK_ENABLED")
    opik_api_key: Optional[str] = Field(default=None, env="OPIK_API_KEY")
    opik_api_url: str = Field(default="http://localhost:5173", env="OPIK_API_URL")

    # Email
    email_enabled: bool = Field(default=False, env="EMAIL_ENABLED")
    email_from: str = Field(default="noreply@evopulse.ai", env="EMAIL_FROM")
    smtp_host: Optional[str] = Field(default=None, env="SMTP_HOST")
    smtp_port: int = Field(default=587, env="SMTP_PORT")
    smtp_user: Optional[str] = Field(default=None, env="SMTP_USER")
    smtp_password: Optional[str] = Field(default=None, env="SMTP_PASSWORD")

    # Logging
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_format: str = Field(default="json", env="LOG_FORMAT")

    class Config:
        env_file = ".env"
        case_sensitive = False

    @validator("cors_origins", pre=True)
    def parse_cors_origins(cls, v: str | list) -> list:
        """Parse CORS origins from comma-separated string or list"""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v

    @validator("cors_allow_methods", pre=True)
    def parse_cors_methods(cls, v: str | list) -> list:
        """Parse CORS methods from comma-separated string or list"""
        if isinstance(v, str):
            return [method.strip() for method in v.split(",")]
        return v

    @validator("cors_allow_headers", pre=True)
    def parse_cors_headers(cls, v: str | list) -> list:
        """Parse CORS headers from comma-separated string or list"""
        if isinstance(v, str):
            return [header.strip() for header in v.split(",")]
        return v

    def validate_on_startup(self) -> list[str]:
        """Validate required settings on startup. Returns list of errors."""
        errors = []

        # Check required fields based on environment
        if self.environment == "production":
            if self.jwt_secret_key == "your-secret-key-change-in-production":
                errors.append(
                    "JWT_SECRET_KEY must be set in production environment"
                )
            if not self.gemini_api_key:
                errors.append("GEMINI_API_KEY is required in production")

        # Validate database URL format
        if not self.database_url.startswith(("postgresql://", "postgres://")):
            errors.append(
                "DATABASE_URL must be a valid PostgreSQL connection string"
            )

        # Validate Redis URL format
        if not self.redis_url.startswith("redis://"):
            errors.append("REDIS_URL must be a valid Redis connection string")

        return errors


# Global settings instance
settings = Settings()

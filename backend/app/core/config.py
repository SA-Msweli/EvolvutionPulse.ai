"""Application configuration management"""

import os
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator, ValidationError


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    # Application
    app_name: str = Field(default="EvoPulse.ai Backend")
    app_version: str = Field(default="0.1.0")
    environment: str = Field(default="development")
    debug: bool = Field(default=True)

    # API
    api_version: str = Field(default="v1")
    api_base_url: str = Field(default="http://localhost:8000")

    # Server
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)

    # Database
    database_url: str = Field(
        default="postgresql://user:password@localhost:5432/evopulse",
    )
    database_pool_size: int = Field(default=20)
    database_max_overflow: int = Field(default=10)
    database_pool_recycle: int = Field(default=3600)

    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0")

    # JWT
    jwt_secret_key: str = Field(
        default="your-secret-key-change-in-production",
    )
    jwt_algorithm: str = Field(default="HS256")
    jwt_access_token_expire_minutes: int = Field(
        default=1440,  # 24 hours
    )
    jwt_refresh_token_expire_days: int = Field(
        default=7,
    )

    # Security
    bcrypt_rounds: int = Field(default=12)
    cors_origins: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:8000"],
    )
    cors_allow_credentials: bool = Field(default=True)
    cors_allow_methods: list[str] = Field(
        default=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    )
    cors_allow_headers: list[str] = Field(
        default=["*"],
    )

    # Rate Limiting
    rate_limit_enabled: bool = Field(default=True)
    rate_limit_requests_per_minute: int = Field(
        default=100,
    )

    # Gemini - Multiple API keys for different stages
    gemini_api_key: Optional[str] = Field(default=None)  # Fallback/default key
    gemini_api_key_goals: Optional[str] = Field(default=None)  # Goals stage
    gemini_api_key_plans: Optional[str] = Field(default=None)  # Plans stage
    gemini_api_key_tasks: Optional[str] = Field(default=None)  # Tasks stage
    gemini_api_key_progress: Optional[str] = Field(default=None)  # Progress stage
    gemini_api_key_coach: Optional[str] = Field(default=None)  # Coaching stage
    
    # Gemini - Model fallback chain (comma-separated)
    gemini_fallback_models: str = Field(
        default="gemini-3-pro-preview,gemini-3-flash-preview,gemini-2.5-flash,gemini-2.5-flash-lite"
    )

    # Opik
    opik_enabled: bool = Field(default=False)
    opik_api_key: Optional[str] = Field(default=None)
    opik_api_url: Optional[str] = Field(default=None)  # Optional for cloud-hosted Opik

    # Email
    email_enabled: bool = Field(default=False)
    email_from: str = Field(default="noreply@evopulse.ai")
    smtp_host: Optional[str] = Field(default=None)
    smtp_port: int = Field(default=587)
    smtp_user: Optional[str] = Field(default=None)
    smtp_password: Optional[str] = Field(default=None)

    # SMS
    sms_enabled: bool = Field(default=False)
    sms_provider: str = Field(default="twilio")  # twilio, aws_sns, etc.
    twilio_account_sid: Optional[str] = Field(default=None)
    twilio_auth_token: Optional[str] = Field(default=None)
    twilio_phone_number: Optional[str] = Field(default=None)

    # In-App Notifications
    in_app_enabled: bool = Field(default=True)

    # Logging
    log_level: str = Field(default="INFO")
    log_format: str = Field(default="json")

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: str | list) -> list:
        """Parse CORS origins from comma-separated string or list"""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v

    @field_validator("cors_allow_methods", mode="before")
    @classmethod
    def parse_cors_methods(cls, v: str | list) -> list:
        """Parse CORS methods from comma-separated string or list"""
        if isinstance(v, str):
            return [method.strip() for method in v.split(",")]
        return v

    @field_validator("cors_allow_headers", mode="before")
    @classmethod
    def parse_cors_headers(cls, v: str | list) -> list:
        """Parse CORS headers from comma-separated string or list"""
        if isinstance(v, str):
            return [header.strip() for header in v.split(",")]
        return v

    def validate_on_startup(self) -> list[str]:
        """
        Validate required settings on startup.

        Returns:
            list[str]: List of validation error messages. Empty list if all valid.

        Raises:
            RuntimeError: If critical validation errors are found.
        """
        errors = []

        # ====================================================================
        # ENVIRONMENT-SPECIFIC VALIDATION
        # ====================================================================
        if self.environment == "production":
            # JWT secret key must be changed in production
            if self.jwt_secret_key == "your-secret-key-change-in-production":
                errors.append(
                    "CRITICAL: JWT_SECRET_KEY must be changed from default in production. "
                    "Generate a strong random key: openssl rand -hex 32"
                )

            # Gemini API key is required for production
            if not self.gemini_api_key:
                errors.append(
                    "CRITICAL: GEMINI_API_KEY is required in production environment. "
                    "Get your key from: https://makersuite.google.com/app/apikey"
                )

            # Debug mode should be disabled in production
            if self.debug:
                errors.append(
                    "WARNING: DEBUG mode is enabled in production. " "Set DEBUG=false for security."
                )

        # ====================================================================
        # DATABASE VALIDATION
        # ====================================================================
        if not self.database_url:
            errors.append(
                "CRITICAL: DATABASE_URL is required. "
                "Format: postgresql+asyncpg://username:password@host:port/database (for async) "
                "or postgresql://username:password@host:port/database (for sync)"
            )
        elif not self.database_url.startswith(("postgresql://", "postgres://", "postgresql+asyncpg://", "postgresql+psycopg://")):
            errors.append(
                "CRITICAL: DATABASE_URL must be a valid PostgreSQL connection string. "
                f"Got: {self.database_url[:50]}... "
                "Expected format: postgresql+asyncpg://username:password@host:port/database (async) "
                "or postgresql://username:password@host:port/database (sync)"
            )

        # Validate database pool settings
        if self.database_pool_size < 1:
            errors.append(
                f"CRITICAL: DATABASE_POOL_SIZE must be >= 1, got {self.database_pool_size}"
            )

        if self.database_max_overflow < 0:
            errors.append(
                f"CRITICAL: DATABASE_MAX_OVERFLOW must be >= 0, got {self.database_max_overflow}"
            )

        # ====================================================================
        # REDIS VALIDATION
        # ====================================================================
        if not self.redis_url:
            errors.append(
                "CRITICAL: REDIS_URL is required. " "Format: redis://[password@]host:port/database"
            )
        elif not self.redis_url.startswith("redis://"):
            errors.append(
                "CRITICAL: REDIS_URL must be a valid Redis connection string. "
                f"Got: {self.redis_url[:50]}... "
                "Expected format: redis://[password@]host:port/database"
            )

        # ====================================================================
        # JWT VALIDATION
        # ====================================================================
        if self.jwt_algorithm not in ("HS256", "RS256"):
            errors.append(
                f"CRITICAL: JWT_ALGORITHM must be 'HS256' or 'RS256', got '{self.jwt_algorithm}'"
            )

        if self.jwt_access_token_expire_minutes < 1:
            errors.append(
                f"CRITICAL: JWT_ACCESS_TOKEN_EXPIRE_MINUTES must be >= 1, "
                f"got {self.jwt_access_token_expire_minutes}"
            )

        if self.jwt_refresh_token_expire_days < 1:
            errors.append(
                f"CRITICAL: JWT_REFRESH_TOKEN_EXPIRE_DAYS must be >= 1, "
                f"got {self.jwt_refresh_token_expire_days}"
            )

        # ====================================================================
        # SECURITY VALIDATION
        # ====================================================================
        if self.bcrypt_rounds < 10:
            errors.append(
                f"WARNING: BCRYPT_ROUNDS should be >= 10 for security, got {self.bcrypt_rounds}"
            )

        if self.bcrypt_rounds > 12:
            errors.append(f"WARNING: BCRYPT_ROUNDS > 12 may be slow, got {self.bcrypt_rounds}")

        if not self.cors_origins:
            errors.append(
                "CRITICAL: CORS_ORIGINS cannot be empty. " "Specify at least one allowed origin."
            )

        if not self.cors_allow_methods:
            errors.append(
                "CRITICAL: CORS_ALLOW_METHODS cannot be empty. "
                "Specify at least one allowed HTTP method."
            )

        # ====================================================================
        # RATE LIMITING VALIDATION
        # ====================================================================
        if self.rate_limit_requests_per_minute < 1:
            errors.append(
                f"CRITICAL: RATE_LIMIT_REQUESTS_PER_MINUTE must be >= 1, "
                f"got {self.rate_limit_requests_per_minute}"
            )

        # ====================================================================
        # OPIK VALIDATION
        # ====================================================================
        if self.opik_enabled and not self.opik_api_key:
            errors.append(
                "CRITICAL: OPIK_API_KEY is required when OPIK_ENABLED=true. "
                "Get your key from: https://www.comet.com/docs/opik/"
            )

        # ====================================================================
        # EMAIL VALIDATION
        # ====================================================================
        if self.email_enabled:
            if not self.smtp_host:
                errors.append("CRITICAL: SMTP_HOST is required when EMAIL_ENABLED=true")
            if not self.smtp_user:
                errors.append("CRITICAL: SMTP_USER is required when EMAIL_ENABLED=true")
            if not self.smtp_password:
                errors.append("CRITICAL: SMTP_PASSWORD is required when EMAIL_ENABLED=true")

        # ====================================================================
        # SMS VALIDATION
        # ====================================================================
        if self.sms_enabled:
            if self.sms_provider == "twilio":
                if not self.twilio_account_sid:
                    errors.append("CRITICAL: TWILIO_ACCOUNT_SID is required when SMS_ENABLED=true with Twilio")
                if not self.twilio_auth_token:
                    errors.append("CRITICAL: TWILIO_AUTH_TOKEN is required when SMS_ENABLED=true with Twilio")
                if not self.twilio_phone_number:
                    errors.append("CRITICAL: TWILIO_PHONE_NUMBER is required when SMS_ENABLED=true with Twilio")

        # ====================================================================
        # LOG LEVEL VALIDATION
        # ====================================================================
        valid_log_levels = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
        if self.log_level not in valid_log_levels:
            errors.append(
                f"CRITICAL: LOG_LEVEL must be one of {valid_log_levels}, " f"got '{self.log_level}'"
            )

        # ====================================================================
        # LOG FORMAT VALIDATION
        # ====================================================================
        valid_log_formats = ("json", "text")
        if self.log_format not in valid_log_formats:
            errors.append(
                f"CRITICAL: LOG_FORMAT must be one of {valid_log_formats}, "
                f"got '{self.log_format}'"
            )

        return errors

    def validate_and_raise(self) -> None:
        """
        Validate configuration and raise RuntimeError if there are critical errors.

        Raises:
            RuntimeError: If any critical validation errors are found.
        """
        errors = self.validate_on_startup()

        if errors:
            # Separate critical errors from warnings
            critical_errors = [e for e in errors if e.startswith("CRITICAL:")]
            warnings = [e for e in errors if e.startswith("WARNING:")]

            # Log warnings
            for warning in warnings:
                print(f"⚠️  {warning}")

            # Raise on critical errors
            if critical_errors:
                error_message = "Configuration validation failed:\n\n"
                for i, error in enumerate(critical_errors, 1):
                    error_message += f"{i}. {error}\n"
                error_message += "\nPlease check your .env file and try again."
                raise RuntimeError(error_message)


# Global settings instance
settings = Settings()

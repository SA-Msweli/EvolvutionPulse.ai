"""Unit tests for environment configuration"""

import pytest
import os
from unittest.mock import patch, MagicMock
from pydantic_settings import BaseSettings

from app.core.config import Settings


class TestSettingsDefaults:
    """Test default configuration values"""

    def test_default_app_name(self):
        """Test default application name"""
        settings = Settings()
        assert settings.app_name == "EvoPulse.ai Backend"

    def test_default_environment(self):
        """Test default environment is development"""
        settings = Settings()
        assert settings.environment == "development"

    def test_default_debug_enabled(self):
        """Test debug is enabled by default"""
        settings = Settings()
        assert settings.debug is True

    def test_default_port(self):
        """Test default port is 8000"""
        settings = Settings()
        assert settings.port == 8000

    def test_default_jwt_algorithm(self):
        """Test default JWT algorithm is HS256"""
        settings = Settings()
        assert settings.jwt_algorithm == "HS256"

    def test_default_bcrypt_rounds(self):
        """Test default bcrypt rounds is 12"""
        settings = Settings()
        assert settings.bcrypt_rounds == 12

    def test_default_rate_limit_enabled(self):
        """Test rate limiting is enabled by default"""
        settings = Settings()
        assert settings.rate_limit_enabled is True

    def test_default_rate_limit_requests(self):
        """Test default rate limit is 100 requests per minute"""
        settings = Settings()
        assert settings.rate_limit_requests_per_minute == 100


class TestSettingsParsing:
    """Test parsing of environment variables"""

    def test_parse_cors_origins_from_json(self):
        """Test parsing CORS origins from JSON list"""
        with patch.dict(os.environ, {
            "CORS_ORIGINS": '["http://localhost:3000","http://localhost:8000"]'
        }):
            settings = Settings()
            assert settings.cors_origins == [
                "http://localhost:3000",
                "http://localhost:8000"
            ]

    def test_parse_cors_origins_from_string(self):
        """Test parsing CORS origins from comma-separated string via validator"""
        # Test the field_validator directly
        settings = Settings()
        result = settings.parse_cors_origins("http://localhost:3000,http://localhost:8000")
        assert result == [
            "http://localhost:3000",
            "http://localhost:8000"
        ]

    def test_parse_cors_origins_with_spaces(self):
        """Test parsing CORS origins with spaces around commas"""
        settings = Settings()
        result = settings.parse_cors_origins("http://localhost:3000 , http://localhost:8000")
        assert result == [
            "http://localhost:3000",
            "http://localhost:8000"
        ]

    def test_parse_cors_methods_from_json(self):
        """Test parsing CORS methods from JSON list"""
        with patch.dict(os.environ, {
            "CORS_ALLOW_METHODS": '["GET","POST","PUT","DELETE"]'
        }):
            settings = Settings()
            assert settings.cors_allow_methods == ["GET", "POST", "PUT", "DELETE"]

    def test_parse_cors_methods_from_string(self):
        """Test parsing CORS methods from comma-separated string via validator"""
        settings = Settings()
        result = settings.parse_cors_methods("GET,POST,PUT,DELETE")
        assert result == ["GET", "POST", "PUT", "DELETE"]

    def test_parse_cors_headers_from_json(self):
        """Test parsing CORS headers from JSON list"""
        with patch.dict(os.environ, {
            "CORS_ALLOW_HEADERS": '["Content-Type","Authorization"]'
        }):
            settings = Settings()
            assert settings.cors_allow_headers == ["Content-Type", "Authorization"]

    def test_parse_cors_headers_from_string(self):
        """Test parsing CORS headers from comma-separated string via validator"""
        settings = Settings()
        result = settings.parse_cors_headers("Content-Type,Authorization")
        assert result == ["Content-Type", "Authorization"]


class TestValidationOnStartup:
    """Test environment validation on startup"""

    def test_validate_on_startup_returns_list(self):
        """Test validate_on_startup returns a list"""
        settings = Settings()
        errors = settings.validate_on_startup()
        assert isinstance(errors, list)

    def test_validate_production_jwt_secret_key(self):
        """Test JWT secret key validation in production"""
        with patch.dict(os.environ, {
            "ENVIRONMENT": "production",
            "JWT_SECRET_KEY": "your-secret-key-change-in-production"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("JWT_SECRET_KEY" in error for error in errors)

    def test_validate_production_gemini_api_key(self):
        """Test Gemini API key is required in production"""
        with patch.dict(os.environ, {
            "ENVIRONMENT": "production",
            "JWT_SECRET_KEY": "valid-secret-key-12345",
            "GEMINI_API_KEY": ""
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("GEMINI_API_KEY" in error for error in errors)

    def test_validate_database_url_format(self):
        """Test database URL format validation"""
        with patch.dict(os.environ, {
            "DATABASE_URL": "mysql://localhost/db"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("DATABASE_URL" in error for error in errors)

    def test_validate_redis_url_format(self):
        """Test Redis URL format validation"""
        with patch.dict(os.environ, {
            "REDIS_URL": "memcached://localhost:11211"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("REDIS_URL" in error for error in errors)

    def test_validate_jwt_algorithm(self):
        """Test JWT algorithm validation"""
        with patch.dict(os.environ, {
            "JWT_ALGORITHM": "RS512"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("JWT_ALGORITHM" in error for error in errors)

    def test_validate_jwt_access_token_expire_minutes(self):
        """Test JWT access token expiration validation"""
        with patch.dict(os.environ, {
            "JWT_ACCESS_TOKEN_EXPIRE_MINUTES": "0"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("JWT_ACCESS_TOKEN_EXPIRE_MINUTES" in error for error in errors)

    def test_validate_jwt_refresh_token_expire_days(self):
        """Test JWT refresh token expiration validation"""
        with patch.dict(os.environ, {
            "JWT_REFRESH_TOKEN_EXPIRE_DAYS": "0"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("JWT_REFRESH_TOKEN_EXPIRE_DAYS" in error for error in errors)

    def test_validate_bcrypt_rounds_minimum(self):
        """Test bcrypt rounds minimum validation"""
        with patch.dict(os.environ, {
            "BCRYPT_ROUNDS": "8"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("BCRYPT_ROUNDS" in error and "WARNING" in error for error in errors)

    def test_validate_bcrypt_rounds_maximum(self):
        """Test bcrypt rounds maximum validation"""
        with patch.dict(os.environ, {
            "BCRYPT_ROUNDS": "15"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("BCRYPT_ROUNDS" in error and "WARNING" in error for error in errors)

    def test_validate_cors_origins_not_empty(self):
        """Test CORS origins cannot be empty"""
        with patch.dict(os.environ, {
            "CORS_ORIGINS": "[]"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("CORS_ORIGINS" in error for error in errors)

    def test_validate_cors_methods_not_empty(self):
        """Test CORS methods cannot be empty"""
        with patch.dict(os.environ, {
            "CORS_ALLOW_METHODS": "[]"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("CORS_ALLOW_METHODS" in error for error in errors)

    def test_validate_rate_limit_requests_minimum(self):
        """Test rate limit requests minimum validation"""
        with patch.dict(os.environ, {
            "RATE_LIMIT_REQUESTS_PER_MINUTE": "0"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("RATE_LIMIT_REQUESTS_PER_MINUTE" in error for error in errors)

    def test_validate_opik_api_key_when_enabled(self):
        """Test Opik API key is required when Opik is enabled"""
        with patch.dict(os.environ, {
            "OPIK_ENABLED": "true",
            "OPIK_API_KEY": ""
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("OPIK_API_KEY" in error for error in errors)

    def test_validate_email_smtp_host_when_enabled(self):
        """Test SMTP host is required when email is enabled"""
        with patch.dict(os.environ, {
            "EMAIL_ENABLED": "true",
            "SMTP_HOST": ""
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("SMTP_HOST" in error for error in errors)

    def test_validate_email_smtp_user_when_enabled(self):
        """Test SMTP user is required when email is enabled"""
        with patch.dict(os.environ, {
            "EMAIL_ENABLED": "true",
            "SMTP_HOST": "smtp.gmail.com",
            "SMTP_USER": ""
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("SMTP_USER" in error for error in errors)

    def test_validate_email_smtp_password_when_enabled(self):
        """Test SMTP password is required when email is enabled"""
        with patch.dict(os.environ, {
            "EMAIL_ENABLED": "true",
            "SMTP_HOST": "smtp.gmail.com",
            "SMTP_USER": "user@gmail.com",
            "SMTP_PASSWORD": ""
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("SMTP_PASSWORD" in error for error in errors)

    def test_validate_log_level(self):
        """Test log level validation"""
        with patch.dict(os.environ, {
            "LOG_LEVEL": "INVALID"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("LOG_LEVEL" in error for error in errors)

    def test_validate_log_format(self):
        """Test log format validation"""
        with patch.dict(os.environ, {
            "LOG_FORMAT": "xml"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("LOG_FORMAT" in error for error in errors)

    def test_validate_database_pool_size_minimum(self):
        """Test database pool size minimum validation"""
        with patch.dict(os.environ, {
            "DATABASE_POOL_SIZE": "0"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("DATABASE_POOL_SIZE" in error for error in errors)

    def test_validate_database_max_overflow_minimum(self):
        """Test database max overflow minimum validation"""
        with patch.dict(os.environ, {
            "DATABASE_MAX_OVERFLOW": "-1"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            assert any("DATABASE_MAX_OVERFLOW" in error for error in errors)


class TestValidateAndRaise:
    """Test validate_and_raise method"""

    def test_validate_and_raise_no_errors(self):
        """Test validate_and_raise does not raise when no errors"""
        settings = Settings()
        # Should not raise
        settings.validate_and_raise()

    def test_validate_and_raise_raises_on_critical_error(self):
        """Test validate_and_raise raises RuntimeError on critical errors"""
        with patch.dict(os.environ, {
            "ENVIRONMENT": "production",
            "JWT_SECRET_KEY": "your-secret-key-change-in-production"
        }):
            settings = Settings()
            with pytest.raises(RuntimeError) as exc_info:
                settings.validate_and_raise()
            assert "Configuration validation failed" in str(exc_info.value)

    def test_validate_and_raise_error_message_format(self):
        """Test validate_and_raise error message includes helpful information"""
        with patch.dict(os.environ, {
            "ENVIRONMENT": "production",
            "JWT_SECRET_KEY": "your-secret-key-change-in-production",
            "GEMINI_API_KEY": ""
        }):
            settings = Settings()
            with pytest.raises(RuntimeError) as exc_info:
                settings.validate_and_raise()
            error_msg = str(exc_info.value)
            assert "Configuration validation failed" in error_msg
            assert "Please check your .env file" in error_msg


class TestValidConfigurationDevelopment:
    """Test valid configurations for development"""

    def test_valid_development_config(self):
        """Test valid development configuration"""
        with patch.dict(os.environ, {
            "ENVIRONMENT": "development",
            "DATABASE_URL": "postgresql://user:pass@localhost:5432/db",
            "REDIS_URL": "redis://localhost:6379/0"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            # Should have no critical errors
            critical_errors = [e for e in errors if e.startswith("CRITICAL:")]
            assert len(critical_errors) == 0


class TestValidConfigurationProduction:
    """Test valid configurations for production"""

    def test_valid_production_config(self):
        """Test valid production configuration"""
        with patch.dict(os.environ, {
            "ENVIRONMENT": "production",
            "DEBUG": "false",
            "JWT_SECRET_KEY": "valid-secret-key-12345",
            "GEMINI_API_KEY": "valid-api-key",
            "DATABASE_URL": "postgresql://user:pass@localhost:5432/db",
            "REDIS_URL": "redis://localhost:6379/0"
        }):
            settings = Settings()
            errors = settings.validate_on_startup()
            # Should have no critical errors
            critical_errors = [e for e in errors if e.startswith("CRITICAL:")]
            assert len(critical_errors) == 0

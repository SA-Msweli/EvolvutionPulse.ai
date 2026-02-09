"""Integration tests for authentication service

These tests use the real Docker PostgreSQL database to validate authentication logic.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse
"""

import pytest
from datetime import datetime, timezone, timedelta
from uuid import uuid4
import jwt

from app.services.auth_service import AuthService, AuthToken
from app.core.config import settings
from app.utils.database import db_manager


@pytest.fixture(scope="session", autouse=True)
async def initialize_db():
    """Initialize database connection for all tests"""
    try:
        await db_manager.initialize()
        is_healthy = await db_manager.health_check()
        if not is_healthy:
            raise RuntimeError("Database health check failed after initialization")
        yield
        await db_manager.close()
    except Exception as e:
        pytest.skip(f"Database initialization failed. Ensure Docker is running: {e}")


@pytest.fixture
async def db_session():
    """Get a database session for tests"""
    async for session in db_manager.get_session():
        yield session


@pytest.fixture
async def auth_service(db_session):
    """Create an auth service instance with real database"""
    return AuthService(db_session)


class TestAuthServicePasswordHashing:
    """Test password hashing functionality"""

    def test_hash_password_returns_string(self):
        """Test hash_password returns a string"""
        password = "TestPassword123"
        hashed = AuthService.hash_password(password)
        assert isinstance(hashed, str)
        assert len(hashed) > 0

    def test_hash_password_different_each_time(self):
        """Test hash_password produces different hashes for same password"""
        password = "TestPassword123"
        hash1 = AuthService.hash_password(password)
        hash2 = AuthService.hash_password(password)
        assert hash1 != hash2

    def test_verify_password_with_correct_password(self):
        """Test verify_password returns True for correct password"""
        password = "TestPassword123"
        hashed = AuthService.hash_password(password)
        assert AuthService.verify_password(password, hashed) is True

    def test_verify_password_with_incorrect_password(self):
        """Test verify_password returns False for incorrect password"""
        password = "TestPassword123"
        wrong_password = "WrongPassword123"
        hashed = AuthService.hash_password(password)
        assert AuthService.verify_password(wrong_password, hashed) is False

    def test_verify_password_case_sensitive(self):
        """Test verify_password is case sensitive"""
        password = "TestPassword123"
        hashed = AuthService.hash_password(password)
        assert AuthService.verify_password("testpassword123", hashed) is False


class TestAuthServiceTokenGeneration:
    """Test JWT token generation"""

    @pytest.mark.asyncio
    async def test_generate_access_token_returns_string(self, auth_service):
        """Test _generate_access_token returns a string"""
        user_id = uuid4()
        token = auth_service._generate_access_token(user_id)
        assert isinstance(token, str)
        assert len(token) > 0

    @pytest.mark.asyncio
    async def test_generate_access_token_is_valid_jwt(self, auth_service):
        """Test _generate_access_token produces valid JWT"""
        user_id = uuid4()
        token = auth_service._generate_access_token(user_id)
        
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        
        assert payload["sub"] == str(user_id)
        assert payload["type"] == "access"

    @pytest.mark.asyncio
    async def test_generate_refresh_token_returns_string(self, auth_service):
        """Test _generate_refresh_token returns a string"""
        user_id = uuid4()
        token = auth_service._generate_refresh_token(user_id)
        assert isinstance(token, str)
        assert len(token) > 0

    @pytest.mark.asyncio
    async def test_generate_refresh_token_is_valid_jwt(self, auth_service):
        """Test _generate_refresh_token produces valid JWT"""
        user_id = uuid4()
        token = auth_service._generate_refresh_token(user_id)
        
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        
        assert payload["sub"] == str(user_id)
        assert payload["type"] == "refresh"

    @pytest.mark.asyncio
    async def test_hash_token_returns_string(self, auth_service):
        """Test _hash_token returns a string"""
        token = "test_token_value"
        hashed = auth_service._hash_token(token)
        assert isinstance(hashed, str)
        assert len(hashed) == 64  # SHA256 hex digest is 64 chars

    @pytest.mark.asyncio
    async def test_hash_token_deterministic(self, auth_service):
        """Test _hash_token produces same hash for same token"""
        token = "test_token_value"
        hash1 = auth_service._hash_token(token)
        hash2 = auth_service._hash_token(token)
        assert hash1 == hash2


class TestAuthServiceAuthentication:
    """Test authentication functionality"""

    @pytest.mark.asyncio
    async def test_authenticate_with_correct_password(self, auth_service, db_session):
        """Test authenticate with correct password"""
        from app.models.user import User
        
        # Create user in database
        user = User(
            email="test@example.com",
            password_hash=AuthService.hash_password("TestPassword123"),
            name="Test User",
            email_verified=False,
        )
        db_session.add(user)
        await db_session.flush()
        
        # Authenticate
        auth_token = await auth_service.authenticate(
            user,
            "TestPassword123",
            ip_address="127.0.0.1",
            user_agent="Mozilla/5.0",
        )
        
        assert isinstance(auth_token, AuthToken)
        assert auth_token.access_token
        assert auth_token.refresh_token
        assert auth_token.token_type == "Bearer"
        assert auth_token.expires_in > 0

    @pytest.mark.asyncio
    async def test_authenticate_with_incorrect_password(self, auth_service, db_session):
        """Test authenticate with incorrect password raises error"""
        from app.models.user import User
        
        user = User(
            email="test@example.com",
            password_hash=AuthService.hash_password("TestPassword123"),
            name="Test User",
            email_verified=False,
        )
        db_session.add(user)
        await db_session.flush()
        
        with pytest.raises(ValueError, match="Invalid credentials"):
            await auth_service.authenticate(
                user,
                "WrongPassword123",
            )

    @pytest.mark.asyncio
    async def test_authenticate_creates_session(self, auth_service, db_session):
        """Test authenticate creates a session"""
        from app.models.user import User
        
        user = User(
            email="test@example.com",
            password_hash=AuthService.hash_password("TestPassword123"),
            name="Test User",
            email_verified=False,
        )
        db_session.add(user)
        await db_session.flush()
        
        auth_token = await auth_service.authenticate(
            user,
            "TestPassword123",
        )
        
        # Verify session was created
        session = await auth_service.session_repo.get_session_by_token_hash(
            auth_service._hash_token(auth_token.access_token)
        )
        assert session is not None
        assert session.user_id == user.id


class TestAuthServiceTokenValidation:
    """Test token validation"""

    @pytest.mark.asyncio
    async def test_validate_token_with_valid_token(self, auth_service, db_session):
        """Test validate_token with valid token"""
        from app.models.user import User
        
        user = User(
            email="test@example.com",
            password_hash=AuthService.hash_password("TestPassword123"),
            name="Test User",
            email_verified=False,
        )
        db_session.add(user)
        await db_session.flush()
        
        # Create token
        auth_token = await auth_service.authenticate(
            user,
            "TestPassword123",
        )
        
        # Validate token
        validated_user = await auth_service.validate_token(auth_token.access_token)
        assert validated_user is not None
        assert validated_user.id == user.id

    @pytest.mark.asyncio
    async def test_validate_token_with_invalid_token(self, auth_service):
        """Test validate_token with invalid token"""
        user = await auth_service.validate_token("invalid_token")
        assert user is None

    @pytest.mark.asyncio
    async def test_validate_token_with_expired_token(self, auth_service, db_session):
        """Test validate_token with expired token"""
        from app.models.user import User
        
        user = User(
            email="test@example.com",
            password_hash=AuthService.hash_password("TestPassword123"),
            name="Test User",
            email_verified=False,
        )
        db_session.add(user)
        await db_session.flush()
        
        # Create token
        auth_token = await auth_service.authenticate(
            user,
            "TestPassword123",
        )
        
        # Manually expire the session
        session = await auth_service.session_repo.get_session_by_token_hash(
            auth_service._hash_token(auth_token.access_token)
        )
        session.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
        await db_session.flush()
        
        # Validate token should fail
        validated_user = await auth_service.validate_token(auth_token.access_token)
        assert validated_user is None

    @pytest.mark.asyncio
    async def test_validate_token_with_refresh_token(self, auth_service, db_session):
        """Test validate_token rejects refresh tokens"""
        from app.models.user import User
        
        user = User(
            email="test@example.com",
            password_hash=AuthService.hash_password("TestPassword123"),
            name="Test User",
            email_verified=False,
        )
        db_session.add(user)
        await db_session.flush()
        
        # Create token
        auth_token = await auth_service.authenticate(
            user,
            "TestPassword123",
        )
        
        # Try to validate refresh token as access token
        validated_user = await auth_service.validate_token(auth_token.refresh_token)
        assert validated_user is None


class TestAuthServiceTokenRefresh:
    """Test token refresh functionality"""

    @pytest.mark.asyncio
    async def test_refresh_token_with_valid_refresh_token(self, auth_service, db_session):
        """Test refresh_token with valid refresh token"""
        from app.models.user import User
        
        user = User(
            email="test@example.com",
            password_hash=AuthService.hash_password("TestPassword123"),
            name="Test User",
            email_verified=False,
        )
        db_session.add(user)
        await db_session.flush()
        
        # Create initial token
        auth_token = await auth_service.authenticate(
            user,
            "TestPassword123",
        )
        
        # Refresh token
        new_auth_token = await auth_service.refresh_token(auth_token.refresh_token)
        
        assert new_auth_token is not None
        assert new_auth_token.access_token
        # Verify new token is valid and can be decoded
        payload = jwt.decode(
            new_auth_token.access_token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        assert payload["sub"] == str(user.id)
        assert payload["type"] == "access"

    @pytest.mark.asyncio
    async def test_refresh_token_with_invalid_token(self, auth_service):
        """Test refresh_token with invalid token"""
        new_auth_token = await auth_service.refresh_token("invalid_token")
        assert new_auth_token is None

    @pytest.mark.asyncio
    async def test_refresh_token_with_access_token(self, auth_service, db_session):
        """Test refresh_token rejects access tokens"""
        from app.models.user import User
        
        user = User(
            email="test@example.com",
            password_hash=AuthService.hash_password("TestPassword123"),
            name="Test User",
            email_verified=False,
        )
        db_session.add(user)
        await db_session.flush()
        
        # Create token
        auth_token = await auth_service.authenticate(
            user,
            "TestPassword123",
        )
        
        # Try to refresh with access token
        new_auth_token = await auth_service.refresh_token(auth_token.access_token)
        assert new_auth_token is None


class TestAuthServiceLogout:
    """Test logout functionality"""

    @pytest.mark.asyncio
    async def test_logout_with_valid_token(self, auth_service, db_session):
        """Test logout with valid token"""
        from app.models.user import User
        
        user = User(
            email="test@example.com",
            password_hash=AuthService.hash_password("TestPassword123"),
            name="Test User",
            email_verified=False,
        )
        db_session.add(user)
        await db_session.flush()
        
        # Create token
        auth_token = await auth_service.authenticate(
            user,
            "TestPassword123",
        )
        
        # Logout
        result = await auth_service.logout(auth_token.access_token)
        assert result is True
        
        # Verify session is deleted
        session = await auth_service.session_repo.get_session_by_token_hash(
            auth_service._hash_token(auth_token.access_token)
        )
        assert session is None

    @pytest.mark.asyncio
    async def test_logout_with_invalid_token(self, auth_service):
        """Test logout with invalid token"""
        result = await auth_service.logout("invalid_token")
        assert result is False


class TestAuthServiceGenerateToken:
    """Test token generation for admin/testing"""

    @pytest.mark.asyncio
    async def test_generate_token_creates_valid_tokens(self, auth_service, db_session):
        """Test generate_token creates valid tokens"""
        from app.models.user import User
        
        user = User(
            email="test@example.com",
            password_hash=AuthService.hash_password("TestPassword123"),
            name="Test User",
            email_verified=False,
        )
        db_session.add(user)
        await db_session.flush()
        
        auth_token = await auth_service.generate_token(user.id)
        
        assert auth_token.access_token
        assert auth_token.refresh_token
        assert auth_token.token_type == "Bearer"

    @pytest.mark.asyncio
    async def test_generate_token_creates_session(self, auth_service, db_session):
        """Test generate_token creates a session"""
        from app.models.user import User
        
        user = User(
            email="test@example.com",
            password_hash=AuthService.hash_password("TestPassword123"),
            name="Test User",
            email_verified=False,
        )
        db_session.add(user)
        await db_session.flush()
        
        auth_token = await auth_service.generate_token(user.id)
        
        # Verify session was created
        session = await auth_service.session_repo.get_session_by_token_hash(
            auth_service._hash_token(auth_token.access_token)
        )
        assert session is not None
        assert session.user_id == user.id

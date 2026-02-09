"""Integration tests for authentication routes

These tests use the real Docker PostgreSQL database to ensure production-like behavior.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse
"""

import pytest
from httpx import AsyncClient, ASGITransport
from fastapi import FastAPI
import uuid

from app.main import app
from app.utils.database import db_manager


@pytest.fixture(scope="session", autouse=True)
def initialize_db():
    """Initialize database connection for all tests"""
    import asyncio
    try:
        asyncio.run(db_manager.initialize())
        # Verify database is actually accessible
        is_healthy = asyncio.run(db_manager.health_check())
        if not is_healthy:
            raise RuntimeError("Database health check failed after initialization")
        yield
        asyncio.run(db_manager.close())
    except Exception as e:
        pytest.skip(f"Database initialization failed. Ensure Docker is running: {e}")


@pytest.fixture
async def client():
    """Create an async test client with real database connection"""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def unique_email():
    """Generate a unique email for each test to avoid conflicts"""
    return f"test-{uuid.uuid4().hex[:8]}@example.com"


class TestAuthRegister:
    """Test user registration endpoint"""

    @pytest.mark.asyncio
    async def test_register_with_valid_data(self, client, unique_email):
        """Test registration with valid data"""
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": unique_email,
                "password": "TestPassword123!",
                "name": "Test User",
            },
        )
        
        assert response.status_code == 201
        data = response.json()
        assert data["success"] is True
        assert data["data"]["user"]["email"] == unique_email
        assert data["data"]["user"]["name"] == "Test User"
        assert data["data"]["auth_token"]["access_token"]
        assert data["data"]["auth_token"]["refresh_token"]

    @pytest.mark.asyncio
    async def test_register_with_duplicate_email(self, client, unique_email):
        """Test registration with duplicate email"""
        # Register first user
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": unique_email,
                "password": "TestPassword123!",
                "name": "Test User",
            },
        )
        
        # Try to register with same email
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": unique_email,
                "password": "AnotherPassword123!",
                "name": "Another User",
            },
        )
        
        assert response.status_code == 409
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "RESOURCE_ALREADY_EXISTS"

    @pytest.mark.asyncio
    async def test_register_with_weak_password(self, client, unique_email):
        """Test registration with weak password"""
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": unique_email,
                "password": "weak",
                "name": "Test User",
            },
        )
        
        assert response.status_code == 400
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "VALIDATION_ERROR"

    @pytest.mark.asyncio
    async def test_register_with_invalid_email(self, client):
        """Test registration with invalid email"""
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "invalid-email",
                "password": "TestPassword123!",
                "name": "Test User",
            },
        )
        
        assert response.status_code == 400  # Pydantic validation error


class TestAuthLogin:
    """Test user login endpoint"""

    @pytest.mark.asyncio
    async def test_login_with_valid_credentials(self, client, unique_email):
        """Test login with valid credentials"""
        # Register user first
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": unique_email,
                "password": "TestPassword123!",
                "name": "Test User",
            },
        )
        
        # Login
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": unique_email,
                "password": "TestPassword123!",
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["user"]["email"] == unique_email
        assert data["data"]["auth_token"]["access_token"]

    @pytest.mark.asyncio
    async def test_login_with_invalid_password(self, client, unique_email):
        """Test login with invalid password"""
        # Register user first
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": unique_email,
                "password": "TestPassword123!",
                "name": "Test User",
            },
        )
        
        # Try to login with wrong password
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": unique_email,
                "password": "WrongPassword123!",
            },
        )
        
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "AUTH_INVALID_CREDENTIALS"

    @pytest.mark.asyncio
    async def test_login_with_nonexistent_user(self, client, unique_email):
        """Test login with nonexistent user"""
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": unique_email,
                "password": "TestPassword123!",
            },
        )
        
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "AUTH_INVALID_CREDENTIALS"


class TestAuthLogout:
    """Test user logout endpoint"""

    @pytest.mark.asyncio
    async def test_logout_with_valid_token(self, client, unique_email):
        """Test logout with valid token"""
        # Register and login
        register_response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": unique_email,
                "password": "TestPassword123!",
                "name": "Test User",
            },
        )
        
        token = register_response.json()["data"]["auth_token"]["access_token"]
        
        # Logout
        response = await client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {token}"},
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    @pytest.mark.asyncio
    async def test_logout_without_token(self, client):
        """Test logout without token"""
        response = await client.post("/api/v1/auth/logout")
        
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "AUTH_UNAUTHORIZED"

    @pytest.mark.asyncio
    async def test_logout_with_invalid_token(self, client):
        """Test logout with invalid token"""
        response = await client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": "Bearer invalid_token"},
        )
        
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False


class TestAuthRefresh:
    """Test token refresh endpoint"""

    @pytest.mark.asyncio
    async def test_refresh_with_valid_refresh_token(self, client, unique_email):
        """Test token refresh with valid refresh token"""
        # Register and login
        register_response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": unique_email,
                "password": "TestPassword123!",
                "name": "Test User",
            },
        )
        
        refresh_token = register_response.json()["data"]["auth_token"]["refresh_token"]
        
        # Refresh token
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["auth_token"]["access_token"]

    @pytest.mark.asyncio
    async def test_refresh_with_invalid_token(self, client):
        """Test token refresh with invalid token"""
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": "invalid_token"},
        )
        
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "AUTH_TOKEN_INVALID"


class TestAuthVerifyEmail:
    """Test email verification endpoint"""

    @pytest.mark.asyncio
    async def test_verify_email_endpoint_exists(self, client):
        """Test that verify email endpoint exists"""
        response = await client.post(
            "/api/v1/auth/verify-email",
            json={"token": "test_token"},
        )
        
        # Should return 200 (not yet implemented)
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True


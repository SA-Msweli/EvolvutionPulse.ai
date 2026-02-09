"""Integration tests for user routes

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

from app.api import auth, users
from app.utils.database import db_manager


@pytest.fixture(scope="session", autouse=True)
async def initialize_db():
    """Initialize database connection for all tests"""
    try:
        await db_manager.initialize()
        # Verify database is actually accessible
        is_healthy = await db_manager.health_check()
        if not is_healthy:
            raise RuntimeError("Database health check failed after initialization")
        yield
        await db_manager.close()
    except Exception as e:
        pytest.skip(f"Database initialization failed. Ensure Docker is running: {e}")


@pytest.fixture
async def db_session():
    """Get a database session for tests
    
    This fixture uses the real db_manager from the application,
    which connects to the Docker PostgreSQL database.
    """
    async for session in db_manager.get_session():
        yield session


@pytest.fixture
def test_app():
    """Create a test app with user routes"""
    from app.middleware.error_handler import register_error_handlers
    from app.middleware.response_wrapper import ResponseWrapperMiddleware
    from app.middleware.request_logger import RequestLoggingMiddleware
    from fastapi.middleware.cors import CORSMiddleware
    
    test_app = FastAPI()
    
    # Register error handlers (must be before middleware)
    register_error_handlers(test_app)
    
    # Add response wrapper middleware (must be early to wrap all responses)
    test_app.add_middleware(ResponseWrapperMiddleware)
    
    # Add CORS middleware
    test_app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Add request logging middleware
    test_app.add_middleware(RequestLoggingMiddleware)
    
    # Include routers
    test_app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
    test_app.include_router(users.router, prefix="/api/v1/users", tags=["users"])
    
    return test_app


@pytest.fixture
async def client(test_app):
    """Create an async test client with real database connection"""
    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def authenticated_client(client):
    """Create an authenticated test client
    
    Registers a new user and returns client with auth token in headers.
    """
    # Register and login
    register_response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "test@example.com",
            "password": "TestPassword123!",
            "name": "Test User",
        },
    )
    
    token = register_response.json()["data"]["auth_token"]["access_token"]
    
    # Create new client with auth header
    transport = ASGITransport(app=client._transport.app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"}
    ) as ac:
        yield ac


class TestGetCurrentUserProfile:
    """Test GET /api/v1/users/me endpoint"""

    @pytest.mark.asyncio
    async def test_get_profile_with_valid_token(self, authenticated_client):
        """Test getting user profile with valid token"""
        response = await authenticated_client.get("/api/v1/users/me")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["email"] == "test@example.com"
        assert data["data"]["name"] == "Test User"
        assert data["data"]["email_verified"] is False
        assert data["data"]["id"]
        assert data["data"]["created_at"]

    @pytest.mark.asyncio
    async def test_get_profile_without_token(self, client):
        """Test getting user profile without token"""
        response = await client.get("/api/v1/users/me")
        
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "AUTH_UNAUTHORIZED"

    @pytest.mark.asyncio
    async def test_get_profile_with_invalid_token(self, client):
        """Test getting user profile with invalid token"""
        response = await client.get(
            "/api/v1/users/me",
            headers={"Authorization": "Bearer invalid_token"},
        )
        
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "AUTH_TOKEN_INVALID"


class TestUpdateCurrentUserProfile:
    """Test PUT /api/v1/users/me endpoint"""

    @pytest.mark.asyncio
    async def test_update_profile_with_valid_data(self, authenticated_client):
        """Test updating user profile with valid data"""
        response = await authenticated_client.put(
            "/api/v1/users/me",
            json={
                "name": "Updated Name",
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["name"] == "Updated Name"
        assert data["data"]["email"] == "test@example.com"

    @pytest.mark.asyncio
    async def test_update_profile_with_new_email(self, authenticated_client):
        """Test updating user profile with new email"""
        response = await authenticated_client.put(
            "/api/v1/users/me",
            json={
                "email": "newemail@example.com",
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["email"] == "newemail@example.com"
        # Email should be unverified after change
        assert data["data"]["email_verified"] is False

    @pytest.mark.asyncio
    async def test_update_profile_with_both_fields(self, authenticated_client):
        """Test updating user profile with both name and email"""
        response = await authenticated_client.put(
            "/api/v1/users/me",
            json={
                "name": "Updated Name",
                "email": "newemail@example.com",
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["name"] == "Updated Name"
        assert data["data"]["email"] == "newemail@example.com"

    @pytest.mark.asyncio
    async def test_update_profile_with_duplicate_email(self, client):
        """Test updating user profile with email already in use"""
        # Register first user
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": "user1@example.com",
                "password": "TestPassword123!",
                "name": "User One",
            },
        )
        
        # Register second user
        register_response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "user2@example.com",
                "password": "TestPassword123!",
                "name": "User Two",
            },
        )
        
        token = register_response.json()["data"]["auth_token"]["access_token"]
        
        # Try to update second user's email to first user's email
        response = await client.put(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "email": "user1@example.com",
            },
        )
        
        assert response.status_code == 409
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "RESOURCE_ALREADY_EXISTS"

    @pytest.mark.asyncio
    async def test_update_profile_with_invalid_email(self, authenticated_client):
        """Test updating user profile with invalid email"""
        response = await authenticated_client.put(
            "/api/v1/users/me",
            json={
                "email": "invalid-email",
            },
        )
        
        assert response.status_code == 400
        data = response.json()
        assert data["success"] is False

    @pytest.mark.asyncio
    async def test_update_profile_without_token(self, client):
        """Test updating user profile without token"""
        response = await client.put(
            "/api/v1/users/me",
            json={
                "name": "Updated Name",
            },
        )
        
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "AUTH_UNAUTHORIZED"

    @pytest.mark.asyncio
    async def test_update_profile_with_invalid_token(self, client):
        """Test updating user profile with invalid token"""
        response = await client.put(
            "/api/v1/users/me",
            headers={"Authorization": "Bearer invalid_token"},
            json={
                "name": "Updated Name",
            },
        )
        
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "AUTH_TOKEN_INVALID"


class TestDeleteCurrentUserAccount:
    """Test DELETE /api/v1/users/me endpoint"""

    @pytest.mark.asyncio
    async def test_delete_account_with_valid_token(self, authenticated_client):
        """Test deleting user account with valid token"""
        response = await authenticated_client.delete("/api/v1/users/me")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["message"] == "Account deleted successfully"

    @pytest.mark.asyncio
    async def test_delete_account_without_token(self, client):
        """Test deleting user account without token"""
        response = await client.delete("/api/v1/users/me")
        
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "AUTH_UNAUTHORIZED"

    @pytest.mark.asyncio
    async def test_delete_account_with_invalid_token(self, client):
        """Test deleting user account with invalid token"""
        response = await client.delete(
            "/api/v1/users/me",
            headers={"Authorization": "Bearer invalid_token"},
        )
        
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "AUTH_TOKEN_INVALID"

    @pytest.mark.asyncio
    async def test_cannot_access_deleted_account(self, authenticated_client):
        """Test that deleted account cannot be accessed"""
        # Delete account
        await authenticated_client.delete("/api/v1/users/me")
        
        # Try to access profile
        response = await authenticated_client.get("/api/v1/users/me")
        
        # Should fail because user is soft deleted
        assert response.status_code == 404
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "RESOURCE_NOT_FOUND"

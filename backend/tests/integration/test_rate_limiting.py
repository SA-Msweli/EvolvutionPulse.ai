"""Integration tests for rate limiting

These tests validate that the rate limiting middleware is working correctly.
Tests use the real Docker PostgreSQL database and real HTTP requests.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse
- Rate limit: 100 requests per minute per user
"""

import pytest
import asyncio
import uuid
from fastapi.testclient import TestClient

from app.main import app
from app.utils.database import db_manager


@pytest.fixture(scope="session", autouse=True)
def initialize_db():
    """Initialize database connection for all tests"""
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


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Reset rate limiter before each test to avoid cross-test pollution"""
    # Each test creates its own TestClient, which gets its own middleware instance
    # So we don't need to reset anything - the rate limiter is fresh per test
    yield


@pytest.fixture
def client():
    """Create a test client with real database connection"""
    return TestClient(app)


@pytest.fixture
def unique_email():
    """Generate a unique email for each test to avoid conflicts"""
    return f"test-{uuid.uuid4().hex[:8]}@example.com"


@pytest.fixture
def authenticated_client(client, unique_email):
    """Create an authenticated test client
    
    Registers a new user and returns client with auth token in headers.
    """
    # Register user
    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": unique_email,
            "password": "TestPassword123!",
            "name": "Test User",
        },
    )
    
    assert register_response.status_code == 201
    token = register_response.json()["data"]["auth_token"]["access_token"]
    
    # Create new client with auth header
    client.headers = {"Authorization": f"Bearer {token}"}
    return client


class TestRateLimitEnforcement:
    """Test rate limiting enforcement with real requests"""

    def test_rate_limit_headers_present_in_response(self):
        """Test that rate limit headers are present in response
        
        Validates:
        - X-RateLimit-Limit: 100
        - X-RateLimit-Remaining: present and valid
        - X-RateLimit-Reset: Unix timestamp
        """
        client = TestClient(app)
        
        # Register user
        email = f"test-{uuid.uuid4().hex[:8]}@example.com"
        register_response = client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "TestPassword123!",
                "name": "Test User",
            },
        )
        assert register_response.status_code == 201
        token = register_response.json()["data"]["auth_token"]["access_token"]
        client.headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get("/api/v1/users/me")
        
        assert response.status_code == 200
        assert "X-RateLimit-Limit" in response.headers
        assert "X-RateLimit-Remaining" in response.headers
        assert "X-RateLimit-Reset" in response.headers
        
        # Verify header values are valid
        limit = int(response.headers["X-RateLimit-Limit"])
        remaining = int(response.headers["X-RateLimit-Remaining"])
        reset_time = int(response.headers["X-RateLimit-Reset"])
        
        assert limit == 100
        assert 0 <= remaining <= 100
        assert reset_time > 0

    def test_rate_limit_decrements_with_requests(self):
        """Test that rate limit remaining count decrements with each request"""
        client = TestClient(app)
        
        # Register user
        email = f"test-{uuid.uuid4().hex[:8]}@example.com"
        register_response = client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "TestPassword123!",
                "name": "Test User",
            },
        )
        assert register_response.status_code == 201
        token = register_response.json()["data"]["auth_token"]["access_token"]
        client.headers = {"Authorization": f"Bearer {token}"}
        
        # Make first request
        response1 = client.get("/api/v1/users/me")
        assert response1.status_code == 200
        remaining1 = int(response1.headers["X-RateLimit-Remaining"])
        
        # Make second request
        response2 = client.get("/api/v1/users/me")
        assert response2.status_code == 200
        remaining2 = int(response2.headers["X-RateLimit-Remaining"])
        
        # Remaining should decrease by 1
        assert remaining2 == remaining1 - 1

    def test_rate_limit_returns_429_when_exceeded(self):
        """Test that 429 Too Many Requests is returned when limit exceeded"""
        # Create a fresh client for this test
        test_client = TestClient(app)
        
        # Register a user to get an auth token
        email = f"ratelimit-{uuid.uuid4().hex[:8]}@example.com"
        register_response = test_client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "TestPassword123!",
                "name": "Rate Limit Test",
            },
        )
        assert register_response.status_code == 201
        token = register_response.json()["data"]["auth_token"]["access_token"]
        test_client.headers = {"Authorization": f"Bearer {token}"}
        
        # Make requests until we hit the limit (100 requests)
        # We'll make 101 requests, but do it more efficiently
        response = None
        for i in range(101):
            response = test_client.get("/api/v1/users/me")
            if response.status_code == 429:
                break
        
        # Should have hit the rate limit
        assert response.status_code == 429
        assert "Retry-After" in response.headers
        assert "X-RateLimit-Remaining" in response.headers
        
        # Verify error response structure
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "RATE_LIMIT_EXCEEDED"

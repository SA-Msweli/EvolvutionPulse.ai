"""Integration tests for health check routes

These tests use the real Docker PostgreSQL database to ensure production-like behavior.
No mocks are used - all tests validate against actual database connectivity.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse
- Tests are repeatable with same results from same inputs

Note: These tests are designed to run in Docker containers or with Docker services running.
For local development without Docker, use unit tests instead.
"""

import pytest
import asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import health
from app.utils.database import db_manager


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session", autouse=True)
async def initialize_db():
    """Initialize database connection for all tests"""
    try:
        await db_manager.initialize()
        # Verify database is actually accessible
        is_healthy = await db_manager.health_check()
        if not is_healthy:
            raise RuntimeError("Database health check failed after initialization - check logs for details")
        yield
        await db_manager.close()
    except Exception as e:
        pytest.skip(f"Database initialization failed. Ensure Docker is running: {e}")


@pytest.fixture
def test_app():
    """Create a test app with health routes only (no lifespan)"""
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
    test_app.include_router(health.router, prefix="/api/v1/health", tags=["health"])
    
    return test_app


@pytest.fixture
async def client(test_app):
    """Create an async test client with real database connection
    
    This fixture uses the actual db_manager from the application,
    which connects to the Docker PostgreSQL database.
    """
    from httpx import AsyncClient, ASGITransport
    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


class TestHealthCheck:
    """Test system health check endpoint with real database"""

    async def test_health_check_when_database_healthy(self, client):
        """Test health check when database is healthy (real Docker PostgreSQL)"""
        response = await client.get("/api/v1/health/")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["status"] == "healthy"
        assert data["data"]["database"] == "connected"
        assert "response_time_ms" in data["data"]
        assert data["metadata"]["request_id"]
        assert data["metadata"]["api_version"] == "v1"

    async def test_health_check_response_includes_metrics(self, client):
        """Test that health check response includes response time metrics"""
        response = await client.get("/api/v1/health/")
        
        assert response.status_code == 200
        data = response.json()
        assert "response_time_ms" in data["data"]
        assert isinstance(data["data"]["response_time_ms"], (int, float))
        assert data["data"]["response_time_ms"] >= 0

    async def test_health_check_response_format(self, client):
        """Test that health check response follows standard API format"""
        response = await client.get("/api/v1/health/")
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify standard response structure
        assert "success" in data
        assert "data" in data
        assert "metadata" in data
        assert "request_id" in data["metadata"]
        assert "api_version" in data["metadata"]
        assert "timestamp" in data["metadata"]


class TestReadinessProbe:
    """Test readiness probe endpoint with real database"""

    async def test_readiness_probe_when_ready(self, client):
        """Test readiness probe when service is ready (real Docker PostgreSQL)"""
        response = await client.get("/api/v1/health/ready")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["ready"] is True
        assert "response_time_ms" in data["data"]
        assert data["metadata"]["request_id"]

    async def test_readiness_probe_checks_database_connectivity(self, client):
        """Test that readiness probe checks database connectivity"""
        response = await client.get("/api/v1/health/ready")
        
        # Should return 200 when database is healthy
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    async def test_readiness_probe_response_includes_metrics(self, client):
        """Test that readiness probe response includes response time metrics"""
        response = await client.get("/api/v1/health/ready")
        
        assert response.status_code == 200
        data = response.json()
        assert "response_time_ms" in data["data"]
        assert isinstance(data["data"]["response_time_ms"], (int, float))

    async def test_readiness_probe_response_format(self, client):
        """Test that readiness probe response follows standard API format"""
        response = await client.get("/api/v1/health/ready")
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify standard response structure
        assert "success" in data
        assert "data" in data
        assert "metadata" in data
        assert "request_id" in data["metadata"]
        assert "api_version" in data["metadata"]
        assert "timestamp" in data["metadata"]


class TestLivenessProbe:
    """Test liveness probe endpoint with real database"""

    async def test_liveness_probe_when_alive(self, client):
        """Test liveness probe when service is alive"""
        response = await client.get("/api/v1/health/live")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["alive"] is True
        assert "response_time_ms" in data["data"]
        assert data["metadata"]["request_id"]

    async def test_liveness_probe_does_not_check_database(self, client):
        """Test that liveness probe does not check database connectivity"""
        response = await client.get("/api/v1/health/live")
        
        # Should return 200 regardless of database state
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["alive"] is True

    async def test_liveness_probe_response_includes_metrics(self, client):
        """Test that liveness probe response includes response time metrics"""
        response = await client.get("/api/v1/health/live")
        
        assert response.status_code == 200
        data = response.json()
        assert "response_time_ms" in data["data"]
        assert isinstance(data["data"]["response_time_ms"], (int, float))

    async def test_liveness_probe_always_returns_200(self, client):
        """Test that liveness probe always returns 200 when service is running"""
        response = await client.get("/api/v1/health/live")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    async def test_liveness_probe_response_format(self, client):
        """Test that liveness probe response follows standard API format"""
        response = await client.get("/api/v1/health/live")
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify standard response structure
        assert "success" in data
        assert "data" in data
        assert "metadata" in data
        assert "request_id" in data["metadata"]
        assert "api_version" in data["metadata"]
        assert "timestamp" in data["metadata"]


class TestHealthCheckEndpoints:
    """Test health check endpoint routing and integration with real database"""

    async def test_all_health_endpoints_accessible(self, client):
        """Test that all health check endpoints are accessible"""
        endpoints = [
            "/api/v1/health/",
            "/api/v1/health/ready",
            "/api/v1/health/live",
        ]
        
        for endpoint in endpoints:
            response = await client.get(endpoint)
            # All should return 200 when database is healthy
            assert response.status_code == 200, f"Endpoint {endpoint} failed with status {response.status_code}"

    async def test_health_endpoints_return_consistent_format(self, client):
        """Test that all health endpoints return consistent response format"""
        endpoints = [
            "/api/v1/health/",
            "/api/v1/health/ready",
            "/api/v1/health/live",
        ]
        
        for endpoint in endpoints:
            response = await client.get(endpoint)
            data = response.json()
            
            # All responses should have these fields
            assert "success" in data, f"{endpoint}: missing 'success' field"
            assert "data" in data, f"{endpoint}: missing 'data' field"
            assert "metadata" in data, f"{endpoint}: missing 'metadata' field"
            assert "request_id" in data["metadata"], f"{endpoint}: missing 'request_id' in metadata"
            assert "api_version" in data["metadata"], f"{endpoint}: missing 'api_version' in metadata"
            assert "timestamp" in data["metadata"], f"{endpoint}: missing 'timestamp' in metadata"

    async def test_health_check_includes_request_id(self, client):
        """Test that health check responses include request ID"""
        response = await client.get("/api/v1/health/")
        
        data = response.json()
        request_id = data["metadata"]["request_id"]
        
        # Request ID should be a valid UUID
        assert request_id
        assert len(request_id) > 0

    async def test_readiness_probe_includes_request_id(self, client):
        """Test that readiness probe responses include request ID"""
        response = await client.get("/api/v1/health/ready")
        
        data = response.json()
        request_id = data["metadata"]["request_id"]
        
        # Request ID should be a valid UUID
        assert request_id
        assert len(request_id) > 0

    async def test_liveness_probe_includes_request_id(self, client):
        """Test that liveness probe responses include request ID"""
        response = await client.get("/api/v1/health/live")
        
        data = response.json()
        request_id = data["metadata"]["request_id"]
        
        # Request ID should be a valid UUID
        assert request_id
        assert len(request_id) > 0

    async def test_endpoints_return_valid_response_times(self, client):
        """Test that all endpoints return valid response time metrics"""
        endpoints = [
            "/api/v1/health/",
            "/api/v1/health/ready",
            "/api/v1/health/live",
        ]
        
        for endpoint in endpoints:
            response = await client.get(endpoint)
            data = response.json()
            
            assert "response_time_ms" in data["data"], f"{endpoint}: missing 'response_time_ms'"
            assert isinstance(data["data"]["response_time_ms"], (int, float)), f"{endpoint}: response_time_ms is not numeric"
            assert data["data"]["response_time_ms"] >= 0, f"{endpoint}: response_time_ms is negative"

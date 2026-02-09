"""Property-based tests for health check endpoints

This module contains property-based tests that validate universal correctness
properties of the health check system across many generated inputs.

**IMPORTANT: All tests use real Docker PostgreSQL database - NO MOCKS ALLOWED**

Property 7: Health Check Consistency
**Validates: Requirements 5.1, 5.3**

For any health check call when database is available, response should include 
status "healthy" with 200 OK and consistent response structure.
"""

import pytest
from hypothesis import given, strategies as st, settings, HealthCheck
from fastapi import status
from fastapi.testclient import TestClient
from datetime import datetime

from app.main import app


@pytest.mark.integration
class TestHealthCheckConsistency:
    """Property 7: Health Check Consistency
    
    **Validates: Requirements 5.1, 5.3**
    
    For any health check call when database is available, response should include 
    status "healthy" with 200 OK and consistent response structure.
    
    **IMPORTANT: These tests use the real FastAPI app with real database connection**
    """

    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup test client with real app"""
        self.client = TestClient(app)
        yield

    def test_health_check_response_structure(self):
        """Test health check response has required structure
        
        When calling GET /api/v1/health, the response should include:
        - success: true
        - data: object with status, database, response_time_ms
        - error: null
        - metadata: object with request_id, api_version, timestamp
        """
        response = self.client.get("/api/v1/health")
        
        # Should return 200 OK
        assert response.status_code == status.HTTP_200_OK
        
        data = response.json()
        
        # Verify response structure
        assert "success" in data
        assert "data" in data
        assert "error" in data
        assert "metadata" in data
        
        # Verify success response
        assert data["success"] is True
        assert data["error"] is None
        
        # Verify data structure
        assert data["data"] is not None
        assert "status" in data["data"]
        assert "database" in data["data"]
        assert "response_time_ms" in data["data"]
        
        # Verify metadata structure
        assert data["metadata"] is not None
        assert "request_id" in data["metadata"]
        assert "api_version" in data["metadata"]
        assert "timestamp" in data["metadata"]

    def test_health_check_status_value(self):
        """Test health check returns correct status value
        
        When database is available, status should be "healthy"
        """
        response = self.client.get("/api/v1/health")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        # Status should be "healthy"
        assert data["data"]["status"] == "healthy"
        assert data["data"]["database"] == "connected"

    def test_health_check_response_time_is_numeric(self):
        """Test health check response_time_ms is numeric
        
        The response_time_ms field should be a number representing milliseconds
        """
        response = self.client.get("/api/v1/health")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        # response_time_ms should be numeric and positive
        assert isinstance(data["data"]["response_time_ms"], (int, float))
        assert data["data"]["response_time_ms"] >= 0

    def test_health_check_request_id_format(self):
        """Test health check request_id has correct format
        
        Request ID should be a string starting with "req-"
        """
        response = self.client.get("/api/v1/health")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        request_id = data["metadata"]["request_id"]
        assert isinstance(request_id, str)
        assert request_id.startswith("req-")
        assert len(request_id) > 4

    def test_health_check_timestamp_is_valid(self):
        """Test health check timestamp is valid ISO format
        
        Timestamp should be a valid ISO 8601 datetime string
        """
        response = self.client.get("/api/v1/health")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        timestamp_str = data["metadata"]["timestamp"]
        assert isinstance(timestamp_str, str)
        
        # Should be parseable as ISO format
        try:
            datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
        except ValueError:
            pytest.fail(f"Invalid timestamp format: {timestamp_str}")

    def test_health_check_api_version_present(self):
        """Test health check includes api_version
        
        API version should be present in metadata
        """
        response = self.client.get("/api/v1/health")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert "api_version" in data["metadata"]
        assert isinstance(data["metadata"]["api_version"], str)
        assert len(data["metadata"]["api_version"]) > 0

    @given(
        call_count=st.integers(min_value=1, max_value=10)
    )
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_health_check_consistency_across_calls(self, call_count):
        """Property: Health check responses are consistent across multiple calls
        
        For any number of consecutive health check calls, all responses should:
        - Have status 200 OK
        - Have success=true
        - Have status="healthy"
        - Have database="connected"
        - Have valid metadata
        """
        for _ in range(call_count):
            response = self.client.get("/api/v1/health")
            
            assert response.status_code == status.HTTP_200_OK
            data = response.json()
            
            # Verify consistency
            assert data["success"] is True
            assert data["error"] is None
            assert data["data"]["status"] == "healthy"
            assert data["data"]["database"] == "connected"
            assert data["metadata"]["request_id"] is not None
            assert data["metadata"]["api_version"] is not None
            assert data["metadata"]["timestamp"] is not None

    def test_readiness_probe_response_structure(self):
        """Test readiness probe response has required structure
        
        When calling GET /api/v1/health/ready, the response should include:
        - success: true
        - data: object with ready, response_time_ms
        - error: null
        - metadata: object with request_id, api_version, timestamp
        """
        response = self.client.get("/api/v1/health/ready")
        
        # Should return 200 OK
        assert response.status_code == status.HTTP_200_OK
        
        data = response.json()
        
        # Verify response structure
        assert "success" in data
        assert "data" in data
        assert "error" in data
        assert "metadata" in data
        
        # Verify success response
        assert data["success"] is True
        assert data["error"] is None
        
        # Verify data structure
        assert data["data"] is not None
        assert "ready" in data["data"]
        assert "response_time_ms" in data["data"]
        
        # Verify metadata structure
        assert data["metadata"] is not None
        assert "request_id" in data["metadata"]
        assert "api_version" in data["metadata"]
        assert "timestamp" in data["metadata"]

    def test_readiness_probe_ready_value(self):
        """Test readiness probe returns correct ready value
        
        When service is ready, ready should be true
        """
        response = self.client.get("/api/v1/health/ready")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        # ready should be true
        assert data["data"]["ready"] is True

    def test_readiness_probe_response_time_is_numeric(self):
        """Test readiness probe response_time_ms is numeric
        
        The response_time_ms field should be a number representing milliseconds
        """
        response = self.client.get("/api/v1/health/ready")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        # response_time_ms should be numeric and positive
        assert isinstance(data["data"]["response_time_ms"], (int, float))
        assert data["data"]["response_time_ms"] >= 0

    @given(
        call_count=st.integers(min_value=1, max_value=10)
    )
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_readiness_probe_consistency_across_calls(self, call_count):
        """Property: Readiness probe responses are consistent across multiple calls
        
        For any number of consecutive readiness probe calls, all responses should:
        - Have status 200 OK
        - Have success=true
        - Have ready=true
        - Have valid metadata
        """
        for _ in range(call_count):
            response = self.client.get("/api/v1/health/ready")
            
            assert response.status_code == status.HTTP_200_OK
            data = response.json()
            
            # Verify consistency
            assert data["success"] is True
            assert data["error"] is None
            assert data["data"]["ready"] is True
            assert data["metadata"]["request_id"] is not None
            assert data["metadata"]["api_version"] is not None
            assert data["metadata"]["timestamp"] is not None

    def test_health_check_and_readiness_probe_consistency(self):
        """Test health check and readiness probe are consistent
        
        When both endpoints are called, they should both indicate system is healthy/ready
        """
        health_response = self.client.get("/api/v1/health")
        readiness_response = self.client.get("/api/v1/health/ready")
        
        assert health_response.status_code == status.HTTP_200_OK
        assert readiness_response.status_code == status.HTTP_200_OK
        
        health_data = health_response.json()
        readiness_data = readiness_response.json()
        
        # Both should indicate system is healthy/ready
        assert health_data["data"]["status"] == "healthy"
        assert readiness_data["data"]["ready"] is True
        
        # Both should have valid metadata
        assert health_data["metadata"]["request_id"] is not None
        assert readiness_data["metadata"]["request_id"] is not None

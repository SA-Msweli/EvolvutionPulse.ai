"""Unit tests for request logging middleware"""

import pytest
import time
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from fastapi.responses import JSONResponse

from app.middleware.request_logger import RequestLoggingMiddleware
from app.utils.logger import Logger


# Create a test app with the middleware
app_for_testing = FastAPI()
app_for_testing.add_middleware(RequestLoggingMiddleware)


@app_for_testing.get("/test")
async def endpoint_get():
    """Test endpoint"""
    return {"message": "success"}


@app_for_testing.post("/test-post")
async def endpoint_post():
    """Test POST endpoint"""
    return {"message": "created"}


@app_for_testing.get("/test-error")
async def endpoint_error():
    """Test endpoint that raises error"""
    raise ValueError("Test error")


@app_for_testing.get("/test-status/{code}")
async def endpoint_status(code: int):
    """Test endpoint that returns specific status code"""
    return JSONResponse(status_code=code, content={"status": code})


@app_for_testing.get("/test-state")
async def endpoint_state(request: Request):
    """Test endpoint that accesses request state"""
    request_id = request.state.request_id
    return {"request_id": request_id}


@app_for_testing.get("/test-slow")
async def endpoint_slow():
    """Test endpoint that takes time"""
    time.sleep(0.1)
    return {"message": "slow"}


class TestRequestLoggingMiddleware:
    """Test request logging middleware"""

    @pytest.fixture
    def client(self):
        """Create test client"""
        return TestClient(app_for_testing)

    def test_middleware_adds_request_id_header(self, client):
        """Test middleware adds request ID to response headers"""
        response = client.get("/test")
        
        assert response.status_code == 200
        assert "X-Request-ID" in response.headers
        assert response.headers["X-Request-ID"].startswith("req-")

    def test_middleware_request_id_is_unique(self, client):
        """Test middleware generates unique request IDs"""
        response1 = client.get("/test")
        response2 = client.get("/test")
        
        request_id_1 = response1.headers["X-Request-ID"]
        request_id_2 = response2.headers["X-Request-ID"]
        
        assert request_id_1 != request_id_2

    def test_middleware_stores_request_id_in_state(self, client):
        """Test middleware stores request ID in request state"""
        response = client.get("/test-state")
        
        assert response.status_code == 200
        data = response.json()
        assert "request_id" in data
        assert data["request_id"].startswith("req-")

    def test_middleware_response_still_works(self, client):
        """Test middleware doesn't break response"""
        response = client.get("/test")
        
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "success"

    def test_middleware_preserves_response_content(self, client):
        """Test middleware preserves response content"""
        response = client.post("/test-post")
        
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "created"

    def test_middleware_preserves_status_codes(self, client):
        """Test middleware preserves different status codes"""
        response = client.get("/test-status/201")
        assert response.status_code == 201
        
        response = client.get("/test-status/204")
        assert response.status_code == 204

    def test_middleware_handles_get_requests(self, client):
        """Test middleware handles GET requests"""
        response = client.get("/test")
        assert response.status_code == 200
        assert "X-Request-ID" in response.headers

    def test_middleware_handles_post_requests(self, client):
        """Test middleware handles POST requests"""
        response = client.post("/test-post")
        assert response.status_code == 200
        assert "X-Request-ID" in response.headers

    def test_middleware_handles_errors(self, client):
        """Test middleware handles error requests"""
        with pytest.raises(ValueError):
            response = client.get("/test-error")

    def test_middleware_request_id_format(self, client):
        """Test middleware generates properly formatted request IDs"""
        response = client.get("/test")
        request_id = response.headers["X-Request-ID"]
        
        # Should start with "req-"
        assert request_id.startswith("req-")
        # Should have reasonable length (req- + uuid)
        assert len(request_id) > 10

    def test_middleware_multiple_requests_have_different_ids(self, client):
        """Test middleware generates different IDs for multiple requests"""
        ids = set()
        for _ in range(10):
            response = client.get("/test")
            ids.add(response.headers["X-Request-ID"])
        
        # All 10 requests should have unique IDs
        assert len(ids) == 10

    def test_middleware_request_id_persists_in_state(self, client):
        """Test middleware request ID is accessible in request state"""
        response = client.get("/test-state")
        data = response.json()
        request_id_from_state = data["request_id"]
        
        # Should be a valid request ID
        assert request_id_from_state.startswith("req-")
        assert len(request_id_from_state) > 10

    def test_middleware_response_time_is_reasonable(self, client):
        """Test middleware doesn't add excessive overhead"""
        start = time.time()
        response = client.get("/test")
        elapsed = (time.time() - start) * 1000  # Convert to ms
        
        # Should complete in reasonable time (< 100ms for simple endpoint)
        assert elapsed < 100
        assert response.status_code == 200

    def test_middleware_handles_slow_requests(self, client):
        """Test middleware properly times slow requests"""
        response = client.get("/test-slow")
        
        assert response.status_code == 200
        assert "X-Request-ID" in response.headers

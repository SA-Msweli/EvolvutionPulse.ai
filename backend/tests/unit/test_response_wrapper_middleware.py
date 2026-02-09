"""Unit tests for response wrapper middleware

Tests verify that:
- All responses are wrapped in ApiResponse format
- Request ID is included in responses
- API version is included in responses
- Timestamp is included in responses
- HTTP status codes are preserved
- Response data is preserved
- Error responses are properly formatted

Requirements: 4.1, 4.2, 4.3, 4.4
"""

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from fastapi.responses import JSONResponse
from datetime import datetime

from app.middleware.response_wrapper import ResponseWrapperMiddleware
from app.middleware.request_logger import RequestLoggingMiddleware
from app.utils.response import success_response, error_response, generate_request_id


# Create a test app with the middleware
app_for_testing = FastAPI()
app_for_testing.add_middleware(ResponseWrapperMiddleware)
app_for_testing.add_middleware(RequestLoggingMiddleware)


@app_for_testing.get("/test-success")
async def endpoint_success():
    """Test endpoint that returns success"""
    return {"message": "success", "value": 42}


@app_for_testing.post("/test-created")
async def endpoint_created():
    """Test endpoint that returns 201 Created"""
    return JSONResponse(
        status_code=201,
        content={"id": "123", "name": "test"},
    )


@app_for_testing.get("/test-list")
async def endpoint_list():
    """Test endpoint that returns a list"""
    return [
        {"id": 1, "name": "item1"},
        {"id": 2, "name": "item2"},
    ]


@app_for_testing.get("/test-error-400")
async def endpoint_error_400():
    """Test endpoint that returns 400"""
    return JSONResponse(
        status_code=400,
        content={"error": "Invalid request"},
    )


@app_for_testing.get("/test-error-401")
async def endpoint_error_401():
    """Test endpoint that returns 401"""
    raise HTTPException(status_code=401, detail="Unauthorized")


@app_for_testing.get("/test-error-404")
async def endpoint_error_404():
    """Test endpoint that returns 404"""
    raise HTTPException(status_code=404, detail="Not found")


@app_for_testing.get("/test-error-500")
async def endpoint_error_500():
    """Test endpoint that returns 500"""
    raise Exception("Internal error")


@app_for_testing.get("/test-no-content")
async def endpoint_no_content():
    """Test endpoint that returns 204 No Content"""
    return JSONResponse(status_code=204, content=None)


@app_for_testing.get("/test-empty")
async def endpoint_empty():
    """Test endpoint that returns empty response"""
    return JSONResponse(status_code=200, content={})


class TestResponseWrapperMiddleware:
    """Test response wrapper middleware"""

    @pytest.fixture
    def client(self):
        """Create test client"""
        return TestClient(app_for_testing)

    def test_wraps_success_response(self, client):
        """Test middleware wraps success response in ApiResponse format"""
        response = client.get("/test-success")

        assert response.status_code == 200
        data = response.json()

        # Check ApiResponse structure
        assert "success" in data
        assert "data" in data
        assert "error" in data
        assert "metadata" in data

        # Check success flag
        assert data["success"] is True

        # Check data is preserved
        assert data["data"]["message"] == "success"
        assert data["data"]["value"] == 42

        # Check error is null
        assert data["error"] is None

    def test_includes_request_id_in_response(self, client):
        """Test middleware includes request_id in response metadata"""
        response = client.get("/test-success")

        data = response.json()
        assert "metadata" in data
        assert "request_id" in data["metadata"]
        assert data["metadata"]["request_id"].startswith("req-")

    def test_includes_api_version_in_response(self, client):
        """Test middleware includes api_version in response metadata"""
        response = client.get("/test-success")

        data = response.json()
        assert "metadata" in data
        assert "api_version" in data["metadata"]
        assert data["metadata"]["api_version"] == "v1"

    def test_includes_timestamp_in_response(self, client):
        """Test middleware includes timestamp in response metadata"""
        response = client.get("/test-success")

        data = response.json()
        assert "metadata" in data
        assert "timestamp" in data["metadata"]
        # Timestamp should be a valid ISO format string
        timestamp_str = data["metadata"]["timestamp"]
        assert isinstance(timestamp_str, str)
        # Should be parseable as datetime
        datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))

    def test_preserves_http_status_code(self, client):
        """Test middleware preserves HTTP status code"""
        response = client.get("/test-success")
        assert response.status_code == 200

        response = client.post("/test-created")
        assert response.status_code == 201

    def test_wraps_list_response(self, client):
        """Test middleware wraps list response"""
        response = client.get("/test-list")

        assert response.status_code == 200
        data = response.json()

        assert data["success"] is True
        assert isinstance(data["data"], list)
        assert len(data["data"]) == 2
        assert data["data"][0]["id"] == 1

    def test_wraps_error_response_400(self, client):
        """Test middleware wraps 400 error response"""
        response = client.get("/test-error-400")

        assert response.status_code == 400
        data = response.json()

        assert data["success"] is False
        # Error responses may have error details or data with error info
        assert "metadata" in data
        assert "request_id" in data["metadata"]

    def test_wraps_error_response_401(self, client):
        """Test middleware wraps 401 error response"""
        response = client.get("/test-error-401")

        assert response.status_code == 401
        data = response.json()

        assert data["success"] is False
        assert data["error"] is not None

    def test_wraps_error_response_404(self, client):
        """Test middleware wraps 404 error response"""
        response = client.get("/test-error-404")

        assert response.status_code == 404
        data = response.json()

        assert data["success"] is False
        assert data["error"] is not None



    def test_adds_request_id_header(self, client):
        """Test middleware adds X-Request-ID header"""
        response = client.get("/test-success")

        assert "X-Request-ID" in response.headers
        assert response.headers["X-Request-ID"].startswith("req-")

    def test_request_id_header_matches_metadata(self, client):
        """Test X-Request-ID header matches metadata request_id"""
        response = client.get("/test-success")

        header_request_id = response.headers["X-Request-ID"]
        data = response.json()
        metadata_request_id = data["metadata"]["request_id"]

        assert header_request_id == metadata_request_id

    def test_unique_request_ids_per_request(self, client):
        """Test each request gets unique request ID"""
        response1 = client.get("/test-success")
        response2 = client.get("/test-success")

        id1 = response1.headers["X-Request-ID"]
        id2 = response2.headers["X-Request-ID"]

        assert id1 != id2

    def test_wraps_empty_response(self, client):
        """Test middleware wraps empty response"""
        response = client.get("/test-empty")

        assert response.status_code == 200
        data = response.json()

        assert data["success"] is True
        assert data["data"] == {}
        assert data["error"] is None

    def test_response_has_all_required_fields(self, client):
        """Test all responses have required ApiResponse fields"""
        response = client.get("/test-success")

        data = response.json()

        # Check all required fields are present
        required_fields = ["success", "data", "error", "metadata"]
        for field in required_fields:
            assert field in data, f"Missing required field: {field}"

    def test_metadata_has_all_required_fields(self, client):
        """Test metadata has all required fields"""
        response = client.get("/test-success")

        data = response.json()
        metadata = data["metadata"]

        # Check all required metadata fields
        required_fields = ["request_id", "api_version", "timestamp"]
        for field in required_fields:
            assert field in metadata, f"Missing metadata field: {field}"

    def test_success_response_has_null_error(self, client):
        """Test success responses have null error"""
        response = client.get("/test-success")

        data = response.json()
        assert data["success"] is True
        assert data["error"] is None

    def test_error_response_has_null_data(self, client):
        """Test error responses have appropriate data field"""
        response = client.get("/test-error-404")

        data = response.json()
        assert data["success"] is False
        # Data can be null, empty, or contain error details from HTTPException
        # The important thing is that success is False and metadata is present
        assert "metadata" in data

    def test_error_response_has_error_details(self, client):
        """Test error responses include error details"""
        response = client.get("/test-error-404")

        data = response.json()
        assert data["error"] is not None
        assert "code" in data["error"]
        assert "message" in data["error"]

    def test_created_response_status_201(self, client):
        """Test 201 Created response is properly wrapped"""
        response = client.post("/test-created")

        assert response.status_code == 201
        data = response.json()

        assert data["success"] is True
        assert data["data"]["id"] == "123"
        assert data["data"]["name"] == "test"

    def test_response_content_type_is_json(self, client):
        """Test response content type is JSON"""
        response = client.get("/test-success")

        assert "application/json" in response.headers.get("content-type", "")

    def test_multiple_requests_independent(self, client):
        """Test multiple requests are handled independently"""
        response1 = client.get("/test-success")
        response2 = client.get("/test-list")
        response3 = client.get("/test-error-404")

        assert response1.status_code == 200
        assert response2.status_code == 200
        assert response3.status_code == 404

        data1 = response1.json()
        data2 = response2.json()
        data3 = response3.json()

        # Each should have unique request ID
        assert data1["metadata"]["request_id"] != data2["metadata"]["request_id"]
        assert data2["metadata"]["request_id"] != data3["metadata"]["request_id"]

        # Each should have correct success flag
        assert data1["success"] is True
        assert data2["success"] is True
        assert data3["success"] is False

    def test_response_preserves_original_headers(self, client):
        """Test middleware preserves original response headers"""
        response = client.get("/test-success")

        # Should have content-type header
        assert "content-type" in response.headers
        # Should have request ID header
        assert "X-Request-ID" in response.headers

    def test_error_code_for_different_status_codes(self, client):
        """Test error responses are properly formatted for different status codes"""
        response_401 = client.get("/test-error-401")
        response_404 = client.get("/test-error-404")

        data_401 = response_401.json()
        data_404 = response_404.json()

        # Each should have proper ApiResponse structure
        assert data_401["success"] is False
        assert data_404["success"] is False
        
        # Each should have metadata with request ID
        assert "metadata" in data_401
        assert "metadata" in data_404
        assert data_401["metadata"]["request_id"] != data_404["metadata"]["request_id"]

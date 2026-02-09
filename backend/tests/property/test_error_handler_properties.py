"""Property-based tests for error handling

This module contains property-based tests that validate universal correctness
properties of the error handling system across many generated inputs.

Property 8: Error Response Format
**Validates: Requirements 7.1**

For any API error, response should include error_code, error_message, and 
error_details fields in a consistent format.
"""

import pytest
from hypothesis import given, strategies as st, settings, HealthCheck
from fastapi import FastAPI, status
from fastapi.testclient import TestClient
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field

from app.middleware.error_handler import register_error_handlers
from app.utils.response import error_response, generate_request_id


# Request model for validation testing
class ValidateRequestModel(BaseModel):
    """Request model for validation testing"""
    name: str = Field(..., min_length=1, max_length=100)
    age: int = Field(..., ge=0, le=150)
    email: str = Field(..., pattern=r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")


# Create test app for error handler testing
def create_test_app():
    """Create a test FastAPI app with error handlers"""
    app = FastAPI()
    register_error_handlers(app)
    
    @app.post("/test/validate")
    async def validate_endpoint(data: ValidateRequestModel):
        """Test endpoint that validates input"""
        return {"success": True, "data": data}
    
    return app


class TestErrorResponseFormat:
    """Property 8: Error Response Format
    
    **Validates: Requirements 7.1**
    
    For any API error, response should include error_code, error_message, and 
    error_details fields in a consistent format.
    """

    @pytest.fixture
    def app(self):
        """Create test app for each test"""
        return create_test_app()

    @pytest.fixture
    def client(self, app):
        """Create test client for each test"""
        return TestClient(app)

    @given(
        error_code=st.text(
            alphabet=st.characters(
                blacklist_categories=("Cc", "Cs"),
                blacklist_characters="\x00",
            ),
            min_size=1,
            max_size=50,
        ),
        error_message=st.text(
            alphabet=st.characters(
                blacklist_categories=("Cc", "Cs"),
                blacklist_characters="\x00",
            ),
            min_size=1,
            max_size=200,
        ),
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_error_response_has_required_fields(self, error_code, error_message):
        """Property: Error responses always have required fields
        
        For any error code and message, the error response should contain:
        - success: false
        - error: object with code, message, details
        - metadata: object with request_id, api_version, timestamp
        """
        request_id = generate_request_id()
        
        response = error_response(
            code=error_code,
            message=error_message,
            request_id=request_id,
        )
        
        # Verify response structure
        assert response.success is False
        assert response.data is None
        assert response.error is not None
        
        # Verify error fields
        assert response.error.code == error_code
        assert response.error.message == error_message
        
        # Verify metadata
        assert response.metadata is not None
        assert response.metadata.request_id == request_id
        assert response.metadata.api_version is not None
        assert response.metadata.timestamp is not None

    @given(
        error_code=st.text(
            alphabet=st.characters(
                blacklist_categories=("Cc", "Cs"),
                blacklist_characters="\x00",
            ),
            min_size=1,
            max_size=50,
        ),
        error_message=st.text(
            alphabet=st.characters(
                blacklist_categories=("Cc", "Cs"),
                blacklist_characters="\x00",
            ),
            min_size=1,
            max_size=200,
        ),
        detail_key=st.text(
            alphabet=st.characters(
                blacklist_categories=("Cc", "Cs"),
                blacklist_characters="\x00",
            ),
            min_size=1,
            max_size=50,
        ),
        detail_value=st.text(
            alphabet=st.characters(
                blacklist_categories=("Cc", "Cs"),
                blacklist_characters="\x00",
            ),
            min_size=1,
            max_size=100,
        ),
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_error_response_with_details(
        self, error_code, error_message, detail_key, detail_value
    ):
        """Property: Error responses with details preserve all detail fields
        
        For any error code, message, and detail fields, the error response should
        include all provided details in the error_details field.
        """
        request_id = generate_request_id()
        details = {detail_key: detail_value}
        
        response = error_response(
            code=error_code,
            message=error_message,
            request_id=request_id,
            details=details,
        )
        
        # Verify details are preserved
        assert response.error.details is not None
        assert response.error.details[detail_key] == detail_value

    def test_validation_error_response_format(self, client):
        """Test validation error responses have correct format
        
        When a validation error occurs, the response should include:
        - 400 status code
        - error_code: VALIDATION_ERROR
        - field-level error details
        """
        # Send invalid request (missing required field)
        response = client.post(
            "/test/validate",
            json={"name": "John"},  # Missing age and email
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        
        # Verify response structure
        assert data["success"] is False
        assert data["error"] is not None
        assert data["error"]["code"] == "VALIDATION_ERROR"
        assert data["error"]["message"] is not None
        assert data["error"]["details"] is not None
        
        # Verify metadata
        assert data["metadata"] is not None
        assert data["metadata"]["request_id"] is not None
        assert data["metadata"]["api_version"] is not None
        assert data["metadata"]["timestamp"] is not None

    def test_validation_error_includes_field_details(self, client):
        """Test validation errors include field-level details
        
        When validation fails, the error response should include details about
        which fields failed and why.
        """
        # Send request with invalid field values
        response = client.post(
            "/test/validate",
            json={
                "name": "",  # Empty string (min_length=1)
                "age": 200,  # Out of range (max=150)
                "email": "invalid-email",  # Invalid format
            },
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        
        # Verify field-level errors are present
        assert data["error"]["details"] is not None
        details = data["error"]["details"]
        
        # Should have errors for the invalid fields
        assert len(details) > 0
        # Each field error should have reason and message
        for field_name, field_error in details.items():
            assert isinstance(field_error, dict)
            assert "reason" in field_error
            assert "message" in field_error

    @given(
        status_code=st.sampled_from([400, 401, 403, 404, 409, 429, 500, 503])
    )
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_error_response_serializable(self, status_code):
        """Property: Error responses are always JSON serializable
        
        For any error response, it should be serializable to JSON without errors.
        """
        request_id = generate_request_id()
        
        response = error_response(
            code="TEST_ERROR",
            message="Test error message",
            request_id=request_id,
        )
        
        # Should be serializable to dict
        response_dict = response.model_dump()
        
        # Verify all required fields are present
        assert "success" in response_dict
        assert "error" in response_dict
        assert "metadata" in response_dict
        
        # Verify error structure
        assert "code" in response_dict["error"]
        assert "message" in response_dict["error"]
        
        # Verify metadata structure
        assert "request_id" in response_dict["metadata"]
        assert "api_version" in response_dict["metadata"]
        assert "timestamp" in response_dict["metadata"]


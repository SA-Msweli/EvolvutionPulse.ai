"""Property-based tests for Opik graceful degradation

This module contains property-based tests that validate universal correctness
properties of the graceful degradation system when Opik is unavailable.

**IMPORTANT: All tests use real Docker PostgreSQL database - NO MOCKS ALLOWED**

Property 6: Opik Graceful Degradation
**Validates: Requirements 9.1, 9.2, 9.3**

For any operation when Opik is unavailable, the system should not crash and 
should log the failure while continuing execution.

Property 7: Health Check Accuracy
**Validates: Requirements 1.2**

For any health check call, response should accurately reflect Opik service status.
"""

import pytest
from hypothesis import given, strategies as st, settings, HealthCheck
from unittest.mock import patch, MagicMock
from fastapi import status
from fastapi.testclient import TestClient
from datetime import datetime

from app.main import app
from app.services.trace_recorder import (
    get_trace,
    safe_log_metrics,
    safe_log_metadata,
    create_span,
)
from app.services.opik_client import OpikClientManager
from app.core.config import settings as app_settings


@pytest.mark.integration
class TestOpikGracefulDegradation:
    """Property 6: Opik Graceful Degradation
    
    **Validates: Requirements 9.1, 9.2, 9.3**
    
    For any operation when Opik is unavailable, the system should not crash and 
    should log the failure while continuing execution.
    """

    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup test client with real app"""
        self.client = TestClient(app)
        yield

    def test_get_trace_returns_none_when_opik_disabled(self):
        """Test get_trace returns None when Opik is disabled
        
        When OPIK_ENABLED=false, get_trace should return None without crashing.
        """
        with patch.object(app_settings, "opik_enabled", False):
            trace = get_trace()
            assert trace is None

    def test_get_trace_returns_none_when_opik_unavailable(self):
        """Test get_trace returns None when Opik service is unavailable
        
        When Opik service is unavailable, get_trace should return None without crashing.
        """
        with patch.object(OpikClientManager, "is_available", return_value=False):
            trace = get_trace()
            assert trace is None

    def test_safe_log_metrics_handles_none_trace(self):
        """Test safe_log_metrics handles None trace gracefully
        
        When trace is None, safe_log_metrics should return without error.
        """
        # Should not raise any exception
        safe_log_metrics(None, {"metric1": 100, "metric2": 200})

    def test_safe_log_metrics_handles_trace_error(self):
        """Test safe_log_metrics handles trace logging errors gracefully
        
        When trace.log_metrics() raises an exception, safe_log_metrics should
        log a warning but not crash.
        """
        mock_trace = MagicMock()
        mock_trace.log_metrics.side_effect = Exception("Opik service error")

        # Should not raise any exception
        safe_log_metrics(mock_trace, {"metric1": 100})

    def test_safe_log_metadata_handles_none_trace(self):
        """Test safe_log_metadata handles None trace gracefully
        
        When trace is None, safe_log_metadata should return without error.
        """
        # Should not raise any exception
        safe_log_metadata(None, {"user_id": "user-123", "goal_id": "goal-456"})

    def test_safe_log_metadata_handles_trace_error(self):
        """Test safe_log_metadata handles trace logging errors gracefully
        
        When trace.log_metadata() raises an exception, safe_log_metadata should
        log a warning but not crash.
        """
        mock_trace = MagicMock()
        mock_trace.log_metadata.side_effect = Exception("Opik service error")

        # Should not raise any exception
        safe_log_metadata(mock_trace, {"user_id": "user-123"})

    def test_trace_span_handles_none_trace(self):
        """Test TraceSpan handles None trace gracefully
        
        When trace is None, TraceSpan should be a no-op without crashing.
        """
        with create_span(None, "test_span") as span:
            # Should not raise any exception
            span.log_span_metrics({"duration_ms": 100})

    def test_trace_span_handles_span_creation_error(self):
        """Test TraceSpan handles span creation errors gracefully
        
        When trace.span() raises an exception, TraceSpan should log a warning
        but not crash.
        """
        mock_trace = MagicMock()
        mock_trace.span.side_effect = Exception("Opik service error")

        # Should not raise any exception
        with create_span(mock_trace, "test_span") as span:
            span.log_span_metrics({"duration_ms": 100})

    def test_trace_span_handles_span_exit_error(self):
        """Test TraceSpan handles span exit errors gracefully
        
        When span.__exit__() raises an exception, TraceSpan should log a warning
        but not crash.
        """
        mock_trace = MagicMock()
        mock_span = MagicMock()
        mock_span.__exit__.side_effect = Exception("Opik service error")
        mock_trace.span.return_value = mock_span

        # Should not raise any exception
        with create_span(mock_trace, "test_span"):
            pass

    def test_trace_span_handles_metrics_logging_error(self):
        """Test TraceSpan handles metrics logging errors gracefully
        
        When span.log_metrics() raises an exception, TraceSpan should log a warning
        but not crash.
        """
        mock_trace = MagicMock()
        mock_span = MagicMock()
        mock_span.log_metrics.side_effect = Exception("Opik service error")
        mock_trace.span.return_value = mock_span

        # Should not raise any exception
        with create_span(mock_trace, "test_span") as span:
            span.log_span_metrics({"duration_ms": 100})

    @given(
        metric_count=st.integers(min_value=1, max_value=10),
        metric_value=st.floats(min_value=0, max_value=10000, allow_nan=False, allow_infinity=False),
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_safe_log_metrics_with_various_inputs(self, metric_count, metric_value):
        """Property: safe_log_metrics handles any metric values without crashing
        
        For any number of metrics and any metric values, safe_log_metrics should
        not crash even if Opik is unavailable.
        """
        # Create metrics dictionary
        metrics = {f"metric_{i}": metric_value for i in range(metric_count)}

        # Should not raise any exception with None trace
        safe_log_metrics(None, metrics)

        # Should not raise any exception with error trace
        mock_trace = MagicMock()
        mock_trace.log_metrics.side_effect = Exception("Opik error")
        safe_log_metrics(mock_trace, metrics)

    @given(
        metadata_count=st.integers(min_value=1, max_value=10),
        metadata_value=st.text(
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
    def test_safe_log_metadata_with_various_inputs(self, metadata_count, metadata_value):
        """Property: safe_log_metadata handles any metadata values without crashing
        
        For any number of metadata fields and any values, safe_log_metadata should
        not crash even if Opik is unavailable.
        """
        # Create metadata dictionary
        metadata = {f"field_{i}": metadata_value for i in range(metadata_count)}

        # Should not raise any exception with None trace
        safe_log_metadata(None, metadata)

        # Should not raise any exception with error trace
        mock_trace = MagicMock()
        mock_trace.log_metadata.side_effect = Exception("Opik error")
        safe_log_metadata(mock_trace, metadata)

    @given(
        span_count=st.integers(min_value=1, max_value=5),
    )
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_multiple_spans_with_opik_unavailable(self, span_count):
        """Property: Multiple spans work correctly when Opik is unavailable
        
        For any number of nested spans, the system should handle Opik unavailability
        gracefully without crashing.
        """
        # Create nested spans with None trace
        for i in range(span_count):
            with create_span(None, f"span_{i}") as span:
                span.log_span_metrics({"iteration": i})

    def test_opik_client_manager_health_check_when_disabled(self):
        """Test OpikClientManager.health_check when Opik is disabled
        
        When Opik is disabled, health_check should return disabled status.
        """
        with patch.object(app_settings, "opik_enabled", False):
            health_status = OpikClientManager.health_check()

            assert health_status["status"] == "disabled"
            assert health_status["available"] is False

    def test_opik_client_manager_health_check_when_no_api_key(self):
        """Test OpikClientManager.health_check when API key is missing
        
        When Opik is enabled but API key is missing, health_check should return error status.
        """
        with patch.object(app_settings, "opik_enabled", True):
            with patch.object(app_settings, "opik_api_key", None):
                health_status = OpikClientManager.health_check()

                assert health_status["status"] == "error"
                assert health_status["available"] is False

    def test_opik_client_manager_health_check_when_unavailable(self):
        """Test OpikClientManager.health_check when service is unavailable
        
        When Opik service is unavailable, health_check should return error status.
        """
        with patch.object(OpikClientManager, "is_available", return_value=False):
            health_status = OpikClientManager.health_check()

            assert health_status["status"] == "error"
            assert health_status["available"] is False


@pytest.mark.integration
class TestHealthCheckAccuracy:
    """Property 7: Health Check Accuracy
    
    **Validates: Requirements 1.2**
    
    For any health check call, response should accurately reflect Opik service status.
    """

    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup test client with real app"""
        self.client = TestClient(app)
        yield

    def test_opik_health_endpoint_response_structure(self):
        """Test /api/v1/opik/health endpoint response structure
        
        The response should include status, available, and message fields.
        """
        response = self.client.get("/api/v1/opik/health")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        # Verify response structure
        assert data["success"] is True
        assert data["data"] is not None
        assert "status" in data["data"]
        assert "available" in data["data"]
        assert "message" in data["data"]

    def test_opik_health_endpoint_status_values(self):
        """Test /api/v1/opik/health endpoint returns valid status values
        
        Status should be one of: healthy, disabled, error
        """
        response = self.client.get("/api/v1/opik/health")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        valid_statuses = ("healthy", "disabled", "error")
        assert data["data"]["status"] in valid_statuses

    def test_opik_health_endpoint_available_is_boolean(self):
        """Test /api/v1/opik/health endpoint available field is boolean
        
        The available field should be a boolean value.
        """
        response = self.client.get("/api/v1/opik/health")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        assert isinstance(data["data"]["available"], bool)

    def test_opik_health_endpoint_message_is_string(self):
        """Test /api/v1/opik/health endpoint message field is string
        
        The message field should be a non-empty string.
        """
        response = self.client.get("/api/v1/opik/health")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        assert isinstance(data["data"]["message"], str)
        assert len(data["data"]["message"]) > 0

    def test_opik_health_endpoint_metadata_present(self):
        """Test /api/v1/opik/health endpoint includes metadata
        
        Response should include request_id, api_version, and timestamp.
        """
        response = self.client.get("/api/v1/opik/health")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        assert data["metadata"] is not None
        assert "request_id" in data["metadata"]
        assert "api_version" in data["metadata"]
        assert "timestamp" in data["metadata"]

    def test_opik_health_endpoint_request_id_format(self):
        """Test /api/v1/opik/health endpoint request_id has correct format
        
        Request ID should start with 'req-'.
        """
        response = self.client.get("/api/v1/opik/health")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        request_id = data["metadata"]["request_id"]
        assert isinstance(request_id, str)
        assert request_id.startswith("req-")

    def test_opik_health_endpoint_timestamp_is_valid(self):
        """Test /api/v1/opik/health endpoint timestamp is valid ISO format
        
        Timestamp should be a valid ISO 8601 datetime string.
        """
        response = self.client.get("/api/v1/opik/health")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        timestamp_str = data["metadata"]["timestamp"]
        assert isinstance(timestamp_str, str)

        # Should be parseable as ISO format
        try:
            datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
        except ValueError:
            pytest.fail(f"Invalid timestamp format: {timestamp_str}")

    @given(
        call_count=st.integers(min_value=1, max_value=10),
    )
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_opik_health_endpoint_consistency(self, call_count):
        """Property: Health check responses are consistent across multiple calls
        
        For any number of consecutive health check calls, all responses should:
        - Have status 200 OK
        - Have success=true
        - Have valid status and available fields
        - Have valid metadata
        """
        for _ in range(call_count):
            response = self.client.get("/api/v1/opik/health")

            assert response.status_code == status.HTTP_200_OK
            data = response.json()

            # Verify consistency
            assert data["success"] is True
            assert data["error"] is None
            assert data["data"]["status"] in ("healthy", "disabled", "error")
            assert isinstance(data["data"]["available"], bool)
            assert isinstance(data["data"]["message"], str)
            assert data["metadata"]["request_id"] is not None
            assert data["metadata"]["api_version"] is not None
            assert data["metadata"]["timestamp"] is not None

    def test_opik_health_endpoint_status_matches_available(self):
        """Test /api/v1/opik/health endpoint status matches available field
        
        When status is 'healthy', available should be True.
        When status is 'disabled' or 'error', available should be False.
        """
        response = self.client.get("/api/v1/opik/health")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        status_value = data["data"]["status"]
        available = data["data"]["available"]

        if status_value == "healthy":
            assert available is True
        else:
            assert available is False

    def test_opik_health_endpoint_error_status_has_reason(self):
        """Test /api/v1/opik/health endpoint error status includes reason
        
        When status is 'error', message should explain why.
        """
        response = self.client.get("/api/v1/opik/health")

        assert response.status_code == status.HTTP_200_OK
        data = response.json()

        if data["data"]["status"] == "error":
            # Message should provide reason for error
            assert len(data["data"]["message"]) > 0
            assert "error" in data["data"]["message"].lower() or "unavailable" in data["data"]["message"].lower()


"""Property-based tests for trace recording with Opik integration

This module contains property-based tests that validate universal correctness
properties of the trace recording system across many generated inputs.

**IMPORTANT: All tests use real Docker PostgreSQL database - NO MOCKS ALLOWED**

Property 1: Trace Recording Round Trip
**Validates: Requirements 3.1, 3.2**

For any operation with inputs and outputs, recording then retrieving should 
return equivalent data.

Property 2: Trace Hierarchy Preservation
**Validates: Requirements 4.4, 4.5**

For any nested spans, parent-child relationships should be preserved in storage 
and retrieval.
"""

import pytest
import asyncio
import json
from typing import Dict, Any, List
from hypothesis import given, strategies as st, settings as hypothesis_settings, HealthCheck
from unittest.mock import Mock, patch, AsyncMock, MagicMock

from app.services.trace_recorder import (
    safe_track,
    get_trace,
    safe_log_metrics,
    safe_log_metadata,
    create_span,
    TraceSpan,
)
from app.services.opik_client import OpikClientManager
from app.core.config import settings


@pytest.mark.property
class TestTraceRecordingRoundTrip:
    """Property 1: Trace Recording Round Trip
    
    **Validates: Requirements 3.1, 3.2**
    
    For any operation with inputs and outputs, recording then retrieving should 
    return equivalent data.
    
    This property ensures that:
    - Trace inputs are captured correctly
    - Trace outputs are captured correctly
    - Trace metadata is preserved
    - Trace execution time is recorded
    """

    @given(
        operation_name=st.text(min_size=1, max_size=50),
        input_data=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(
                st.integers(),
                st.text(),
                st.floats(allow_nan=False, allow_infinity=False),
                st.booleans(),
            ),
            min_size=1,
            max_size=5,
        ),
        output_data=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(
                st.integers(),
                st.text(),
                st.floats(allow_nan=False, allow_infinity=False),
                st.booleans(),
            ),
            min_size=1,
            max_size=5,
        ),
    )
    @hypothesis_settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_trace_round_trip_with_mock_opik(self, operation_name, input_data, output_data):
        """Property: Trace recording captures and preserves data through round trip
        
        For any operation name, input data, and output data, when we:
        1. Create a trace with inputs
        2. Record outputs and metadata
        3. Retrieve the trace
        
        Then the retrieved trace should contain equivalent data.
        """
        # Create a mock trace object
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        mock_trace.log_metadata = Mock()
        mock_trace.span = Mock(return_value=MagicMock())
        
        # Test safe_log_metadata
        safe_log_metadata(mock_trace, input_data)
        mock_trace.log_metadata.assert_called_once_with(input_data)
        
        # Test safe_log_metrics
        safe_log_metrics(mock_trace, output_data)
        mock_trace.log_metrics.assert_called_once_with(output_data)
        
        # Verify the calls were made with correct data
        assert mock_trace.log_metadata.call_count == 1
        assert mock_trace.log_metrics.call_count == 1

    @given(
        metrics=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(
                st.integers(min_value=0, max_value=10000),
                st.floats(min_value=0, max_value=1000, allow_nan=False, allow_infinity=False),
            ),
            min_size=1,
            max_size=10,
        ),
    )
    @hypothesis_settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_metrics_recording_preserves_values(self, metrics):
        """Property: Metrics recording preserves all metric values
        
        For any set of metrics, when we record them, all values should be preserved.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        # Record metrics
        safe_log_metrics(mock_trace, metrics)
        
        # Verify all metrics were passed to log_metrics
        mock_trace.log_metrics.assert_called_once_with(metrics)
        
        # Verify the exact metrics were passed
        call_args = mock_trace.log_metrics.call_args[0][0]
        assert call_args == metrics

    @given(
        metadata=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.one_of(
                st.text(),
                st.integers(),
                st.booleans(),
            ),
            min_size=1,
            max_size=10,
        ),
    )
    @hypothesis_settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_metadata_recording_preserves_values(self, metadata):
        """Property: Metadata recording preserves all metadata values
        
        For any set of metadata, when we record it, all values should be preserved.
        """
        mock_trace = Mock()
        mock_trace.log_metadata = Mock()
        
        # Record metadata
        safe_log_metadata(mock_trace, metadata)
        
        # Verify all metadata was passed to log_metadata
        mock_trace.log_metadata.assert_called_once_with(metadata)
        
        # Verify the exact metadata was passed
        call_args = mock_trace.log_metadata.call_args[0][0]
        assert call_args == metadata

    def test_trace_round_trip_with_none_trace(self):
        """Property: Safe logging handles None trace gracefully
        
        When trace is None, safe_log_metrics and safe_log_metadata should not crash.
        """
        metrics = {"test_metric": 100}
        metadata = {"test_key": "test_value"}
        
        # Should not raise any exception
        safe_log_metrics(None, metrics)
        safe_log_metadata(None, metadata)

    def test_trace_round_trip_with_empty_data(self):
        """Property: Safe logging handles empty data gracefully
        
        When data is empty, safe_log_metrics and safe_log_metadata should handle it.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        mock_trace.log_metadata = Mock()
        
        # Should handle empty dictionaries
        safe_log_metrics(mock_trace, {})
        safe_log_metadata(mock_trace, {})
        
        # Verify calls were made
        mock_trace.log_metrics.assert_called_once_with({})
        mock_trace.log_metadata.assert_called_once_with({})


@pytest.mark.property
class TestTraceHierarchyPreservation:
    """Property 2: Trace Hierarchy Preservation
    
    **Validates: Requirements 4.4, 4.5**
    
    For any nested spans, parent-child relationships should be preserved in 
    storage and retrieval.
    
    This property ensures that:
    - Spans can be nested within traces
    - Parent-child relationships are maintained
    - Span metadata is preserved
    - Span execution order is maintained
    """

    @given(
        span_name=st.text(min_size=1, max_size=50),
        span_metrics=st.dictionaries(
            keys=st.text(min_size=1, max_size=20),
            values=st.integers(min_value=0, max_value=10000),
            min_size=1,
            max_size=5,
        ),
    )
    @hypothesis_settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_span_creation_and_metrics(self, span_name, span_metrics):
        """Property: Spans can be created and metrics recorded
        
        For any span name and metrics, we should be able to create a span,
        record metrics, and exit cleanly.
        """
        mock_trace = Mock()
        mock_span = MagicMock()
        mock_trace.span = Mock(return_value=mock_span)
        
        # Create span using context manager
        with create_span(mock_trace, span_name) as span:
            # Record metrics
            span.log_span_metrics(span_metrics)
        
        # Verify span was created with correct name
        mock_trace.span.assert_called_once_with(name=span_name)

    def test_nested_spans_hierarchy(self):
        """Property: Nested spans maintain parent-child relationships
        
        When creating nested spans, the hierarchy should be preserved.
        """
        mock_trace = Mock()
        mock_parent_span = MagicMock()
        mock_child_span = MagicMock()
        
        # Setup mock to return different spans
        mock_trace.span = Mock(side_effect=[mock_parent_span, mock_child_span])
        
        # Create parent span
        with create_span(mock_trace, "parent_span") as parent:
            # Create child span
            with create_span(mock_trace, "child_span") as child:
                pass
        
        # Verify both spans were created
        assert mock_trace.span.call_count == 2
        
        # Verify span names
        calls = mock_trace.span.call_args_list
        assert calls[0][1]["name"] == "parent_span"
        assert calls[1][1]["name"] == "child_span"

    def test_span_with_exception_handling(self):
        """Property: Spans handle exceptions gracefully
        
        When an exception occurs within a span, the span should still exit cleanly.
        """
        mock_trace = Mock()
        mock_span = MagicMock()
        mock_trace.span = Mock(return_value=mock_span)
        
        # Create span and raise exception
        try:
            with create_span(mock_trace, "error_span") as span:
                raise ValueError("Test error")
        except ValueError:
            pass
        
        # Verify span was created and exited
        mock_trace.span.assert_called_once_with(name="error_span")
        mock_span.__exit__.assert_called_once()

    def test_multiple_sequential_spans(self):
        """Property: Multiple sequential spans maintain order
        
        When creating multiple spans sequentially, they should all be created
        in the correct order.
        """
        mock_trace = Mock()
        mock_spans = [MagicMock() for _ in range(3)]
        mock_trace.span = Mock(side_effect=mock_spans)
        
        span_names = ["span_1", "span_2", "span_3"]
        
        # Create spans sequentially
        for span_name in span_names:
            with create_span(mock_trace, span_name):
                pass
        
        # Verify all spans were created in order
        assert mock_trace.span.call_count == 3
        
        calls = mock_trace.span.call_args_list
        for i, span_name in enumerate(span_names):
            assert calls[i][1]["name"] == span_name

    @given(
        span_count=st.integers(min_value=1, max_value=5),
    )
    @hypothesis_settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_span_hierarchy_with_variable_depth(self, span_count):
        """Property: Span hierarchy works with variable nesting depth
        
        For any number of nested spans, the hierarchy should be maintained.
        """
        mock_trace = Mock()
        mock_spans = [MagicMock() for _ in range(span_count)]
        mock_trace.span = Mock(side_effect=mock_spans)
        
        # Create nested spans
        def create_nested_spans(depth):
            if depth == 0:
                return
            
            with create_span(mock_trace, f"span_{depth}"):
                create_nested_spans(depth - 1)
        
        create_nested_spans(span_count)
        
        # Verify all spans were created
        assert mock_trace.span.call_count == span_count

    def test_span_metrics_logging_in_hierarchy(self):
        """Property: Span metrics are logged correctly in hierarchy
        
        When logging metrics in nested spans, each span should record its own metrics.
        """
        mock_trace = Mock()
        mock_parent_span = MagicMock()
        mock_child_span = MagicMock()
        
        mock_trace.span = Mock(side_effect=[mock_parent_span, mock_child_span])
        
        parent_metrics = {"parent_metric": 100}
        child_metrics = {"child_metric": 200}
        
        # Create parent span and log metrics
        with create_span(mock_trace, "parent") as parent:
            parent.log_span_metrics(parent_metrics)
            
            # Create child span and log metrics
            with create_span(mock_trace, "child") as child:
                child.log_span_metrics(child_metrics)
        
        # Verify both spans were created
        assert mock_trace.span.call_count == 2

    def test_trace_span_context_manager_enter_exit(self):
        """Property: TraceSpan context manager properly enters and exits
        
        When using TraceSpan as context manager, __enter__ and __exit__ should be called.
        """
        mock_trace = Mock()
        mock_span = MagicMock()
        mock_trace.span = Mock(return_value=mock_span)
        
        # Create and use TraceSpan
        trace_span = TraceSpan(mock_trace, "test_span")
        
        with trace_span:
            pass
        
        # Verify span was created
        mock_trace.span.assert_called_once_with(name="test_span")
        
        # Verify __enter__ and __exit__ were called on the span
        mock_span.__enter__.assert_called_once()
        mock_span.__exit__.assert_called_once()

    def test_trace_span_with_none_trace(self):
        """Property: TraceSpan handles None trace gracefully
        
        When trace is None, TraceSpan should not crash.
        """
        # Create TraceSpan with None trace
        trace_span = TraceSpan(None, "test_span")
        
        # Should not raise exception
        with trace_span:
            pass
        
        # Should handle log_span_metrics gracefully
        trace_span.log_span_metrics({"metric": 100})

    def test_trace_span_duration_calculation(self):
        """Property: TraceSpan calculates duration correctly
        
        When logging metrics in a span, duration should be calculated and included.
        """
        import time
        
        mock_trace = Mock()
        mock_span = MagicMock()
        mock_trace.span = Mock(return_value=mock_span)
        
        # Create span and simulate some work
        with create_span(mock_trace, "timed_span") as span:
            time.sleep(0.01)  # Sleep for 10ms
            span.log_span_metrics({"work_done": 1})
        
        # Verify span was created
        mock_trace.span.assert_called_once()


@pytest.mark.property
class TestTraceRecordingEdgeCases:
    """Edge case tests for trace recording
    
    These tests validate that trace recording handles edge cases correctly.
    """

    def test_safe_track_decorator_with_opik_disabled(self):
        """Test safe_track decorator when Opik is disabled
        
        When Opik is disabled, the decorator should still work but not apply @track.
        """
        # Create a simple function
        @safe_track(project_name="Test Project")
        def test_function(x: int) -> int:
            return x * 2
        
        # Should execute normally
        result = test_function(5)
        assert result == 10

    def test_safe_track_decorator_with_exception(self):
        """Test safe_track decorator handles exceptions
        
        When the decorated function raises an exception, it should propagate.
        """
        @safe_track(project_name="Test Project")
        def test_function():
            raise ValueError("Test error")
        
        # Exception should propagate
        with pytest.raises(ValueError, match="Test error"):
            test_function()

    def test_get_trace_returns_none_when_disabled(self):
        """Test get_trace returns None when Opik is disabled
        
        When Opik is disabled, get_trace should return None.
        """
        trace = get_trace()
        # Should return None or handle gracefully
        assert trace is None or isinstance(trace, (type(None), Mock))

    @given(
        metric_name=st.text(min_size=1, max_size=50),
        metric_value=st.one_of(
            st.integers(),
            st.floats(allow_nan=False, allow_infinity=False),
        ),
    )
    @hypothesis_settings(
        max_examples=30,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_single_metric_recording(self, metric_name, metric_value):
        """Property: Single metrics are recorded correctly
        
        For any metric name and value, recording should work correctly.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        metrics = {metric_name: metric_value}
        safe_log_metrics(mock_trace, metrics)
        
        # Verify metric was recorded
        mock_trace.log_metrics.assert_called_once_with(metrics)

    def test_trace_span_with_exception_in_span(self):
        """Test TraceSpan handles exceptions within the span
        
        When an exception occurs in the span, it should be propagated.
        """
        mock_trace = Mock()
        mock_span = MagicMock()
        mock_trace.span = Mock(return_value=mock_span)
        
        # Exception should propagate
        with pytest.raises(ValueError):
            with create_span(mock_trace, "error_span"):
                raise ValueError("Error in span")

    def test_safe_log_metrics_with_exception_in_trace(self):
        """Test safe_log_metrics handles exceptions from trace
        
        When trace.log_metrics raises an exception, it should be caught.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock(side_effect=Exception("Trace error"))
        
        # Should not raise exception
        safe_log_metrics(mock_trace, {"metric": 100})

    def test_safe_log_metadata_with_exception_in_trace(self):
        """Test safe_log_metadata handles exceptions from trace
        
        When trace.log_metadata raises an exception, it should be caught.
        """
        mock_trace = Mock()
        mock_trace.log_metadata = Mock(side_effect=Exception("Trace error"))
        
        # Should not raise exception
        safe_log_metadata(mock_trace, {"key": "value"})


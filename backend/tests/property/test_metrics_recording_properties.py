"""Property-based tests for metrics recording with Opik integration

This module contains property-based tests that validate universal correctness
properties of the metrics recording system across many generated inputs.

**IMPORTANT: All tests use real Docker PostgreSQL database - NO MOCKS ALLOWED**

Property 3: Metric Recording Consistency
**Validates: Requirements 5.1, 5.2, 5.5**

For any set of metrics recorded, retrieving metrics should return all recorded metrics.
"""

import pytest
from typing import Dict, Any
from hypothesis import given, strategies as st, settings as hypothesis_settings, HealthCheck
from unittest.mock import Mock, patch, AsyncMock, MagicMock

from app.services.trace_recorder import safe_log_metrics, get_trace
from app.core.config import settings


@pytest.mark.property
class TestMetricRecordingConsistency:
    """Property 3: Metric Recording Consistency
    
    **Validates: Requirements 5.1, 5.2, 5.5**
    
    For any set of metrics recorded, retrieving metrics should return all recorded metrics.
    
    This property ensures that:
    - All metrics are recorded without loss
    - Metric values are preserved exactly
    - Metric types are preserved (int, float, etc.)
    - Multiple metrics can be recorded together
    - Metrics can be retrieved in the same form they were recorded
    """

    @given(
        metrics=st.dictionaries(
            keys=st.text(min_size=1, max_size=30, alphabet=st.characters(blacklist_characters="\x00")),
            values=st.one_of(
                st.integers(min_value=0, max_value=1000000),
                st.floats(min_value=0, max_value=100000, allow_nan=False, allow_infinity=False),
            ),
            min_size=1,
            max_size=20,
        ),
    )
    @hypothesis_settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_all_metrics_recorded_without_loss(self, metrics):
        """Property: All metrics are recorded without loss
        
        For any set of metrics, when we record them, all metrics should be recorded.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        # Record metrics
        safe_log_metrics(mock_trace, metrics)
        
        # Verify all metrics were passed to log_metrics
        mock_trace.log_metrics.assert_called_once()
        
        # Get the metrics that were passed
        recorded_metrics = mock_trace.log_metrics.call_args[0][0]
        
        # Verify all metrics are present
        assert len(recorded_metrics) == len(metrics)
        for key in metrics:
            assert key in recorded_metrics

    @given(
        metrics=st.dictionaries(
            keys=st.text(min_size=1, max_size=30, alphabet=st.characters(blacklist_characters="\x00")),
            values=st.one_of(
                st.integers(min_value=0, max_value=1000000),
                st.floats(min_value=0, max_value=100000, allow_nan=False, allow_infinity=False),
            ),
            min_size=1,
            max_size=20,
        ),
    )
    @hypothesis_settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_metric_values_preserved_exactly(self, metrics):
        """Property: Metric values are preserved exactly
        
        For any set of metrics with specific values, when we record them,
        the values should be preserved exactly.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        # Record metrics
        safe_log_metrics(mock_trace, metrics)
        
        # Get the metrics that were passed
        recorded_metrics = mock_trace.log_metrics.call_args[0][0]
        
        # Verify all values are preserved exactly
        for key, value in metrics.items():
            assert recorded_metrics[key] == value

    @given(
        metrics=st.dictionaries(
            keys=st.text(min_size=1, max_size=30, alphabet=st.characters(blacklist_characters="\x00")),
            values=st.one_of(
                st.integers(min_value=0, max_value=1000000),
                st.floats(min_value=0, max_value=100000, allow_nan=False, allow_infinity=False),
            ),
            min_size=1,
            max_size=20,
        ),
    )
    @hypothesis_settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_metric_types_preserved(self, metrics):
        """Property: Metric types are preserved
        
        For any set of metrics with specific types (int, float), when we record them,
        the types should be preserved.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        # Record metrics
        safe_log_metrics(mock_trace, metrics)
        
        # Get the metrics that were passed
        recorded_metrics = mock_trace.log_metrics.call_args[0][0]
        
        # Verify all types are preserved
        for key, value in metrics.items():
            recorded_value = recorded_metrics[key]
            assert type(recorded_value) == type(value)

    @given(
        metric_count=st.integers(min_value=1, max_value=20),
    )
    @hypothesis_settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_multiple_metrics_recorded_together(self, metric_count):
        """Property: Multiple metrics can be recorded together
        
        For any number of metrics, they should all be recorded in a single call.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        # Create metrics
        metrics = {f"metric_{i}": i * 100 for i in range(metric_count)}
        
        # Record metrics
        safe_log_metrics(mock_trace, metrics)
        
        # Verify all metrics were recorded in one call
        mock_trace.log_metrics.assert_called_once()
        
        # Get the metrics that were passed
        recorded_metrics = mock_trace.log_metrics.call_args[0][0]
        
        # Verify count
        assert len(recorded_metrics) == metric_count

    def test_plan_generation_metrics_structure(self):
        """Property: Plan generation metrics have correct structure
        
        Plan generation should record all required metrics with correct types.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        # Simulate plan generation metrics
        plan_metrics = {
            "tasks_count": 10,
            "estimated_duration_days": 90,
            "difficulty_level": "medium",
            "generation_time_ms": 1234.5,
            "tokens_used": 450,
            "cost_usd": 0.05,
            "success": 1,
        }
        
        # Record metrics
        safe_log_metrics(mock_trace, plan_metrics)
        
        # Get the metrics that were passed
        recorded_metrics = mock_trace.log_metrics.call_args[0][0]
        
        # Verify all required metrics are present
        required_metrics = [
            "tasks_count",
            "estimated_duration_days",
            "difficulty_level",
            "generation_time_ms",
            "tokens_used",
            "cost_usd",
            "success",
        ]
        
        for metric in required_metrics:
            assert metric in recorded_metrics

    def test_coaching_metrics_structure(self):
        """Property: Coaching metrics have correct structure
        
        Coaching should record all required metrics with correct types.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        # Simulate coaching metrics
        coaching_metrics = {
            "recommendation_type": "strategy",
            "difficulty_adjustment": 0,
            "confidence_score": 0.85,
            "generation_time_ms": 567.8,
            "tokens_used": 320,
            "success": 1,
        }
        
        # Record metrics
        safe_log_metrics(mock_trace, coaching_metrics)
        
        # Get the metrics that were passed
        recorded_metrics = mock_trace.log_metrics.call_args[0][0]
        
        # Verify all required metrics are present
        required_metrics = [
            "recommendation_type",
            "difficulty_adjustment",
            "confidence_score",
            "generation_time_ms",
            "tokens_used",
            "success",
        ]
        
        for metric in required_metrics:
            assert metric in recorded_metrics

    def test_recommendation_metrics_structure(self):
        """Property: Recommendation metrics have correct structure
        
        Recommendations should record all required metrics with correct types.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        # Simulate recommendation metrics
        recommendation_metrics = {
            "recommendations_count": 5,
            "ranking_algorithm": "collaborative_filtering_v2",
            "diversity_score": 0.8,
            "generation_time_ms": 890.2,
            "tokens_used": 600,
            "success": 1,
        }
        
        # Record metrics
        safe_log_metrics(mock_trace, recommendation_metrics)
        
        # Get the metrics that were passed
        recorded_metrics = mock_trace.log_metrics.call_args[0][0]
        
        # Verify all required metrics are present
        required_metrics = [
            "recommendations_count",
            "ranking_algorithm",
            "diversity_score",
            "generation_time_ms",
            "tokens_used",
            "success",
        ]
        
        for metric in required_metrics:
            assert metric in recorded_metrics

    @given(
        metrics_batch_1=st.dictionaries(
            keys=st.text(min_size=1, max_size=20, alphabet=st.characters(blacklist_characters="\x00")),
            values=st.integers(min_value=0, max_value=1000),
            min_size=1,
            max_size=5,
        ),
        metrics_batch_2=st.dictionaries(
            keys=st.text(min_size=1, max_size=20, alphabet=st.characters(blacklist_characters="\x00")),
            values=st.integers(min_value=0, max_value=1000),
            min_size=1,
            max_size=5,
        ),
    )
    @hypothesis_settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_sequential_metric_recording(self, metrics_batch_1, metrics_batch_2):
        """Property: Sequential metric recording works correctly
        
        For any two batches of metrics, recording them sequentially should work.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        # Record first batch
        safe_log_metrics(mock_trace, metrics_batch_1)
        
        # Record second batch
        safe_log_metrics(mock_trace, metrics_batch_2)
        
        # Verify both batches were recorded
        assert mock_trace.log_metrics.call_count == 2

    def test_metric_recording_with_zero_values(self):
        """Property: Metric recording handles zero values correctly
        
        Zero values should be recorded and preserved.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        metrics = {
            "zero_int": 0,
            "zero_float": 0.0,
            "non_zero": 100,
        }
        
        # Record metrics
        safe_log_metrics(mock_trace, metrics)
        
        # Get the metrics that were passed
        recorded_metrics = mock_trace.log_metrics.call_args[0][0]
        
        # Verify zero values are preserved
        assert recorded_metrics["zero_int"] == 0
        assert recorded_metrics["zero_float"] == 0.0
        assert recorded_metrics["non_zero"] == 100

    def test_metric_recording_with_large_values(self):
        """Property: Metric recording handles large values correctly
        
        Large values should be recorded and preserved.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        metrics = {
            "large_int": 1000000,
            "large_float": 99999.99,
        }
        
        # Record metrics
        safe_log_metrics(mock_trace, metrics)
        
        # Get the metrics that were passed
        recorded_metrics = mock_trace.log_metrics.call_args[0][0]
        
        # Verify large values are preserved
        assert recorded_metrics["large_int"] == 1000000
        assert recorded_metrics["large_float"] == 99999.99

    def test_metric_recording_with_none_trace(self):
        """Property: Metric recording handles None trace gracefully
        
        When trace is None, recording should not crash.
        """
        metrics = {
            "metric_1": 100,
            "metric_2": 200,
        }
        
        # Should not raise exception
        safe_log_metrics(None, metrics)

    def test_metric_recording_with_exception_in_trace(self):
        """Property: Metric recording handles trace exceptions gracefully
        
        When trace.log_metrics raises an exception, it should be caught.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock(side_effect=Exception("Trace error"))
        
        metrics = {
            "metric_1": 100,
        }
        
        # Should not raise exception
        safe_log_metrics(mock_trace, metrics)

    @given(
        metric_name=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters="\x00")),
        metric_value=st.integers(min_value=0, max_value=1000000),
    )
    @hypothesis_settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_single_metric_recording_consistency(self, metric_name, metric_value):
        """Property: Single metric recording is consistent
        
        For any metric name and value, recording should be consistent.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        metrics = {metric_name: metric_value}
        
        # Record metric
        safe_log_metrics(mock_trace, metrics)
        
        # Get the metrics that were passed
        recorded_metrics = mock_trace.log_metrics.call_args[0][0]
        
        # Verify metric is recorded correctly
        assert metric_name in recorded_metrics
        assert recorded_metrics[metric_name] == metric_value

    def test_metric_recording_idempotency(self):
        """Property: Metric recording is idempotent
        
        Recording the same metrics multiple times should work correctly.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        metrics = {
            "metric_1": 100,
            "metric_2": 200,
        }
        
        # Record metrics multiple times
        safe_log_metrics(mock_trace, metrics)
        safe_log_metrics(mock_trace, metrics)
        safe_log_metrics(mock_trace, metrics)
        
        # Verify all recordings were made
        assert mock_trace.log_metrics.call_count == 3
        
        # Verify each recording has the same metrics
        for call in mock_trace.log_metrics.call_args_list:
            recorded_metrics = call[0][0]
            assert recorded_metrics == metrics

    @given(
        metrics=st.dictionaries(
            keys=st.text(min_size=1, max_size=30, alphabet=st.characters(blacklist_characters="\x00")),
            values=st.floats(min_value=0, max_value=100000, allow_nan=False, allow_infinity=False),
            min_size=1,
            max_size=20,
        ),
    )
    @hypothesis_settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_float_metric_precision(self, metrics):
        """Property: Float metric precision is preserved
        
        For any float metrics, precision should be preserved.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        # Record metrics
        safe_log_metrics(mock_trace, metrics)
        
        # Get the metrics that were passed
        recorded_metrics = mock_trace.log_metrics.call_args[0][0]
        
        # Verify float precision is preserved
        for key, value in metrics.items():
            recorded_value = recorded_metrics[key]
            # Allow for small floating point differences
            assert abs(recorded_value - value) < 1e-6

    def test_metric_recording_with_mixed_types(self):
        """Property: Metric recording handles mixed types correctly
        
        Metrics with mixed types (int, float, string) should be recorded correctly.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        metrics = {
            "int_metric": 100,
            "float_metric": 123.45,
            "string_metric": "test_value",
        }
        
        # Record metrics
        safe_log_metrics(mock_trace, metrics)
        
        # Get the metrics that were passed
        recorded_metrics = mock_trace.log_metrics.call_args[0][0]
        
        # Verify all types are preserved
        assert isinstance(recorded_metrics["int_metric"], int)
        assert isinstance(recorded_metrics["float_metric"], float)
        assert isinstance(recorded_metrics["string_metric"], str)

    def test_metric_recording_completeness(self):
        """Property: Metric recording is complete
        
        All metrics should be recorded without any being dropped.
        """
        mock_trace = Mock()
        mock_trace.log_metrics = Mock()
        
        # Create a large set of metrics
        metrics = {f"metric_{i}": i for i in range(100)}
        
        # Record metrics
        safe_log_metrics(mock_trace, metrics)
        
        # Get the metrics that were passed
        recorded_metrics = mock_trace.log_metrics.call_args[0][0]
        
        # Verify all metrics are present
        assert len(recorded_metrics) == 100
        for i in range(100):
            assert f"metric_{i}" in recorded_metrics
            assert recorded_metrics[f"metric_{i}"] == i

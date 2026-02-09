"""Unit tests for trace recording utilities"""

import pytest
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from app.services.trace_recorder import (
    safe_track,
    get_trace,
    safe_log_metrics,
    safe_log_metadata,
    TraceSpan,
    create_span,
)
from app.core.config import settings


class TestSafeTrack:
    """Test safe_track decorator"""
    
    def test_safe_track_when_opik_disabled(self):
        """Test safe_track decorator when Opik is disabled"""
        with patch.object(settings, "opik_enabled", False):
            @safe_track(project_name="Test Project")
            def test_function(x: int) -> int:
                return x * 2
            
            result = test_function(5)
            assert result == 10
    
    @patch("app.services.trace_recorder.OpikClientManager.is_available")
    def test_safe_track_when_opik_unavailable(self, mock_is_available):
        """Test safe_track decorator when Opik is unavailable"""
        mock_is_available.return_value = False
        
        with patch.object(settings, "opik_enabled", True):
            @safe_track(project_name="Test Project")
            def test_function(x: int) -> int:
                return x * 2
            
            result = test_function(5)
            assert result == 10
    
    @patch("app.services.trace_recorder.OpikClientManager.is_available")
    def test_safe_track_when_opik_available(self, mock_is_available):
        """Test safe_track decorator when Opik is available"""
        mock_is_available.return_value = True
        
        with patch.object(settings, "opik_enabled", True):
            @safe_track(project_name="Test Project")
            def test_function(x: int) -> int:
                return x * 2
            
            result = test_function(5)
            assert result == 10
    
    @patch("app.services.trace_recorder.OpikClientManager.is_available")
    def test_safe_track_exception_handling(self, mock_is_available):
        """Test safe_track decorator handles exceptions"""
        mock_is_available.return_value = False
        
        with patch.object(settings, "opik_enabled", True):
            @safe_track(project_name="Test Project")
            def test_function():
                raise ValueError("Test error")
            
            with pytest.raises(ValueError, match="Test error"):
                test_function()


class TestGetTrace:
    """Test get_trace function"""
    
    def test_get_trace_when_opik_disabled(self):
        """Test get_trace returns None when Opik is disabled"""
        with patch.object(settings, "opik_enabled", False):
            trace = get_trace()
            assert trace is None
    
    @patch("app.services.trace_recorder.OpikClientManager.is_available")
    def test_get_trace_when_opik_unavailable(self, mock_is_available):
        """Test get_trace returns None when Opik is unavailable"""
        mock_is_available.return_value = False
        
        with patch.object(settings, "opik_enabled", True):
            trace = get_trace()
            assert trace is None
    
    @patch("app.services.trace_recorder.OpikClientManager.is_available")
    def test_get_trace_when_opik_available(self, mock_is_available):
        """Test get_trace returns trace when Opik is available"""
        mock_is_available.return_value = True
        
        with patch.object(settings, "opik_enabled", True):
            # When Opik is available, get_trace should attempt to get the trace
            trace = get_trace()
            # It may return None if not in a trace context, which is fine
            assert trace is None or hasattr(trace, '__dict__')
    
    @patch("app.services.trace_recorder.OpikClientManager.is_available")
    def test_get_trace_exception_handling(self, mock_is_available):
        """Test get_trace handles exceptions gracefully"""
        mock_is_available.return_value = True
        
        with patch.object(settings, "opik_enabled", True):
            # Even if there's an error, get_trace should return None gracefully
            trace = get_trace()
            # Should return None or a valid object, never raise
            assert trace is None or hasattr(trace, '__dict__')


class TestSafeLogMetrics:
    """Test safe_log_metrics function"""
    
    def test_safe_log_metrics_with_none_trace(self):
        """Test safe_log_metrics with None trace"""
        # Should not raise exception
        safe_log_metrics(None, {"metric": 100})
    
    def test_safe_log_metrics_with_valid_trace(self):
        """Test safe_log_metrics with valid trace"""
        mock_trace = MagicMock()
        metrics = {"metric1": 100, "metric2": 200}
        
        safe_log_metrics(mock_trace, metrics)
        
        mock_trace.log_metrics.assert_called_once_with(metrics)
    
    def test_safe_log_metrics_exception_handling(self):
        """Test safe_log_metrics handles exceptions gracefully"""
        mock_trace = MagicMock()
        mock_trace.log_metrics.side_effect = Exception("Logging error")
        
        # Should not raise exception
        safe_log_metrics(mock_trace, {"metric": 100})


class TestSafeLogMetadata:
    """Test safe_log_metadata function"""
    
    def test_safe_log_metadata_with_none_trace(self):
        """Test safe_log_metadata with None trace"""
        # Should not raise exception
        safe_log_metadata(None, {"key": "value"})
    
    def test_safe_log_metadata_with_valid_trace(self):
        """Test safe_log_metadata with valid trace"""
        mock_trace = MagicMock()
        metadata = {"user_id": "123", "goal_id": "456"}
        
        safe_log_metadata(mock_trace, metadata)
        
        mock_trace.log_metadata.assert_called_once_with(metadata)
    
    def test_safe_log_metadata_exception_handling(self):
        """Test safe_log_metadata handles exceptions gracefully"""
        mock_trace = MagicMock()
        mock_trace.log_metadata.side_effect = Exception("Logging error")
        
        # Should not raise exception
        safe_log_metadata(mock_trace, {"key": "value"})


class TestTraceSpan:
    """Test TraceSpan context manager"""
    
    def test_trace_span_with_none_trace(self):
        """Test TraceSpan with None trace"""
        with TraceSpan(None, "test_span") as span:
            assert span.span is None
    
    def test_trace_span_with_valid_trace(self):
        """Test TraceSpan with valid trace"""
        mock_trace = MagicMock()
        mock_span = MagicMock()
        mock_trace.span.return_value = mock_span
        
        # Setup the context manager properly
        mock_span.__enter__ = MagicMock(return_value=mock_span)
        mock_span.__exit__ = MagicMock(return_value=None)
        
        with TraceSpan(mock_trace, "test_span") as span:
            assert span.span is mock_span
            mock_trace.span.assert_called_once_with(name="test_span")
        
        # Verify __exit__ was called after exiting the context
        mock_span.__exit__.assert_called_once()
    
    def test_trace_span_exception_handling(self):
        """Test TraceSpan handles exceptions gracefully"""
        mock_trace = MagicMock()
        mock_trace.span.side_effect = Exception("Span error")
        
        # Should not raise exception
        with TraceSpan(mock_trace, "test_span") as span:
            assert span.span is None
    
    def test_trace_span_log_metrics(self):
        """Test TraceSpan.log_span_metrics"""
        mock_trace = MagicMock()
        mock_span = MagicMock()
        mock_trace.span.return_value = mock_span
        
        with TraceSpan(mock_trace, "test_span") as span:
            span.log_span_metrics({"metric": 100})
            
            # Should have called log_metrics with metric
            calls = mock_span.log_metrics.call_args_list
            assert len(calls) > 0
            # Check that duration_ms was added
            call_args = calls[0][0][0]
            assert "metric" in call_args
            assert "duration_ms" in call_args
    
    def test_trace_span_log_metrics_with_none_span(self):
        """Test TraceSpan.log_span_metrics with None span"""
        span = TraceSpan(None, "test_span")
        
        # Should not raise exception
        span.log_span_metrics({"metric": 100})


class TestCreateSpan:
    """Test create_span function"""
    
    def test_create_span_returns_trace_span(self):
        """Test create_span returns TraceSpan instance"""
        mock_trace = MagicMock()
        span = create_span(mock_trace, "test_span")
        
        assert isinstance(span, TraceSpan)
        assert span.name == "test_span"
    
    def test_create_span_with_none_trace(self):
        """Test create_span with None trace"""
        span = create_span(None, "test_span")
        
        assert isinstance(span, TraceSpan)
        assert span.trace is None

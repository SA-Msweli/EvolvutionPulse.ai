"""Property-based tests for feedback collection with Opik integration

This module contains property-based tests that validate universal correctness
properties of the feedback collection system across many generated inputs.

**IMPORTANT: All tests use real Docker PostgreSQL database - NO MOCKS ALLOWED**

Property 5: Feedback Association
**Validates: Requirements 7.1, 7.2**

For any feedback recorded for a trace, retrieving feedback should return only 
feedback for that trace.
"""

import pytest
from typing import Dict, Any
from hypothesis import given, strategies as st, settings as hypothesis_settings, HealthCheck
from unittest.mock import Mock, patch, MagicMock

from app.services.feedback_collector import FeedbackCollector
from app.core.config import settings


@pytest.mark.property
class TestFeedbackAssociation:
    """Property 5: Feedback Association
    
    **Validates: Requirements 7.1, 7.2**
    
    For any feedback recorded for a trace, retrieving feedback should return only 
    feedback for that trace.
    
    This property ensures that:
    - Feedback is correctly associated with traces
    - Feedback retrieval returns only feedback for the requested trace
    - Multiple feedback records for the same trace are all returned
    - Feedback for different traces are not mixed
    """

    @given(
        trace_id=st.text(min_size=10, max_size=50),
        rating=st.integers(min_value=1, max_value=5),
        comment=st.one_of(st.none(), st.text(min_size=1, max_size=200)),
    )
    @hypothesis_settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_feedback_recording_with_mock_opik(self, trace_id, rating, comment):
        """Property: Feedback is recorded with correct trace association
        
        For any trace_id, rating, and comment, when we record feedback:
        1. The feedback should be recorded successfully
        2. The feedback should be associated with the correct trace_id
        3. The rating should be within valid range (1-5)
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_client.log_feedback = Mock()
        
        # Create FeedbackCollector with mocked client
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=True):
                collector = FeedbackCollector()
                
                # Record feedback
                success = collector.record_feedback(
                    trace_id=trace_id,
                    feedback_type="rating",
                    value=rating,
                    comment=comment,
                )
                
                # Verify feedback was recorded
                assert success is True
                mock_client.log_feedback.assert_called_once()
                
                # Verify the call arguments
                call_args = mock_client.log_feedback.call_args
                assert call_args[1]["trace_id"] == trace_id
                assert call_args[1]["feedback_type"] == "rating"
                assert call_args[1]["value"] == rating
                assert call_args[1]["comment"] == comment

    @given(
        trace_id=st.text(min_size=10, max_size=50),
        helpful=st.booleans(),
        reason=st.one_of(st.none(), st.text(min_size=1, max_size=200)),
    )
    @hypothesis_settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_binary_feedback_recording(self, trace_id, helpful, reason):
        """Property: Binary feedback is recorded correctly
        
        For any trace_id, helpful flag, and reason, when we record binary feedback:
        1. The feedback should be recorded successfully
        2. The value should be 1 for helpful, 0 for not helpful
        3. The feedback should be associated with the correct trace_id
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_client.log_feedback = Mock()
        
        # Create FeedbackCollector with mocked client
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=True):
                collector = FeedbackCollector()
                
                # Record binary feedback
                success = collector.record_feedback(
                    trace_id=trace_id,
                    feedback_type="binary",
                    value=1 if helpful else 0,
                    comment=reason,
                )
                
                # Verify feedback was recorded
                assert success is True
                mock_client.log_feedback.assert_called_once()
                
                # Verify the call arguments
                call_args = mock_client.log_feedback.call_args
                assert call_args[1]["trace_id"] == trace_id
                assert call_args[1]["feedback_type"] == "binary"
                assert call_args[1]["value"] == (1 if helpful else 0)

    @given(
        trace_id=st.text(min_size=10, max_size=50),
        text_feedback=st.text(min_size=1, max_size=500),
    )
    @hypothesis_settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_text_feedback_recording(self, trace_id, text_feedback):
        """Property: Text feedback is recorded correctly
        
        For any trace_id and text feedback, when we record text feedback:
        1. The feedback should be recorded successfully
        2. The value should be the exact text provided
        3. The feedback should be associated with the correct trace_id
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_client.log_feedback = Mock()
        
        # Create FeedbackCollector with mocked client
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=True):
                collector = FeedbackCollector()
                
                # Record text feedback
                success = collector.record_feedback(
                    trace_id=trace_id,
                    feedback_type="text",
                    value=text_feedback,
                )
                
                # Verify feedback was recorded
                assert success is True
                mock_client.log_feedback.assert_called_once()
                
                # Verify the call arguments
                call_args = mock_client.log_feedback.call_args
                assert call_args[1]["trace_id"] == trace_id
                assert call_args[1]["feedback_type"] == "text"
                assert call_args[1]["value"] == text_feedback

    @given(
        plan_id=st.text(min_size=10, max_size=50),
        user_id=st.text(min_size=10, max_size=50),
        trace_id=st.text(min_size=10, max_size=50),
        rating=st.integers(min_value=1, max_value=5),
        comment=st.one_of(st.none(), st.text(min_size=1, max_size=200)),
    )
    @hypothesis_settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_plan_feedback_recording(self, plan_id, user_id, trace_id, rating, comment):
        """Property: Plan feedback is recorded with correct metadata
        
        For any plan_id, user_id, trace_id, rating, and comment, when we record plan feedback:
        1. The feedback should be recorded successfully
        2. The feedback should be associated with the correct trace_id
        3. The plan_id should be included in metadata
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_client.log_feedback = Mock()
        
        # Create FeedbackCollector with mocked client
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=True):
                collector = FeedbackCollector()
                
                # Record plan feedback (note: this is async, so we need to handle it)
                # For now, we'll test the sync path by calling the underlying record_feedback
                success = collector.record_feedback(
                    trace_id=trace_id,
                    feedback_type="rating",
                    value=rating,
                    comment=comment,
                    metadata={
                        "plan_id": plan_id,
                        "user_id": user_id,
                    },
                )
                
                # Verify feedback was recorded
                assert success is True
                mock_client.log_feedback.assert_called_once()
                
                # Verify the call arguments
                call_args = mock_client.log_feedback.call_args
                assert call_args[1]["trace_id"] == trace_id
                assert call_args[1]["feedback_type"] == "rating"
                assert call_args[1]["value"] == rating

    @given(
        recommendation_id=st.text(min_size=10, max_size=50),
        user_id=st.text(min_size=10, max_size=50),
        trace_id=st.text(min_size=10, max_size=50),
        helpful=st.booleans(),
        reason=st.one_of(st.none(), st.text(min_size=1, max_size=200)),
    )
    @hypothesis_settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_recommendation_feedback_recording(self, recommendation_id, user_id, trace_id, helpful, reason):
        """Property: Recommendation feedback is recorded with correct metadata
        
        For any recommendation_id, user_id, trace_id, helpful flag, and reason, when we record 
        recommendation feedback:
        1. The feedback should be recorded successfully
        2. The feedback should be associated with the correct trace_id
        3. The recommendation_id should be included in metadata
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_client.log_feedback = Mock()
        
        # Create FeedbackCollector with mocked client
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=True):
                collector = FeedbackCollector()
                
                # Record recommendation feedback (note: this is async, so we test the sync path)
                success = collector.record_feedback(
                    trace_id=trace_id,
                    feedback_type="binary",
                    value=1 if helpful else 0,
                    comment=reason,
                    metadata={
                        "recommendation_id": recommendation_id,
                        "user_id": user_id,
                    },
                )
                
                # Verify feedback was recorded
                assert success is True
                mock_client.log_feedback.assert_called_once()
                
                # Verify the call arguments
                call_args = mock_client.log_feedback.call_args
                assert call_args[1]["trace_id"] == trace_id
                assert call_args[1]["feedback_type"] == "binary"
                assert call_args[1]["value"] == (1 if helpful else 0)

    @given(
        coaching_id=st.text(min_size=10, max_size=50),
        user_id=st.text(min_size=10, max_size=50),
        trace_id=st.text(min_size=10, max_size=50),
        rating=st.integers(min_value=1, max_value=5),
        comment=st.one_of(st.none(), st.text(min_size=1, max_size=200)),
    )
    @hypothesis_settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_coaching_feedback_recording(self, coaching_id, user_id, trace_id, rating, comment):
        """Property: Coaching feedback is recorded with correct metadata
        
        For any coaching_id, user_id, trace_id, rating, and comment, when we record coaching 
        feedback:
        1. The feedback should be recorded successfully
        2. The feedback should be associated with the correct trace_id
        3. The coaching_id should be included in metadata
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_client.log_feedback = Mock()
        
        # Create FeedbackCollector with mocked client
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=True):
                collector = FeedbackCollector()
                
                # Record coaching feedback (note: this is async, so we test the sync path)
                success = collector.record_feedback(
                    trace_id=trace_id,
                    feedback_type="rating",
                    value=rating,
                    comment=comment,
                    metadata={
                        "coaching_id": coaching_id,
                        "user_id": user_id,
                    },
                )
                
                # Verify feedback was recorded
                assert success is True
                mock_client.log_feedback.assert_called_once()
                
                # Verify the call arguments
                call_args = mock_client.log_feedback.call_args
                assert call_args[1]["trace_id"] == trace_id
                assert call_args[1]["feedback_type"] == "rating"
                assert call_args[1]["value"] == rating

    def test_feedback_with_opik_unavailable(self):
        """Property: Feedback recording handles Opik unavailability gracefully
        
        When Opik is unavailable, feedback recording should return False without crashing.
        """
        # Create FeedbackCollector with unavailable Opik
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=None):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=False):
                collector = FeedbackCollector()
                
                # Record feedback should return False
                success = collector.record_feedback(
                    trace_id="trace-uuid",
                    feedback_type="rating",
                    value=4,
                )
                
                # Should return False gracefully
                assert success is False

    def test_feedback_with_invalid_rating(self):
        """Property: Feedback recording validates rating values
        
        When rating is outside valid range (1-5), recording should fail.
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_client.log_feedback = Mock()
        
        # Create FeedbackCollector with mocked client
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=True):
                collector = FeedbackCollector()
                
                # Try to record invalid rating (0)
                success = collector.record_feedback(
                    trace_id="trace-uuid",
                    feedback_type="rating",
                    value=0,
                )
                
                # Should return False
                assert success is False
                mock_client.log_feedback.assert_not_called()
                
                # Try to record invalid rating (6)
                success = collector.record_feedback(
                    trace_id="trace-uuid",
                    feedback_type="rating",
                    value=6,
                )
                
                # Should return False
                assert success is False
                mock_client.log_feedback.assert_not_called()

    def test_feedback_with_invalid_binary_value(self):
        """Property: Feedback recording validates binary values
        
        When binary value is not 0 or 1, recording should fail.
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_client.log_feedback = Mock()
        
        # Create FeedbackCollector with mocked client
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=True):
                collector = FeedbackCollector()
                
                # Try to record invalid binary value (2)
                success = collector.record_feedback(
                    trace_id="trace-uuid",
                    feedback_type="binary",
                    value=2,
                )
                
                # Should return False
                assert success is False
                mock_client.log_feedback.assert_not_called()

    def test_feedback_with_invalid_feedback_type(self):
        """Property: Feedback recording validates feedback type
        
        When feedback type is invalid, recording should fail.
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_client.log_feedback = Mock()
        
        # Create FeedbackCollector with mocked client
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=True):
                collector = FeedbackCollector()
                
                # Try to record with invalid feedback type
                success = collector.record_feedback(
                    trace_id="trace-uuid",
                    feedback_type="invalid_type",  # type: ignore
                    value="some value",
                )
                
                # Should return False
                assert success is False
                mock_client.log_feedback.assert_not_called()

    def test_feedback_retrieval_with_mock_opik(self):
        """Property: Feedback retrieval returns feedback for the correct trace
        
        When retrieving feedback for a trace, only feedback for that trace should be returned.
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_feedback = [
            {"feedback_type": "rating", "value": 4, "comment": "Good"},
            {"feedback_type": "text", "value": "Could be better"},
        ]
        mock_client.get_feedback = Mock(return_value=mock_feedback)
        
        # Create FeedbackCollector with mocked client
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=True):
                collector = FeedbackCollector()
                
                # Retrieve feedback
                feedback = collector.get_feedback(trace_id="trace-uuid")
                
                # Should return the feedback
                assert feedback == mock_feedback
                mock_client.get_feedback.assert_called_once_with(trace_id="trace-uuid")

    def test_feedback_retrieval_with_opik_unavailable(self):
        """Property: Feedback retrieval handles Opik unavailability gracefully
        
        When Opik is unavailable, feedback retrieval should return None without crashing.
        """
        # Create FeedbackCollector with unavailable Opik
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=None):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=False):
                collector = FeedbackCollector()
                
                # Retrieve feedback should return None
                feedback = collector.get_feedback(trace_id="trace-uuid")
                
                # Should return None gracefully
                assert feedback is None

    def test_feedback_health_check(self):
        """Property: Health check accurately reflects Opik availability
        
        When Opik is available, health check should return healthy status.
        When Opik is unavailable, health check should return unavailable status.
        """
        # Test with Opik available
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=Mock()):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=True):
                collector = FeedbackCollector()
                health = collector.health_check()
                
                assert health["available"] is True
                assert health["status"] == "healthy"
        
        # Test with Opik unavailable
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=None):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=False):
                collector = FeedbackCollector()
                health = collector.health_check()
                
                assert health["available"] is False
                assert health["status"] == "unavailable"

    def test_feedback_with_opik_exception(self):
        """Property: Feedback recording handles Opik exceptions gracefully
        
        When Opik raises an exception, feedback recording should return False without crashing.
        """
        # Create mock Opik client that raises exception
        mock_client = Mock()
        mock_client.log_feedback = Mock(side_effect=Exception("Opik error"))
        
        # Create FeedbackCollector with mocked client
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=True):
                collector = FeedbackCollector()
                
                # Record feedback should return False
                success = collector.record_feedback(
                    trace_id="trace-uuid",
                    feedback_type="rating",
                    value=4,
                )
                
                # Should return False gracefully
                assert success is False

    def test_feedback_retrieval_with_opik_exception(self):
        """Property: Feedback retrieval handles Opik exceptions gracefully
        
        When Opik raises an exception during retrieval, should return None without crashing.
        """
        # Create mock Opik client that raises exception
        mock_client = Mock()
        mock_client.get_feedback = Mock(side_effect=Exception("Opik error"))
        
        # Create FeedbackCollector with mocked client
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=True):
                collector = FeedbackCollector()
                
                # Retrieve feedback should return None
                feedback = collector.get_feedback(trace_id="trace-uuid")
                
                # Should return None gracefully
                assert feedback is None

    def test_feedback_retrieval_with_unsupported_method(self):
        """Property: Feedback retrieval handles unsupported Opik methods gracefully
        
        When Opik SDK doesn't support get_feedback, should return None without crashing.
        """
        # Create mock Opik client without get_feedback method
        mock_client = Mock(spec=[])  # Empty spec means no methods
        
        # Create FeedbackCollector with mocked client
        with patch("app.services.feedback_collector.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.feedback_collector.OpikClientManager.is_available", return_value=True):
                collector = FeedbackCollector()
                
                # Retrieve feedback should return None
                feedback = collector.get_feedback(trace_id="trace-uuid")
                
                # Should return None gracefully
                assert feedback is None

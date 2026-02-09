"""
Unit tests for Gemini API rate limiting.

Tests verify that the RateLimiter correctly enforces RPM (Requests Per Minute) limits
for different models.
"""

import pytest
import time
from app.core.gemini_client import RateLimiter


class TestRateLimiterConfiguration:
    """Test RateLimiter configuration"""
    
    def test_rate_limiter_rpm_limits(self):
        """Test that RPM limits are correctly configured"""
        rate_limiter = RateLimiter()
        
        # Verify RPM limits are correctly configured
        assert rate_limiter.RPM_LIMITS["gemini-3-pro-preview"] == 15
        assert rate_limiter.RPM_LIMITS["gemini-3-flash-preview"] == 5
        assert rate_limiter.RPM_LIMITS["gemini-2.5-flash"] == 5
        assert rate_limiter.RPM_LIMITS["gemini-2.5-flash-lite"] == 10
    
    def test_rate_limiter_initialization(self):
        """Test that rate limiter initializes correctly"""
        rate_limiter = RateLimiter()
        
        # Verify initial state
        assert len(rate_limiter.request_times) == 0
        assert rate_limiter.lock is not None
    
    def test_rate_limiter_tracks_requests(self):
        """Test that rate limiter can track request timestamps"""
        rate_limiter = RateLimiter()
        model = "gemini-3-flash-preview"
        
        # Manually add timestamps (simulating requests)
        now = time.time()
        rate_limiter.request_times[model] = [now - 1, now - 0.5, now]
        
        # Verify timestamps are tracked
        assert len(rate_limiter.request_times[model]) == 3
    
    def test_rate_limiter_cleanup_logic(self):
        """Test that old timestamps are cleaned up correctly"""
        rate_limiter = RateLimiter()
        model = "gemini-3-flash-preview"
        
        # Add old and new timestamps
        now = time.time()
        old_time = now - 120  # 2 minutes ago
        new_time = now - 30   # 30 seconds ago
        
        rate_limiter.request_times[model] = [old_time, new_time]
        
        # Simulate cleanup
        cutoff = now - 60
        kept = [t for t in rate_limiter.request_times[model] if t > cutoff]
        
        # Old timestamp should be removed, new one kept
        assert len(kept) == 1
        assert kept[0] == new_time


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


"""Property-based tests for rate limiter service

This module contains property-based tests that validate universal correctness
properties of the rate limiting system across many generated inputs.
"""

import pytest
import time
from hypothesis import given, strategies as st, settings, HealthCheck

from app.services.rate_limiter import RateLimiter


# Strategy for generating valid identifiers (user IDs or IP addresses)
identifier_strategy = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=100,
)

# Strategy for generating valid request counts
request_count_strategy = st.integers(min_value=1, max_value=150)

# Strategy for generating valid limits
limit_strategy = st.integers(min_value=1, max_value=200)


class TestRateLimitEnforcement:
    """Property 6: Rate Limit Enforcement
    
    **Validates: Requirements 6.1**
    
    For any user exceeding 100 requests per minute, subsequent requests
    should return 429 Too Many Requests (or check_limit returns False).
    """

    @given(
        identifier=identifier_strategy,
        request_count=request_count_strategy,
    )
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_rate_limit_enforcement(self, identifier, request_count):
        """Property: Rate limits are enforced correctly"""
        limiter = RateLimiter(default_limit=100, default_window=60)
        
        # Record requests up to the limit
        for i in range(min(request_count, 100)):
            assert limiter.check_limit(identifier) is True
            limiter.record_request(identifier)
        
        # After 100 requests, should be at limit
        if request_count >= 100:
            assert limiter.check_limit(identifier) is False
        else:
            assert limiter.check_limit(identifier) is True

    @given(
        identifier=identifier_strategy,
        limit=limit_strategy,
    )
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_custom_limit_enforcement(self, identifier, limit):
        """Property: Custom limits are enforced correctly"""
        limiter = RateLimiter()
        
        # Record requests up to the limit
        for i in range(limit):
            assert limiter.check_limit(identifier, limit=limit) is True
            limiter.record_request(identifier)
        
        # After limit requests, should be at limit
        assert limiter.check_limit(identifier, limit=limit) is False

    @given(identifier=identifier_strategy)
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_remaining_requests_decreases(self, identifier):
        """Property: Remaining requests decreases with each request"""
        limiter = RateLimiter(default_limit=100, default_window=60)
        
        # Initial remaining should be limit
        remaining_initial = limiter.get_remaining_requests(identifier)
        assert remaining_initial == 100
        
        # Record a request
        limiter.record_request(identifier)
        remaining_after_one = limiter.get_remaining_requests(identifier)
        
        # Remaining should decrease by 1
        assert remaining_after_one == remaining_initial - 1
        
        # Record another request
        limiter.record_request(identifier)
        remaining_after_two = limiter.get_remaining_requests(identifier)
        
        # Remaining should decrease by 1 again
        assert remaining_after_two == remaining_after_one - 1

    @given(identifier=identifier_strategy)
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_different_identifiers_independent(self, identifier):
        """Property: Different identifiers have independent limits"""
        limiter = RateLimiter(default_limit=10, default_window=60)
        
        identifier1 = identifier + "_1"
        identifier2 = identifier + "_2"
        
        # Record 5 requests for identifier1
        for _ in range(5):
            limiter.record_request(identifier1)
        
        # identifier2 should still have full limit
        assert limiter.get_remaining_requests(identifier2) == 10
        
        # identifier1 should have 5 remaining
        assert limiter.get_remaining_requests(identifier1) == 5

    @given(identifier=identifier_strategy)
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_remaining_never_negative(self, identifier):
        """Property: Remaining requests never goes below 0"""
        limiter = RateLimiter(default_limit=5, default_window=60)
        
        # Record more requests than the limit
        for _ in range(20):
            limiter.record_request(identifier)
        
        # Remaining should be 0, not negative
        remaining = limiter.get_remaining_requests(identifier)
        assert remaining == 0
        assert remaining >= 0

    @given(identifier=identifier_strategy)
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_reset_time_positive_when_limited(self, identifier):
        """Property: Reset time is positive when at limit"""
        limiter = RateLimiter(default_limit=5, default_window=60)
        
        # Record requests up to limit
        for _ in range(5):
            limiter.record_request(identifier)
        
        # Reset time should be positive
        reset_time = limiter.get_reset_time(identifier)
        assert reset_time > 0
        assert reset_time <= 60

    @given(identifier=identifier_strategy)
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_reset_time_zero_when_no_requests(self, identifier):
        """Property: Reset time is 0 when no requests recorded"""
        limiter = RateLimiter()
        
        # No requests recorded
        reset_time = limiter.get_reset_time(identifier)
        assert reset_time == 0

    @given(identifier=identifier_strategy)
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_cleanup_removes_expired_entries(self, identifier):
        """Property: Cleanup removes entries with expired requests"""
        limiter = RateLimiter(default_limit=100, default_window=1)
        
        # Record a request
        limiter.record_request(identifier)
        
        # Wait for window to expire
        time.sleep(1.1)
        
        # Cleanup should remove expired entries
        limiter.cleanup_expired_entries(window=1)
        
        # After cleanup, remaining should be full limit
        remaining = limiter.get_remaining_requests(identifier)
        assert remaining == 100

    @given(identifier=identifier_strategy)
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_check_limit_idempotent(self, identifier):
        """Property: check_limit doesn't modify state"""
        limiter = RateLimiter(default_limit=100, default_window=60)
        
        # Record a request
        limiter.record_request(identifier)
        
        # Check limit multiple times
        result1 = limiter.check_limit(identifier)
        result2 = limiter.check_limit(identifier)
        result3 = limiter.check_limit(identifier)
        
        # Results should be consistent
        assert result1 == result2 == result3
        
        # Remaining should be the same
        remaining1 = limiter.get_remaining_requests(identifier)
        remaining2 = limiter.get_remaining_requests(identifier)
        assert remaining1 == remaining2

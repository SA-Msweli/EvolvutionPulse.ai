"""Rate limiting service for preventing abuse and DDoS attacks.

This module implements rate limiting functionality to track and enforce
request limits per user ID and IP address.

Requirements: 6.1, 6.2, 6.3, 6.4, 6.5
"""

import time
from typing import Dict, Tuple
from datetime import datetime, timezone


class RateLimiter:
    """Rate limiter for tracking and enforcing request limits.

    Tracks requests per identifier (user ID or IP address) within a time window.
    Supports configurable limits and windows.

    Attributes:
        _requests: Dictionary mapping identifier to list of request timestamps
        _default_limit: Default request limit (100 per minute)
        _default_window: Default time window in seconds (60 seconds)
    """

    def __init__(self, default_limit: int = 100, default_window: int = 60):
        """Initialize the rate limiter.

        Args:
            default_limit: Default number of requests allowed per window (default: 100)
            default_window: Default time window in seconds (default: 60)
        """
        self._requests: Dict[str, list] = {}
        self._default_limit = default_limit
        self._default_window = default_window

    def check_limit(
        self,
        identifier: str,
        limit: int | None = None,
        window: int | None = None,
    ) -> bool:
        """Check if an identifier has exceeded the rate limit.

        Args:
            identifier: User ID or IP address to check
            limit: Request limit (uses default if None)
            window: Time window in seconds (uses default if None)

        Returns:
            True if within limit, False if exceeded

        Requirements: 6.1
        """
        limit = limit or self._default_limit
        window = window or self._default_window

        current_time = time.time()

        # Get requests for this identifier
        if identifier not in self._requests:
            return True

        # Remove expired requests
        self._requests[identifier] = [
            req_time for req_time in self._requests[identifier] if current_time - req_time < window
        ]

        # Check if within limit
        return len(self._requests[identifier]) < limit

    def record_request(self, identifier: str) -> None:
        """Record a request for an identifier.

        Args:
            identifier: User ID or IP address making the request

        Requirements: 6.3, 6.4
        """
        current_time = time.time()

        if identifier not in self._requests:
            self._requests[identifier] = []

        self._requests[identifier].append(current_time)

    def get_remaining_requests(
        self,
        identifier: str,
        limit: int | None = None,
        window: int | None = None,
    ) -> int:
        """Get the number of remaining requests for an identifier.

        Args:
            identifier: User ID or IP address
            limit: Request limit (uses default if None)
            window: Time window in seconds (uses default if None)

        Returns:
            Number of remaining requests (0 if exceeded)

        Requirements: 6.2
        """
        limit = limit or self._default_limit
        window = window or self._default_window

        current_time = time.time()

        if identifier not in self._requests:
            return limit

        # Remove expired requests
        self._requests[identifier] = [
            req_time for req_time in self._requests[identifier] if current_time - req_time < window
        ]

        remaining = limit - len(self._requests[identifier])
        return max(0, remaining)

    def get_reset_time(
        self,
        identifier: str,
        window: int | None = None,
    ) -> int:
        """Get the time (in seconds) until the rate limit resets.

        Args:
            identifier: User ID or IP address
            window: Time window in seconds (uses default if None)

        Returns:
            Seconds until rate limit resets (0 if no requests recorded)

        Requirements: 6.2
        """
        window = window or self._default_window

        if identifier not in self._requests or not self._requests[identifier]:
            return 0

        current_time = time.time()
        oldest_request = min(self._requests[identifier])
        reset_time = oldest_request + window - current_time

        return max(0, int(reset_time) + 1)

    def cleanup_expired_entries(self, window: int | None = None) -> None:
        """Clean up expired request entries.

        Removes identifiers with no recent requests to prevent memory leaks.

        Args:
            window: Time window in seconds (uses default if None)

        Requirements: 6.5
        """
        window = window or self._default_window
        current_time = time.time()

        # Remove expired requests for each identifier
        expired_identifiers = []
        for identifier, requests in self._requests.items():
            # Keep only recent requests
            self._requests[identifier] = [
                req_time for req_time in requests if current_time - req_time < window
            ]

            # Mark identifier for removal if no requests left
            if not self._requests[identifier]:
                expired_identifiers.append(identifier)

        # Remove identifiers with no requests
        for identifier in expired_identifiers:
            del self._requests[identifier]

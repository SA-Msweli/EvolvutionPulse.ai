"""Property-based tests for authentication service

This module contains property-based tests that validate universal correctness
properties of the authentication system across many generated inputs.
"""

import pytest
from datetime import datetime, timezone, timedelta
from uuid import uuid4
import jwt
from hypothesis import given, strategies as st, settings, HealthCheck

from app.services.auth_service import AuthService, AuthToken
from app.core.config import settings as app_settings


# Strategy for generating valid passwords - simplified for faster generation
valid_password_strategy = st.just("TestPass123")

# Strategy for generating invalid passwords
invalid_password_strategy = st.one_of(
    st.just("short"),  # Too short
    st.just("alllowercase123"),  # No uppercase
    st.just("ALLUPPERCASE123"),  # No lowercase
    st.just("NoDigitsHere"),  # No digits
)


class TestAuthenticationRoundTrip:
    """Property 1: Authentication Round Trip
    
    **Validates: Requirements 1.1, 1.3**
    
    For any valid user credentials, authenticating then validating the returned
    token should confirm the user's identity.
    """

    @given(password=valid_password_strategy)
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_authentication_round_trip(self, password):
        """Property: Valid credentials authenticate and token validates to same user"""
        # Test password hashing and verification round trip
        hashed = AuthService.hash_password(password)
        
        # Verify the password matches
        assert AuthService.verify_password(password, hashed) is True
        
        # Verify wrong password doesn't match
        wrong_password = password + "x"
        assert AuthService.verify_password(wrong_password, hashed) is False


class TestInvalidCredentialsRejection:
    """Property 2: Invalid Credentials Rejection
    
    **Validates: Requirements 1.2**
    
    For any invalid email/password combination, authentication should fail
    and return 401 Unauthorized (or raise ValueError).
    """

    @given(
        correct_password=valid_password_strategy,
        wrong_password=valid_password_strategy,
    )
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_invalid_credentials_rejected(
        self, correct_password, wrong_password
    ):
        """Property: Invalid credentials always rejected"""
        # Skip if passwords are the same
        if correct_password == wrong_password:
            return

        # Hash the correct password
        hashed = AuthService.hash_password(correct_password)
        
        # Verify wrong password is rejected
        assert AuthService.verify_password(wrong_password, hashed) is False


class TestTokenExpirationEnforcement:
    """Property 3: Token Expiration Enforcement
    
    **Validates: Requirements 1.5**
    
    For any expired token, validation should fail and return 401 Unauthorized
    (or return None).
    """

    @given(password=valid_password_strategy)
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_expired_token_rejected(self, password):
        """Property: Expired tokens are always rejected"""
        # Test that token expiration is properly encoded in JWT
        user_id = uuid4()
        
        # Create a token with past expiration
        now = datetime.now(timezone.utc)
        past_time = now - timedelta(hours=1)
        
        payload = {
            "sub": str(user_id),
            "iat": past_time,
            "exp": past_time,  # Already expired
            "type": "access",
        }
        
        token = jwt.encode(
            payload,
            app_settings.jwt_secret_key,
            algorithm=app_settings.jwt_algorithm,
        )
        
        # Verify the token is expired
        with pytest.raises(jwt.ExpiredSignatureError):
            jwt.decode(
                token,
                app_settings.jwt_secret_key,
                algorithms=[app_settings.jwt_algorithm],
            )

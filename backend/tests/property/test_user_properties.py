"""Property-based tests for user service

This module contains property-based tests that validate universal correctness
properties of the user management system across many generated inputs.

These tests use the real Docker PostgreSQL database to ensure production-like behavior.
No mocks or in-memory databases are used - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Note: These tests are designed to run in Docker containers or with Docker services running.
For local development without Docker, tests will be skipped if asyncpg is not available.
"""

import pytest
from hypothesis import given, strategies as st, settings, HealthCheck

from app.services.user_service import UserService
from app.utils.database import db_manager


@pytest.fixture(scope="session", autouse=True)
async def initialize_db_for_properties():
    """Initialize database connection for all property tests"""
    try:
        await db_manager.initialize()
        # Verify database is actually accessible
        is_healthy = await db_manager.health_check()
        if not is_healthy:
            raise RuntimeError("Database health check failed after initialization")
        yield
        await db_manager.close()
    except Exception as e:
        pytest.skip(f"Database initialization failed. Ensure Docker is running: {e}")


@pytest.fixture
async def db_session():
    """Get a database session for property tests
    
    This fixture uses the real db_manager from the application,
    which connects to the Docker PostgreSQL database.
    """
    async for session in db_manager.get_session():
        yield session


# Strategy for generating valid emails
valid_email_strategy = st.builds(
    lambda local, domain: f"{local}@{domain}.com",
    local=st.text(
        alphabet="abcdefghijklmnopqrstuvwxyz0123456789",
        min_size=1,
        max_size=20,
    ),
    domain=st.text(
        alphabet="abcdefghijklmnopqrstuvwxyz0123456789",
        min_size=1,
        max_size=20,
    ),
)

# Strategy for generating valid passwords
valid_password_strategy = st.just("TestPass123!")

# Strategy for generating invalid passwords
invalid_password_strategy = st.one_of(
    st.just("short"),
    st.just("alllowercase123!"),
    st.just("ALLUPPERCASE123!"),
    st.just("NoDigitsHere!"),
    st.just("NoSpecialChar123"),
)

# Strategy for generating valid names
valid_name_strategy = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ -'",
    min_size=2,
    max_size=100,
).filter(lambda x: len(x.strip()) >= 2 and all(c.isalpha() or c in " -'" for c in x))


class TestEmailUniquenessProperty:
    """Property 4: Email Uniqueness - Validates: Requirements 2.2"""

    @given(
        email=valid_email_strategy,
        password=valid_password_strategy,
        name=valid_name_strategy,
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture], deadline=None)
    @pytest.mark.asyncio
    async def test_email_uniqueness_enforced(self, email, password, name, db_session):
        """Property: Email uniqueness is always enforced"""
        user_service = UserService(db_session)
        email = email.lower()
        
        user1 = await user_service.create_user(email=email, password=password, name=name)
        assert user1 is not None
        assert user1.email == email
        
        with pytest.raises(ValueError, match="Email already registered"):
            await user_service.create_user(email=email, password=password, name=name + " Two")
        
        await db_session.delete(user1)
        await db_session.commit()

    @given(
        email1=valid_email_strategy,
        email2=valid_email_strategy,
        password=valid_password_strategy,
        name=valid_name_strategy,
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture], deadline=None)
    @pytest.mark.asyncio
    async def test_different_emails_allowed(self, email1, email2, password, name, db_session):
        """Property: Different emails are always allowed"""
        user_service = UserService(db_session)
        email1 = email1.lower()
        email2 = email2.lower()
        
        if email1 == email2:
            return
        
        user1 = await user_service.create_user(email=email1, password=password, name=name)
        assert user1 is not None
        
        user2 = await user_service.create_user(email=email2, password=password, name=name + " Two")
        assert user2 is not None
        assert user1.id != user2.id
        
        await db_session.delete(user1)
        await db_session.delete(user2)
        await db_session.commit()

    @given(
        email=valid_email_strategy,
        password=valid_password_strategy,
        name=valid_name_strategy,
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture], deadline=None)
    @pytest.mark.asyncio
    async def test_email_case_insensitive_uniqueness(self, email, password, name, db_session):
        """Property: Email uniqueness is case-insensitive"""
        user_service = UserService(db_session)
        email = email.lower()
        
        user1 = await user_service.create_user(email=email, password=password, name=name)
        assert user1 is not None
        
        with pytest.raises(ValueError, match="Email already registered"):
            await user_service.create_user(email=email.upper(), password=password, name=name + " Two")
        
        await db_session.delete(user1)
        await db_session.commit()


class TestPasswordValidationProperty:
    """Property 5: Password Validation - Validates: Requirements 2.3"""

    @given(
        email=valid_email_strategy,
        password=invalid_password_strategy,
        name=valid_name_strategy,
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture], deadline=None)
    @pytest.mark.asyncio
    async def test_invalid_password_rejected(self, email, password, name, db_session):
        """Property: Invalid passwords are always rejected"""
        user_service = UserService(db_session)
        
        with pytest.raises(ValueError):
            await user_service.create_user(email=email, password=password, name=name)

    @given(
        email=valid_email_strategy,
        password=valid_password_strategy,
        name=valid_name_strategy,
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture], deadline=None)
    @pytest.mark.asyncio
    async def test_valid_password_accepted(self, email, password, name, db_session):
        """Property: Valid passwords are always accepted"""
        user_service = UserService(db_session)
        
        user = await user_service.create_user(email=email, password=password, name=name)
        assert user is not None
        assert user.email == email.lower()
        
        await db_session.delete(user)
        await db_session.commit()

    @given(
        email=valid_email_strategy,
        password=valid_password_strategy,
        name=valid_name_strategy,
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture], deadline=None)
    @pytest.mark.asyncio
    async def test_password_too_short_rejected(self, email, password, name, db_session):
        """Property: Passwords shorter than 8 characters are always rejected"""
        user_service = UserService(db_session)
        
        with pytest.raises(ValueError, match="at least 8 characters"):
            await user_service.create_user(email=email, password="Short1!", name=name)

    @given(
        email=valid_email_strategy,
        password=valid_password_strategy,
        name=valid_name_strategy,
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture], deadline=None)
    @pytest.mark.asyncio
    async def test_password_no_uppercase_rejected(self, email, password, name, db_session):
        """Property: Passwords without uppercase are always rejected"""
        user_service = UserService(db_session)
        
        with pytest.raises(ValueError, match="uppercase"):
            await user_service.create_user(email=email, password="lowercase123!", name=name)

    @given(
        email=valid_email_strategy,
        password=valid_password_strategy,
        name=valid_name_strategy,
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture], deadline=None)
    @pytest.mark.asyncio
    async def test_password_no_lowercase_rejected(self, email, password, name, db_session):
        """Property: Passwords without lowercase are always rejected"""
        user_service = UserService(db_session)
        
        with pytest.raises(ValueError, match="lowercase"):
            await user_service.create_user(email=email, password="UPPERCASE123!", name=name)

    @given(
        email=valid_email_strategy,
        password=valid_password_strategy,
        name=valid_name_strategy,
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture], deadline=None)
    @pytest.mark.asyncio
    async def test_password_no_digit_rejected(self, email, password, name, db_session):
        """Property: Passwords without digits are always rejected"""
        user_service = UserService(db_session)
        
        with pytest.raises(ValueError, match="digit"):
            await user_service.create_user(email=email, password="NoDigitHere!", name=name)

    @given(
        email=valid_email_strategy,
        password=valid_password_strategy,
        name=valid_name_strategy,
    )
    @settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture], deadline=None)
    @pytest.mark.asyncio
    async def test_password_no_special_char_rejected(self, email, password, name, db_session):
        """Property: Passwords without special characters are always rejected"""
        user_service = UserService(db_session)
        
        with pytest.raises(ValueError, match="special character"):
            await user_service.create_user(email=email, password="NoSpecialChar123", name=name)

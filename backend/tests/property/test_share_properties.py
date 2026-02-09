"""Property-based tests for share service

This module contains property-based tests that validate universal correctness
properties of the goal sharing system across many generated inputs.

These tests use the real Docker PostgreSQL database to ensure production-like behavior.
No mocks or in-memory databases are used - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Validates:
- Property 8: Share Permission Enforcement (Requirements 10.2, 10.3)
"""

import pytest
import secrets
from datetime import datetime, timedelta, timezone
from hypothesis import given, strategies as st, settings, HealthCheck
from uuid import uuid4

from app.services.share_service import ShareService
from app.services.goal_service import GoalService
from app.services.user_service import UserService
from app.schemas.goal import GoalCreate
from app.utils.database import db_manager


@pytest.fixture(scope="session", autouse=True)
async def initialize_db_for_share_properties():
    """Initialize database connection for all property tests"""
    try:
        await db_manager.initialize()
        is_healthy = await db_manager.health_check()
        if not is_healthy:
            raise RuntimeError("Database health check failed after initialization")
        yield
        await db_manager.close()
    except Exception as e:
        pytest.skip(f"Database initialization failed. Ensure Docker is running: {e}")


@pytest.fixture
async def db_session():
    """Get a database session for property tests"""
    async for session in db_manager.get_session():
        yield session


@pytest.fixture
async def test_user(db_session):
    """Create a test user for share tests"""
    user_service = UserService(db_session)
    user = await user_service.create_user(
        email=f"test-{uuid4()}@example.com",
        password="TestPassword123!",
        name="Test User",
    )
    yield user
    # Cleanup
    await user_service.delete_user(user.id)


@pytest.fixture
async def test_goal(db_session, test_user):
    """Create a test goal for share tests"""
    goal_service = GoalService(db_session)
    goal_data = GoalCreate(
        title="Test Goal",
        priority="medium",
        category="health",
    )
    goal = await goal_service.create_goal(test_user.id, goal_data)
    yield goal


# Strategy for generating valid permissions
valid_permissions_strategy = st.sampled_from(["read", "read-write"])

# Strategy for generating valid expiration days
valid_expiration_strategy = st.one_of(
    st.none(),
    st.integers(min_value=1, max_value=365),
)


class TestSharePermissionEnforcement:
    """Property 8: Share Permission Enforcement - Validates: Requirements 10.2, 10.3"""

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_share_creation_with_valid_permissions(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Creating a share with valid permissions succeeds (Requirement 10.1, 10.2)"""
        share_service = ShareService(db_session)

        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions=permissions,
        )

        assert share is not None
        assert share.id is not None
        assert share.goal_id == test_goal.id
        assert share.shared_by_user_id == test_user.id
        assert share.permissions == permissions
        assert share.share_token is not None
        assert len(share.share_token) > 0

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_shared_goal_accessible_with_valid_token(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Shared goals are accessible with valid share token (Requirement 10.3)"""
        share_service = ShareService(db_session)

        # Create share
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions=permissions,
        )

        # Access shared goal
        accessed_goal = await share_service.get_shared_goal(share.share_token)

        assert accessed_goal is not None
        assert accessed_goal.id == test_goal.id
        assert accessed_goal.title == test_goal.title

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_share_permission_check_read(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Read permission check works correctly (Requirement 10.2, 10.3)"""
        share_service = ShareService(db_session)

        # Create share with any permission
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions=permissions,
        )

        # Check read permission - should always succeed
        has_read = await share_service.check_share_permission(
            share.share_token,
            permission_required="read",
        )

        assert has_read is True

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_share_permission_check_write(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Write permission check enforces read-write requirement (Requirement 10.2)"""
        share_service = ShareService(db_session)

        # Create share with specified permission
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions=permissions,
        )

        # Check write permission
        has_write = await share_service.check_share_permission(
            share.share_token,
            permission_required="read-write",
        )

        # Should only succeed if permissions is "read-write"
        if permissions == "read-write":
            assert has_write is True
        else:
            assert has_write is False

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_revoke_share_removes_access(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Revoking a share removes access (Requirement 10.5)"""
        share_service = ShareService(db_session)

        # Create share
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions=permissions,
        )

        # Verify share is accessible
        accessed_goal = await share_service.get_shared_goal(share.share_token)
        assert accessed_goal is not None

        # Revoke share
        revoked = await share_service.revoke_share(share.id, test_user.id)
        assert revoked is True

        # Verify share is no longer accessible
        accessed_goal = await share_service.get_shared_goal(share.share_token)
        assert accessed_goal is None

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_share_token_is_unique(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Each share has a unique token (Requirement 10.1)"""
        share_service = ShareService(db_session)

        # Create two shares
        share1 = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions=permissions,
        )

        share2 = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions=permissions,
        )

        # Tokens should be different
        assert share1.share_token != share2.share_token

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_share_preserves_goal_data(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Sharing a goal preserves all goal data (Requirement 10.3)"""
        share_service = ShareService(db_session)

        # Create share
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions=permissions,
        )

        # Access shared goal
        accessed_goal = await share_service.get_shared_goal(share.share_token)

        # Verify all data is preserved
        assert accessed_goal.id == test_goal.id
        assert accessed_goal.title == test_goal.title
        assert accessed_goal.description == test_goal.description
        assert accessed_goal.category == test_goal.category
        assert accessed_goal.priority == test_goal.priority
        assert accessed_goal.status == test_goal.status

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_invalid_token_returns_none(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Invalid share tokens return None (Requirement 10.3)"""
        share_service = ShareService(db_session)

        # Try to access with invalid token
        accessed_goal = await share_service.get_shared_goal("invalid-token-12345")

        assert accessed_goal is None

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_revoke_nonexistent_share_returns_false(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Revoking a non-existent share returns False"""
        share_service = ShareService(db_session)

        result = await share_service.revoke_share(uuid4(), test_user.id)
        assert result is False

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_non_owner_cannot_revoke_share(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Non-owner cannot revoke a share (Requirement 10.5)"""
        share_service = ShareService(db_session)
        user_service = UserService(db_session)

        # Create another user
        other_user = await user_service.create_user(
            email=f"other-{uuid4()}@example.com",
            password="TestPassword123!",
            name="Other User",
        )

        try:
            # Create share
            share = await share_service.share_goal(
                goal_id=test_goal.id,
                user_id=test_user.id,
                permissions=permissions,
            )

            # Try to revoke as different user
            with pytest.raises(ValueError) as exc_info:
                await share_service.revoke_share(share.id, other_user.id)

            assert "not the share creator" in str(exc_info.value)
        finally:
            # Cleanup
            await user_service.delete_user(other_user.id)

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_non_owner_cannot_share_goal(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Non-owner cannot share a goal (Requirement 10.1)"""
        share_service = ShareService(db_session)
        user_service = UserService(db_session)

        # Create another user
        other_user = await user_service.create_user(
            email=f"other-{uuid4()}@example.com",
            password="TestPassword123!",
            name="Other User",
        )

        try:
            # Try to share goal as different user
            with pytest.raises(ValueError) as exc_info:
                await share_service.share_goal(
                    goal_id=test_goal.id,
                    user_id=other_user.id,
                    permissions=permissions,
                )

            assert "not the goal owner" in str(exc_info.value)
        finally:
            # Cleanup
            await user_service.delete_user(other_user.id)

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_share_nonexistent_goal_raises_error(
        self,
        permissions,
        db_session,
        test_user,
    ):
        """Property: Sharing a non-existent goal raises error"""
        share_service = ShareService(db_session)

        with pytest.raises(ValueError) as exc_info:
            await share_service.share_goal(
                goal_id=uuid4(),
                user_id=test_user.id,
                permissions=permissions,
            )

        assert "not found" in str(exc_info.value)

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_invalid_permissions_rejected(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Invalid permissions are rejected"""
        share_service = ShareService(db_session)

        with pytest.raises(ValueError) as exc_info:
            await share_service.share_goal(
                goal_id=test_goal.id,
                user_id=test_user.id,
                permissions="invalid-permission",
            )

        assert "Invalid permissions" in str(exc_info.value)

    @given(
        permissions=valid_permissions_strategy,
        expires_in_days=valid_expiration_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_share_expiration_works(
        self,
        permissions,
        expires_in_days,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Share expiration is set correctly (Requirement 10.1)"""
        share_service = ShareService(db_session)

        # Create share with expiration
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions=permissions,
            expires_in_days=expires_in_days,
        )

        if expires_in_days is None:
            assert share.expires_at is None
        else:
            assert share.expires_at is not None
            # Verify expiration is approximately correct (within 1 minute)
            expected_expiration = datetime.now(timezone.utc) + timedelta(days=expires_in_days)
            time_diff = abs((share.expires_at - expected_expiration).total_seconds())
            assert time_diff < 60  # Within 1 minute

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_expired_share_not_accessible(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Expired shares are not accessible (Requirement 10.1)"""
        from datetime import datetime, timezone, timedelta
        
        share_service = ShareService(db_session)

        # Create share with expiration in the past
        past_expiration = datetime.now(timezone.utc) - timedelta(seconds=1)
        
        # Manually create an expired share by setting expires_at to past
        share = await share_service.share_repo.create_share(
            goal_id=test_goal.id,
            shared_by_user_id=test_user.id,
            permissions=permissions,
            share_token=secrets.token_urlsafe(32),
            expires_at=past_expiration,
        )

        # Try to access expired share
        accessed_goal = await share_service.get_shared_goal(share.share_token)

        assert accessed_goal is None

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_get_goal_shares_requires_ownership(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Only goal owner can view shares (Requirement 10.1)"""
        share_service = ShareService(db_session)
        user_service = UserService(db_session)

        # Create another user
        other_user = await user_service.create_user(
            email=f"other-{uuid4()}@example.com",
            password="TestPassword123!",
            name="Other User",
        )

        try:
            # Create share
            await share_service.share_goal(
                goal_id=test_goal.id,
                user_id=test_user.id,
                permissions=permissions,
            )

            # Try to get shares as different user
            with pytest.raises(ValueError) as exc_info:
                await share_service.get_goal_shares(test_goal.id, other_user.id)

            assert "not the goal owner" in str(exc_info.value)
        finally:
            # Cleanup
            await user_service.delete_user(other_user.id)

    @given(permissions=valid_permissions_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_get_goal_shares_returns_all_shares(
        self,
        permissions,
        db_session,
        test_user,
        test_goal,
    ):
        """Property: Getting goal shares returns all shares for that goal (Requirement 10.1)"""
        share_service = ShareService(db_session)

        # Create multiple shares
        share1 = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions=permissions,
        )

        share2 = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions=permissions,
        )

        # Get all shares
        shares = await share_service.get_goal_shares(test_goal.id, test_user.id)

        assert len(shares) >= 2
        share_ids = [s.id for s in shares]
        assert share1.id in share_ids
        assert share2.id in share_ids

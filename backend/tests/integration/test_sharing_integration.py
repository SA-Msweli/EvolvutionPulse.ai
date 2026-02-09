"""Integration tests for goal sharing

These tests validate goal sharing functionality including permission enforcement.
Tests use the real Docker PostgreSQL database - no mocks for database operations.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Validates Requirements: 10.1, 10.2, 10.3, 10.4, 10.5
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.services.goal_service import GoalService
from app.services.share_service import ShareService
from app.services.user_service import UserService
from app.schemas.goal import GoalCreate
from app.utils.database import db_manager


@pytest.fixture(scope="session", autouse=True)
async def initialize_db():
    """Initialize database connection for all tests"""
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
    """Get a database session for tests"""
    async for session in db_manager.get_session():
        yield session


@pytest.fixture
async def user_service(db_session):
    """Create a user service instance with real database"""
    return UserService(db_session)


@pytest.fixture
async def goal_service(db_session):
    """Create a goal service instance with real database"""
    return GoalService(db_session)


@pytest.fixture
async def share_service(db_session):
    """Create a share service instance with real database"""
    return ShareService(db_session)


@pytest.fixture
async def test_user(user_service):
    """Create a test user"""
    user = await user_service.create_user(
        email=f"test-{uuid4()}@example.com",
        password="TestPassword123!",
        name="Test User",
    )
    yield user
    # Cleanup
    await user_service.delete_user(user.id)


@pytest.fixture
async def test_user_2(user_service):
    """Create a second test user"""
    user = await user_service.create_user(
        email=f"test-{uuid4()}@example.com",
        password="TestPassword123!",
        name="Test User Two",
    )
    yield user
    # Cleanup
    await user_service.delete_user(user.id)


@pytest.fixture
async def test_goal(goal_service, test_user):
    """Create a test goal"""
    goal_data = GoalCreate(
        title="Learn Spanish",
        description="Become fluent in Spanish",
        category="education",
        priority="high",
        deadline=datetime.now(timezone.utc) + timedelta(days=90),
    )
    goal = await goal_service.create_goal(test_user.id, goal_data)
    yield goal


class TestSharingWorkflow:
    """Test complete goal sharing workflow"""

    @pytest.mark.asyncio
    async def test_complete_sharing_workflow(self, share_service, goal_service, test_user, test_user_2, test_goal):
        """Test complete workflow: share goal, access it, revoke access"""
        # Step 1: Share goal with read permission
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
        )
        assert share.id is not None
        assert share.share_token is not None

        # Step 2: Access shared goal with token
        shared_goal = await share_service.get_shared_goal(share.share_token)
        assert shared_goal is not None
        assert shared_goal.id == test_goal.id
        assert shared_goal.title == test_goal.title

        # Step 3: Verify read permission
        has_read = await share_service.check_share_permission(share.share_token, "read")
        assert has_read is True

        # Step 4: Verify cannot write with read permission
        has_write = await share_service.check_share_permission(share.share_token, "read-write")
        assert has_write is False

        # Step 5: Revoke share
        success = await share_service.revoke_share(share.id, test_user.id)
        assert success is True

        # Step 6: Verify access is revoked
        shared_goal = await share_service.get_shared_goal(share.share_token)
        assert shared_goal is None

    @pytest.mark.asyncio
    async def test_sharing_with_read_write_permission(self, share_service, test_user, test_goal):
        """Test sharing with read-write permission"""
        # Share with read-write
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read-write",
        )

        # Verify read-write permission
        has_read = await share_service.check_share_permission(share.share_token, "read")
        assert has_read is True

        has_write = await share_service.check_share_permission(share.share_token, "read-write")
        assert has_write is True

    @pytest.mark.asyncio
    async def test_multiple_shares_same_goal(self, share_service, test_user, test_goal):
        """Test creating multiple shares for same goal"""
        # Create first share
        share1 = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
        )

        # Create second share with different permissions
        share2 = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read-write",
        )

        # Both shares should work independently
        goal1 = await share_service.get_shared_goal(share1.share_token)
        goal2 = await share_service.get_shared_goal(share2.share_token)

        assert goal1 is not None
        assert goal2 is not None
        assert goal1.id == goal2.id

        # Verify different permissions
        assert await share_service.check_share_permission(share1.share_token, "read-write") is False
        assert await share_service.check_share_permission(share2.share_token, "read-write") is True

    @pytest.mark.asyncio
    async def test_share_expiration_workflow(self, share_service, test_user, test_goal):
        """Test share expiration workflow"""
        # Create share that expires in 7 days
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
            expires_in_days=7,
        )

        # Should be accessible now
        goal = await share_service.get_shared_goal(share.share_token)
        assert goal is not None

        # Create share that expires in the past
        expired_share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
            expires_in_days=-1,
        )

        # Should not be accessible
        goal = await share_service.get_shared_goal(expired_share.share_token)
        assert goal is None

    @pytest.mark.asyncio
    async def test_permission_enforcement_on_read_share(self, share_service, test_user, test_goal):
        """Test that read-only shares enforce read permission"""
        # Create read-only share
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
        )

        # Verify read permission is granted
        assert await share_service.check_share_permission(share.share_token, "read") is True

        # Verify write permission is denied
        assert await share_service.check_share_permission(share.share_token, "read-write") is False

    @pytest.mark.asyncio
    async def test_permission_enforcement_on_read_write_share(self, share_service, test_user, test_goal):
        """Test that read-write shares grant both permissions"""
        # Create read-write share
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read-write",
        )

        # Verify both permissions are granted
        assert await share_service.check_share_permission(share.share_token, "read") is True
        assert await share_service.check_share_permission(share.share_token, "read-write") is True

    @pytest.mark.asyncio
    async def test_share_with_specific_user(self, share_service, test_user, test_user_2, test_goal):
        """Test sharing goal with specific user"""
        # Share with specific user
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
            shared_with_user_id=test_user_2.id,
        )

        # Verify share is created with specific user
        assert share.shared_with_user_id == test_user_2.id

        # Verify share is accessible
        goal = await share_service.get_shared_goal(share.share_token)
        assert goal is not None

    @pytest.mark.asyncio
    async def test_get_all_shares_for_goal(self, share_service, test_user, test_goal):
        """Test retrieving all shares for a goal"""
        # Create multiple shares
        share1 = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
        )
        share2 = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read-write",
        )

        # Get all shares
        shares = await share_service.get_goal_shares(test_goal.id, test_user.id)

        # Verify all shares are returned
        assert len(shares) >= 2
        share_ids = {s.id for s in shares}
        assert share1.id in share_ids
        assert share2.id in share_ids

    @pytest.mark.asyncio
    async def test_get_all_user_shares(self, share_service, test_user, test_goal):
        """Test retrieving all shares created by user"""
        # Create share
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
        )

        # Get all user shares
        shares = await share_service.get_user_shares(test_user.id)

        # Verify share is in list
        assert len(shares) >= 1
        assert any(s.id == share.id for s in shares)

    @pytest.mark.asyncio
    async def test_revoke_share_prevents_access(self, share_service, test_user, test_goal):
        """Test that revoking share prevents further access"""
        # Create share
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
        )

        # Verify access works
        goal = await share_service.get_shared_goal(share.share_token)
        assert goal is not None

        # Revoke share
        await share_service.revoke_share(share.id, test_user.id)

        # Verify access is denied
        goal = await share_service.get_shared_goal(share.share_token)
        assert goal is None

    @pytest.mark.asyncio
    async def test_invalid_share_token_returns_none(self, share_service):
        """Test that invalid share token returns None"""
        goal = await share_service.get_shared_goal("invalid-token-xyz")
        assert goal is None

    @pytest.mark.asyncio
    async def test_non_owner_cannot_share_goal(self, share_service, test_user, test_user_2, test_goal):
        """Test that non-owner cannot share goal"""
        with pytest.raises(ValueError, match="not the goal owner"):
            await share_service.share_goal(
                goal_id=test_goal.id,
                user_id=test_user_2.id,  # Different user
                permissions="read",
            )

    @pytest.mark.asyncio
    async def test_non_creator_cannot_revoke_share(self, share_service, test_user, test_user_2, test_goal):
        """Test that non-creator cannot revoke share"""
        # Create share
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
        )

        # Try to revoke as different user
        with pytest.raises(ValueError, match="not the share creator"):
            await share_service.revoke_share(share.id, test_user_2.id)

    @pytest.mark.asyncio
    async def test_non_owner_cannot_view_shares(self, share_service, test_user, test_user_2, test_goal):
        """Test that non-owner cannot view goal shares"""
        with pytest.raises(ValueError, match="not the goal owner"):
            await share_service.get_goal_shares(test_goal.id, test_user_2.id)
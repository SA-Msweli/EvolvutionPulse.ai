"""Integration tests for goal sharing endpoints

These tests use the real Docker PostgreSQL database to validate goal sharing operations.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse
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


class TestShareGoal:
    """Test goal sharing functionality"""

    @pytest.mark.asyncio
    async def test_share_goal_with_read_permission(self, share_service, test_user, test_goal):
        """Test sharing a goal with read permission"""
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
        )

        assert share.id is not None
        assert share.goal_id == test_goal.id
        assert share.shared_by_user_id == test_user.id
        assert share.permissions == "read"
        assert share.share_token is not None
        assert len(share.share_token) > 20  # Verify token is generated

    @pytest.mark.asyncio
    async def test_share_goal_with_read_write_permission(self, share_service, test_user, test_goal):
        """Test sharing a goal with read-write permission"""
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read-write",
        )

        assert share.permissions == "read-write"

    @pytest.mark.asyncio
    async def test_share_goal_with_expiration(self, share_service, test_user, test_goal):
        """Test sharing a goal with expiration"""
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
            expires_in_days=7,
        )

        assert share.expires_at is not None
        # Verify expiration is approximately 7 days from now
        time_diff = (share.expires_at - datetime.now(timezone.utc)).total_seconds()
        assert 6 * 24 * 3600 < time_diff < 8 * 24 * 3600  # Between 6 and 8 days

    @pytest.mark.asyncio
    async def test_share_goal_with_specific_user(self, share_service, test_user, test_user_2, test_goal):
        """Test sharing a goal with a specific user"""
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
            shared_with_user_id=test_user_2.id,
        )

        assert share.shared_with_user_id == test_user_2.id

    @pytest.mark.asyncio
    async def test_share_goal_not_owner_fails(self, share_service, test_user, test_user_2, test_goal):
        """Test that non-owner cannot share goal"""
        with pytest.raises(ValueError, match="not the goal owner"):
            await share_service.share_goal(
                goal_id=test_goal.id,
                user_id=test_user_2.id,  # Different user
                permissions="read",
            )

    @pytest.mark.asyncio
    async def test_share_goal_invalid_permission_fails(self, share_service, test_user, test_goal):
        """Test that invalid permission is rejected"""
        with pytest.raises(ValueError, match="Invalid permissions"):
            await share_service.share_goal(
                goal_id=test_goal.id,
                user_id=test_user.id,
                permissions="invalid",
            )

    @pytest.mark.asyncio
    async def test_share_goal_nonexistent_goal_fails(self, share_service, test_user):
        """Test that sharing nonexistent goal fails"""
        with pytest.raises(ValueError, match="not found"):
            await share_service.share_goal(
                goal_id=uuid4(),
                user_id=test_user.id,
                permissions="read",
            )


class TestGetSharedGoal:
    """Test accessing shared goals"""

    @pytest.mark.asyncio
    async def test_get_shared_goal_with_valid_token(self, share_service, test_user, test_goal):
        """Test accessing shared goal with valid token"""
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
        )

        # Access shared goal
        shared_goal = await share_service.get_shared_goal(share.share_token)

        assert shared_goal is not None
        assert shared_goal.id == test_goal.id
        assert shared_goal.title == test_goal.title

    @pytest.mark.asyncio
    async def test_get_shared_goal_with_invalid_token(self, share_service):
        """Test accessing shared goal with invalid token"""
        shared_goal = await share_service.get_shared_goal("invalid-token")

        assert shared_goal is None

    @pytest.mark.asyncio
    async def test_get_shared_goal_expired_fails(self, share_service, test_user, test_goal):
        """Test that accessing expired share fails"""
        # Create share that expires in the past
        from datetime import datetime, timezone
        past_time = datetime.now(timezone.utc) - timedelta(days=1)
        
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
            expires_in_days=-1,  # Expires in the past
        )

        # Try to access - should fail because it's expired
        shared_goal = await share_service.get_shared_goal(share.share_token)

        assert shared_goal is None


class TestCheckSharePermission:
    """Test share permission checking"""

    @pytest.mark.asyncio
    async def test_check_read_permission_with_read_share(self, share_service, test_user, test_goal):
        """Test checking read permission on read share"""
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
        )

        has_permission = await share_service.check_share_permission(
            share.share_token,
            permission_required="read",
        )

        assert has_permission is True

    @pytest.mark.asyncio
    async def test_check_read_write_permission_with_read_share_fails(self, share_service, test_user, test_goal):
        """Test that read-write permission check fails on read share"""
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
        )

        has_permission = await share_service.check_share_permission(
            share.share_token,
            permission_required="read-write",
        )

        assert has_permission is False

    @pytest.mark.asyncio
    async def test_check_read_write_permission_with_read_write_share(self, share_service, test_user, test_goal):
        """Test checking read-write permission on read-write share"""
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read-write",
        )

        has_permission = await share_service.check_share_permission(
            share.share_token,
            permission_required="read-write",
        )

        assert has_permission is True

    @pytest.mark.asyncio
    async def test_check_permission_with_invalid_token(self, share_service):
        """Test checking permission with invalid token"""
        has_permission = await share_service.check_share_permission(
            "invalid-token",
            permission_required="read",
        )

        assert has_permission is False


class TestRevokeShare:
    """Test revoking goal shares"""

    @pytest.mark.asyncio
    async def test_revoke_share_by_creator(self, share_service, test_user, test_goal):
        """Test revoking share by creator"""
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
        )

        # Revoke share
        success = await share_service.revoke_share(
            share_id=share.id,
            user_id=test_user.id,
        )

        assert success is True

        # Verify share is revoked
        shared_goal = await share_service.get_shared_goal(share.share_token)
        assert shared_goal is None

    @pytest.mark.asyncio
    async def test_revoke_share_not_creator_fails(self, share_service, test_user, test_user_2, test_goal):
        """Test that non-creator cannot revoke share"""
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
        )

        # Try to revoke as different user
        with pytest.raises(ValueError, match="not the share creator"):
            await share_service.revoke_share(
                share_id=share.id,
                user_id=test_user_2.id,
            )

    @pytest.mark.asyncio
    async def test_revoke_nonexistent_share_fails(self, share_service, test_user):
        """Test revoking nonexistent share"""
        success = await share_service.revoke_share(
            share_id=uuid4(),
            user_id=test_user.id,
        )

        assert success is False


class TestGetGoalShares:
    """Test retrieving goal shares"""

    @pytest.mark.asyncio
    async def test_get_goal_shares_by_owner(self, share_service, test_user, test_goal):
        """Test getting shares for a goal by owner"""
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

        # Get shares
        shares = await share_service.get_goal_shares(
            goal_id=test_goal.id,
            user_id=test_user.id,
        )

        assert len(shares) == 2
        share_ids = {share.id for share in shares}
        assert share1.id in share_ids
        assert share2.id in share_ids

    @pytest.mark.asyncio
    async def test_get_goal_shares_not_owner_fails(self, share_service, test_user, test_user_2, test_goal):
        """Test that non-owner cannot get shares"""
        with pytest.raises(ValueError, match="not the goal owner"):
            await share_service.get_goal_shares(
                goal_id=test_goal.id,
                user_id=test_user_2.id,
            )


class TestGetUserShares:
    """Test retrieving user's shares"""

    @pytest.mark.asyncio
    async def test_get_user_shares(self, share_service, test_user, test_goal):
        """Test getting all shares created by user"""
        # Create share
        share = await share_service.share_goal(
            goal_id=test_goal.id,
            user_id=test_user.id,
            permissions="read",
        )

        # Get user shares
        shares = await share_service.get_user_shares(test_user.id)

        assert len(shares) >= 1
        assert any(s.id == share.id for s in shares)

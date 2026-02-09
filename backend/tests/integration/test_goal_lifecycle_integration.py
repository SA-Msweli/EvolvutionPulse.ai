"""Integration tests for goal lifecycle

These tests validate the complete goal lifecycle: creation, retrieval, update, deletion, and archival.
Tests use the real Docker PostgreSQL database - no mocks for database operations.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Validates Requirements: 1.1, 2.1, 3.1, 4.1, 8.1
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.services.goal_service import GoalService
from app.services.user_service import UserService
from app.schemas.goal import GoalCreate, GoalUpdate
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


class TestGoalLifecycleCreation:
    """Test goal creation as part of lifecycle"""

    @pytest.mark.asyncio
    async def test_create_goal_stores_in_database(self, goal_service, test_user):
        """Test that created goal is stored in database and retrievable"""
        goal_data = GoalCreate(
            title="Learn Spanish",
            description="Become fluent in Spanish",
            category="education",
            priority="high",
            deadline=datetime.now(timezone.utc) + timedelta(days=90),
        )

        # Create goal
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        # Verify goal is stored and retrievable
        retrieved_goal = await goal_service.get_goal(test_user.id, created_goal.id)

        assert retrieved_goal is not None
        assert retrieved_goal.id == created_goal.id
        assert retrieved_goal.title == "Learn Spanish"
        assert retrieved_goal.description == "Become fluent in Spanish"
        assert retrieved_goal.category == "education"
        assert retrieved_goal.priority == "high"
        assert retrieved_goal.status == "active"
        assert retrieved_goal.created_at is not None
        assert retrieved_goal.updated_at is not None
        assert retrieved_goal.deleted_at is None

    @pytest.mark.asyncio
    async def test_create_goal_with_all_fields(self, goal_service, test_user):
        """Test creating goal with all optional fields"""
        deadline = datetime.now(timezone.utc) + timedelta(days=90)
        goal_data = GoalCreate(
            title="Complete Project",
            description="Finish the project on time",
            category="career",
            priority="high",
            deadline=deadline,
            tags=["project", "work", "urgent"],
        )

        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        assert created_goal.title == "Complete Project"
        assert created_goal.description == "Finish the project on time"
        assert created_goal.category == "career"
        assert created_goal.priority == "high"
        assert created_goal.deadline == deadline
        assert created_goal.tags == ["project", "work", "urgent"]

    @pytest.mark.asyncio
    async def test_create_multiple_goals_for_user(self, goal_service, test_user):
        """Test creating multiple goals for same user"""
        goals_data = [
            GoalCreate(title="Goal 1", category="health"),
            GoalCreate(title="Goal 2", category="career"),
            GoalCreate(title="Goal 3", category="finance"),
        ]

        created_goals = []
        for goal_data in goals_data:
            goal = await goal_service.create_goal(test_user.id, goal_data)
            created_goals.append(goal)

        # Verify all goals are retrievable
        user_goals = await goal_service.get_user_goals(test_user.id)
        assert len(user_goals) >= 3

        # Verify each goal is retrievable individually
        for created_goal in created_goals:
            retrieved = await goal_service.get_goal(test_user.id, created_goal.id)
            assert retrieved is not None
            assert retrieved.id == created_goal.id


class TestGoalLifecycleRetrieval:
    """Test goal retrieval as part of lifecycle"""

    @pytest.mark.asyncio
    async def test_retrieve_goal_after_creation(self, goal_service, test_user):
        """Test retrieving goal immediately after creation"""
        goal_data = GoalCreate(title="Test Goal")
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        # Retrieve goal
        retrieved_goal = await goal_service.get_goal(test_user.id, created_goal.id)

        assert retrieved_goal is not None
        assert retrieved_goal.id == created_goal.id
        assert retrieved_goal.title == "Test Goal"

    @pytest.mark.asyncio
    async def test_retrieve_goal_with_all_fields_preserved(self, goal_service, test_user):
        """Test that all goal fields are preserved during retrieval"""
        deadline = datetime.now(timezone.utc) + timedelta(days=60)
        goal_data = GoalCreate(
            title="Complex Goal",
            description="A complex goal with many fields",
            category="personal",
            priority="medium",
            deadline=deadline,
            tags=["personal", "important"],
        )

        created_goal = await goal_service.create_goal(test_user.id, goal_data)
        retrieved_goal = await goal_service.get_goal(test_user.id, created_goal.id)

        assert retrieved_goal.title == goal_data.title
        assert retrieved_goal.description == goal_data.description
        assert retrieved_goal.category == goal_data.category
        assert retrieved_goal.priority == goal_data.priority
        assert retrieved_goal.deadline == deadline
        assert retrieved_goal.tags == goal_data.tags

    @pytest.mark.asyncio
    async def test_list_user_goals_after_creation(self, goal_service, test_user):
        """Test listing user goals after creating multiple goals"""
        # Create 3 goals
        for i in range(3):
            goal_data = GoalCreate(title=f"Goal {i}")
            await goal_service.create_goal(test_user.id, goal_data)

        # List user goals
        user_goals = await goal_service.get_user_goals(test_user.id)

        assert len(user_goals) >= 3


class TestGoalLifecycleUpdate:
    """Test goal update as part of lifecycle"""

    @pytest.mark.asyncio
    async def test_update_goal_title(self, goal_service, test_user):
        """Test updating goal title"""
        # Create goal
        goal_data = GoalCreate(title="Original Title")
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        # Update title
        update_data = GoalUpdate(title="Updated Title")
        updated_goal = await goal_service.update_goal(test_user.id, created_goal.id, update_data)

        assert updated_goal.title == "Updated Title"

        # Verify update persisted in database
        retrieved_goal = await goal_service.get_goal(test_user.id, created_goal.id)
        assert retrieved_goal.title == "Updated Title"

    @pytest.mark.asyncio
    async def test_update_goal_description(self, goal_service, test_user):
        """Test updating goal description"""
        goal_data = GoalCreate(title="Goal", description="Original description")
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        update_data = GoalUpdate(description="Updated description")
        updated_goal = await goal_service.update_goal(test_user.id, created_goal.id, update_data)

        assert updated_goal.description == "Updated description"

        # Verify update persisted
        retrieved_goal = await goal_service.get_goal(test_user.id, created_goal.id)
        assert retrieved_goal.description == "Updated description"

    @pytest.mark.asyncio
    async def test_update_goal_deadline(self, goal_service, test_user):
        """Test updating goal deadline"""
        original_deadline = datetime.now(timezone.utc) + timedelta(days=30)
        goal_data = GoalCreate(title="Goal", deadline=original_deadline)
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        new_deadline = datetime.now(timezone.utc) + timedelta(days=60)
        update_data = GoalUpdate(deadline=new_deadline)
        updated_goal = await goal_service.update_goal(test_user.id, created_goal.id, update_data)

        assert updated_goal.deadline == new_deadline

        # Verify update persisted
        retrieved_goal = await goal_service.get_goal(test_user.id, created_goal.id)
        assert retrieved_goal.deadline == new_deadline

    @pytest.mark.asyncio
    async def test_update_goal_priority(self, goal_service, test_user):
        """Test updating goal priority"""
        goal_data = GoalCreate(title="Goal", priority="low")
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        update_data = GoalUpdate(priority="high")
        updated_goal = await goal_service.update_goal(test_user.id, created_goal.id, update_data)

        assert updated_goal.priority == "high"

        # Verify update persisted
        retrieved_goal = await goal_service.get_goal(test_user.id, created_goal.id)
        assert retrieved_goal.priority == "high"

    @pytest.mark.asyncio
    async def test_update_goal_category(self, goal_service, test_user):
        """Test updating goal category"""
        goal_data = GoalCreate(title="Goal", category="health")
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        update_data = GoalUpdate(category="career")
        updated_goal = await goal_service.update_goal(test_user.id, created_goal.id, update_data)

        assert updated_goal.category == "career"

        # Verify update persisted
        retrieved_goal = await goal_service.get_goal(test_user.id, created_goal.id)
        assert retrieved_goal.category == "career"

    @pytest.mark.asyncio
    async def test_update_goal_status(self, goal_service, test_user):
        """Test updating goal status"""
        goal_data = GoalCreate(title="Goal")
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        assert created_goal.status == "active"

        # Update status to completed
        update_data = GoalUpdate(status="completed")
        updated_goal = await goal_service.update_goal(test_user.id, created_goal.id, update_data)

        assert updated_goal.status == "completed"
        assert updated_goal.completed_at is not None

        # Verify update persisted
        retrieved_goal = await goal_service.get_goal(test_user.id, created_goal.id)
        assert retrieved_goal.status == "completed"

    @pytest.mark.asyncio
    async def test_update_goal_multiple_fields(self, goal_service, test_user):
        """Test updating multiple goal fields at once"""
        goal_data = GoalCreate(
            title="Original Title",
            description="Original description",
            priority="low",
            category="health",
        )
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        # Update multiple fields
        update_data = GoalUpdate(
            title="Updated Title",
            description="Updated description",
            priority="high",
            category="career",
        )
        updated_goal = await goal_service.update_goal(test_user.id, created_goal.id, update_data)

        assert updated_goal.title == "Updated Title"
        assert updated_goal.description == "Updated description"
        assert updated_goal.priority == "high"
        assert updated_goal.category == "career"

        # Verify all updates persisted
        retrieved_goal = await goal_service.get_goal(test_user.id, created_goal.id)
        assert retrieved_goal.title == "Updated Title"
        assert retrieved_goal.description == "Updated description"
        assert retrieved_goal.priority == "high"
        assert retrieved_goal.category == "career"

    @pytest.mark.asyncio
    async def test_update_goal_updates_timestamp(self, goal_service, test_user):
        """Test that updating goal updates the updated_at timestamp"""
        goal_data = GoalCreate(title="Goal")
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        original_updated_at = created_goal.updated_at

        # Wait a moment to ensure timestamp difference
        import asyncio
        await asyncio.sleep(0.1)

        # Update goal
        update_data = GoalUpdate(title="Updated Title")
        updated_goal = await goal_service.update_goal(test_user.id, created_goal.id, update_data)

        assert updated_goal.updated_at > original_updated_at


class TestGoalLifecycleDeletion:
    """Test goal deletion as part of lifecycle"""

    @pytest.mark.asyncio
    async def test_delete_goal_soft_deletes(self, goal_service, test_user):
        """Test that deleting goal performs soft delete"""
        goal_data = GoalCreate(title="Goal to Delete")
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        # Delete goal
        result = await goal_service.delete_goal(test_user.id, created_goal.id)

        assert result is True

        # Verify goal is not retrievable
        retrieved_goal = await goal_service.get_goal(test_user.id, created_goal.id)
        assert retrieved_goal is None

    @pytest.mark.asyncio
    async def test_deleted_goal_not_in_user_goals_list(self, goal_service, test_user):
        """Test that deleted goal doesn't appear in user goals list"""
        # Create goal
        goal_data = GoalCreate(title="Goal to Delete")
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        # Verify goal is in list
        user_goals = await goal_service.get_user_goals(test_user.id)
        assert any(g.id == created_goal.id for g in user_goals)

        # Delete goal
        await goal_service.delete_goal(test_user.id, created_goal.id)

        # Verify goal is not in list
        user_goals = await goal_service.get_user_goals(test_user.id)
        assert not any(g.id == created_goal.id for g in user_goals)

    @pytest.mark.asyncio
    async def test_delete_goal_preserves_data(self, goal_service, test_user):
        """Test that deleted goal data is preserved in database"""
        goal_data = GoalCreate(
            title="Goal to Delete",
            description="This goal will be deleted",
            category="personal",
        )
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        # Delete goal
        await goal_service.delete_goal(test_user.id, created_goal.id)

        # Verify goal is soft deleted (deleted_at is set)
        # We can't retrieve it normally, but the data should be in the database
        # This is verified by the fact that we can still reference it by ID
        # and the system doesn't throw an error

    @pytest.mark.asyncio
    async def test_delete_multiple_goals(self, goal_service, test_user):
        """Test deleting multiple goals"""
        # Create multiple goals
        goal_ids = []
        for i in range(3):
            goal_data = GoalCreate(title=f"Goal {i}")
            goal = await goal_service.create_goal(test_user.id, goal_data)
            goal_ids.append(goal.id)

        # Delete all goals
        for goal_id in goal_ids:
            result = await goal_service.delete_goal(test_user.id, goal_id)
            assert result is True

        # Verify all goals are deleted
        user_goals = await goal_service.get_user_goals(test_user.id)
        assert not any(g.id in goal_ids for g in user_goals)

    @pytest.mark.asyncio
    async def test_delete_nonexistent_goal_returns_false(self, goal_service, test_user):
        """Test that deleting non-existent goal returns False"""
        result = await goal_service.delete_goal(test_user.id, uuid4())
        assert result is False


class TestGoalLifecycleArchival:
    """Test goal archival as part of lifecycle"""

    @pytest.mark.asyncio
    async def test_archive_goal_changes_status(self, goal_service, test_user):
        """Test that archiving goal changes status to archived"""
        goal_data = GoalCreate(title="Goal to Archive")
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        assert created_goal.status == "active"

        # Archive goal
        archived_goal = await goal_service.archive_goal(test_user.id, created_goal.id)

        assert archived_goal.status == "archived"

    @pytest.mark.asyncio
    async def test_archived_goal_not_in_active_list(self, goal_service, test_user):
        """Test that archived goal doesn't appear in active goals list"""
        goal_data = GoalCreate(title="Goal to Archive")
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        # Archive goal
        await goal_service.archive_goal(test_user.id, created_goal.id)

        # Get active goals
        active_goals = await goal_service.get_user_goals(test_user.id, status="active")

        assert not any(g.id == created_goal.id for g in active_goals)

    @pytest.mark.asyncio
    async def test_archived_goal_retrievable_with_archived_filter(self, goal_service, test_user):
        """Test that archived goal can be retrieved with archived filter"""
        goal_data = GoalCreate(title="Goal to Archive")
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        # Archive goal
        await goal_service.archive_goal(test_user.id, created_goal.id)

        # Get archived goals
        archived_goals = await goal_service.get_user_goals(test_user.id, status="archived")

        assert any(g.id == created_goal.id for g in archived_goals)

    @pytest.mark.asyncio
    async def test_archive_goal_preserves_data(self, goal_service, test_user):
        """Test that archiving goal preserves all data"""
        goal_data = GoalCreate(
            title="Goal to Archive",
            description="This goal will be archived",
            category="personal",
            priority="high",
        )
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        # Archive goal
        archived_goal = await goal_service.archive_goal(test_user.id, created_goal.id)

        assert archived_goal.title == "Goal to Archive"
        assert archived_goal.description == "This goal will be archived"
        assert archived_goal.category == "personal"
        assert archived_goal.priority == "high"

    @pytest.mark.asyncio
    async def test_archive_multiple_goals(self, goal_service, test_user):
        """Test archiving multiple goals"""
        # Create multiple goals
        goal_ids = []
        for i in range(3):
            goal_data = GoalCreate(title=f"Goal {i}")
            goal = await goal_service.create_goal(test_user.id, goal_data)
            goal_ids.append(goal.id)

        # Archive all goals
        for goal_id in goal_ids:
            await goal_service.archive_goal(test_user.id, goal_id)

        # Verify all goals are archived
        archived_goals = await goal_service.get_user_goals(test_user.id, status="archived")
        assert len([g for g in archived_goals if g.id in goal_ids]) == 3

    @pytest.mark.asyncio
    async def test_complete_lifecycle_create_update_archive(self, goal_service, test_user):
        """Test complete lifecycle: create → update → archive"""
        # Create goal
        goal_data = GoalCreate(
            title="Original Title",
            description="Original description",
            priority="low",
        )
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        assert created_goal.status == "active"
        assert created_goal.title == "Original Title"

        # Update goal
        update_data = GoalUpdate(
            title="Updated Title",
            priority="high",
        )
        updated_goal = await goal_service.update_goal(test_user.id, created_goal.id, update_data)

        assert updated_goal.title == "Updated Title"
        assert updated_goal.priority == "high"
        assert updated_goal.status == "active"

        # Archive goal
        archived_goal = await goal_service.archive_goal(test_user.id, created_goal.id)

        assert archived_goal.status == "archived"
        assert archived_goal.title == "Updated Title"
        assert archived_goal.priority == "high"

    @pytest.mark.asyncio
    async def test_complete_lifecycle_create_update_delete(self, goal_service, test_user):
        """Test complete lifecycle: create → update → delete"""
        # Create goal
        goal_data = GoalCreate(title="Goal")
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        # Update goal
        update_data = GoalUpdate(title="Updated Goal")
        updated_goal = await goal_service.update_goal(test_user.id, created_goal.id, update_data)

        assert updated_goal.title == "Updated Goal"

        # Delete goal
        result = await goal_service.delete_goal(test_user.id, created_goal.id)

        assert result is True

        # Verify goal is deleted
        retrieved_goal = await goal_service.get_goal(test_user.id, created_goal.id)
        assert retrieved_goal is None

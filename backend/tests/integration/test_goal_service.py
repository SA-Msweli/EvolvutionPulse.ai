"""Integration tests for goal service

These tests use the real Docker PostgreSQL database to validate goal operations.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from pydantic import ValidationError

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


class TestGoalServiceCreateGoal:
    """Test goal creation functionality"""

    @pytest.mark.asyncio
    async def test_create_goal_with_valid_data(self, goal_service, test_user):
        """Test creating goal with valid data"""
        goal_data = GoalCreate(
            title="Learn Spanish",
            description="Become fluent in Spanish",
            category="education",
            priority="high",
            deadline=datetime.now(timezone.utc) + timedelta(days=90),
        )

        goal = await goal_service.create_goal(test_user.id, goal_data)

        assert goal.id is not None
        assert goal.user_id == test_user.id
        assert goal.title == "Learn Spanish"
        assert goal.description == "Become fluent in Spanish"
        assert goal.category == "education"
        assert goal.priority == "high"
        assert goal.status == "active"
        assert goal.deleted_at is None

    @pytest.mark.asyncio
    async def test_create_goal_with_minimal_data(self, goal_service, test_user):
        """Test creating goal with minimal data"""
        goal_data = GoalCreate(title="Simple Goal")

        goal = await goal_service.create_goal(test_user.id, goal_data)

        assert goal.id is not None
        assert goal.title == "Simple Goal"
        assert goal.priority == "medium"
        assert goal.status == "active"

    @pytest.mark.asyncio
    async def test_create_goal_with_tags(self, goal_service, test_user):
        """Test creating goal with tags"""
        goal_data = GoalCreate(
            title="Learn Spanish",
            tags=["language", "education"],
        )

        goal = await goal_service.create_goal(test_user.id, goal_data)

        assert goal.tags == ["language", "education"]

    @pytest.mark.asyncio
    async def test_create_goal_with_short_title_fails(self, goal_service, test_user):
        """Test creating goal with title too short fails"""
        with pytest.raises(ValidationError):
            GoalCreate(title="AB")

    @pytest.mark.asyncio
    async def test_create_goal_with_past_deadline_fails(self, goal_service, test_user):
        """Test creating goal with past deadline fails"""
        with pytest.raises(ValidationError):
            GoalCreate(
                title="Learn Spanish",
                deadline=datetime.now(timezone.utc) - timedelta(days=1),
            )

    @pytest.mark.asyncio
    async def test_create_goal_with_invalid_priority_fails(self, goal_service, test_user):
        """Test creating goal with invalid priority fails"""
        with pytest.raises(ValidationError):
            GoalCreate(
                title="Learn Spanish",
                priority="invalid",
            )

    @pytest.mark.asyncio
    async def test_create_goal_with_nonexistent_parent_fails(self, goal_service, test_user):
        """Test creating goal with non-existent parent fails"""
        goal_data = GoalCreate(
            title="Learn Spanish",
            parent_goal_id=uuid4(),
        )

        with pytest.raises(ValueError, match="Parent goal does not exist"):
            await goal_service.create_goal(test_user.id, goal_data)

    @pytest.mark.asyncio
    async def test_create_goal_with_parent_from_different_user_fails(self, goal_service, user_service):
        """Test creating goal with parent from different user fails"""
        # Create two users
        user1 = await user_service.create_user(
            email=f"user1-{uuid4()}@example.com",
            password="TestPassword123!",
            name="User One",
        )
        user2 = await user_service.create_user(
            email=f"user2-{uuid4()}@example.com",
            password="TestPassword123!",
            name="User Two",
        )

        # Create goal for user1
        goal_data1 = GoalCreate(title="Parent Goal")
        parent_goal = await goal_service.create_goal(user1.id, goal_data1)

        # Try to create goal for user2 with user1's goal as parent
        goal_data2 = GoalCreate(
            title="Child Goal",
            parent_goal_id=parent_goal.id,
        )

        with pytest.raises(ValueError, match="Parent goal must belong to the same user"):
            await goal_service.create_goal(user2.id, goal_data2)

        # Cleanup
        await user_service.delete_user(user1.id)
        await user_service.delete_user(user2.id)


class TestGoalServiceGetGoal:
    """Test goal retrieval functionality"""

    @pytest.mark.asyncio
    async def test_get_goal_by_id(self, goal_service, test_user):
        """Test getting goal by ID"""
        goal_data = GoalCreate(title="Learn Spanish")
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        goal = await goal_service.get_goal(test_user.id, created_goal.id)

        assert goal is not None
        assert goal.id == created_goal.id
        assert goal.title == "Learn Spanish"

    @pytest.mark.asyncio
    async def test_get_nonexistent_goal_returns_none(self, goal_service, test_user):
        """Test getting non-existent goal returns None"""
        goal = await goal_service.get_goal(test_user.id, uuid4())
        assert goal is None

    @pytest.mark.asyncio
    async def test_get_goal_from_different_user_fails(self, goal_service, user_service):
        """Test getting goal from different user fails"""
        # Create two users
        user1 = await user_service.create_user(
            email=f"user1-{uuid4()}@example.com",
            password="TestPassword123!",
            name="User One",
        )
        user2 = await user_service.create_user(
            email=f"user2-{uuid4()}@example.com",
            password="TestPassword123!",
            name="User Two",
        )

        # Create goal for user1
        goal_data = GoalCreate(title="User1 Goal")
        goal = await goal_service.create_goal(user1.id, goal_data)

        # Try to get goal as user2
        with pytest.raises(ValueError, match="Goal does not belong to this user"):
            await goal_service.get_goal(user2.id, goal.id)

        # Cleanup
        await user_service.delete_user(user1.id)
        await user_service.delete_user(user2.id)


class TestGoalServiceGetUserGoals:
    """Test getting user's goals"""

    @pytest.mark.asyncio
    async def test_get_user_goals(self, goal_service, test_user):
        """Test getting user's goals"""
        # Create multiple goals
        for i in range(3):
            goal_data = GoalCreate(title=f"Goal {i}")
            await goal_service.create_goal(test_user.id, goal_data)

        goals = await goal_service.get_user_goals(test_user.id)

        assert len(goals) == 3

    @pytest.mark.asyncio
    async def test_get_user_goals_with_status_filter(self, goal_service, test_user):
        """Test getting user's goals with status filter"""
        # Create active goal
        goal_data1 = GoalCreate(title="Active Goal")
        goal1 = await goal_service.create_goal(test_user.id, goal_data1)

        # Create completed goal
        goal_data2 = GoalCreate(title="Completed Goal")
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)
        await goal_service.update_goal(
            test_user.id,
            goal2.id,
            GoalUpdate(status="completed"),
        )

        # Get active goals
        active_goals = await goal_service.get_user_goals(test_user.id, status="active")
        assert len(active_goals) == 1
        assert active_goals[0].id == goal1.id

        # Get completed goals
        completed_goals = await goal_service.get_user_goals(test_user.id, status="completed")
        assert len(completed_goals) == 1
        assert completed_goals[0].id == goal2.id

    @pytest.mark.asyncio
    async def test_get_user_goals_with_category_filter(self, goal_service, test_user):
        """Test getting user's goals with category filter"""
        # Create goals with different categories
        goal_data1 = GoalCreate(title="Health Goal", category="health")
        await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(title="Career Goal", category="career")
        await goal_service.create_goal(test_user.id, goal_data2)

        # Get health goals
        health_goals = await goal_service.get_user_goals(test_user.id, category="health")
        assert len(health_goals) == 1
        assert health_goals[0].category == "health"

    @pytest.mark.asyncio
    async def test_get_user_goals_with_priority_filter(self, goal_service, test_user):
        """Test getting user's goals with priority filter"""
        # Create goals with different priorities
        goal_data1 = GoalCreate(title="High Priority", priority="high")
        await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(title="Low Priority", priority="low")
        await goal_service.create_goal(test_user.id, goal_data2)

        # Get high priority goals
        high_priority_goals = await goal_service.get_user_goals(test_user.id, priority="high")
        assert len(high_priority_goals) == 1
        assert high_priority_goals[0].priority == "high"

    @pytest.mark.asyncio
    async def test_get_user_goals_pagination(self, goal_service, test_user):
        """Test getting user's goals with pagination"""
        # Create 5 goals
        for i in range(5):
            goal_data = GoalCreate(title=f"Goal {i}")
            await goal_service.create_goal(test_user.id, goal_data)

        # Get first page
        page1 = await goal_service.get_user_goals(test_user.id, skip=0, limit=2)
        assert len(page1) == 2

        # Get second page
        page2 = await goal_service.get_user_goals(test_user.id, skip=2, limit=2)
        assert len(page2) == 2

        # Get third page
        page3 = await goal_service.get_user_goals(test_user.id, skip=4, limit=2)
        assert len(page3) == 1


class TestGoalServiceUpdateGoal:
    """Test goal update functionality"""

    @pytest.mark.asyncio
    async def test_update_goal_title(self, goal_service, test_user):
        """Test updating goal title"""
        goal_data = GoalCreate(title="Original Title")
        goal = await goal_service.create_goal(test_user.id, goal_data)

        update_data = GoalUpdate(title="Updated Title")
        updated_goal = await goal_service.update_goal(test_user.id, goal.id, update_data)

        assert updated_goal.title == "Updated Title"

    @pytest.mark.asyncio
    async def test_update_goal_status(self, goal_service, test_user):
        """Test updating goal status"""
        goal_data = GoalCreate(title="Goal")
        goal = await goal_service.create_goal(test_user.id, goal_data)

        update_data = GoalUpdate(status="completed")
        updated_goal = await goal_service.update_goal(test_user.id, goal.id, update_data)

        assert updated_goal.status == "completed"
        assert updated_goal.completed_at is not None

    @pytest.mark.asyncio
    async def test_update_goal_with_invalid_title_fails(self, goal_service, test_user):
        """Test updating goal with invalid title fails"""
        goal_data = GoalCreate(title="Goal")
        goal = await goal_service.create_goal(test_user.id, goal_data)

        with pytest.raises(ValidationError):
            GoalUpdate(title="AB")

    @pytest.mark.asyncio
    async def test_update_goal_with_past_deadline_fails(self, goal_service, test_user):
        """Test updating goal with past deadline fails"""
        goal_data = GoalCreate(title="Goal")
        goal = await goal_service.create_goal(test_user.id, goal_data)

        with pytest.raises(ValidationError):
            GoalUpdate(
                deadline=datetime.now(timezone.utc) - timedelta(days=1)
            )


class TestGoalServiceDeleteGoal:
    """Test goal deletion functionality"""

    @pytest.mark.asyncio
    async def test_delete_goal(self, goal_service, test_user):
        """Test soft deleting goal"""
        goal_data = GoalCreate(title="Goal to Delete")
        goal = await goal_service.create_goal(test_user.id, goal_data)

        result = await goal_service.delete_goal(test_user.id, goal.id)

        assert result is True

        # Verify goal is not retrievable
        retrieved_goal = await goal_service.get_goal(test_user.id, goal.id)
        assert retrieved_goal is None

    @pytest.mark.asyncio
    async def test_delete_nonexistent_goal_returns_false(self, goal_service, test_user):
        """Test deleting non-existent goal returns False"""
        result = await goal_service.delete_goal(test_user.id, uuid4())
        assert result is False


class TestGoalServiceArchiveGoal:
    """Test goal archival functionality"""

    @pytest.mark.asyncio
    async def test_archive_goal(self, goal_service, test_user):
        """Test archiving goal"""
        goal_data = GoalCreate(title="Goal to Archive")
        goal = await goal_service.create_goal(test_user.id, goal_data)

        archived_goal = await goal_service.archive_goal(test_user.id, goal.id)

        assert archived_goal.status == "archived"

    @pytest.mark.asyncio
    async def test_archived_goal_not_in_active_list(self, goal_service, test_user):
        """Test archived goal not in active list"""
        goal_data = GoalCreate(title="Goal to Archive")
        goal = await goal_service.create_goal(test_user.id, goal_data)

        await goal_service.archive_goal(test_user.id, goal.id)

        active_goals = await goal_service.get_user_goals(test_user.id, status="active")
        assert not any(g.id == goal.id for g in active_goals)


class TestGoalServiceSearchGoals:
    """Test goal search functionality"""

    @pytest.mark.asyncio
    async def test_search_goals_by_title(self, goal_service, test_user):
        """Test searching goals by title"""
        goal_data1 = GoalCreate(title="Learn Spanish")
        await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(title="Learn French")
        await goal_service.create_goal(test_user.id, goal_data2)

        results = await goal_service.search_goals(test_user.id, "Spanish")

        assert len(results) == 1
        assert results[0].title == "Learn Spanish"

    @pytest.mark.asyncio
    async def test_search_goals_by_description(self, goal_service, test_user):
        """Test searching goals by description"""
        goal_data = GoalCreate(
            title="Goal",
            description="This is about learning languages",
        )
        await goal_service.create_goal(test_user.id, goal_data)

        results = await goal_service.search_goals(test_user.id, "languages")

        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_search_goals_empty_query_returns_empty(self, goal_service, test_user):
        """Test searching with empty query returns empty"""
        goal_data = GoalCreate(title="Goal")
        await goal_service.create_goal(test_user.id, goal_data)

        results = await goal_service.search_goals(test_user.id, "")

        assert len(results) == 0


class TestGoalServiceGetGoalsByTag:
    """Test getting goals by tag"""

    @pytest.mark.asyncio
    async def test_get_goals_by_tag(self, goal_service, test_user):
        """Test getting goals by tag"""
        goal_data1 = GoalCreate(title="Goal 1", tags=["learning", "language"])
        await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(title="Goal 2", tags=["learning", "fitness"])
        await goal_service.create_goal(test_user.id, goal_data2)

        results = await goal_service.get_goals_by_tag(test_user.id, "language")

        assert len(results) == 1
        assert results[0].title == "Goal 1"


class TestGoalServiceHierarchy:
    """Test goal hierarchy functionality"""

    @pytest.mark.asyncio
    async def test_create_goal_with_parent(self, goal_service, test_user):
        """Test creating a goal with a parent goal"""
        # Create parent goal
        parent_data = GoalCreate(title="Parent Goal")
        parent_goal = await goal_service.create_goal(test_user.id, parent_data)

        # Create child goal
        child_data = GoalCreate(
            title="Child Goal",
            parent_goal_id=parent_goal.id,
        )
        child_goal = await goal_service.create_goal(test_user.id, child_data)

        assert child_goal.parent_goal_id == parent_goal.id

    @pytest.mark.asyncio
    async def test_get_child_goals(self, goal_service, test_user):
        """Test getting child goals for a parent"""
        # Create parent goal
        parent_data = GoalCreate(title="Parent Goal")
        parent_goal = await goal_service.create_goal(test_user.id, parent_data)

        # Create multiple child goals
        for i in range(3):
            child_data = GoalCreate(
                title=f"Child Goal {i}",
                parent_goal_id=parent_goal.id,
            )
            await goal_service.create_goal(test_user.id, child_data)

        # Get child goals
        children = await goal_service.get_child_goals(test_user.id, parent_goal.id)

        assert len(children) == 3
        assert all(child.parent_goal_id == parent_goal.id for child in children)

    @pytest.mark.asyncio
    async def test_count_child_goals(self, goal_service, test_user):
        """Test counting child goals"""
        # Create parent goal
        parent_data = GoalCreate(title="Parent Goal")
        parent_goal = await goal_service.create_goal(test_user.id, parent_data)

        # Create child goals
        for i in range(3):
            child_data = GoalCreate(
                title=f"Child Goal {i}",
                parent_goal_id=parent_goal.id,
            )
            await goal_service.create_goal(test_user.id, child_data)

        # Count child goals
        count = await goal_service.count_child_goals(test_user.id, parent_goal.id)

        assert count == 3

    @pytest.mark.asyncio
    async def test_get_parent_goal(self, goal_service, test_user):
        """Test getting parent goal"""
        # Create parent goal
        parent_data = GoalCreate(title="Parent Goal")
        parent_goal = await goal_service.create_goal(test_user.id, parent_data)

        # Create child goal
        child_data = GoalCreate(
            title="Child Goal",
            parent_goal_id=parent_goal.id,
        )
        child_goal = await goal_service.create_goal(test_user.id, child_data)

        # Get parent goal
        retrieved_parent = await goal_service.get_parent_goal(test_user.id, child_goal.id)

        assert retrieved_parent is not None
        assert retrieved_parent.id == parent_goal.id
        assert retrieved_parent.title == "Parent Goal"

    @pytest.mark.asyncio
    async def test_get_parent_goal_for_root_returns_none(self, goal_service, test_user):
        """Test getting parent goal for root goal returns None"""
        # Create root goal (no parent)
        goal_data = GoalCreate(title="Root Goal")
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Get parent goal
        parent = await goal_service.get_parent_goal(test_user.id, goal.id)

        assert parent is None

    @pytest.mark.asyncio
    async def test_get_goal_hierarchy(self, goal_service, test_user):
        """Test getting complete goal hierarchy"""
        # Create root goal
        root_data = GoalCreate(title="Root Goal")
        root_goal = await goal_service.create_goal(test_user.id, root_data)

        # Create parent goal
        parent_data = GoalCreate(
            title="Parent Goal",
            parent_goal_id=root_goal.id,
        )
        parent_goal = await goal_service.create_goal(test_user.id, parent_data)

        # Create child goals
        child_ids = []
        for i in range(2):
            child_data = GoalCreate(
                title=f"Child Goal {i}",
                parent_goal_id=parent_goal.id,
            )
            child = await goal_service.create_goal(test_user.id, child_data)
            child_ids.append(child.id)

        # Get hierarchy
        hierarchy = await goal_service.get_goal_hierarchy(test_user.id, parent_goal.id)

        assert hierarchy["goal"].id == parent_goal.id
        assert len(hierarchy["parent_chain"]) == 1
        assert hierarchy["parent_chain"][0].id == root_goal.id
        assert len(hierarchy["children"]) == 2
        assert all(child.id in child_ids for child in hierarchy["children"])

    @pytest.mark.asyncio
    async def test_get_all_descendants(self, goal_service, test_user):
        """Test getting all descendant goals recursively"""
        # Create root goal
        root_data = GoalCreate(title="Root Goal")
        root_goal = await goal_service.create_goal(test_user.id, root_data)

        # Create level 1 child
        level1_data = GoalCreate(
            title="Level 1 Goal",
            parent_goal_id=root_goal.id,
        )
        level1_goal = await goal_service.create_goal(test_user.id, level1_data)

        # Create level 2 children
        for i in range(2):
            level2_data = GoalCreate(
                title=f"Level 2 Goal {i}",
                parent_goal_id=level1_goal.id,
            )
            await goal_service.create_goal(test_user.id, level2_data)

        # Get all descendants of root
        descendants = await goal_service.get_all_descendants(test_user.id, root_goal.id)

        # Should have 1 level 1 goal + 2 level 2 goals = 3 total
        assert len(descendants) == 3

    @pytest.mark.asyncio
    async def test_get_root_goals(self, goal_service, test_user):
        """Test getting root goals (goals with no parent)"""
        # Create root goals
        for i in range(3):
            root_data = GoalCreate(title=f"Root Goal {i}")
            await goal_service.create_goal(test_user.id, root_data)

        # Create a parent goal
        parent_data = GoalCreate(title="Parent Goal")
        parent_goal = await goal_service.create_goal(test_user.id, parent_data)

        # Create a child goal (not a root)
        child_data = GoalCreate(
            title="Child Goal",
            parent_goal_id=parent_goal.id,
        )
        await goal_service.create_goal(test_user.id, child_data)

        # Get root goals
        root_goals = await goal_service.get_root_goals(test_user.id)

        # Should have 4 root goals (3 created as root + 1 parent)
        assert len(root_goals) == 4
        assert all(goal.parent_goal_id is None for goal in root_goals)

    @pytest.mark.asyncio
    async def test_count_root_goals(self, goal_service, test_user):
        """Test counting root goals"""
        # Create root goals
        for i in range(3):
            root_data = GoalCreate(title=f"Root Goal {i}")
            await goal_service.create_goal(test_user.id, root_data)

        # Count root goals
        count = await goal_service.count_root_goals(test_user.id)

        assert count == 3

    @pytest.mark.asyncio
    async def test_cannot_set_goal_as_own_parent(self, goal_service, test_user):
        """Test that a goal cannot be its own parent"""
        # Create goal
        goal_data = GoalCreate(title="Goal")
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Try to set goal as its own parent
        update_data = GoalUpdate(parent_goal_id=goal.id)

        with pytest.raises(ValueError, match="Goal cannot be its own parent"):
            await goal_service.update_goal(test_user.id, goal.id, update_data)

    @pytest.mark.asyncio
    async def test_child_goals_not_in_active_list_when_parent_deleted(self, goal_service, test_user):
        """Test that child goals are preserved when parent is deleted"""
        # Create parent goal
        parent_data = GoalCreate(title="Parent Goal")
        parent_goal = await goal_service.create_goal(test_user.id, parent_data)

        # Create child goal
        child_data = GoalCreate(
            title="Child Goal",
            parent_goal_id=parent_goal.id,
        )
        child_goal = await goal_service.create_goal(test_user.id, child_data)

        # Delete parent goal
        await goal_service.delete_goal(test_user.id, parent_goal.id)

        # Child goal should still exist but parent_goal_id should be preserved
        retrieved_child = await goal_service.get_goal(test_user.id, child_goal.id)
        assert retrieved_child is not None
        assert retrieved_child.parent_goal_id == parent_goal.id

"""Integration tests for goal search and filtering

These tests validate goal search and filtering functionality using the real Docker PostgreSQL database.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Validates Requirements: 7.1, 7.2, 7.3, 7.4, 7.5
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.services.goal_service import GoalService
from app.services.search_service import SearchService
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
async def search_service(db_session):
    """Create a search service instance with real database"""
    return SearchService(db_session)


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


class TestSearchGoalsByTitle:
    """Test searching goals by title"""

    @pytest.mark.asyncio
    async def test_search_goals_by_exact_title(self, goal_service, search_service, test_user):
        """Test searching goals by exact title match"""
        # Create goals
        goal_data1 = GoalCreate(title="Learn Spanish")
        goal1 = await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(title="Learn French")
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)

        # Search for Spanish
        results = await search_service.search_goals(test_user.id, "Spanish")

        assert len(results) == 1
        assert results[0].id == goal1.id
        assert results[0].title == "Learn Spanish"

    @pytest.mark.asyncio
    async def test_search_goals_by_partial_title(self, goal_service, search_service, test_user):
        """Test searching goals by partial title match"""
        # Create goals
        goal_data1 = GoalCreate(title="Learn Spanish")
        goal1 = await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(title="Learn French")
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)

        # Search for "Learn"
        results = await search_service.search_goals(test_user.id, "Learn")

        assert len(results) == 2
        result_ids = {r.id for r in results}
        assert goal1.id in result_ids
        assert goal2.id in result_ids

    @pytest.mark.asyncio
    async def test_search_goals_case_insensitive(self, goal_service, search_service, test_user):
        """Test that search is case insensitive"""
        goal_data = GoalCreate(title="Learn Spanish")
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Search with different cases
        results_lower = await search_service.search_goals(test_user.id, "spanish")
        results_upper = await search_service.search_goals(test_user.id, "SPANISH")
        results_mixed = await search_service.search_goals(test_user.id, "SpAnIsH")

        assert len(results_lower) == 1
        assert len(results_upper) == 1
        assert len(results_mixed) == 1
        assert results_lower[0].id == goal.id

    @pytest.mark.asyncio
    async def test_search_goals_no_results(self, goal_service, search_service, test_user):
        """Test search with no matching results"""
        goal_data = GoalCreate(title="Learn Spanish")
        await goal_service.create_goal(test_user.id, goal_data)

        # Search for non-existent term
        results = await search_service.search_goals(test_user.id, "Nonexistent")

        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_search_goals_empty_query_returns_empty(self, goal_service, search_service, test_user):
        """Test that empty search query returns empty results"""
        goal_data = GoalCreate(title="Goal")
        await goal_service.create_goal(test_user.id, goal_data)

        # Search with empty query
        results = await search_service.search_goals(test_user.id, "")

        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_search_goals_whitespace_only_query_returns_empty(self, goal_service, search_service, test_user):
        """Test that whitespace-only query returns empty results"""
        goal_data = GoalCreate(title="Goal")
        await goal_service.create_goal(test_user.id, goal_data)

        # Search with whitespace
        results = await search_service.search_goals(test_user.id, "   ")

        assert len(results) == 0


class TestSearchGoalsByDescription:
    """Test searching goals by description"""

    @pytest.mark.asyncio
    async def test_search_goals_by_description(self, goal_service, search_service, test_user):
        """Test searching goals by description"""
        goal_data = GoalCreate(
            title="Goal",
            description="This is about learning languages",
        )
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Search by description term
        results = await search_service.search_goals(test_user.id, "languages")

        assert len(results) == 1
        assert results[0].id == goal.id

    @pytest.mark.asyncio
    async def test_search_goals_by_description_partial_match(self, goal_service, search_service, test_user):
        """Test searching goals by partial description match"""
        goal_data = GoalCreate(
            title="Goal",
            description="This is about learning languages and cultures",
        )
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Search by partial description
        results = await search_service.search_goals(test_user.id, "learning")

        assert len(results) == 1
        assert results[0].id == goal.id

    @pytest.mark.asyncio
    async def test_search_goals_title_and_description(self, goal_service, search_service, test_user):
        """Test that search matches both title and description"""
        # Goal with term in title
        goal_data1 = GoalCreate(
            title="Learn Spanish",
            description="Become fluent",
        )
        goal1 = await goal_service.create_goal(test_user.id, goal_data1)

        # Goal with term in description
        goal_data2 = GoalCreate(
            title="Language Goal",
            description="Learn Spanish culture",
        )
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)

        # Search for "Spanish"
        results = await search_service.search_goals(test_user.id, "Spanish")

        assert len(results) == 2
        result_ids = {r.id for r in results}
        assert goal1.id in result_ids
        assert goal2.id in result_ids


class TestSearchGoalsByTag:
    """Test searching goals by tag"""

    @pytest.mark.asyncio
    async def test_get_goals_by_tag(self, goal_service, search_service, test_user):
        """Test getting goals by tag"""
        # Create goals with tags
        goal_data1 = GoalCreate(title="Goal 1", tags=["learning", "language"])
        goal1 = await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(title="Goal 2", tags=["learning", "fitness"])
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)

        goal_data3 = GoalCreate(title="Goal 3", tags=["fitness"])
        goal3 = await goal_service.create_goal(test_user.id, goal_data3)

        # Get goals by tag "learning"
        results = await search_service.get_goals_by_tag(test_user.id, "learning")

        assert len(results) == 2
        result_ids = {r.id for r in results}
        assert goal1.id in result_ids
        assert goal2.id in result_ids
        assert goal3.id not in result_ids

    @pytest.mark.asyncio
    async def test_get_goals_by_tag_single_tag(self, goal_service, search_service, test_user):
        """Test getting goals by single tag"""
        goal_data = GoalCreate(title="Goal", tags=["fitness"])
        goal = await goal_service.create_goal(test_user.id, goal_data)

        results = await search_service.get_goals_by_tag(test_user.id, "fitness")

        assert len(results) == 1
        assert results[0].id == goal.id

    @pytest.mark.asyncio
    async def test_get_goals_by_nonexistent_tag(self, goal_service, search_service, test_user):
        """Test getting goals by non-existent tag"""
        goal_data = GoalCreate(title="Goal", tags=["fitness"])
        await goal_service.create_goal(test_user.id, goal_data)

        results = await search_service.get_goals_by_tag(test_user.id, "nonexistent")

        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_get_goals_by_tag_empty_tag_returns_empty(self, goal_service, search_service, test_user):
        """Test that empty tag returns empty results"""
        goal_data = GoalCreate(title="Goal", tags=["fitness"])
        await goal_service.create_goal(test_user.id, goal_data)

        results = await search_service.get_goals_by_tag(test_user.id, "")

        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_get_goals_by_tag_case_insensitive(self, goal_service, search_service, test_user):
        """Test that tag search is case insensitive"""
        goal_data = GoalCreate(title="Goal", tags=["Fitness"])
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Search with different cases
        results_lower = await search_service.get_goals_by_tag(test_user.id, "fitness")
        results_upper = await search_service.get_goals_by_tag(test_user.id, "FITNESS")

        assert len(results_lower) == 1
        assert len(results_upper) == 1


class TestFilterGoalsByStatus:
    """Test filtering goals by status"""

    @pytest.mark.asyncio
    async def test_filter_goals_by_active_status(self, goal_service, search_service, test_user):
        """Test filtering goals by active status"""
        # Create active goal
        goal_data1 = GoalCreate(title="Active Goal")
        goal1 = await goal_service.create_goal(test_user.id, goal_data1)

        # Create completed goal
        goal_data2 = GoalCreate(title="Completed Goal")
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)
        from app.schemas.goal import GoalUpdate
        await goal_service.update_goal(test_user.id, goal2.id, GoalUpdate(status="completed"))

        # Filter by active status
        results = await search_service.filter_goals(test_user.id, status="active")

        assert len(results) == 1
        assert results[0].id == goal1.id
        assert results[0].status == "active"

    @pytest.mark.asyncio
    async def test_filter_goals_by_completed_status(self, goal_service, search_service, test_user):
        """Test filtering goals by completed status"""
        from app.schemas.goal import GoalUpdate

        # Create and complete goal
        goal_data = GoalCreate(title="Goal")
        goal = await goal_service.create_goal(test_user.id, goal_data)
        await goal_service.update_goal(test_user.id, goal.id, GoalUpdate(status="completed"))

        # Filter by completed status
        results = await search_service.filter_goals(test_user.id, status="completed")

        assert len(results) == 1
        assert results[0].id == goal.id
        assert results[0].status == "completed"

    @pytest.mark.asyncio
    async def test_filter_goals_by_archived_status(self, goal_service, search_service, test_user):
        """Test filtering goals by archived status"""
        # Create and archive goal
        goal_data = GoalCreate(title="Goal")
        goal = await goal_service.create_goal(test_user.id, goal_data)
        await goal_service.archive_goal(test_user.id, goal.id)

        # Filter by archived status
        results = await search_service.filter_goals(test_user.id, status="archived")

        assert len(results) == 1
        assert results[0].id == goal.id
        assert results[0].status == "archived"

    @pytest.mark.asyncio
    async def test_filter_goals_by_status_no_results(self, goal_service, search_service, test_user):
        """Test filtering by status with no results"""
        goal_data = GoalCreate(title="Goal")
        await goal_service.create_goal(test_user.id, goal_data)

        # Filter by completed status (no completed goals)
        results = await search_service.filter_goals(test_user.id, status="completed")

        assert len(results) == 0


class TestFilterGoalsByCategory:
    """Test filtering goals by category"""

    @pytest.mark.asyncio
    async def test_filter_goals_by_category(self, goal_service, search_service, test_user):
        """Test filtering goals by category"""
        # Create goals with different categories
        goal_data1 = GoalCreate(title="Health Goal", category="health")
        goal1 = await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(title="Career Goal", category="career")
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)

        goal_data3 = GoalCreate(title="Finance Goal", category="finance")
        goal3 = await goal_service.create_goal(test_user.id, goal_data3)

        # Filter by health category
        results = await search_service.filter_goals(test_user.id, category="health")

        assert len(results) == 1
        assert results[0].id == goal1.id
        assert results[0].category == "health"

    @pytest.mark.asyncio
    async def test_filter_goals_by_multiple_categories(self, goal_service, search_service, test_user):
        """Test filtering goals by different categories"""
        # Create goals
        goal_data1 = GoalCreate(title="Goal 1", category="health")
        goal1 = await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(title="Goal 2", category="career")
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)

        # Filter by career
        results = await search_service.filter_goals(test_user.id, category="career")

        assert len(results) == 1
        assert results[0].id == goal2.id

    @pytest.mark.asyncio
    async def test_filter_goals_by_category_no_results(self, goal_service, search_service, test_user):
        """Test filtering by category with no results"""
        goal_data = GoalCreate(title="Goal", category="health")
        await goal_service.create_goal(test_user.id, goal_data)

        # Filter by non-existent category
        results = await search_service.filter_goals(test_user.id, category="nonexistent")

        assert len(results) == 0


class TestFilterGoalsByPriority:
    """Test filtering goals by priority"""

    @pytest.mark.asyncio
    async def test_filter_goals_by_priority(self, goal_service, search_service, test_user):
        """Test filtering goals by priority"""
        # Create goals with different priorities
        goal_data1 = GoalCreate(title="High Priority", priority="high")
        goal1 = await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(title="Low Priority", priority="low")
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)

        goal_data3 = GoalCreate(title="Medium Priority", priority="medium")
        goal3 = await goal_service.create_goal(test_user.id, goal_data3)

        # Filter by high priority
        results = await search_service.filter_goals(test_user.id, priority="high")

        assert len(results) == 1
        assert results[0].id == goal1.id
        assert results[0].priority == "high"

    @pytest.mark.asyncio
    async def test_filter_goals_by_low_priority(self, goal_service, search_service, test_user):
        """Test filtering goals by low priority"""
        goal_data1 = GoalCreate(title="High Priority", priority="high")
        await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(title="Low Priority", priority="low")
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)

        # Filter by low priority
        results = await search_service.filter_goals(test_user.id, priority="low")

        assert len(results) == 1
        assert results[0].id == goal2.id
        assert results[0].priority == "low"

    @pytest.mark.asyncio
    async def test_filter_goals_by_priority_no_results(self, goal_service, search_service, test_user):
        """Test filtering by priority with no results"""
        goal_data = GoalCreate(title="Goal", priority="high")
        await goal_service.create_goal(test_user.id, goal_data)

        # Filter by low priority (no low priority goals)
        results = await search_service.filter_goals(test_user.id, priority="low")

        assert len(results) == 0


class TestCombinedFiltering:
    """Test combining multiple filters"""

    @pytest.mark.asyncio
    async def test_filter_goals_by_status_and_category(self, goal_service, search_service, test_user):
        """Test filtering goals by status and category"""
        from app.schemas.goal import GoalUpdate

        # Create goals
        goal_data1 = GoalCreate(title="Active Health", category="health")
        goal1 = await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(title="Completed Health", category="health")
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)
        await goal_service.update_goal(test_user.id, goal2.id, GoalUpdate(status="completed"))

        goal_data3 = GoalCreate(title="Active Career", category="career")
        goal3 = await goal_service.create_goal(test_user.id, goal_data3)

        # Filter by active status and health category
        results = await search_service.filter_goals(
            test_user.id,
            status="active",
            category="health",
        )

        assert len(results) == 1
        assert results[0].id == goal1.id

    @pytest.mark.asyncio
    async def test_filter_goals_by_status_and_priority(self, goal_service, search_service, test_user):
        """Test filtering goals by status and priority"""
        from app.schemas.goal import GoalUpdate

        # Create goals
        goal_data1 = GoalCreate(title="Active High", priority="high")
        goal1 = await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(title="Active Low", priority="low")
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)

        goal_data3 = GoalCreate(title="Completed High", priority="high")
        goal3 = await goal_service.create_goal(test_user.id, goal_data3)
        await goal_service.update_goal(test_user.id, goal3.id, GoalUpdate(status="completed"))

        # Filter by active status and high priority
        results = await search_service.filter_goals(
            test_user.id,
            status="active",
            priority="high",
        )

        assert len(results) == 1
        assert results[0].id == goal1.id

    @pytest.mark.asyncio
    async def test_filter_goals_by_all_criteria(self, goal_service, search_service, test_user):
        """Test filtering goals by all criteria"""
        # Create goals
        goal_data1 = GoalCreate(
            title="Active Health High",
            category="health",
            priority="high",
        )
        goal1 = await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(
            title="Active Health Low",
            category="health",
            priority="low",
        )
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)

        goal_data3 = GoalCreate(
            title="Active Career High",
            category="career",
            priority="high",
        )
        goal3 = await goal_service.create_goal(test_user.id, goal_data3)

        # Filter by active status, health category, and high priority
        results = await search_service.filter_goals(
            test_user.id,
            status="active",
            category="health",
            priority="high",
        )

        assert len(results) == 1
        assert results[0].id == goal1.id


class TestSearchPagination:
    """Test pagination in search results"""

    @pytest.mark.asyncio
    async def test_search_goals_with_pagination(self, goal_service, search_service, test_user):
        """Test search results pagination"""
        # Create multiple goals
        for i in range(5):
            goal_data = GoalCreate(title=f"Goal {i}")
            await goal_service.create_goal(test_user.id, goal_data)

        # Get first page
        page1 = await search_service.filter_goals(test_user.id, skip=0, limit=2)
        assert len(page1) == 2

        # Get second page
        page2 = await search_service.filter_goals(test_user.id, skip=2, limit=2)
        assert len(page2) == 2

        # Get third page
        page3 = await search_service.filter_goals(test_user.id, skip=4, limit=2)
        assert len(page3) == 1

    @pytest.mark.asyncio
    async def test_search_goals_pagination_no_duplicates(self, goal_service, search_service, test_user):
        """Test that pagination doesn't return duplicates"""
        # Create multiple goals
        goal_ids = []
        for i in range(5):
            goal_data = GoalCreate(title=f"Goal {i}")
            goal = await goal_service.create_goal(test_user.id, goal_data)
            goal_ids.append(goal.id)

        # Get all pages
        page1 = await search_service.filter_goals(test_user.id, skip=0, limit=2)
        page2 = await search_service.filter_goals(test_user.id, skip=2, limit=2)
        page3 = await search_service.filter_goals(test_user.id, skip=4, limit=2)

        # Collect all IDs
        all_ids = [g.id for g in page1] + [g.id for g in page2] + [g.id for g in page3]

        # Verify no duplicates
        assert len(all_ids) == len(set(all_ids))

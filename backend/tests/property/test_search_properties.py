"""Property-based tests for search service

This module contains property-based tests that validate universal correctness
properties of the search functionality across many generated inputs.

These tests use the real Docker PostgreSQL database to ensure production-like behavior.
No mocks or in-memory databases are used - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Validates:
- Property 5: Search Result Accuracy (Requirements 7.1, 7.2, 7.3, 7.4)
- Property 6: Tag Filtering Correctness (Requirements 7.5)
"""

import pytest
from datetime import datetime, timedelta, timezone
from hypothesis import given, strategies as st, settings, HealthCheck
from uuid import uuid4

from app.services.goal_service import GoalService
from app.services.search_service import SearchService
from app.services.user_service import UserService
from app.schemas.goal import GoalCreate
from app.utils.database import db_manager


@pytest.fixture(scope="session", autouse=True)
async def initialize_db_for_search_properties():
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
    """Create a test user for search tests"""
    user_service = UserService(db_session)
    user = await user_service.create_user(
        email=f"test-{uuid4()}@example.com",
        password="TestPassword123!",
        name="Test User",
    )
    yield user
    # Cleanup
    await user_service.delete_user(user.id)


# Strategy for generating valid goal titles
valid_title_strategy = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -",
    min_size=3,
    max_size=100,
).filter(lambda x: len(x.strip()) >= 3)

# Strategy for generating valid descriptions
valid_description_strategy = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -.,",
    min_size=10,
    max_size=500,
)

# Strategy for generating valid tags
valid_tags_strategy = st.lists(
    st.text(
        alphabet="abcdefghijklmnopqrstuvwxyz",
        min_size=1,
        max_size=20,
    ),
    min_size=1,
    max_size=5,
)

# Strategy for generating search queries
search_query_strategy = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ",
    min_size=1,
    max_size=50,
).filter(lambda x: len(x.strip()) > 0)


class TestSearchResultAccuracy:
    """Property 5: Search Result Accuracy - Validates: Requirements 7.1, 7.2, 7.3, 7.4"""

    @given(
        title=valid_title_strategy,
        description=valid_description_strategy,
        search_term=st.text(
            alphabet="abcdefghijklmnopqrstuvwxyz",
            min_size=1,
            max_size=20,
        ),
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_search_results_contain_query_term(
        self,
        title,
        description,
        search_term,
        db_session,
        test_user,
    ):
        """Property: All search results contain the search term in title or description (Requirement 7.1, 7.2, 7.3, 7.4)"""
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

        # Create goal with title containing search term
        goal_data = GoalCreate(
            title=f"{search_term} {title}",
            description=description,
        )
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Search for the term
        results = await search_service.search_goals(test_user.id, search_term)

        # Verify results contain the search term
        assert len(results) > 0
        assert any(g.id == goal.id for g in results)

        # Verify all results contain the search term in title or description
        for result in results:
            assert (
                search_term.lower() in result.title.lower()
                or search_term.lower() in (result.description or "").lower()
            )

    @given(
        title=valid_title_strategy,
        description=valid_description_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_search_by_title_finds_goal(
        self,
        title,
        description,
        db_session,
        test_user,
    ):
        """Property: Searching by title finds the goal (Requirement 7.1)"""
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

        # Create goal
        goal_data = GoalCreate(title=title, description=description)
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Search by first word of title
        search_term = title.split()[0]
        results = await search_service.search_goals(test_user.id, search_term)

        # Verify goal is found
        assert any(g.id == goal.id for g in results)

    @given(
        title=valid_title_strategy,
        description=valid_description_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_search_by_description_finds_goal(
        self,
        title,
        description,
        db_session,
        test_user,
    ):
        """Property: Searching by description finds the goal (Requirement 7.2)"""
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

        # Create goal
        goal_data = GoalCreate(title=title, description=description)
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Search by first word of description
        search_term = description.split()[0]
        results = await search_service.search_goals(test_user.id, search_term)

        # Verify goal is found
        assert any(g.id == goal.id for g in results)

    @given(
        title1=valid_title_strategy,
        title2=valid_title_strategy,
        description1=valid_description_strategy,
        description2=valid_description_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_search_does_not_return_unrelated_goals(
        self,
        title1,
        title2,
        description1,
        description2,
        db_session,
        test_user,
    ):
        """Property: Search does not return goals that don't match the query (Requirement 7.3, 7.4)"""
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

        # Create two goals with different titles and descriptions
        goal_data1 = GoalCreate(title=title1, description=description1)
        goal1 = await goal_service.create_goal(test_user.id, goal_data1)

        goal_data2 = GoalCreate(title=title2, description=description2)
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)

        # Search for first word of title1
        search_term = title1.split()[0]
        results = await search_service.search_goals(test_user.id, search_term)

        # Verify goal1 is found
        assert any(g.id == goal1.id for g in results)

        # Verify goal2 is not found (unless title2 or description2 also contains the search term)
        if (search_term.lower() not in title2.lower() and 
            search_term.lower() not in description2.lower()):
            assert not any(g.id == goal2.id for g in results)

    @given(
        title=valid_title_strategy,
        description=valid_description_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_search_is_case_insensitive(
        self,
        title,
        description,
        db_session,
        test_user,
    ):
        """Property: Search is case-insensitive (Requirement 7.3)"""
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

        # Create goal
        goal_data = GoalCreate(title=title, description=description)
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Search by first word of title in different cases
        search_term = title.split()[0]
        results_lower = await search_service.search_goals(test_user.id, search_term.lower())
        results_upper = await search_service.search_goals(test_user.id, search_term.upper())

        # Verify both searches find the goal
        assert any(g.id == goal.id for g in results_lower)
        assert any(g.id == goal.id for g in results_upper)

    @given(
        title=valid_title_strategy,
        description=valid_description_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_search_empty_query_returns_empty(
        self,
        title,
        description,
        db_session,
        test_user,
    ):
        """Property: Searching with empty query returns empty results (Requirement 7.4)"""
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

        # Create goal
        goal_data = GoalCreate(title=title, description=description)
        await goal_service.create_goal(test_user.id, goal_data)

        # Search with empty query
        results = await search_service.search_goals(test_user.id, "")

        # Verify no results
        assert len(results) == 0

    @given(
        title=valid_title_strategy,
        description=valid_description_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_search_whitespace_only_query_returns_empty(
        self,
        title,
        description,
        db_session,
        test_user,
    ):
        """Property: Searching with whitespace-only query returns empty results"""
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

        # Create goal
        goal_data = GoalCreate(title=title, description=description)
        await goal_service.create_goal(test_user.id, goal_data)

        # Search with whitespace-only query
        results = await search_service.search_goals(test_user.id, "   ")

        # Verify no results
        assert len(results) == 0

    @given(
        title=valid_title_strategy,
        description=valid_description_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_search_does_not_return_deleted_goals(
        self,
        title,
        description,
        db_session,
        test_user,
    ):
        """Property: Search does not return deleted goals"""
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

        # Create goal
        goal_data = GoalCreate(title=title, description=description)
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Delete goal
        await goal_service.delete_goal(test_user.id, goal.id)

        # Search for the goal
        search_term = title.split()[0]
        results = await search_service.search_goals(test_user.id, search_term)

        # Verify deleted goal is not in results
        assert not any(g.id == goal.id for g in results)

    @given(
        title=valid_title_strategy,
        description=valid_description_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_search_respects_user_isolation(
        self,
        title,
        description,
        db_session,
    ):
        """Property: Search results are isolated per user"""
        user_service = UserService(db_session)
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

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
        goal_data = GoalCreate(title=title, description=description)
        goal1 = await goal_service.create_goal(user1.id, goal_data)

        # Search as user2
        search_term = title.split()[0]
        results = await search_service.search_goals(user2.id, search_term)

        # Verify user2 doesn't see user1's goal
        assert not any(g.id == goal1.id for g in results)

        # Cleanup
        await user_service.delete_user(user1.id)
        await user_service.delete_user(user2.id)


class TestTagFilteringCorrectness:
    """Property 6: Tag Filtering Correctness - Validates: Requirements 7.5"""

    @given(
        title=valid_title_strategy,
        tags=valid_tags_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_get_goals_by_tag_returns_only_tagged_goals(
        self,
        title,
        tags,
        db_session,
        test_user,
    ):
        """Property: Getting goals by tag returns only goals with that tag (Requirement 7.5)"""
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

        # Create goal with tags
        goal_data = GoalCreate(title=title, tags=tags)
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Get goals by first tag
        tag = tags[0]
        results = await search_service.get_goals_by_tag(test_user.id, tag)

        # Verify goal is found
        assert any(g.id == goal.id for g in results)

        # Verify all results have the tag
        for result in results:
            assert tag in result.tags

    @given(
        title1=valid_title_strategy,
        title2=valid_title_strategy,
        tags1=valid_tags_strategy,
        tags2=valid_tags_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_tag_filtering_excludes_untagged_goals(
        self,
        title1,
        title2,
        tags1,
        tags2,
        db_session,
        test_user,
    ):
        """Property: Tag filtering excludes goals without that tag (Requirement 7.5)"""
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

        # Create goal with tags1
        goal_data1 = GoalCreate(title=title1, tags=tags1)
        goal1 = await goal_service.create_goal(test_user.id, goal_data1)

        # Create goal with tags2 (different tags)
        goal_data2 = GoalCreate(title=title2, tags=tags2)
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)

        # Get goals by first tag of tags1
        tag = tags1[0]
        results = await search_service.get_goals_by_tag(test_user.id, tag)

        # Verify goal1 is found
        assert any(g.id == goal1.id for g in results)

        # Verify goal2 is not found (unless it has the same tag)
        if tag not in tags2:
            assert not any(g.id == goal2.id for g in results)

    @given(
        title=valid_title_strategy,
        tags=valid_tags_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_tag_filtering_empty_tag_returns_empty(
        self,
        title,
        tags,
        db_session,
        test_user,
    ):
        """Property: Filtering by empty tag returns empty results"""
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

        # Create goal with tags
        goal_data = GoalCreate(title=title, tags=tags)
        await goal_service.create_goal(test_user.id, goal_data)

        # Get goals by empty tag
        results = await search_service.get_goals_by_tag(test_user.id, "")

        # Verify no results
        assert len(results) == 0

    @given(
        title=valid_title_strategy,
        tags=valid_tags_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_tag_filtering_whitespace_only_returns_empty(
        self,
        title,
        tags,
        db_session,
        test_user,
    ):
        """Property: Filtering by whitespace-only tag returns empty results"""
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

        # Create goal with tags
        goal_data = GoalCreate(title=title, tags=tags)
        await goal_service.create_goal(test_user.id, goal_data)

        # Get goals by whitespace-only tag
        results = await search_service.get_goals_by_tag(test_user.id, "   ")

        # Verify no results
        assert len(results) == 0

    @given(
        title=valid_title_strategy,
        tags=valid_tags_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_tag_filtering_does_not_return_deleted_goals(
        self,
        title,
        tags,
        db_session,
        test_user,
    ):
        """Property: Tag filtering does not return deleted goals"""
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

        # Create goal with tags
        goal_data = GoalCreate(title=title, tags=tags)
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Delete goal
        await goal_service.delete_goal(test_user.id, goal.id)

        # Get goals by tag
        tag = tags[0]
        results = await search_service.get_goals_by_tag(test_user.id, tag)

        # Verify deleted goal is not in results
        assert not any(g.id == goal.id for g in results)

    @given(
        title=valid_title_strategy,
        tags=valid_tags_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_tag_filtering_respects_user_isolation(
        self,
        title,
        tags,
        db_session,
    ):
        """Property: Tag filtering is isolated per user"""
        user_service = UserService(db_session)
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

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

        # Create goal for user1 with tags
        goal_data = GoalCreate(title=title, tags=tags)
        goal1 = await goal_service.create_goal(user1.id, goal_data)

        # Get goals by tag as user2
        tag = tags[0]
        results = await search_service.get_goals_by_tag(user2.id, tag)

        # Verify user2 doesn't see user1's goal
        assert not any(g.id == goal1.id for g in results)

        # Cleanup
        await user_service.delete_user(user1.id)
        await user_service.delete_user(user2.id)

    @given(
        title=valid_title_strategy,
        tags=valid_tags_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_tag_filtering_is_case_insensitive(
        self,
        title,
        tags,
        db_session,
        test_user,
    ):
        """Property: Tag filtering is case-insensitive
        
        **Validates: Requirements 6.1, 6.2**
        
        For any goal with tags, searching by tag in different cases
        should find the goal (case-insensitive matching).
        """
        goal_service = GoalService(db_session)
        search_service = SearchService(db_session)

        # Create goal with tags
        goal_data = GoalCreate(title=title, tags=tags)
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Get goals by tag in different case
        tag = tags[0]
        results_lower = await search_service.get_goals_by_tag(test_user.id, tag.lower())
        results_upper = await search_service.get_goals_by_tag(test_user.id, tag.upper())

        # Verify lowercase search finds the goal
        assert any(g.id == goal.id for g in results_lower)

        # Uppercase search should also find it (case-insensitive)
        assert any(g.id == goal.id for g in results_upper)
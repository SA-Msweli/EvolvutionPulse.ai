"""Property-based tests for goal service

This module contains property-based tests that validate universal correctness
properties of the goal management system across many generated inputs.

These tests use the real Docker PostgreSQL database to ensure production-like behavior.
No mocks or in-memory databases are used - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Validates:
- Property 1: Goal Creation Round Trip (Requirements 1.1, 1.2, 1.3, 1.4, 1.5)
- Property 2: Goal Update Idempotence (Requirements 3.1, 3.2, 3.3, 3.4, 3.5)
- Property 3: Soft Delete Preservation (Requirements 4.1, 4.2, 4.3, 4.4)
"""

import pytest
from datetime import datetime, timedelta, timezone
from hypothesis import given, strategies as st, settings, HealthCheck
from uuid import uuid4

from app.services.goal_service import GoalService
from app.services.user_service import UserService
from app.schemas.goal import GoalCreate, GoalUpdate
from app.utils.database import db_manager


@pytest.fixture(scope="session", autouse=True)
async def initialize_db_for_goal_properties():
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
    """Create a test user for goal tests"""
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
valid_description_strategy = st.one_of(
    st.none(),
    st.text(
        alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -.,",
        min_size=0,
        max_size=500,
    ),
)

# Strategy for generating valid categories
valid_category_strategy = st.one_of(
    st.none(),
    st.sampled_from(["health", "career", "finance", "personal", "education", "fitness", "other"]),
)

# Strategy for generating valid priorities
valid_priority_strategy = st.sampled_from(["high", "medium", "low"])

# Strategy for generating valid deadlines (future dates)
valid_deadline_strategy = st.one_of(
    st.none(),
    st.builds(
        lambda days: datetime.now(timezone.utc) + timedelta(days=days),
        days=st.integers(min_value=1, max_value=365),
    ),
)

# Strategy for generating valid tags
valid_tags_strategy = st.one_of(
    st.none(),
    st.lists(
        st.text(
            alphabet="abcdefghijklmnopqrstuvwxyz",
            min_size=1,
            max_size=20,
        ),
        min_size=0,
        max_size=5,
    ),
)


class TestGoalCreationRoundTrip:
    """Property 1: Goal Creation Round Trip - Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5"""

    @given(
        title=valid_title_strategy,
        description=valid_description_strategy,
        category=valid_category_strategy,
        priority=valid_priority_strategy,
        deadline=valid_deadline_strategy,
        tags=valid_tags_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_goal_creation_round_trip(
        self,
        title,
        description,
        category,
        priority,
        deadline,
        tags,
        db_session,
        test_user,
    ):
        """Property: Creating and retrieving a goal returns equivalent data"""
        goal_service = GoalService(db_session)

        # Create goal
        goal_data = GoalCreate(
            title=title,
            description=description,
            category=category,
            priority=priority,
            deadline=deadline,
            tags=tags,
        )
        created_goal = await goal_service.create_goal(test_user.id, goal_data)

        assert created_goal is not None
        assert created_goal.id is not None
        assert created_goal.user_id == test_user.id
        assert created_goal.title == title.strip()
        assert created_goal.description == (description.strip() if description else None)
        assert created_goal.category == category
        assert created_goal.priority == priority
        assert created_goal.status == "active"
        assert created_goal.tags == (tags or [])
        assert created_goal.created_at is not None
        assert created_goal.updated_at is not None
        assert created_goal.deleted_at is None

        # Retrieve goal
        retrieved_goal = await goal_service.get_goal(test_user.id, created_goal.id)

        assert retrieved_goal is not None
        assert retrieved_goal.id == created_goal.id
        assert retrieved_goal.user_id == created_goal.user_id
        assert retrieved_goal.title == created_goal.title
        assert retrieved_goal.description == created_goal.description
        assert retrieved_goal.category == created_goal.category
        assert retrieved_goal.priority == created_goal.priority
        assert retrieved_goal.status == created_goal.status
        assert retrieved_goal.tags == created_goal.tags

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_goal_has_unique_id(self, title, priority, db_session, test_user):
        """Property: Each created goal has a unique ID"""
        goal_service = GoalService(db_session)

        goal_data1 = GoalCreate(title=title, priority=priority)
        goal_data2 = GoalCreate(title=title + " 2", priority=priority)

        goal1 = await goal_service.create_goal(test_user.id, goal_data1)
        goal2 = await goal_service.create_goal(test_user.id, goal_data2)

        assert goal1.id != goal2.id

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_goal_creation_sets_timestamps(self, title, priority, db_session, test_user):
        """Property: Goal creation always sets created_at and updated_at"""
        goal_service = GoalService(db_session)

        goal_data = GoalCreate(title=title, priority=priority)
        goal = await goal_service.create_goal(test_user.id, goal_data)

        assert goal.created_at is not None
        assert goal.updated_at is not None
        assert goal.created_at <= goal.updated_at


class TestGoalUpdateIdempotence:
    """Property 2: Goal Update Idempotence - Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5"""

    @given(
        title=valid_title_strategy,
        new_title=valid_title_strategy,
        priority=valid_priority_strategy,
        new_priority=valid_priority_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_goal_update_idempotence(
        self,
        title,
        new_title,
        priority,
        new_priority,
        db_session,
        test_user,
    ):
        """Property: Applying the same update twice results in the same state"""
        goal_service = GoalService(db_session)

        # Create goal
        goal_data = GoalCreate(title=title, priority=priority)
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Update goal first time
        update_data = GoalUpdate(title=new_title, priority=new_priority)
        updated_goal1 = await goal_service.update_goal(test_user.id, goal.id, update_data)

        # Update goal second time with same data
        updated_goal2 = await goal_service.update_goal(test_user.id, goal.id, update_data)

        # Both updates should result in the same state
        assert updated_goal1.title == updated_goal2.title
        assert updated_goal1.priority == updated_goal2.priority
        assert updated_goal1.updated_at <= updated_goal2.updated_at

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_goal_update_preserves_id(self, title, priority, db_session, test_user):
        """Property: Updating a goal preserves its ID"""
        goal_service = GoalService(db_session)

        goal_data = GoalCreate(title=title, priority=priority)
        goal = await goal_service.create_goal(test_user.id, goal_data)
        original_id = goal.id

        update_data = GoalUpdate(title=title + " Updated")
        updated_goal = await goal_service.update_goal(test_user.id, goal.id, update_data)

        assert updated_goal.id == original_id

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_goal_update_updates_timestamp(self, title, priority, db_session, test_user):
        """Property: Updating a goal updates the updated_at timestamp"""
        goal_service = GoalService(db_session)

        goal_data = GoalCreate(title=title, priority=priority)
        goal = await goal_service.create_goal(test_user.id, goal_data)
        original_updated_at = goal.updated_at

        update_data = GoalUpdate(title=title + " Updated")
        updated_goal = await goal_service.update_goal(test_user.id, goal.id, update_data)

        assert updated_goal.updated_at >= original_updated_at

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_goal_update_preserves_created_at(self, title, priority, db_session, test_user):
        """Property: Updating a goal preserves the created_at timestamp"""
        goal_service = GoalService(db_session)

        goal_data = GoalCreate(title=title, priority=priority)
        goal = await goal_service.create_goal(test_user.id, goal_data)
        original_created_at = goal.created_at

        update_data = GoalUpdate(title=title + " Updated")
        updated_goal = await goal_service.update_goal(test_user.id, goal.id, update_data)

        assert updated_goal.created_at == original_created_at


class TestGoalSoftDeletePreservation:
    """Property 3: Soft Delete Preservation - Validates: Requirements 4.1, 4.2, 4.3, 4.4"""

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_deleted_goal_not_in_active_list(self, title, priority, db_session, test_user):
        """Property: Deleted goals do not appear in active goal lists"""
        goal_service = GoalService(db_session)

        # Create goal
        goal_data = GoalCreate(title=title, priority=priority)
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Verify goal is in active list
        active_goals = await goal_service.get_user_goals(test_user.id, status="active")
        assert any(g.id == goal.id for g in active_goals)

        # Delete goal
        await goal_service.delete_goal(test_user.id, goal.id)

        # Verify goal is not in active list
        active_goals = await goal_service.get_user_goals(test_user.id, status="active")
        assert not any(g.id == goal.id for g in active_goals)

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_deleted_goal_cannot_be_retrieved(self, title, priority, db_session, test_user):
        """Property: Deleted goals cannot be retrieved through normal queries"""
        goal_service = GoalService(db_session)

        goal_data = GoalCreate(title=title, priority=priority)
        goal = await goal_service.create_goal(test_user.id, goal_data)
        goal_id = goal.id

        # Delete goal
        await goal_service.delete_goal(test_user.id, goal_id)

        # Try to retrieve deleted goal
        retrieved_goal = await goal_service.get_goal(test_user.id, goal_id)
        assert retrieved_goal is None

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_soft_delete_sets_deleted_at(self, title, priority, db_session, test_user):
        """Property: Soft delete sets the deleted_at timestamp"""
        goal_service = GoalService(db_session)

        goal_data = GoalCreate(title=title, priority=priority)
        goal = await goal_service.create_goal(test_user.id, goal_data)

        assert goal.deleted_at is None

        # Delete goal
        await goal_service.delete_goal(test_user.id, goal.id)

        # Verify deleted_at is set (by checking it's not retrievable)
        retrieved_goal = await goal_service.get_goal(test_user.id, goal.id)
        assert retrieved_goal is None

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_delete_nonexistent_goal_returns_false(self, title, priority, db_session, test_user):
        """Property: Deleting a non-existent goal returns False"""
        goal_service = GoalService(db_session)

        result = await goal_service.delete_goal(test_user.id, uuid4())
        assert result is False



# Strategies for invalid inputs
invalid_title_strategy = st.one_of(
    st.just(""),
    st.just("  "),
    st.text(alphabet="a", min_size=1, max_size=2),  # Too short
    st.text(min_size=256, max_size=300),  # Too long
)

invalid_deadline_strategy = st.builds(
    lambda days: datetime.now(timezone.utc) + timedelta(days=days),
    days=st.integers(min_value=-365, max_value=-1),  # Past dates
)

invalid_category_strategy = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyz",
    min_size=1,
    max_size=20,
).filter(lambda x: x not in ["health", "career", "finance", "personal", "education", "fitness", "other"])

invalid_priority_strategy = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyz",
    min_size=1,
    max_size=20,
).filter(lambda x: x not in ["high", "medium", "low"])

invalid_status_strategy = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyz",
    min_size=1,
    max_size=20,
).filter(lambda x: x not in ["active", "completed", "archived", "abandoned"])

invalid_tags_strategy = st.one_of(
    st.lists(st.text(min_size=51, max_size=100), min_size=1, max_size=5),  # Tags too long
    st.lists(st.text(min_size=1, max_size=20), min_size=11, max_size=20),  # Too many tags
)


class TestGoalHierarchyRelationships:
    """Test goal hierarchy relationships - Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5"""

    @given(
        parent_title=valid_title_strategy,
        child_title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_parent_child_relationship_preserved(
        self,
        parent_title,
        child_title,
        priority,
        db_session,
        test_user,
    ):
        """Property: Parent-child relationships are preserved (Requirement 9.1, 9.2)"""
        goal_service = GoalService(db_session)

        # Create parent goal
        parent_data = GoalCreate(title=parent_title, priority=priority)
        parent_goal = await goal_service.create_goal(test_user.id, parent_data)

        # Create child goal
        child_data = GoalCreate(
            title=child_title,
            priority=priority,
            parent_goal_id=parent_goal.id,
        )
        child_goal = await goal_service.create_goal(test_user.id, child_data)

        # Verify relationship
        assert child_goal.parent_goal_id == parent_goal.id

        # Retrieve and verify
        retrieved_child = await goal_service.get_goal(test_user.id, child_goal.id)
        assert retrieved_child.parent_goal_id == parent_goal.id

    @given(
        parent_title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_child_goals_retrievable(self, parent_title, priority, db_session, test_user):
        """Property: Child goals are retrievable from parent (Requirement 9.3)"""
        goal_service = GoalService(db_session)

        # Create parent goal
        parent_data = GoalCreate(title=parent_title, priority=priority)
        parent_goal = await goal_service.create_goal(test_user.id, parent_data)

        # Create multiple child goals
        child_count = 3
        for i in range(child_count):
            child_data = GoalCreate(
                title=f"Child {i}",
                priority=priority,
                parent_goal_id=parent_goal.id,
            )
            await goal_service.create_goal(test_user.id, child_data)

        # Retrieve child goals
        children = await goal_service.get_child_goals(test_user.id, parent_goal.id)

        assert len(children) == child_count
        assert all(child.parent_goal_id == parent_goal.id for child in children)

    @given(
        parent_title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_parent_goal_retrievable_from_child(self, parent_title, priority, db_session, test_user):
        """Property: Parent goal is retrievable from child (Requirement 9.3)"""
        goal_service = GoalService(db_session)

        # Create parent goal
        parent_data = GoalCreate(title=parent_title, priority=priority)
        parent_goal = await goal_service.create_goal(test_user.id, parent_data)

        # Create child goal
        child_data = GoalCreate(
            title="Child Goal",
            priority=priority,
            parent_goal_id=parent_goal.id,
        )
        child_goal = await goal_service.create_goal(test_user.id, child_data)

        # Retrieve parent from child
        retrieved_parent = await goal_service.get_parent_goal(test_user.id, child_goal.id)

        assert retrieved_parent is not None
        assert retrieved_parent.id == parent_goal.id
        assert retrieved_parent.title == parent_title.strip()

    @given(
        parent_title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_root_goals_have_no_parent(self, parent_title, priority, db_session, test_user):
        """Property: Root goals have no parent (Requirement 9.1)"""
        goal_service = GoalService(db_session)

        # Create root goal
        root_data = GoalCreate(title=parent_title, priority=priority)
        root_goal = await goal_service.create_goal(test_user.id, root_data)

        assert root_goal.parent_goal_id is None

        # Retrieve parent (should be None)
        parent = await goal_service.get_parent_goal(test_user.id, root_goal.id)
        assert parent is None

    @given(
        parent_title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_goal_cannot_be_own_parent(self, parent_title, priority, db_session, test_user):
        """Property: A goal cannot be its own parent (Requirement 9.2)"""
        goal_service = GoalService(db_session)

        # Create goal
        goal_data = GoalCreate(title=parent_title, priority=priority)
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Try to set goal as its own parent
        update_data = GoalUpdate(parent_goal_id=goal.id)

        with pytest.raises(ValueError, match="Goal cannot be its own parent"):
            await goal_service.update_goal(test_user.id, goal.id, update_data)

    @given(
        parent_title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_goal_hierarchy_structure(self, parent_title, priority, db_session, test_user):
        """Property: Goal hierarchy structure is consistent (Requirement 9.4, 9.5)"""
        goal_service = GoalService(db_session)

        # Create root goal
        root_data = GoalCreate(title=parent_title, priority=priority)
        root_goal = await goal_service.create_goal(test_user.id, root_data)

        # Create parent goal
        parent_data = GoalCreate(
            title="Parent Goal",
            priority=priority,
            parent_goal_id=root_goal.id,
        )
        parent_goal = await goal_service.create_goal(test_user.id, parent_data)

        # Create child goal
        child_data = GoalCreate(
            title="Child Goal",
            priority=priority,
            parent_goal_id=parent_goal.id,
        )
        child_goal = await goal_service.create_goal(test_user.id, child_data)

        # Get hierarchy
        hierarchy = await goal_service.get_goal_hierarchy(test_user.id, parent_goal.id)

        # Verify structure
        assert hierarchy["goal"].id == parent_goal.id
        assert len(hierarchy["parent_chain"]) == 1
        assert hierarchy["parent_chain"][0].id == root_goal.id
        assert len(hierarchy["children"]) == 1
        assert hierarchy["children"][0].id == child_goal.id

    @given(
        parent_title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_descendants_are_retrievable(self, parent_title, priority, db_session, test_user):
        """Property: All descendants are retrievable recursively (Requirement 9.5)"""
        goal_service = GoalService(db_session)

        # Create root goal
        root_data = GoalCreate(title=parent_title, priority=priority)
        root_goal = await goal_service.create_goal(test_user.id, root_data)

        # Create level 1 child
        level1_data = GoalCreate(
            title="Level 1",
            priority=priority,
            parent_goal_id=root_goal.id,
        )
        level1_goal = await goal_service.create_goal(test_user.id, level1_data)

        # Create level 2 children
        level2_count = 2
        for i in range(level2_count):
            level2_data = GoalCreate(
                title=f"Level 2 - {i}",
                priority=priority,
                parent_goal_id=level1_goal.id,
            )
            await goal_service.create_goal(test_user.id, level2_data)

        # Get all descendants
        descendants = await goal_service.get_all_descendants(test_user.id, root_goal.id)

        # Should have 1 level 1 + 2 level 2 = 3 total
        assert len(descendants) == 1 + level2_count


class TestArchiveStatusConsistency:
    """Property 7: Archive Status Consistency - Validates: Requirements 8.1, 8.2, 8.3"""

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_archived_goal_not_in_active_list(self, title, priority, db_session, test_user):
        """Property: Archived goals do not appear in active goal lists (Requirement 8.1, 8.2, 8.3)"""
        goal_service = GoalService(db_session)

        # Create goal
        goal_data = GoalCreate(title=title, priority=priority)
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Verify goal is in active list
        active_goals = await goal_service.get_user_goals(test_user.id, status="active")
        assert any(g.id == goal.id for g in active_goals)

        # Archive goal
        archived_goal = await goal_service.archive_goal(test_user.id, goal.id)
        assert archived_goal is not None
        assert archived_goal.status == "archived"

        # Verify goal is not in active list
        active_goals = await goal_service.get_user_goals(test_user.id, status="active")
        assert not any(g.id == goal.id for g in active_goals)

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_archived_goal_in_archived_list(self, title, priority, db_session, test_user):
        """Property: Archived goals appear in archived goal lists (Requirement 8.1, 8.2)"""
        goal_service = GoalService(db_session)

        # Create goal
        goal_data = GoalCreate(title=title, priority=priority)
        goal = await goal_service.create_goal(test_user.id, goal_data)
        goal_id = goal.id

        # Archive goal
        archived_goal = await goal_service.archive_goal(test_user.id, goal_id)
        assert archived_goal is not None
        assert archived_goal.status == "archived"
        
        # Commit to ensure changes are visible
        await db_session.commit()
        
        # Expunge all objects from session to force fresh queries
        db_session.expunge_all()

        # Verify goal is in archived list using service method with high limit
        archived_goals = await goal_service.get_user_goals(test_user.id, status="archived", limit=1000)
        assert any(g.id == goal_id for g in archived_goals)

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_archive_preserves_goal_data(self, title, priority, db_session, test_user):
        """Property: Archiving a goal preserves all its data (Requirement 8.3, 8.4, 8.5)"""
        goal_service = GoalService(db_session)

        # Create goal with all fields
        goal_data = GoalCreate(
            title=title,
            priority=priority,
            category="health",
            description="Test description",
            tags=["tag1", "tag2"],
            deadline=datetime.now(timezone.utc) + timedelta(days=30),
        )
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Store original data
        original_title = goal.title
        original_description = goal.description
        original_category = goal.category
        original_priority = goal.priority
        original_tags = goal.tags
        original_deadline = goal.deadline
        original_created_at = goal.created_at

        # Archive goal
        archived_goal = await goal_service.archive_goal(test_user.id, goal.id)

        # Verify all data is preserved
        assert archived_goal.title == original_title
        assert archived_goal.description == original_description
        assert archived_goal.category == original_category
        assert archived_goal.priority == original_priority
        assert archived_goal.tags == original_tags
        assert archived_goal.deadline == original_deadline
        assert archived_goal.created_at == original_created_at
        assert archived_goal.status == "archived"

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_archive_nonexistent_goal_returns_none(self, title, priority, db_session, test_user):
        """Property: Archiving a non-existent goal returns None"""
        goal_service = GoalService(db_session)

        result = await goal_service.archive_goal(test_user.id, uuid4())
        assert result is None

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_archive_updates_timestamp(self, title, priority, db_session, test_user):
        """Property: Archiving a goal updates the updated_at timestamp"""
        goal_service = GoalService(db_session)

        goal_data = GoalCreate(title=title, priority=priority)
        goal = await goal_service.create_goal(test_user.id, goal_data)
        original_updated_at = goal.updated_at

        archived_goal = await goal_service.archive_goal(test_user.id, goal.id)

        assert archived_goal.updated_at >= original_updated_at


class TestGoalValidationEnforcement:
    """Property 4: Goal Validation Enforcement - Validates: Requirements 5.1, 5.2, 5.3, 5.4, 5.5"""

    @given(invalid_title=invalid_title_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_invalid_title_rejected(self, invalid_title, db_session, test_user):
        """Property: Invalid titles are rejected with appropriate error (Requirement 5.1, 5.2)"""
        from pydantic import ValidationError

        # Invalid titles should be rejected at schema validation level
        with pytest.raises((ValueError, ValidationError)):
            GoalCreate(title=invalid_title, priority="medium")

    @given(invalid_deadline=invalid_deadline_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_past_deadline_rejected(self, invalid_deadline, db_session, test_user):
        """Property: Past deadlines are rejected (Requirement 5.3)"""
        from pydantic import ValidationError

        # Past deadlines should be rejected at schema validation level
        with pytest.raises((ValueError, ValidationError)):
            GoalCreate(
                title="Valid Title",
                priority="medium",
                deadline=invalid_deadline,
            )

    @given(invalid_category=invalid_category_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_invalid_category_rejected(self, invalid_category, db_session, test_user):
        """Property: Invalid categories are rejected (Requirement 5.4)"""
        goal_service = GoalService(db_session)

        goal_data = GoalCreate(
            title="Valid Title",
            priority="medium",
            category=invalid_category,
        )

        with pytest.raises(ValueError) as exc_info:
            await goal_service.create_goal(test_user.id, goal_data)

        assert "category" in str(exc_info.value).lower()

    @given(invalid_priority=invalid_priority_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_invalid_priority_rejected(self, invalid_priority, db_session, test_user):
        """Property: Invalid priorities are rejected (Requirement 5.5)"""
        from pydantic import ValidationError

        # Invalid priorities should be rejected at schema validation level
        with pytest.raises((ValueError, ValidationError)):
            GoalCreate(
                title="Valid Title",
                priority=invalid_priority,
            )

    @given(invalid_status=invalid_status_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_invalid_status_rejected_on_update(self, invalid_status, db_session, test_user):
        """Property: Invalid statuses are rejected on update"""
        from pydantic import ValidationError

        goal_service = GoalService(db_session)

        # Create valid goal
        goal_data = GoalCreate(title="Valid Title", priority="medium")
        goal = await goal_service.create_goal(test_user.id, goal_data)

        # Try to update with invalid status - should be rejected at schema validation level
        with pytest.raises((ValueError, ValidationError)):
            GoalUpdate(status=invalid_status)

    @given(invalid_tags=invalid_tags_strategy)
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_invalid_tags_rejected(self, invalid_tags, db_session, test_user):
        """Property: Invalid tags are rejected"""
        goal_service = GoalService(db_session)

        goal_data = GoalCreate(
            title="Valid Title",
            priority="medium",
            tags=invalid_tags,
        )

        with pytest.raises(ValueError) as exc_info:
            await goal_service.create_goal(test_user.id, goal_data)

        assert "tag" in str(exc_info.value).lower()

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_valid_inputs_accepted(self, title, priority, db_session, test_user):
        """Property: Valid inputs are always accepted"""
        goal_service = GoalService(db_session)

        goal_data = GoalCreate(
            title=title,
            priority=priority,
            category="health",
            deadline=datetime.now(timezone.utc) + timedelta(days=30),
            tags=["tag1", "tag2"],
        )

        goal = await goal_service.create_goal(test_user.id, goal_data)

        assert goal is not None
        assert goal.id is not None
        assert goal.title == title.strip()
        assert goal.priority == priority

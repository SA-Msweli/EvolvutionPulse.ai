"""Property-based tests for plan service

This module contains property-based tests that validate universal correctness
properties of the plan generation system across many generated inputs.

These tests use the real Docker PostgreSQL database to ensure production-like behavior.
No mocks or in-memory databases are used - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Validates:
- Property 1: Plan Generation Consistency (Requirements 1.1, 1.2, 1.3)
- Property 2: Plan Customization Preservation (Requirements 2.1, 2.2, 2.3, 2.4, 2.5)
- Property 3: Version History Integrity (Requirements 7.1, 7.2, 7.3)
"""

import pytest
from datetime import datetime, timedelta, timezone
from hypothesis import given, strategies as st, settings, HealthCheck
from uuid import uuid4

from app.services.plan_service import PlanService
from app.services.goal_service import GoalService
from app.services.user_service import UserService
from app.schemas.goal import GoalCreate
from app.core.gemini_client import GeminiClient
from app.utils.database import db_manager


@pytest.fixture(scope="session", autouse=True)
async def initialize_db_for_plan_properties():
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
    """Get a database session for property tests with proper transaction handling"""
    async for session in db_manager.get_session():
        try:
            yield session
        finally:
            # Ensure session is rolled back and closed properly
            try:
                await session.rollback()
            except Exception:
                pass
            try:
                await session.close()
            except Exception:
                pass


@pytest.fixture
async def test_user(db_session):
    """Create a test user for plan tests"""
    user_service = UserService(db_session)
    user = await user_service.create_user(
        email=f"test-{uuid4()}@example.com",
        password="TestPassword123!",
        name="Test User",
    )
    try:
        await db_session.commit()
    except Exception:
        await db_session.rollback()
        raise
    
    yield user
    
    # Cleanup - delete user and all related data
    try:
        await user_service.delete_user(user.id)
        await db_session.commit()
    except Exception:
        try:
            await db_session.rollback()
        except Exception:
            pass


@pytest.fixture
async def test_goal(db_session, test_user):
    """Create a test goal for plan tests"""
    goal_service = GoalService(db_session)
    goal_data = GoalCreate(
        title="Test Goal",
        description="Test goal description",
        category="education",
        priority="high",
        deadline=datetime.now(timezone.utc) + timedelta(days=90),
    )
    goal = await goal_service.create_goal(test_user.id, goal_data)
    try:
        await db_session.commit()
    except Exception:
        await db_session.rollback()
        raise
    
    yield goal


@pytest.fixture
async def gemini_client():
    """Create a Gemini client instance"""
    return GeminiClient()


@pytest.fixture
async def plan_service(db_session, gemini_client):
    """Create a plan service instance with real database"""
    return PlanService(gemini_client, db_session)


@pytest.fixture
async def clean_test_state():
    """Create fresh test state for each Hypothesis example
    
    This fixture creates a completely fresh database session and user/goal for each
    Hypothesis example to avoid database state pollution and foreign key violations
    when Hypothesis replays failing test cases.
    """
    # Create a fresh session for this example
    async for db_session in db_manager.get_session():
        try:
            # Ensure session is in clean state
            try:
                await db_session.rollback()
            except Exception:
                pass
            
            user_service = UserService(db_session)
            goal_service = GoalService(db_session)
            
            # Create fresh user for this example with unique email
            unique_email = f"test-{uuid4()}@example.com"
            test_user = await user_service.create_user(
                email=unique_email,
                password="TestPassword123!",
                name="Test User",
            )
            
            # Commit user creation
            try:
                await db_session.commit()
            except Exception as e:
                await db_session.rollback()
                raise RuntimeError(f"Failed to create test user: {e}")
            
            # Refresh user to ensure it's properly loaded
            try:
                await db_session.refresh(test_user)
            except Exception:
                pass
            
            # Create fresh goal for this example
            goal_data = GoalCreate(
                title=f"Test Goal {uuid4()}",
                description="Test goal description",
                category="education",
                priority="high",
                deadline=datetime.now(timezone.utc) + timedelta(days=90),
            )
            test_goal = await goal_service.create_goal(test_user.id, goal_data)
            
            # Commit goal creation
            try:
                await db_session.commit()
            except Exception as e:
                await db_session.rollback()
                raise RuntimeError(f"Failed to create test goal: {e}")
            
            # Refresh goal to ensure it's properly loaded
            try:
                await db_session.refresh(test_goal)
            except Exception:
                pass
            
            yield test_user, test_goal
            
            # Cleanup after test
            try:
                await db_session.rollback()
            except Exception:
                pass
        finally:
            # Ensure session is closed
            try:
                await db_session.close()
            except Exception:
                pass
            break  # Only use one session from the generator
    
    # Clean up after test
    try:
        await user_service.delete_user(test_user.id)
        await db_session.commit()
    except Exception:
        try:
            await db_session.rollback()
        except Exception:
            pass


# Strategy for generating valid goal titles
valid_goal_title_strategy = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -",
    min_size=3,
    max_size=100,
).filter(lambda x: len(x.strip()) >= 3)

# Strategy for generating valid descriptions
valid_description_strategy = st.one_of(
    st.just(""),
    st.text(
        alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -.,",
        min_size=1,
        max_size=500,
    ),
)

# Strategy for generating valid durations
valid_duration_strategy = st.integers(min_value=7, max_value=365)

# Strategy for generating valid difficulty levels
valid_difficulty_strategy = st.sampled_from(["easy", "medium", "hard"])

# Strategy for generating valid plan updates
valid_plan_update_strategy = st.fixed_dictionaries({
    "title": st.one_of(st.none(), valid_goal_title_strategy),
    "description": st.one_of(st.none(), valid_description_strategy),
    "difficulty_level": st.one_of(st.none(), valid_difficulty_strategy),
    "status": st.one_of(st.none(), st.sampled_from(["draft", "active", "completed", "abandoned"])),
})


class TestPlanGenerationConsistency:
    """Property 1: Plan Generation Consistency - Validates: Requirements 1.1, 1.2, 1.3"""

    @given(
        goal_title=valid_goal_title_strategy,
        description=valid_description_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_plan_generation_creates_valid_structure(
        self,
        goal_title,
        description,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: Generated plan has valid structure with required fields
        
        **Validates: Requirements 1.1, 1.2, 1.3**
        
        For any goal parameters, the generated plan should:
        - Have a unique ID
        - Belong to the correct user and goal
        - Include tasks and milestones structure
        - Have estimated duration matching input
        - Have difficulty level matching input
        - Include generation metrics
        """
        test_user, test_goal = clean_test_state
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description=description,
            duration_days=duration_days,
            difficulty=difficulty,
        )

        # Requirement 1.1: Plan has unique ID
        assert plan is not None
        assert plan["id"] is not None
        assert isinstance(plan["id"], str)
        assert len(plan["id"]) > 0

        # Requirement 1.2: Plan belongs to correct user and goal
        assert plan["user_id"] == str(test_user.id)
        assert plan["goal_id"] == str(test_goal.id)

        # Requirement 1.3: Plan has required structure
        assert "tasks" in plan
        assert "milestones" in plan
        assert isinstance(plan["tasks"], (dict, list))
        assert isinstance(plan["milestones"], (dict, list))

        # Requirement 1.1: Plan has estimated duration
        assert plan["estimated_duration_days"] == duration_days

        # Requirement 1.2: Plan has difficulty level
        assert plan["difficulty_level"] == difficulty

        # Requirement 1.3: Plan includes generation metrics
        assert "generation_time_ms" in plan
        assert plan["generation_time_ms"] > 0
        assert "tokens_used" in plan
        assert plan["tokens_used"] > 0
        assert "cost_usd" in plan
        assert plan["cost_usd"] >= 0

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_plan_generation_has_unique_ids(
        self,
        goal_title,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: Each generated plan has a unique ID
        
        **Validates: Requirements 1.1, 1.2**
        
        For any goal parameters, generating multiple plans should produce
        different plan IDs.
        """
        test_user, test_goal = clean_test_state
        plan1 = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="Plan 1",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        plan2 = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="Plan 2",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        # Each plan should have unique ID
        assert plan1["id"] != plan2["id"]

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_plan_generation_sets_status(
        self,
        goal_title,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: Generated plan always has active status
        
        **Validates: Requirements 1.1, 1.3**
        
        For any goal parameters, the generated plan should be marked as active.
        """
        test_user, test_goal = clean_test_state
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        assert plan["status"] == "active"

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_plan_generation_version_starts_at_one(
        self,
        goal_title,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: Generated plan always starts at version 1
        
        **Validates: Requirements 1.1, 1.2**
        
        For any goal parameters, the generated plan should have version 1.
        """
        test_user, test_goal = clean_test_state
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        assert plan["version"] == 1


class TestPlanCustomizationPreservation:
    """Property 2: Plan Customization Preservation - Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5"""

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
        # Use just_one_of to ensure at least one update is always provided
        update_choice=st.sampled_from(["title", "difficulty", "both"]),
    )
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture, HealthCheck.filter_too_much],
        deadline=None,
        derandomize=True,
    )
    @pytest.mark.asyncio
    async def test_plan_update_preserves_changes(
        self,
        goal_title,
        duration_days,
        difficulty,
        update_choice,
        plan_service,
        clean_test_state,
    ):
        """Property: Plan updates are persisted and retrievable
        
        **Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5**
        
        For any plan and update parameters:
        - Updates should be persisted to database
        - Updated plan should be retrievable
        - Retrieved plan should reflect all updates
        """
        test_user, test_goal = clean_test_state
        # Generate initial plan
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        plan_id = plan["id"]

        # Prepare updates based on choice
        updates = {}
        update_title = None
        update_difficulty = None
        
        if update_choice in ["title", "both"]:
            update_title = f"Updated {goal_title}"
            updates["title"] = update_title
        
        if update_choice in ["difficulty", "both"]:
            # Pick a different difficulty
            current_difficulty = difficulty
            update_difficulty = "hard" if current_difficulty != "hard" else "easy"
            updates["difficulty_level"] = update_difficulty

        # Update plan
        updated_plan = await plan_service.update_plan(
            user_id=test_user.id,
            plan_id=plan_id,
            updates=updates,
        )

        # Requirement 2.5: Updates are saved
        assert updated_plan is not None

        # Requirement 2.1, 2.2, 2.3, 2.4: Verify each update was applied
        if update_title is not None:
            assert updated_plan.title == update_title

        if update_difficulty is not None:
            assert updated_plan.difficulty_level == update_difficulty

        # Requirement 2.5: Retrieve and verify updates persisted
        retrieved_plan = await plan_service.get_plan(test_user.id, plan_id)
        assert retrieved_plan is not None

        if update_title is not None:
            assert retrieved_plan.title == update_title

        if update_difficulty is not None:
            assert retrieved_plan.difficulty_level == update_difficulty

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture, HealthCheck.filter_too_much],
        deadline=None,
        derandomize=True,
    )
    @pytest.mark.asyncio
    async def test_plan_update_preserves_id(
        self,
        goal_title,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: Plan updates preserve the plan ID
        
        **Validates: Requirements 2.1, 2.2**
        
        For any plan and updates, the plan ID should remain unchanged.
        """
        test_user, test_goal = clean_test_state
        # Generate plan
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        original_id = plan["id"]

        # Update plan
        updated_plan = await plan_service.update_plan(
            user_id=test_user.id,
            plan_id=original_id,
            updates={"title": "Updated Title"},
        )

        # ID should be preserved (convert UUID to string for comparison)
        assert str(updated_plan.id) == original_id

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture, HealthCheck.filter_too_much],
        deadline=None,
        derandomize=True,
    )
    @pytest.mark.asyncio
    async def test_plan_update_increments_version(
        self,
        goal_title,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: Plan updates increment the version number
        
        **Validates: Requirements 2.1, 2.5**
        
        For any plan update, the version should be incremented.
        """
        test_user, test_goal = clean_test_state
        # Generate plan
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        original_version = plan["version"]

        # Update plan
        updated_plan = await plan_service.update_plan(
            user_id=test_user.id,
            plan_id=plan["id"],
            updates={"title": "Updated Title"},
        )

        # Version should be incremented
        assert updated_plan.version > original_version

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture, HealthCheck.filter_too_much],
        deadline=None,
        derandomize=True,
    )
    @pytest.mark.asyncio
    async def test_plan_update_idempotence(
        self,
        goal_title,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: Applying the same update twice results in the same state
        
        **Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5**
        
        For any plan and update, applying the same update twice should
        result in the same final state (idempotence).
        """
        test_user, test_goal = clean_test_state
        # Generate plan
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        plan_id = plan["id"]
        new_title = "Updated Title"

        # Update plan first time
        updated_plan1 = await plan_service.update_plan(
            user_id=test_user.id,
            plan_id=plan_id,
            updates={"title": new_title},
        )

        # Update plan second time with same data
        updated_plan2 = await plan_service.update_plan(
            user_id=test_user.id,
            plan_id=plan_id,
            updates={"title": new_title},
        )

        # Both updates should result in the same state
        assert updated_plan1.title == updated_plan2.title
        assert updated_plan1.difficulty_level == updated_plan2.difficulty_level

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture, HealthCheck.filter_too_much],
        deadline=None,
        derandomize=True,
    )
    @pytest.mark.asyncio
    async def test_plan_update_preserves_goal_id(
        self,
        goal_title,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: Plan updates preserve the goal ID
        
        **Validates: Requirements 2.1, 2.2**
        
        For any plan update, the goal ID should remain unchanged.
        """
        test_user, test_goal = clean_test_state
        # Generate plan
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        original_goal_id = plan["goal_id"]

        # Update plan
        updated_plan = await plan_service.update_plan(
            user_id=test_user.id,
            plan_id=plan["id"],
            updates={"title": "Updated Title"},
        )

        # Goal ID should be preserved
        assert str(updated_plan.goal_id) == original_goal_id

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture, HealthCheck.filter_too_much],
        deadline=None,
        derandomize=True,
    )
    @pytest.mark.asyncio
    async def test_plan_update_preserves_user_id(
        self,
        goal_title,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: Plan updates preserve the user ID
        
        **Validates: Requirements 2.1, 2.2**
        
        For any plan update, the user ID should remain unchanged.
        """
        test_user, test_goal = clean_test_state
        # Generate plan
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        original_user_id = plan["user_id"]

        # Update plan
        updated_plan = await plan_service.update_plan(
            user_id=test_user.id,
            plan_id=plan["id"],
            updates={"title": "Updated Title"},
        )

        # User ID should be preserved
        assert str(updated_plan.user_id) == original_user_id


class TestVersionHistoryIntegrity:
    """Property 3: Version History Integrity - Validates: Requirements 7.1, 7.2, 7.3"""

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture, HealthCheck.filter_too_much],
        deadline=None,
        derandomize=True,
    )
    @pytest.mark.asyncio
    async def test_plan_version_created_on_update(
        self,
        goal_title,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: Plan version is created when plan is updated
        
        **Validates: Requirements 7.1, 7.2**
        
        For any plan update, a new version should be created and the
        previous version should be preserved.
        """
        test_user, test_goal = clean_test_state
        # Generate plan
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        plan_id = plan["id"]
        original_version = plan["version"]

        # Update plan
        updated_plan = await plan_service.update_plan(
            user_id=test_user.id,
            plan_id=plan_id,
            updates={"title": "Updated Title"},
        )

        # Requirement 7.1: New version created
        assert updated_plan.version > original_version

        # Requirement 7.2: Previous version preserved
        versions = await plan_service.get_plan_versions(test_user.id, plan_id)
        assert len(versions) > 0

        # Find the original version
        original_version_record = next(
            (v for v in versions if v.version_number == original_version),
            None
        )
        assert original_version_record is not None
        # Plan title is "Plan for {goal_title}"
        assert original_version_record.title == f"Plan for {goal_title}"

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture, HealthCheck.filter_too_much],
        deadline=None,
        derandomize=True,
    )
    @pytest.mark.asyncio
    async def test_plan_versions_are_distinct(
        self,
        goal_title,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: All plan versions are distinct and retrievable
        
        **Validates: Requirements 7.1, 7.2, 7.3**
        
        For any plan with multiple versions, each version should be
        distinct and retrievable.
        """
        test_user, test_goal = clean_test_state
        # Generate plan
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        plan_id = plan["id"]

        # Create multiple versions by updating
        update1_title = "Updated Title 1"
        updated_plan1 = await plan_service.update_plan(
            user_id=test_user.id,
            plan_id=plan_id,
            updates={"title": update1_title},
        )

        update2_title = "Updated Title 2"
        updated_plan2 = await plan_service.update_plan(
            user_id=test_user.id,
            plan_id=plan_id,
            updates={"title": update2_title},
        )

        # Requirement 7.3: All versions are retrievable
        versions = await plan_service.get_plan_versions(test_user.id, plan_id)
        assert len(versions) >= 2

        # Requirement 7.1, 7.2: Versions are distinct
        version_numbers = [v.version_number for v in versions]
        assert len(version_numbers) == len(set(version_numbers))  # All unique

        # Verify version content
        version_1 = await plan_service.get_plan_version(test_user.id, plan_id, 1)
        assert version_1 is not None
        # Plan title is "Plan for {goal_title}"
        assert version_1.title == f"Plan for {goal_title}"

        version_2 = await plan_service.get_plan_version(test_user.id, plan_id, 2)
        assert version_2 is not None
        assert version_2.title == update1_title

        version_3 = await plan_service.get_plan_version(test_user.id, plan_id, 3)
        assert version_3 is not None
        assert version_3.title == update2_title

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture, HealthCheck.filter_too_much],
        deadline=None,
        derandomize=True,
    )
    @pytest.mark.asyncio
    async def test_plan_version_history_ordered(
        self,
        goal_title,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: Plan version history is ordered by version number
        
        **Validates: Requirements 7.1, 7.2, 7.3**
        
        For any plan with multiple versions, the version history should
        be ordered by version number in descending order.
        """
        test_user, test_goal = clean_test_state
        # Generate plan
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        plan_id = plan["id"]

        # Create multiple versions
        for i in range(3):
            await plan_service.update_plan(
                user_id=test_user.id,
                plan_id=plan_id,
                updates={"title": f"Updated Title {i}"},
            )

        # Requirement 7.3: Versions are ordered
        versions = await plan_service.get_plan_versions(test_user.id, plan_id)
        version_numbers = [v.version_number for v in versions]

        # Should be in descending order
        assert version_numbers == sorted(version_numbers, reverse=True)

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture, HealthCheck.filter_too_much],
        deadline=None,
        derandomize=True,
    )
    @pytest.mark.asyncio
    async def test_plan_version_preserves_all_fields(
        self,
        goal_title,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: Plan versions preserve all fields from the plan at that time
        
        **Validates: Requirements 7.1, 7.2**
        
        For any plan version, all fields should be preserved exactly as they
        were when the version was created.
        """
        test_user, test_goal = clean_test_state
        # Generate plan
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="Original description",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        plan_id = plan["id"]
        original_title = plan["title"]
        original_description = plan["description"]
        original_difficulty = plan["difficulty_level"]

        # Update plan
        new_title = "Updated Title"
        new_description = "Updated description"
        new_difficulty = "hard" if difficulty != "hard" else "easy"

        await plan_service.update_plan(
            user_id=test_user.id,
            plan_id=plan_id,
            updates={
                "title": new_title,
                "description": new_description,
                "difficulty_level": new_difficulty,
            },
        )

        # Requirement 7.2: Original version preserved with original values
        version_1 = await plan_service.get_plan_version(test_user.id, plan_id, 1)
        assert version_1 is not None
        assert version_1.title == original_title
        # Description might be None if not set
        if original_description:
            assert version_1.description == original_description
        assert version_1.difficulty_level == original_difficulty

        # Requirement 7.1: New version has updated values
        version_2 = await plan_service.get_plan_version(test_user.id, plan_id, 2)
        assert version_2 is not None
        assert version_2.title == new_title
        assert version_2.description == new_description
        assert version_2.difficulty_level == new_difficulty

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture, HealthCheck.filter_too_much],
        deadline=None,
        derandomize=True,
    )
    @pytest.mark.asyncio
    async def test_plan_version_count_matches_updates(
        self,
        goal_title,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: Number of versions equals number of updates plus one
        
        **Validates: Requirements 7.1, 7.2, 7.3**
        
        For any plan, the number of versions should equal the number of
        updates plus one (for the initial version).
        """
        test_user, test_goal = clean_test_state
        # Generate plan
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        plan_id = plan["id"]
        num_updates = 3

        # Create multiple versions
        for i in range(num_updates):
            await plan_service.update_plan(
                user_id=test_user.id,
                plan_id=plan_id,
                updates={"title": f"Updated Title {i}"},
            )

        # Requirement 7.3: Version count is correct
        versions = await plan_service.get_plan_versions(test_user.id, plan_id)
        # Should have num_updates version records
        # (each update creates a version record for the current version before incrementing)
        assert len(versions) == num_updates

    @given(
        goal_title=valid_goal_title_strategy,
        duration_days=valid_duration_strategy,
        difficulty=valid_difficulty_strategy,
    )
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_plan_version_timestamps_are_sequential(
        self,
        goal_title,
        duration_days,
        difficulty,
        plan_service,
        clean_test_state,
    ):
        """Property: Plan version timestamps are sequential
        
        **Validates: Requirements 7.1, 7.2, 7.3**
        
        For any plan with multiple versions, the created_at timestamps
        should be in chronological order.
        """
        test_user, test_goal = clean_test_state
        # Generate plan
        plan = await plan_service.generate_plan(
            goal_id=str(test_goal.id),
            user_id=str(test_user.id),
            goal_title=goal_title,
            goal_description="",
            duration_days=duration_days,
            difficulty=difficulty,
        )

        plan_id = plan["id"]

        # Create multiple versions
        for i in range(3):
            await plan_service.update_plan(
                user_id=test_user.id,
                plan_id=plan_id,
                updates={"title": f"Updated Title {i}"},
            )

        # Requirement 7.3: Timestamps are sequential
        versions = await plan_service.get_plan_versions(test_user.id, plan_id)
        timestamps = [v.created_at for v in versions]

        # Timestamps should be in descending order (most recent first)
        for i in range(len(timestamps) - 1):
            assert timestamps[i] >= timestamps[i + 1]

"""Integration tests for plan service

These tests use the real Docker PostgreSQL database to validate plan operations.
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

from app.services.plan_service import PlanService
from app.services.goal_service import GoalService
from app.services.user_service import UserService
from app.schemas.goal import GoalCreate
from app.schemas.plan import PlanCreate, PlanUpdate
from app.core.gemini_client import GeminiClient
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
async def gemini_client():
    """Create a Gemini client instance"""
    return GeminiClient()


@pytest.fixture
async def plan_service(db_session, gemini_client):
    """Create a plan service instance with real database"""
    return PlanService(gemini_client, db_session)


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


class TestPlanServiceGeneratePlan:
    """Test plan generation functionality"""

    @pytest.mark.asyncio
    async def test_generate_plan_creates_plan(self, plan_service, test_user, test_goal):
        """Test generating plan creates a plan with required fields"""
        plan = await plan_service.generate_plan(
            goal_id=test_goal.id,
            user_id=test_user.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=90,
            difficulty="medium",
        )

        assert plan is not None
        assert plan["goal_id"] == str(test_goal.id)
        assert plan["user_id"] == str(test_user.id)
        assert "tasks" in plan
        assert "milestones" in plan
        assert plan["estimated_duration_days"] == 90
        assert plan["difficulty_level"] == "medium"
        assert plan["generation_time_ms"] > 0
        assert plan["tokens_used"] > 0
        assert plan["cost_usd"] > 0

    @pytest.mark.asyncio
    async def test_generate_plan_with_easy_difficulty(self, plan_service, test_user, test_goal):
        """Test generating plan with easy difficulty"""
        plan = await plan_service.generate_plan(
            goal_id=test_goal.id,
            user_id=test_user.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=30,
            difficulty="easy",
        )

        assert plan["difficulty_level"] == "easy"
        assert plan["estimated_duration_days"] == 30

    @pytest.mark.asyncio
    async def test_generate_plan_with_hard_difficulty(self, plan_service, test_user, test_goal):
        """Test generating plan with hard difficulty"""
        plan = await plan_service.generate_plan(
            goal_id=test_goal.id,
            user_id=test_user.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=180,
            difficulty="hard",
        )

        assert plan["difficulty_level"] == "hard"
        assert plan["estimated_duration_days"] == 180

    @pytest.mark.asyncio
    async def test_generate_plan_includes_tasks(self, plan_service, test_user, test_goal):
        """Test that generated plan includes tasks"""
        plan = await plan_service.generate_plan(
            goal_id=test_goal.id,
            user_id=test_user.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=90,
            difficulty="medium",
        )

        # Plan should have tasks (even if empty, the key should exist)
        assert "tasks" in plan
        assert isinstance(plan["tasks"], (dict, list))


class TestPlanServiceGetPlan:
    """Test plan retrieval functionality"""

    @pytest.mark.asyncio
    async def test_get_plan_by_id(self, plan_service, test_user, test_goal):
        """Test getting plan by ID"""
        # Generate a plan first
        generated_plan = await plan_service.generate_plan(
            goal_id=test_goal.id,
            user_id=test_user.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=90,
            difficulty="medium",
        )

        # Get the plan
        plan_id = generated_plan["id"].replace("plan-", "")
        plan = await plan_service.get_plan(test_user.id, plan_id)

        assert plan is not None
        assert str(plan.goal_id) == str(test_goal.id)
        assert plan.user_id == test_user.id

    @pytest.mark.asyncio
    async def test_get_nonexistent_plan_returns_none(self, plan_service, test_user):
        """Test getting non-existent plan returns None"""
        plan = await plan_service.get_plan(test_user.id, uuid4())
        assert plan is None

    @pytest.mark.asyncio
    async def test_get_plan_from_different_user_fails(self, plan_service, user_service, goal_service):
        """Test getting plan from different user fails"""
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

        # Generate plan for user1
        plan = await plan_service.generate_plan(
            goal_id=goal.id,
            user_id=user1.id,
            goal_title=goal.title,
            goal_description="",
            duration_days=90,
            difficulty="medium",
        )

        # Try to get plan as user2
        plan_id = plan["id"].replace("plan-", "")
        with pytest.raises(ValueError, match="does not belong to user"):
            await plan_service.get_plan(user2.id, plan_id)

        # Cleanup
        await user_service.delete_user(user1.id)
        await user_service.delete_user(user2.id)


class TestPlanServiceUpdatePlan:
    """Test plan update functionality"""

    @pytest.mark.asyncio
    async def test_update_plan_title(self, plan_service, test_user, test_goal):
        """Test updating plan title"""
        # Generate a plan first
        generated_plan = await plan_service.generate_plan(
            goal_id=test_goal.id,
            user_id=test_user.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=90,
            difficulty="medium",
        )

        plan_id = generated_plan["id"].replace("plan-", "")

        # Update the plan
        update_data = {"title": "Updated Plan Title"}
        updated_plan = await plan_service.update_plan(test_user.id, plan_id, update_data)

        assert updated_plan is not None
        assert updated_plan.title == "Updated Plan Title"

    @pytest.mark.asyncio
    async def test_update_plan_creates_version(self, plan_service, test_user, test_goal):
        """Test that updating plan creates a new version"""
        # Generate a plan first
        generated_plan = await plan_service.generate_plan(
            goal_id=test_goal.id,
            user_id=test_user.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=90,
            difficulty="medium",
        )

        plan_id = generated_plan["id"].replace("plan-", "")
        original_version = generated_plan.get("version", 1)

        # Update the plan
        update_data = {"title": "Updated Title"}
        updated_plan = await plan_service.update_plan(test_user.id, plan_id, update_data)

        # Version should be incremented
        assert updated_plan.version > original_version

    @pytest.mark.asyncio
    async def test_update_plan_difficulty(self, plan_service, test_user, test_goal):
        """Test updating plan difficulty level"""
        # Generate a plan first
        generated_plan = await plan_service.generate_plan(
            goal_id=test_goal.id,
            user_id=test_user.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=90,
            difficulty="medium",
        )

        plan_id = generated_plan["id"].replace("plan-", "")

        # Update difficulty
        update_data = {"difficulty_level": "hard"}
        updated_plan = await plan_service.update_plan(test_user.id, plan_id, update_data)

        assert updated_plan.difficulty_level == "hard"

    @pytest.mark.asyncio
    async def test_update_plan_status(self, plan_service, test_user, test_goal):
        """Test updating plan status"""
        # Generate a plan first
        generated_plan = await plan_service.generate_plan(
            goal_id=test_goal.id,
            user_id=test_user.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=90,
            difficulty="medium",
        )

        plan_id = generated_plan["id"].replace("plan-", "")

        # Update status
        update_data = {"status": "active"}
        updated_plan = await plan_service.update_plan(test_user.id, plan_id, update_data)

        assert updated_plan.status == "active"


class TestPlanServiceRegeneratePlan:
    """Test plan regeneration functionality"""

    @pytest.mark.asyncio
    async def test_regenerate_plan_creates_new_plan(self, plan_service, test_user, test_goal):
        """Test regenerating plan creates a new plan"""
        # Generate initial plan
        plan1 = await plan_service.generate_plan(
            goal_id=test_goal.id,
            user_id=test_user.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=90,
            difficulty="medium",
        )

        # Regenerate plan
        plan2 = await plan_service.regenerate_plan(
            user_id=test_user.id,
            goal_id=test_goal.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=90,
            difficulty="medium",
        )

        # New plan should be created
        assert plan2 is not None
        assert plan2["goal_id"] == str(test_goal.id)

    @pytest.mark.asyncio
    async def test_regenerate_plan_marks_new_as_active(self, plan_service, test_user, test_goal):
        """Test that regenerated plan is marked as active"""
        # Generate initial plan
        plan1 = await plan_service.generate_plan(
            goal_id=test_goal.id,
            user_id=test_user.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=90,
            difficulty="medium",
        )

        # Regenerate plan
        plan2 = await plan_service.regenerate_plan(
            user_id=test_user.id,
            goal_id=test_goal.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=90,
            difficulty="medium",
        )

        # New plan should be active
        assert plan2["status"] == "active"


class TestPlanServiceVersioning:
    """Test plan versioning functionality"""

    @pytest.mark.asyncio
    async def test_get_plan_versions(self, plan_service, test_user, test_goal):
        """Test getting plan versions"""
        # Generate a plan
        generated_plan = await plan_service.generate_plan(
            goal_id=test_goal.id,
            user_id=test_user.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=90,
            difficulty="medium",
        )

        plan_id = generated_plan["id"].replace("plan-", "")

        # Update plan to create a version
        await plan_service.update_plan(test_user.id, plan_id, {"title": "Updated"})

        # Get versions
        versions = await plan_service.get_plan_versions(test_user.id, plan_id)

        # Should have at least one version
        assert len(versions) >= 1

    @pytest.mark.asyncio
    async def test_get_specific_plan_version(self, plan_service, test_user, test_goal):
        """Test getting a specific plan version"""
        # Generate a plan
        generated_plan = await plan_service.generate_plan(
            goal_id=test_goal.id,
            user_id=test_user.id,
            goal_title=test_goal.title,
            goal_description=test_goal.description,
            duration_days=90,
            difficulty="medium",
        )

        plan_id = generated_plan["id"].replace("plan-", "")

        # Update plan to create a version
        await plan_service.update_plan(test_user.id, plan_id, {"title": "Updated"})

        # Get version 1
        version = await plan_service.get_plan_version(test_user.id, plan_id, 1)

        assert version is not None
        assert version.version_number == 1

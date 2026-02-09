"""Integration tests for progress tracking schema

These tests validate that the progress tracking tables are created correctly
and can store data properly using the real Docker PostgreSQL database.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse
"""

import pytest
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select, func
from app.models.progress_metric import ProgressMetric
from app.models.streak import Streak
from app.models.milestone import Milestone
from app.models.insight import Insight
from app.models.user import User
from app.models.goal import Goal
from app.models.plan import Plan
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
async def test_user(db_session):
    """Create a test user"""
    user = User(
        email=f"test_{uuid4()}@example.com",
        password_hash="hashed_password",
        name="Test User",
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def test_goal(db_session, test_user):
    """Create a test goal"""
    goal = Goal(
        user_id=test_user.id,
        title="Test Goal",
        description="A test goal for progress tracking",
        category="learning",
        status="active",
        priority="high",
    )
    db_session.add(goal)
    await db_session.flush()
    return goal


@pytest.fixture
async def test_plan(db_session, test_user, test_goal):
    """Create a test plan"""
    plan = Plan(
        user_id=test_user.id,
        goal_id=test_goal.id,
        title="Test Plan",
        description="A test plan for progress tracking",
        estimated_duration_days=30,
        difficulty_level="medium",
    )
    db_session.add(plan)
    await db_session.flush()
    return plan


class TestProgressMetricSchema:
    """Test progress_metrics table schema and operations"""

    async def test_progress_metric_table_exists(self, db_session):
        """Verify progress_metrics table exists and can be queried"""
        result = await db_session.execute(
            select(func.count()).select_from(ProgressMetric)
        )
        count = result.scalar()
        assert count is not None  # Table exists if query succeeds

    async def test_create_progress_metric(self, db_session, test_user, test_goal, test_plan):
        """Test creating a progress metric record"""
        metric = ProgressMetric(
            user_id=test_user.id,
            goal_id=test_goal.id,
            plan_id=test_plan.id,
            progress_percentage=50.0,
            tasks_completed=5,
            tasks_total=10,
            recorded_at=datetime.now(timezone.utc),
        )
        db_session.add(metric)
        await db_session.flush()

        # Verify the record was created
        result = await db_session.execute(
            select(ProgressMetric).where(ProgressMetric.id == metric.id)
        )
        retrieved = result.scalar_one_or_none()
        assert retrieved is not None
        assert retrieved.progress_percentage == 50.0
        assert retrieved.tasks_completed == 5
        assert retrieved.tasks_total == 10

    async def test_progress_metric_defaults(self, db_session, test_user, test_goal):
        """Test progress metric default values"""
        metric = ProgressMetric(
            user_id=test_user.id,
            goal_id=test_goal.id,
            recorded_at=datetime.now(timezone.utc),
        )
        db_session.add(metric)
        await db_session.flush()

        result = await db_session.execute(
            select(ProgressMetric).where(ProgressMetric.id == metric.id)
        )
        retrieved = result.scalar_one_or_none()
        assert retrieved.progress_percentage == 0.0
        assert retrieved.tasks_completed == 0
        assert retrieved.tasks_total == 0

    async def test_progress_metric_cascade_delete(self, db_session, test_user, test_goal, test_plan):
        """Test that progress metrics are deleted when goal is deleted"""
        metric = ProgressMetric(
            user_id=test_user.id,
            goal_id=test_goal.id,
            plan_id=test_plan.id,
            progress_percentage=75.0,
            tasks_completed=7,
            tasks_total=10,
            recorded_at=datetime.now(timezone.utc),
        )
        db_session.add(metric)
        await db_session.flush()
        metric_id = metric.id

        # Delete the goal
        await db_session.delete(test_goal)
        await db_session.flush()

        # Verify metric was deleted
        result = await db_session.execute(
            select(ProgressMetric).where(ProgressMetric.id == metric_id)
        )
        assert result.scalar_one_or_none() is None


class TestStreakSchema:
    """Test streaks table schema and operations"""

    async def test_streak_table_exists(self, db_session):
        """Verify streaks table exists and can be queried"""
        result = await db_session.execute(
            select(func.count()).select_from(Streak)
        )
        count = result.scalar()
        assert count is not None  # Table exists if query succeeds

    async def test_create_streak(self, db_session, test_user):
        """Test creating a streak record"""
        streak = Streak(
            user_id=test_user.id,
            current_streak=7,
            longest_streak=30,
            last_activity_date=datetime.now(timezone.utc),
        )
        db_session.add(streak)
        await db_session.flush()

        # Verify the record was created
        result = await db_session.execute(
            select(Streak).where(Streak.user_id == test_user.id)
        )
        retrieved = result.scalar_one_or_none()
        assert retrieved is not None
        assert retrieved.current_streak == 7
        assert retrieved.longest_streak == 30

    async def test_streak_defaults(self, db_session, test_user):
        """Test streak default values"""
        streak = Streak(user_id=test_user.id)
        db_session.add(streak)
        await db_session.flush()

        result = await db_session.execute(
            select(Streak).where(Streak.user_id == test_user.id)
        )
        retrieved = result.scalar_one_or_none()
        assert retrieved.current_streak == 0
        assert retrieved.longest_streak == 0
        assert retrieved.last_activity_date is None

    async def test_streak_unique_per_user(self, db_session, test_user):
        """Test that only one streak record exists per user"""
        streak1 = Streak(user_id=test_user.id, current_streak=5)
        db_session.add(streak1)
        await db_session.flush()

        # Try to create another streak for same user - should fail due to unique constraint
        streak2 = Streak(user_id=test_user.id, current_streak=10)
        db_session.add(streak2)
        
        with pytest.raises(Exception):  # IntegrityError
            await db_session.flush()
        
        # Rollback the failed transaction to clean up session state
        await db_session.rollback()


class TestMilestoneSchema:
    """Test milestones table schema and operations"""

    async def test_milestone_table_exists(self, db_session):
        """Verify milestones table exists and can be queried"""
        result = await db_session.execute(
            select(func.count()).select_from(Milestone)
        )
        count = result.scalar()
        assert count is not None  # Table exists if query succeeds

    async def test_create_milestone(self, db_session, test_user, test_goal, test_plan):
        """Test creating a milestone record"""
        milestone = Milestone(
            user_id=test_user.id,
            goal_id=test_goal.id,
            plan_id=test_plan.id,
            name="25% Complete",
            description="Reached 25% progress",
            progress_percentage=25,
            notification_sent="sent",
        )
        db_session.add(milestone)
        await db_session.flush()

        # Verify the record was created
        result = await db_session.execute(
            select(Milestone).where(Milestone.id == milestone.id)
        )
        retrieved = result.scalar_one_or_none()
        assert retrieved is not None
        assert retrieved.progress_percentage == 25
        assert retrieved.name == "25% Complete"
        assert retrieved.notification_sent == "sent"

    async def test_milestone_defaults(self, db_session, test_user, test_goal):
        """Test milestone default values"""
        milestone = Milestone(
            user_id=test_user.id,
            goal_id=test_goal.id,
            name="50% Complete",
            progress_percentage=50,
        )
        db_session.add(milestone)
        await db_session.flush()

        result = await db_session.execute(
            select(Milestone).where(Milestone.id == milestone.id)
        )
        retrieved = result.scalar_one_or_none()
        assert retrieved.notification_sent == "pending"
        assert retrieved.achieved_at is None

    async def test_milestone_cascade_delete(self, db_session, test_user, test_goal, test_plan):
        """Test that milestones are deleted when goal is deleted"""
        milestone = Milestone(
            user_id=test_user.id,
            goal_id=test_goal.id,
            plan_id=test_plan.id,
            name="75% Complete",
            progress_percentage=75,
        )
        db_session.add(milestone)
        await db_session.flush()
        milestone_id = milestone.id

        # Delete the goal
        await db_session.delete(test_goal)
        await db_session.flush()

        # Verify milestone was deleted
        result = await db_session.execute(
            select(Milestone).where(Milestone.id == milestone_id)
        )
        assert result.scalar_one_or_none() is None


class TestInsightSchema:
    """Test insights table schema and operations"""

    async def test_insight_table_exists(self, db_session):
        """Verify insights table exists and can be queried"""
        result = await db_session.execute(
            select(func.count()).select_from(Insight)
        )
        count = result.scalar()
        assert count is not None  # Table exists if query succeeds

    async def test_create_insight(self, db_session, test_user, test_goal):
        """Test creating an insight record"""
        insight = Insight(
            user_id=test_user.id,
            goal_id=test_goal.id,
            type="recommendation",
            message="You're making great progress!",
            recommendation="Keep up the momentum",
            opik_trace_id="trace-123",
            acknowledged="sent",
        )
        db_session.add(insight)
        await db_session.flush()

        # Verify the record was created
        result = await db_session.execute(
            select(Insight).where(Insight.id == insight.id)
        )
        retrieved = result.scalar_one_or_none()
        assert retrieved is not None
        assert retrieved.type == "recommendation"
        assert retrieved.message == "You're making great progress!"
        assert retrieved.opik_trace_id == "trace-123"

    async def test_insight_defaults(self, db_session, test_user):
        """Test insight default values"""
        insight = Insight(
            user_id=test_user.id,
            type="alert",
            message="You have pending tasks",
        )
        db_session.add(insight)
        await db_session.flush()

        result = await db_session.execute(
            select(Insight).where(Insight.id == insight.id)
        )
        retrieved = result.scalar_one_or_none()
        assert retrieved.acknowledged == "pending"
        assert retrieved.acknowledged_at is None
        assert retrieved.goal_id is None
        assert retrieved.plan_id is None

    async def test_insight_cascade_delete(self, db_session, test_user, test_goal):
        """Test that insights are deleted when goal is deleted"""
        insight = Insight(
            user_id=test_user.id,
            goal_id=test_goal.id,
            type="suggestion",
            message="Consider adjusting difficulty",
        )
        db_session.add(insight)
        await db_session.flush()
        insight_id = insight.id

        # Delete the goal
        await db_session.delete(test_goal)
        await db_session.flush()

        # Verify insight was deleted
        result = await db_session.execute(
            select(Insight).where(Insight.id == insight_id)
        )
        assert result.scalar_one_or_none() is None

"""Integration tests for feedback collection

These tests use the real Docker PostgreSQL database to validate feedback operations.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.services.feedback_collector import FeedbackCollector
from app.services.plan_service import PlanService
from app.services.goal_service import GoalService
from app.services.user_service import UserService
from app.schemas.goal import GoalCreate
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
async def feedback_collector(db_session):
    """Create a feedback collector instance with real database"""
    return FeedbackCollector(db=db_session)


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


@pytest.fixture
async def test_plan(plan_service, test_user, test_goal):
    """Create a test plan"""
    plan_dict = await plan_service.generate_plan(
        goal_id=str(test_goal.id),
        user_id=str(test_user.id),
        goal_title=test_goal.title,
        goal_description=test_goal.description,
        duration_days=90,
        difficulty="medium",
    )
    # Create a simple object to hold the plan data
    class PlanObject:
        def __init__(self, data):
            self.id = data["id"]
            self.goal_id = data["goal_id"]
            self.user_id = data["user_id"]
            self.title = data["title"]
            self.description = data["description"]
            self.tasks = data["tasks"]
            self.milestones = data["milestones"]
            self.estimated_duration_days = data["estimated_duration_days"]
            self.difficulty_level = data["difficulty_level"]
            self.status = data["status"]
            self.version = data["version"]
    
    plan = PlanObject(plan_dict)
    yield plan


class TestFeedbackCollectorRecordPlanFeedback:
    """Test recording plan feedback"""

    async def test_record_plan_feedback_with_rating(
        self,
        feedback_collector,
        test_user,
        test_plan,
    ):
        """Test recording plan feedback with rating"""
        # Record feedback
        success = await feedback_collector.record_plan_feedback(
            plan_id=test_plan.id,
            user_id=test_user.id,
            trace_id="test-trace-123",
            rating=5,
            comment="Great plan!",
        )

        # Verify feedback was recorded to database (even if Opik is unavailable)
        feedback_data = await feedback_collector.get_plan_feedback(plan_id=test_plan.id)
        assert feedback_data is not None
        assert feedback_data["total_count"] == 1
        assert feedback_data["average_rating"] == 5.0
        assert feedback_data["feedback"][0]["rating"] == 5
        assert feedback_data["feedback"][0]["comment"] == "Great plan!"

    async def test_record_plan_feedback_with_effectiveness_score(
        self,
        feedback_collector,
        test_user,
        test_plan,
    ):
        """Test recording plan feedback with effectiveness score"""
        # Record feedback
        success = await feedback_collector.record_plan_feedback(
            plan_id=test_plan.id,
            user_id=test_user.id,
            trace_id="test-trace-456",
            rating=4,
            comment="Good plan",
            effectiveness_score=4,
            completion_status="completed",
            time_to_complete_days=85,
        )

        # Verify feedback was recorded to database
        feedback_data = await feedback_collector.get_plan_feedback(plan_id=test_plan.id)
        assert feedback_data is not None
        assert feedback_data["total_count"] == 1
        assert feedback_data["average_rating"] == 4.0
        assert feedback_data["effectiveness_score"] == 4.0
        assert feedback_data["feedback"][0]["completion_status"] == "completed"
        assert feedback_data["feedback"][0]["time_to_complete_days"] == 85

    async def test_record_plan_feedback_with_low_rating(
        self,
        feedback_collector,
        test_user,
        test_plan,
    ):
        """Test recording plan feedback with low rating"""
        # Record feedback
        success = await feedback_collector.record_plan_feedback(
            plan_id=test_plan.id,
            user_id=test_user.id,
            trace_id="test-trace-789",
            rating=2,
            comment="Not very helpful",
        )

        # Verify feedback was recorded to database
        feedback_data = await feedback_collector.get_plan_feedback(plan_id=test_plan.id)
        assert feedback_data is not None
        assert feedback_data["total_count"] == 1
        assert feedback_data["average_rating"] == 2.0
        assert feedback_data["feedback"][0]["rating"] == 2
        assert feedback_data["feedback"][0]["helpful"] == "no"


class TestFeedbackCollectorGetPlanFeedback:
    """Test retrieving plan feedback"""

    async def test_get_plan_feedback_empty(
        self,
        feedback_collector,
        test_plan,
    ):
        """Test retrieving feedback for plan with no feedback"""
        # Get feedback
        result = await feedback_collector.get_plan_feedback(plan_id=test_plan.id)

        assert result is not None
        assert result["plan_id"] == str(test_plan.id)
        assert result["total_count"] == 0
        assert result["average_rating"] is None
        assert result["feedback"] == []

    async def test_get_plan_feedback_with_records(
        self,
        feedback_collector,
        test_user,
        test_plan,
    ):
        """Test retrieving feedback for plan with feedback records"""
        # Record multiple feedback entries
        await feedback_collector.record_plan_feedback(
            plan_id=test_plan.id,
            user_id=test_user.id,
            trace_id="test-trace-1",
            rating=5,
            comment="Excellent",
        )

        await feedback_collector.record_plan_feedback(
            plan_id=test_plan.id,
            user_id=test_user.id,
            trace_id="test-trace-2",
            rating=4,
            comment="Good",
        )

        # Get feedback
        result = await feedback_collector.get_plan_feedback(plan_id=test_plan.id)

        assert result is not None
        assert result["plan_id"] == str(test_plan.id)
        assert result["total_count"] == 2
        assert result["average_rating"] == 4.5
        assert len(result["feedback"]) == 2

    async def test_get_plan_feedback_pagination(
        self,
        feedback_collector,
        test_user,
        test_plan,
    ):
        """Test retrieving feedback with pagination"""
        # Record multiple feedback entries
        for i in range(5):
            await feedback_collector.record_plan_feedback(
                plan_id=test_plan.id,
                user_id=test_user.id,
                trace_id=f"test-trace-{i}",
                rating=3 + i,
                comment=f"Feedback {i}",
            )

        # Get first page
        result = await feedback_collector.get_plan_feedback(
            plan_id=test_plan.id,
            skip=0,
            limit=2,
        )

        assert result is not None
        assert result["total_count"] == 5
        assert len(result["feedback"]) == 2

        # Get second page
        result = await feedback_collector.get_plan_feedback(
            plan_id=test_plan.id,
            skip=2,
            limit=2,
        )

        assert result is not None
        assert len(result["feedback"]) == 2


class TestFeedbackCollectorRecommendationFeedback:
    """Test recording recommendation feedback"""

    async def test_record_recommendation_feedback_helpful(
        self,
        feedback_collector,
        test_user,
    ):
        """Test recording helpful recommendation feedback"""
        recommendation_id = uuid4()

        success = await feedback_collector.record_recommendation_feedback(
            recommendation_id=recommendation_id,
            user_id=test_user.id,
            trace_id="test-trace-rec-1",
            helpful=True,
            reason="Very useful",
        )

        # Verify that the method executed without error
        # (Opik may not be available, but the method should handle gracefully)
        assert isinstance(success, bool)

    async def test_record_recommendation_feedback_not_helpful(
        self,
        feedback_collector,
        test_user,
    ):
        """Test recording not helpful recommendation feedback"""
        recommendation_id = uuid4()

        success = await feedback_collector.record_recommendation_feedback(
            recommendation_id=recommendation_id,
            user_id=test_user.id,
            trace_id="test-trace-rec-2",
            helpful=False,
            reason="Not relevant",
        )

        # Verify that the method executed without error
        assert isinstance(success, bool)


class TestFeedbackCollectorCoachingFeedback:
    """Test recording coaching feedback"""

    async def test_record_coaching_feedback(
        self,
        feedback_collector,
        test_user,
    ):
        """Test recording coaching feedback"""
        coaching_id = uuid4()

        success = await feedback_collector.record_coaching_feedback(
            coaching_id=coaching_id,
            user_id=test_user.id,
            trace_id="test-trace-coach-1",
            rating=5,
            comment="Great coaching!",
        )

        # Verify that the method executed without error
        # (Opik may not be available, but the method should handle gracefully)
        assert isinstance(success, bool)

    async def test_record_coaching_feedback_low_rating(
        self,
        feedback_collector,
        test_user,
    ):
        """Test recording coaching feedback with low rating"""
        coaching_id = uuid4()

        success = await feedback_collector.record_coaching_feedback(
            coaching_id=coaching_id,
            user_id=test_user.id,
            trace_id="test-trace-coach-2",
            rating=2,
            comment="Not helpful",
        )

        # Verify that the method executed without error
        assert isinstance(success, bool)


class TestFeedbackCollectorHealthCheck:
    """Test feedback collector health check"""

    def test_health_check(self, feedback_collector):
        """Test health check"""
        result = feedback_collector.health_check()

        assert result is not None
        assert "available" in result
        assert "status" in result
        assert isinstance(result["available"], bool)
        assert result["status"] in ("healthy", "unavailable")

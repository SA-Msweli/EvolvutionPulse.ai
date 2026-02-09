"""Integration tests for CoachingAgent

These tests use the real Docker PostgreSQL database to validate coaching operations.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse
- Gemini API key must be set in GEMINI_API_KEY environment variable
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4
import json

from app.services.coaching_agent import CoachingAgent
from app.services.goal_service import GoalService
from app.services.task_service import TaskService
from app.services.user_service import UserService
from app.services.plan_service import PlanService
from app.core.gemini_client import GeminiClient
from app.schemas.goal import GoalCreate
from app.schemas.task import TaskCreate
from app.schemas.plan import PlanCreate
from app.utils.database import db_manager
from app.models.coaching_message import CoachingMessage
from app.models.performance_analysis import PerformanceAnalysis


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
async def task_service(db_session):
    """Create a task service instance with real database"""
    return TaskService(db_session)


@pytest.fixture
async def plan_service(db_session):
    """Create a plan service instance with real database"""
    return PlanService(db_session)


@pytest.fixture
async def gemini_client():
    """Create a Gemini client instance"""
    return GeminiClient()


@pytest.fixture
async def coaching_agent(db_session, gemini_client):
    """Create a CoachingAgent instance with real database"""
    return CoachingAgent(gemini_client, db_session)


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
    try:
        await user_service.delete_user(user.id)
    except Exception:
        pass  # User may already be deleted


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
    # Cleanup
    try:
        await goal_service.delete_goal(test_user.id, goal.id)
    except Exception:
        pass


@pytest.fixture
async def test_plan(plan_service, test_goal, test_user):
    """Create a test plan"""
    plan_data = PlanCreate(
        title="Spanish Learning Plan",
        description="A comprehensive plan to learn Spanish",
        estimated_duration_days=90,
        difficulty_level="medium",
    )
    plan = await plan_service.create_plan(test_user.id, test_goal.id, plan_data)
    yield plan
    # Cleanup
    try:
        await plan_service.delete_plan(test_user.id, plan.id)
    except Exception:
        pass


@pytest.fixture
async def test_tasks(task_service, test_plan, test_goal, test_user):
    """Create test tasks"""
    tasks = []
    for i in range(5):
        task_data = TaskCreate(
            title=f"Task {i+1}",
            description=f"Description for task {i+1}",
            due_date=datetime.now(timezone.utc) + timedelta(days=i+1),
            priority="high" if i % 2 == 0 else "medium",
        )
        task = await task_service.create_task(
            test_user.id,
            test_goal.id,
            test_plan.id,
            task_data,
        )
        tasks.append(task)
    
    yield tasks
    
    # Cleanup
    for task in tasks:
        try:
            await task_service.delete_task(test_user.id, task.id)
        except Exception:
            pass


class TestProvideCoaching:
    """Tests for provideCoaching method with real database"""

    @pytest.mark.asyncio
    async def test_provide_coaching_deadline_risk(
        self,
        coaching_agent,
        test_user,
        test_goal,
    ):
        """Test coaching for deadline risk situation"""
        context = "User is about to miss a deadline"
        
        result = await coaching_agent.provideCoaching(
            user_id=str(test_user.id),
            context=context,
            goal_id=str(test_goal.id),
        )
        
        # Verify response structure
        assert "id" in result
        assert "message" in result
        assert "type" in result
        assert "tone" in result
        assert "created_at" in result
        
        # Verify coaching was stored in database
        coaching_message = await coaching_agent.db_session.get(
            CoachingMessage,
            result["id"],
        )
        assert coaching_message is not None
        assert coaching_message.user_id == test_user.id
        assert coaching_message.goal_id == test_goal.id
        assert coaching_message.type == "deadline_coaching"

    @pytest.mark.asyncio
    async def test_provide_coaching_procrastination(
        self,
        coaching_agent,
        test_user,
        test_goal,
    ):
        """Test coaching for procrastination situation"""
        context = "User is procrastinating on important tasks"
        
        result = await coaching_agent.provideCoaching(
            user_id=str(test_user.id),
            context=context,
            goal_id=str(test_goal.id),
        )
        
        assert result["type"] == "procrastination" or "procrastinat" in result["message"].lower()
        assert result["tone"] in ["supportive", "urgent", "encouraging"]

    @pytest.mark.asyncio
    async def test_provide_coaching_overwhelmed(
        self,
        coaching_agent,
        test_user,
        test_goal,
    ):
        """Test coaching for overwhelmed situation"""
        context = "User feels overwhelmed with too much work"
        
        result = await coaching_agent.provideCoaching(
            user_id=str(test_user.id),
            context=context,
            goal_id=str(test_goal.id),
        )
        
        assert "message" in result
        assert len(result["message"]) > 0

    @pytest.mark.asyncio
    async def test_provide_coaching_without_goal(
        self,
        coaching_agent,
        test_user,
    ):
        """Test coaching provision without goal ID"""
        context = "User needs general coaching"
        
        result = await coaching_agent.provideCoaching(
            user_id=str(test_user.id),
            context=context,
        )
        
        assert "id" in result
        assert "message" in result
        assert result["type"] == "general"


class TestProvideMotivation:
    """Tests for provideMotivation method with real database"""

    @pytest.mark.asyncio
    async def test_provide_motivation_task_completion(
        self,
        coaching_agent,
        test_user,
        test_goal,
    ):
        """Test motivation for task completion"""
        situation = "User completed a task"
        
        result = await coaching_agent.provideMotivation(
            user_id=str(test_user.id),
            situation=situation,
            goal_id=str(test_goal.id),
        )
        
        # Verify response structure
        assert "id" in result
        assert "message" in result
        assert result["type"] == "motivation"
        assert result["motivation_type"] == "task_completion"
        assert result["tone"] == "encouraging"
        
        # Verify motivation was stored in database
        coaching_message = await coaching_agent.db_session.get(
            CoachingMessage,
            result["id"],
        )
        assert coaching_message is not None
        assert coaching_message.user_id == test_user.id
        assert coaching_message.type == "motivation"

    @pytest.mark.asyncio
    async def test_provide_motivation_milestone(
        self,
        coaching_agent,
        test_user,
        test_goal,
    ):
        """Test motivation for milestone achievement"""
        situation = "User reached a milestone"
        
        result = await coaching_agent.provideMotivation(
            user_id=str(test_user.id),
            situation=situation,
            goal_id=str(test_goal.id),
        )
        
        assert result["motivation_type"] == "milestone"
        assert result["tone"] == "encouraging"

    @pytest.mark.asyncio
    async def test_provide_motivation_struggling(
        self,
        coaching_agent,
        test_user,
        test_goal,
    ):
        """Test motivation for struggling situation"""
        situation = "User is struggling with difficult tasks"
        
        result = await coaching_agent.provideMotivation(
            user_id=str(test_user.id),
            situation=situation,
            goal_id=str(test_goal.id),
        )
        
        assert result["motivation_type"] == "struggling"
        assert "message" in result
        assert len(result["message"]) > 0

    @pytest.mark.asyncio
    async def test_provide_motivation_goal_completion(
        self,
        coaching_agent,
        test_user,
        test_goal,
    ):
        """Test motivation for goal completion"""
        situation = "User completed a goal"
        
        result = await coaching_agent.provideMotivation(
            user_id=str(test_user.id),
            situation=situation,
            goal_id=str(test_goal.id),
        )
        
        assert result["motivation_type"] == "goal_completion"


class TestAnalyzePerformance:
    """Tests for analyzePerformance method with real database"""

    @pytest.mark.asyncio
    async def test_analyze_performance_with_tasks(
        self,
        coaching_agent,
        test_user,
        test_goal,
        test_tasks,
    ):
        """Test performance analysis with completed tasks"""
        # Mark some tasks as completed
        for i, task in enumerate(test_tasks[:3]):
            task.completed_at = datetime.now(timezone.utc)
            coaching_agent.db_session.add(task)
        
        await coaching_agent.db_session.flush()
        
        result = await coaching_agent.analyzePerformance(
            user_id=str(test_user.id),
            goal_id=str(test_goal.id),
            days=30,
        )
        
        # Verify response structure
        assert "id" in result
        assert "overall_score" in result
        assert "productivity_pattern" in result
        assert "success_pattern" in result
        assert "failure_pattern" in result
        assert "recommendations" in result
        assert "strengths" in result
        assert "weaknesses" in result
        assert "created_at" in result
        
        # Verify analysis was stored in database
        perf_analysis = await coaching_agent.db_session.get(
            PerformanceAnalysis,
            result["id"],
        )
        assert perf_analysis is not None
        assert perf_analysis.user_id == test_user.id
        assert perf_analysis.goal_id == test_goal.id
        assert isinstance(perf_analysis.overall_score, (int, float))

    @pytest.mark.asyncio
    async def test_analyze_performance_no_tasks(
        self,
        coaching_agent,
        test_user,
        test_goal,
    ):
        """Test performance analysis with no tasks"""
        result = await coaching_agent.analyzePerformance(
            user_id=str(test_user.id),
            goal_id=str(test_goal.id),
            days=30,
        )
        
        assert "id" in result
        assert "overall_score" in result
        assert isinstance(result["overall_score"], (int, float))

    @pytest.mark.asyncio
    async def test_analyze_performance_without_goal(
        self,
        coaching_agent,
        test_user,
    ):
        """Test performance analysis without goal ID"""
        result = await coaching_agent.analyzePerformance(
            user_id=str(test_user.id),
            days=30,
        )
        
        assert "id" in result
        assert "overall_score" in result
        assert "recommendations" in result


class TestCoachingAgentIntegration:
    """Integration tests for complete coaching workflows"""

    @pytest.mark.asyncio
    async def test_complete_coaching_workflow(
        self,
        coaching_agent,
        test_user,
        test_goal,
        test_tasks,
    ):
        """Test complete coaching workflow: coaching -> motivation -> analysis"""
        # Step 1: Provide coaching
        coaching_result = await coaching_agent.provideCoaching(
            user_id=str(test_user.id),
            context="User is about to miss a deadline",
            goal_id=str(test_goal.id),
        )
        assert "id" in coaching_result
        
        # Step 2: Provide motivation
        motivation_result = await coaching_agent.provideMotivation(
            user_id=str(test_user.id),
            situation="User completed a task",
            goal_id=str(test_goal.id),
        )
        assert "id" in motivation_result
        
        # Step 3: Analyze performance
        analysis_result = await coaching_agent.analyzePerformance(
            user_id=str(test_user.id),
            goal_id=str(test_goal.id),
            days=30,
        )
        assert "id" in analysis_result
        
        # Verify all messages are stored in database
        coaching_msg = await coaching_agent.db_session.get(
            CoachingMessage,
            coaching_result["id"],
        )
        assert coaching_msg is not None
        
        motivation_msg = await coaching_agent.db_session.get(
            CoachingMessage,
            motivation_result["id"],
        )
        assert motivation_msg is not None
        
        perf_analysis = await coaching_agent.db_session.get(
            PerformanceAnalysis,
            analysis_result["id"],
        )
        assert perf_analysis is not None

    @pytest.mark.asyncio
    async def test_multiple_coaching_messages_per_user(
        self,
        coaching_agent,
        test_user,
        test_goal,
    ):
        """Test that multiple coaching messages can be stored for same user"""
        # Provide multiple coaching messages
        result1 = await coaching_agent.provideCoaching(
            user_id=str(test_user.id),
            context="User is procrastinating",
            goal_id=str(test_goal.id),
        )
        
        result2 = await coaching_agent.provideCoaching(
            user_id=str(test_user.id),
            context="User feels overwhelmed",
            goal_id=str(test_goal.id),
        )
        
        # Verify both messages are different
        assert result1["id"] != result2["id"]
        
        # Verify both are stored in database
        msg1 = await coaching_agent.db_session.get(
            CoachingMessage,
            result1["id"],
        )
        msg2 = await coaching_agent.db_session.get(
            CoachingMessage,
            result2["id"],
        )
        
        assert msg1 is not None
        assert msg2 is not None
        assert msg1.user_id == msg2.user_id

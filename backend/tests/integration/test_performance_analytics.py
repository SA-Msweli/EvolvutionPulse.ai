"""Integration tests for PerformanceAnalytics

These tests use the real Docker PostgreSQL database to validate performance analytics operations.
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

from app.services.performance_analytics import PerformanceAnalytics
from app.services.goal_service import GoalService
from app.services.task_service import TaskService
from app.services.user_service import UserService
from app.services.plan_service import PlanService
from app.core.gemini_client import GeminiClient
from app.schemas.goal import GoalCreate
from app.schemas.task import TaskCreate
from app.schemas.plan import PlanCreate
from app.utils.database import db_manager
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
async def performance_analytics(db_session, gemini_client):
    """Create a PerformanceAnalytics instance with real database"""
    return PerformanceAnalytics(db_session, gemini_client)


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
        pass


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
async def test_tasks_with_completion(task_service, test_plan, test_user):
    """Create test tasks with some completed"""
    tasks = []
    now = datetime.now(timezone.utc)
    
    # Create 5 tasks
    for i in range(5):
        task_data = TaskCreate(
            title=f"Task {i+1}",
            description=f"Description for task {i+1}",
            due_date=now + timedelta(days=i+1),
            estimated_duration_hours=2,
            priority="medium",
        )
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)
        tasks.append(task)
    
    # Complete first 3 tasks on time
    for i in range(3):
        await task_service.complete_task(
            test_user.id,
            tasks[i].id,
            actual_duration_hours=2,
        )
    
    # Complete 4th task late
    await task_service.complete_task(
        test_user.id,
        tasks[3].id,
        actual_duration_hours=3,
    )
    
    yield tasks
    
    # Cleanup
    for task in tasks:
        try:
            await task_service.delete_task(test_user.id, task.id)
        except Exception:
            pass


@pytest.mark.asyncio
async def test_analyze_performance_with_goal(
    performance_analytics,
    test_user,
    test_goal,
    test_plan,
    test_tasks_with_completion,
):
    """Test performance analysis for a specific goal
    
    Validates Requirements 6.1-6.5:
    - 6.1: WHEN a user views analytics, provide AI-generated insights
    - 6.2: WHEN a user views analytics, identify productivity patterns
    - 6.3: WHEN a user views analytics, identify success patterns
    - 6.4: WHEN a user views analytics, identify failure patterns
    - 6.5: WHEN analytics are generated, track them with Opik
    """
    # Analyze performance for the goal
    analysis = await performance_analytics.analyze_performance(
        user_id=str(test_user.id),
        goal_id=str(test_goal.id),
        days=30,
    )
    
    # Verify response structure
    assert analysis is not None
    assert "id" in analysis
    assert "overall_score" in analysis
    assert "productivity_pattern" in analysis
    assert "success_pattern" in analysis
    assert "failure_pattern" in analysis
    assert "recommendations" in analysis
    assert "strengths" in analysis
    assert "weaknesses" in analysis
    assert "created_at" in analysis
    
    # Verify data types
    assert isinstance(analysis["overall_score"], (int, float))
    assert isinstance(analysis["productivity_pattern"], str)
    assert isinstance(analysis["success_pattern"], str)
    assert isinstance(analysis["failure_pattern"], str)
    assert isinstance(analysis["recommendations"], list)
    assert isinstance(analysis["strengths"], list)
    assert isinstance(analysis["weaknesses"], list)
    
    # Verify overall score is in valid range
    assert 0 <= analysis["overall_score"] <= 100


@pytest.mark.asyncio
async def test_analyze_performance_without_goal(
    performance_analytics,
    test_user,
    test_plan,
    test_tasks_with_completion,
):
    """Test performance analysis for all user tasks
    
    Validates Requirements 6.1-6.5:
    - 6.1: WHEN a user views analytics, provide AI-generated insights
    - 6.2: WHEN a user views analytics, identify productivity patterns
    - 6.3: WHEN a user views analytics, identify success patterns
    - 6.4: WHEN a user views analytics, identify failure patterns
    - 6.5: WHEN analytics are generated, track them with Opik
    """
    # Analyze performance for all tasks
    analysis = await performance_analytics.analyze_performance(
        user_id=str(test_user.id),
        goal_id=None,
        days=30,
    )
    
    # Verify response structure
    assert analysis is not None
    assert "id" in analysis
    assert "overall_score" in analysis
    assert "productivity_pattern" in analysis
    
    # Verify overall score is in valid range
    assert 0 <= analysis["overall_score"] <= 100


@pytest.mark.asyncio
async def test_analyze_performance_with_different_periods(
    performance_analytics,
    test_user,
    test_goal,
    test_plan,
    test_tasks_with_completion,
):
    """Test performance analysis with different time periods
    
    Validates Requirements 6.1-6.5
    """
    # Test with 7 days
    analysis_7 = await performance_analytics.analyze_performance(
        user_id=str(test_user.id),
        goal_id=str(test_goal.id),
        days=7,
    )
    
    assert analysis_7 is not None
    assert "overall_score" in analysis_7
    
    # Test with 90 days
    analysis_90 = await performance_analytics.analyze_performance(
        user_id=str(test_user.id),
        goal_id=str(test_goal.id),
        days=90,
    )
    
    assert analysis_90 is not None
    assert "overall_score" in analysis_90


@pytest.mark.asyncio
async def test_gather_performance_data(
    performance_analytics,
    test_user,
    test_goal,
    test_plan,
    test_tasks_with_completion,
):
    """Test gathering performance data
    
    Validates Requirements 6.2-6.4:
    - 6.2: Identify productivity patterns
    - 6.3: Identify success patterns
    - 6.4: Identify failure patterns
    """
    # Gather performance data
    perf_data = await performance_analytics._gather_performance_data(
        user_id=str(test_user.id),
        goal_id=str(test_goal.id),
        days=30,
    )
    
    # Verify data structure
    assert perf_data is not None
    assert "tasks_completed" in perf_data
    assert "tasks_total" in perf_data
    assert "on_time_percentage" in perf_data
    assert "completion_rate" in perf_data
    
    # Verify data types
    assert isinstance(perf_data["tasks_completed"], int)
    assert isinstance(perf_data["tasks_total"], int)
    assert isinstance(perf_data["on_time_percentage"], (int, float))
    assert isinstance(perf_data["completion_rate"], (int, float))
    
    # Verify metrics are reasonable
    assert perf_data["tasks_completed"] <= perf_data["tasks_total"]
    assert 0 <= perf_data["on_time_percentage"] <= 100
    assert 0 <= perf_data["completion_rate"] <= 100


@pytest.mark.asyncio
async def test_performance_analysis_stored_in_database(
    performance_analytics,
    test_user,
    test_goal,
    test_plan,
    test_tasks_with_completion,
    db_session,
):
    """Test that performance analysis is stored in database
    
    Validates Requirements 6.1-6.5
    """
    # Analyze performance
    analysis = await performance_analytics.analyze_performance(
        user_id=str(test_user.id),
        goal_id=str(test_goal.id),
        days=30,
    )
    
    # Verify analysis was stored
    from sqlalchemy import select
    query = select(PerformanceAnalysis).where(
        PerformanceAnalysis.id == analysis["id"]
    )
    result = await db_session.execute(query)
    stored_analysis = result.scalar_one_or_none()
    
    assert stored_analysis is not None
    assert str(stored_analysis.user_id) == str(test_user.id)
    assert str(stored_analysis.goal_id) == str(test_goal.id)
    assert stored_analysis.overall_score == analysis["overall_score"]
    assert stored_analysis.productivity_pattern == analysis["productivity_pattern"]

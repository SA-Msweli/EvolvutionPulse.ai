"""Integration tests for task service

These tests use the real Docker PostgreSQL database to validate task operations.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.services.task_service import TaskService
from app.services.user_service import UserService
from app.services.goal_service import GoalService
from app.services.plan_service import PlanService
from app.schemas.task import TaskCreate, TaskUpdate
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
async def plan_service(db_session):
    """Create a plan service instance with real database"""
    from app.core.gemini_client import GeminiClient
    gemini_client = GeminiClient()
    return PlanService(gemini_client, db_session)


@pytest.fixture
async def task_service(db_session):
    """Create a task service instance with real database"""
    return TaskService(db_session)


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
        title="Test Goal",
        description="Test goal for task testing",
        category="education",
        priority="high",
        deadline=datetime.now(timezone.utc) + timedelta(days=90),
    )
    goal = await goal_service.create_goal(test_user.id, goal_data)
    yield goal


@pytest.fixture
async def test_plan(plan_service, test_user, test_goal, db_session):
    """Create a test plan"""
    from app.repositories.plan_repository import PlanRepository
    from uuid import uuid4
    
    # Mock plan generation by directly creating a plan in the database
    # This avoids calling the real Gemini API which has quota limits
    repo = PlanRepository(db_session)
    plan = await repo.create_plan(
        user_id=test_user.id,
        goal_id=test_goal.id,
        title=f"Plan for {test_goal.title}",
        description="Test plan for task testing",
        tasks=[
            {
                "id": str(uuid4()),
                "title": "Task 1",
                "description": "First task",
                "duration_days": 10,
                "priority": "high"
            },
            {
                "id": str(uuid4()),
                "title": "Task 2",
                "description": "Second task",
                "duration_days": 20,
                "priority": "medium"
            }
        ],
        milestones=[
            {
                "id": str(uuid4()),
                "title": "Milestone 1",
                "target_date": "2026-03-01",
                "description": "First milestone"
            }
        ],
        estimated_duration_days=90,
        difficulty_level="medium",
        status="active"
    )
    await db_session.flush()
    yield plan


class TestTaskServiceCreateTask:
    """Test task creation functionality (Requirement 1.1-1.5)"""

    @pytest.mark.asyncio
    async def test_create_task_with_valid_data(self, task_service, test_user, test_plan):
        """Test creating task with valid data"""
        task_data = TaskCreate(
            title="Learn Spanish Basics",
            description="Learn basic Spanish vocabulary and grammar",
            priority="high",
            due_date=datetime.now(timezone.utc) + timedelta(days=30),
            estimated_duration_hours=10,
        )

        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        assert task.id is not None
        assert task.plan_id == test_plan.id
        assert task.user_id == test_user.id
        assert task.title == "Learn Spanish Basics"
        assert task.description == "Learn basic Spanish vocabulary and grammar"
        assert task.priority == "high"
        assert task.status == "pending"
        assert task.estimated_duration_hours == 10
        assert task.deleted_at is None

    @pytest.mark.asyncio
    async def test_create_task_with_minimal_data(self, task_service, test_user, test_plan):
        """Test creating task with minimal data"""
        task_data = TaskCreate(title="Simple Task")

        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        assert task.id is not None
        assert task.title == "Simple Task"
        assert task.status == "pending"
        assert task.priority == "medium"

    @pytest.mark.asyncio
    async def test_create_task_with_invalid_title(self, task_service, test_user, test_plan):
        """Test creating task with invalid title"""
        from pydantic_core import ValidationError
        
        with pytest.raises(ValidationError):
            task_data = TaskCreate(title="")
            await task_service.create_task(test_user.id, test_plan.id, task_data)

    @pytest.mark.asyncio
    async def test_create_task_with_invalid_priority(self, task_service, test_user, test_plan):
        """Test creating task with invalid priority"""
        from pydantic_core import ValidationError
        
        with pytest.raises(ValidationError):
            task_data = TaskCreate(title="Task", priority="invalid")
            await task_service.create_task(test_user.id, test_plan.id, task_data)

    @pytest.mark.asyncio
    async def test_create_task_with_past_due_date(self, task_service, test_user, test_plan):
        """Test creating task with past due date"""
        from pydantic_core import ValidationError
        
        with pytest.raises(ValidationError):
            task_data = TaskCreate(
                title="Task",
                due_date=datetime.now(timezone.utc) - timedelta(days=1),
            )
            await task_service.create_task(test_user.id, test_plan.id, task_data)


class TestTaskServiceGetTask:
    """Test task retrieval functionality (Requirement 5.1)"""

    @pytest.mark.asyncio
    async def test_get_task_by_id(self, task_service, test_user, test_plan):
        """Test getting task by ID"""
        task_data = TaskCreate(title="Test Task")
        created_task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        retrieved_task = await task_service.get_task(test_user.id, created_task.id)

        assert retrieved_task is not None
        assert retrieved_task.id == created_task.id
        assert retrieved_task.title == "Test Task"

    @pytest.mark.asyncio
    async def test_get_nonexistent_task(self, task_service, test_user):
        """Test getting nonexistent task"""
        task = await task_service.get_task(test_user.id, uuid4())

        assert task is None

    @pytest.mark.asyncio
    async def test_get_task_from_different_user(self, task_service, test_user, test_plan, user_service):
        """Test getting task from different user"""
        task_data = TaskCreate(title="Test Task")
        created_task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        # Create another user
        other_user = await user_service.create_user(
            email=f"test-{uuid4()}@example.com",
            password="TestPassword123!",
            name="Other User",
        )

        with pytest.raises(ValueError, match="Task does not belong to this user"):
            await task_service.get_task(other_user.id, created_task.id)

        # Cleanup
        await user_service.delete_user(other_user.id)


class TestTaskServiceUpdateTask:
    """Test task update functionality (Requirement 3.1-3.5)"""

    @pytest.mark.asyncio
    async def test_update_task_title(self, task_service, test_user, test_plan):
        """Test updating task title"""
        task_data = TaskCreate(title="Original Title")
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        update_data = TaskUpdate(title="Updated Title")
        updated_task = await task_service.update_task(test_user.id, task.id, update_data)

        assert updated_task.title == "Updated Title"

    @pytest.mark.asyncio
    async def test_update_task_status(self, task_service, test_user, test_plan):
        """Test updating task status"""
        task_data = TaskCreate(title="Task")
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        update_data = TaskUpdate(status="in_progress")
        updated_task = await task_service.update_task(test_user.id, task.id, update_data)

        assert updated_task.status == "in_progress"

    @pytest.mark.asyncio
    async def test_update_task_with_invalid_status(self, task_service, test_user, test_plan):
        """Test updating task with invalid status"""
        from pydantic_core import ValidationError
        
        task_data = TaskCreate(title="Task")
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        with pytest.raises(ValidationError):
            update_data = TaskUpdate(status="invalid")
            await task_service.update_task(test_user.id, task.id, update_data)

    @pytest.mark.asyncio
    async def test_update_nonexistent_task(self, task_service, test_user):
        """Test updating nonexistent task"""
        update_data = TaskUpdate(title="Updated")

        result = await task_service.update_task(test_user.id, uuid4(), update_data)

        assert result is None


class TestTaskServiceCompleteTask:
    """Test task completion functionality (Requirement 2.1-2.5)"""

    @pytest.mark.asyncio
    async def test_complete_task(self, task_service, test_user, test_plan):
        """Test completing a task"""
        task_data = TaskCreate(title="Task to Complete")
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        completed_task = await task_service.complete_task(test_user.id, task.id)

        assert completed_task.status == "completed"
        assert completed_task.completed_at is not None

    @pytest.mark.asyncio
    async def test_complete_task_with_dependencies(self, task_service, test_user, test_plan):
        """Test completing task with incomplete dependencies"""
        # Create first task
        task1_data = TaskCreate(title="Task 1")
        task1 = await task_service.create_task(test_user.id, test_plan.id, task1_data)

        # Create second task that depends on first
        task2_data = TaskCreate(title="Task 2", dependencies=[task1.id])
        task2 = await task_service.create_task(test_user.id, test_plan.id, task2_data)

        # Try to complete task2 before task1
        with pytest.raises(ValueError, match="Cannot complete task: dependency"):
            await task_service.complete_task(test_user.id, task2.id)

        # Complete task1
        await task_service.complete_task(test_user.id, task1.id)

        # Now complete task2 should work
        completed_task2 = await task_service.complete_task(test_user.id, task2.id)
        assert completed_task2.status == "completed"

    @pytest.mark.asyncio
    async def test_complete_nonexistent_task(self, task_service, test_user):
        """Test completing nonexistent task"""
        result = await task_service.complete_task(test_user.id, uuid4())

        assert result is None


class TestTaskServiceDeleteTask:
    """Test task deletion functionality (Requirement 4.1-4.5)"""

    @pytest.mark.asyncio
    async def test_delete_task(self, task_service, test_user, test_plan):
        """Test deleting a task"""
        task_data = TaskCreate(title="Task to Delete")
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        result = await task_service.delete_task(test_user.id, task.id)

        assert result is True

        # Verify task is soft deleted
        retrieved_task = await task_service.get_task(test_user.id, task.id)
        assert retrieved_task is None

    @pytest.mark.asyncio
    async def test_delete_nonexistent_task(self, task_service, test_user):
        """Test deleting nonexistent task"""
        result = await task_service.delete_task(test_user.id, uuid4())

        assert result is False


class TestTaskServiceGetUserTasks:
    """Test task retrieval with filtering (Requirement 5.1-5.5)"""

    @pytest.mark.asyncio
    async def test_get_user_tasks(self, task_service, test_user, test_plan):
        """Test getting user's tasks"""
        # Create multiple tasks
        for i in range(3):
            task_data = TaskCreate(title=f"Task {i}")
            await task_service.create_task(test_user.id, test_plan.id, task_data)

        tasks = await task_service.get_user_tasks(test_user.id)

        assert len(tasks) >= 3

    @pytest.mark.asyncio
    async def test_get_user_tasks_filtered_by_status(self, task_service, test_user, test_plan):
        """Test getting user's tasks filtered by status"""
        # Create tasks with different statuses
        task1_data = TaskCreate(title="Pending Task")
        task1 = await task_service.create_task(test_user.id, test_plan.id, task1_data)

        task2_data = TaskCreate(title="Completed Task")
        task2 = await task_service.create_task(test_user.id, test_plan.id, task2_data)
        await task_service.complete_task(test_user.id, task2.id)

        # Get only pending tasks
        pending_tasks = await task_service.get_user_tasks(test_user.id, status="pending")

        assert any(t.id == task1.id for t in pending_tasks)
        assert not any(t.id == task2.id for t in pending_tasks)

    @pytest.mark.asyncio
    async def test_get_user_tasks_filtered_by_priority(self, task_service, test_user, test_plan):
        """Test getting user's tasks filtered by priority"""
        # Create tasks with different priorities
        task1_data = TaskCreate(title="High Priority", priority="high")
        task1 = await task_service.create_task(test_user.id, test_plan.id, task1_data)

        task2_data = TaskCreate(title="Low Priority", priority="low")
        task2 = await task_service.create_task(test_user.id, test_plan.id, task2_data)

        # Get only high priority tasks
        high_priority_tasks = await task_service.get_user_tasks(test_user.id, priority="high")

        assert any(t.id == task1.id for t in high_priority_tasks)
        assert not any(t.id == task2.id for t in high_priority_tasks)


class TestTaskServiceSubtasks:
    """Test subtask functionality (Requirement 9.1-9.5)"""

    @pytest.mark.asyncio
    async def test_create_subtask(self, task_service, test_user, test_plan):
        """Test creating a subtask"""
        # Create parent task
        parent_data = TaskCreate(title="Parent Task")
        parent_task = await task_service.create_task(test_user.id, test_plan.id, parent_data)

        # Create subtask
        subtask_data = TaskCreate(title="Subtask", parent_task_id=parent_task.id)
        subtask = await task_service.create_task(test_user.id, test_plan.id, subtask_data)

        assert subtask.parent_task_id == parent_task.id

    @pytest.mark.asyncio
    async def test_get_subtasks(self, task_service, test_user, test_plan):
        """Test getting subtasks for a parent task"""
        # Create parent task
        parent_data = TaskCreate(title="Parent Task")
        parent_task = await task_service.create_task(test_user.id, test_plan.id, parent_data)

        # Create subtasks
        for i in range(3):
            subtask_data = TaskCreate(title=f"Subtask {i}", parent_task_id=parent_task.id)
            await task_service.create_task(test_user.id, test_plan.id, subtask_data)

        subtasks = await task_service.get_subtasks(test_user.id, parent_task.id)

        assert len(subtasks) == 3


class TestTaskServiceDependencies:
    """Test task dependencies (Requirement 6.1-6.5)"""

    @pytest.mark.asyncio
    async def test_create_task_with_dependencies(self, task_service, test_user, test_plan):
        """Test creating task with dependencies"""
        # Create first task
        task1_data = TaskCreate(title="Task 1")
        task1 = await task_service.create_task(test_user.id, test_plan.id, task1_data)

        # Create second task with dependency
        task2_data = TaskCreate(title="Task 2", dependencies=[task1.id])
        task2 = await task_service.create_task(test_user.id, test_plan.id, task2_data)

        assert task2.dependencies == [task1.id]

    @pytest.mark.asyncio
    async def test_get_dependent_tasks(self, task_service, test_user, test_plan):
        """Test getting tasks that depend on a task"""
        # Create first task
        task1_data = TaskCreate(title="Task 1")
        task1 = await task_service.create_task(test_user.id, test_plan.id, task1_data)

        # Create tasks that depend on task1
        task2_data = TaskCreate(title="Task 2", dependencies=[task1.id])
        task2 = await task_service.create_task(test_user.id, test_plan.id, task2_data)

        task3_data = TaskCreate(title="Task 3", dependencies=[task1.id])
        task3 = await task_service.create_task(test_user.id, test_plan.id, task3_data)

        dependent_tasks = await task_service.get_dependent_tasks(test_user.id, task1.id)

        assert len(dependent_tasks) == 2
        assert any(t.id == task2.id for t in dependent_tasks)
        assert any(t.id == task3.id for t in dependent_tasks)

    @pytest.mark.asyncio
    async def test_get_task_dependencies(self, task_service, test_user, test_plan):
        """Test getting tasks that a task depends on"""
        # Create first tasks
        task1_data = TaskCreate(title="Task 1")
        task1 = await task_service.create_task(test_user.id, test_plan.id, task1_data)

        task2_data = TaskCreate(title="Task 2")
        task2 = await task_service.create_task(test_user.id, test_plan.id, task2_data)

        # Create task that depends on both
        task3_data = TaskCreate(title="Task 3", dependencies=[task1.id, task2.id])
        task3 = await task_service.create_task(test_user.id, test_plan.id, task3_data)

        dependencies = await task_service.get_task_dependencies(test_user.id, task3.id)

        assert len(dependencies) == 2
        assert any(t.id == task1.id for t in dependencies)
        assert any(t.id == task2.id for t in dependencies)

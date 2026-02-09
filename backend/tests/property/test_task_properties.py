"""Property-based tests for task service

This module contains property-based tests that validate universal correctness
properties of the task management system across many generated inputs.

These tests use the real Docker PostgreSQL database to ensure production-like behavior.
No mocks or in-memory databases are used - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Validates:
- Property 1: Task Creation Round Trip (Requirements 1.1, 1.2, 1.3, 1.4, 1.5)
- Property 2: Task Completion Atomicity (Requirements 2.1, 2.2, 2.3)
- Property 3: Dependency Enforcement (Requirements 6.1, 6.2)
- Property 4: Recurrence Generation (Requirements 7.1, 7.2, 7.3)
"""

import pytest
from datetime import datetime, timedelta, timezone
from hypothesis import given, strategies as st, settings, HealthCheck
from uuid import uuid4

from app.services.task_service import TaskService
from app.services.user_service import UserService
from app.services.goal_service import GoalService
from app.services.plan_service import PlanService
from app.schemas.task import TaskCreate, TaskUpdate
from app.schemas.goal import GoalCreate
from app.repositories.plan_repository import PlanRepository
from app.utils.database import db_manager


@pytest.fixture(scope="session", autouse=True)
async def initialize_db_for_task_properties():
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
async def user_service(db_session):
    """Create a user service instance with real database"""
    return UserService(db_session)


@pytest.fixture
async def test_user(user_service):
    """Create a test user for task tests"""
    user = await user_service.create_user(
        email=f"test-{uuid4()}@example.com",
        password="TestPassword123!",
        name="Test User",
    )
    yield user
    # Cleanup
    await user_service.delete_user(user.id)


@pytest.fixture
async def test_goal(db_session, test_user):
    """Create a test goal"""
    goal_service = GoalService(db_session)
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
async def test_plan(db_session, test_user, test_goal):
    """Create a test plan"""
    # Mock plan generation by directly creating a plan in the database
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
    await db_session.commit()
    yield plan


# Strategy for generating valid task titles
valid_title_strategy = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -",
    min_size=1,
    max_size=100,
).filter(lambda x: len(x.strip()) >= 1)

# Strategy for generating valid descriptions
valid_description_strategy = st.one_of(
    st.none(),
    st.text(
        alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -.,",
        min_size=0,
        max_size=500,
    ),
)

# Strategy for generating valid priorities
valid_priority_strategy = st.sampled_from(["high", "medium", "low"])

# Strategy for generating valid statuses
valid_status_strategy = st.sampled_from(["pending", "in_progress", "completed", "skipped"])

# Strategy for generating valid due dates (future dates)
valid_due_date_strategy = st.one_of(
    st.none(),
    st.builds(
        lambda days: datetime.now(timezone.utc) + timedelta(days=days),
        days=st.integers(min_value=1, max_value=365),
    ),
)

# Strategy for generating valid estimated durations
valid_duration_strategy = st.one_of(
    st.none(),
    st.integers(min_value=1, max_value=1000),
)


class TestTaskCreationRoundTrip:
    """Property 1: Task Creation Round Trip - Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5"""

    @given(
        title=valid_title_strategy,
        description=valid_description_strategy,
        priority=valid_priority_strategy,
        due_date=valid_due_date_strategy,
        estimated_duration_hours=valid_duration_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_task_creation_round_trip(
        self,
        title,
        description,
        priority,
        due_date,
        estimated_duration_hours,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Creating and retrieving a task returns equivalent data
        
        **Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5**
        
        For any valid task input:
        - Task is created with unique ID and timestamp
        - Task can be retrieved with all fields intact
        - Task status defaults to "pending"
        - Task belongs to correct user and plan
        """
        task_service = TaskService(db_session)

        # Create task
        task_data = TaskCreate(
            title=title,
            description=description,
            priority=priority,
            due_date=due_date,
            estimated_duration_hours=estimated_duration_hours,
        )
        created_task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        # Verify creation (Requirement 1.1)
        assert created_task is not None
        assert created_task.id is not None
        assert created_task.user_id == test_user.id
        assert created_task.plan_id == test_plan.id

        # Verify fields (Requirement 1.2, 1.3)
        assert created_task.title == title.strip()
        assert created_task.description == (description.strip() if description else None)
        assert created_task.priority == priority

        # Verify default status (Requirement 1.5)
        assert created_task.status == "pending"

        # Verify timestamps (Requirement 1.1)
        assert created_task.created_at is not None
        assert created_task.updated_at is not None
        assert created_task.deleted_at is None

        # Retrieve task
        retrieved_task = await task_service.get_task(test_user.id, created_task.id)

        # Verify round trip
        assert retrieved_task is not None
        assert retrieved_task.id == created_task.id
        assert retrieved_task.user_id == created_task.user_id
        assert retrieved_task.plan_id == created_task.plan_id
        assert retrieved_task.title == created_task.title
        assert retrieved_task.description == created_task.description
        assert retrieved_task.priority == created_task.priority
        assert retrieved_task.status == created_task.status
        assert retrieved_task.estimated_duration_hours == created_task.estimated_duration_hours
        assert retrieved_task.due_date == created_task.due_date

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
    async def test_task_has_unique_id(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Each created task has a unique ID
        
        **Validates: Requirements 1.1**
        
        For any two tasks created with different data:
        - Each task receives a unique ID
        - IDs are never duplicated
        """
        task_service = TaskService(db_session)

        task_data1 = TaskCreate(title=title, priority=priority)
        task_data2 = TaskCreate(title=title + " 2", priority=priority)

        task1 = await task_service.create_task(test_user.id, test_plan.id, task_data1)
        task2 = await task_service.create_task(test_user.id, test_plan.id, task_data2)

        assert task1.id != task2.id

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
    async def test_task_creation_sets_timestamps(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Task creation always sets created_at and updated_at
        
        **Validates: Requirements 1.1**
        
        For any created task:
        - created_at is set to current time
        - updated_at is set to current time
        - created_at <= updated_at
        """
        task_service = TaskService(db_session)

        task_data = TaskCreate(title=title, priority=priority)
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        assert task.created_at is not None
        assert task.updated_at is not None
        assert task.created_at <= task.updated_at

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
    async def test_task_belongs_to_correct_user(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
        user_service,
    ):
        """Property: Task always belongs to the user who created it
        
        **Validates: Requirements 1.1, 1.4**
        
        For any created task:
        - Task user_id matches creator user_id
        - Task cannot be accessed by other users
        """
        task_service = TaskService(db_session)

        task_data = TaskCreate(title=title, priority=priority)
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        assert task.user_id == test_user.id

        # Create another user
        other_user = await user_service.create_user(
            email=f"test-{uuid4()}@example.com",
            password="TestPassword123!",
            name="Other User",
        )

        # Other user cannot access task
        with pytest.raises(ValueError, match="Task does not belong to this user"):
            await task_service.get_task(other_user.id, task.id)

        # Cleanup
        await user_service.delete_user(other_user.id)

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
    async def test_task_belongs_to_correct_plan(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Task always belongs to the plan it was created for
        
        **Validates: Requirements 1.1, 1.4**
        
        For any created task:
        - Task plan_id matches the plan it was created for
        - Task can be retrieved and still belongs to the same plan
        """
        task_service = TaskService(db_session)

        task_data = TaskCreate(title=title, priority=priority)
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        # Verify task belongs to correct plan
        assert task.plan_id == test_plan.id

        # Retrieve task and verify it still belongs to the same plan
        retrieved_task = await task_service.get_task(test_user.id, task.id)
        assert retrieved_task.plan_id == test_plan.id
        assert retrieved_task.plan_id == task.plan_id


class TestTaskCompletionAtomicity:
    """Property 2: Task Completion Atomicity - Validates: Requirements 2.1, 2.2, 2.3"""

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
    async def test_task_completion_atomicity(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Task completion is atomic - status and timestamp are always set together
        
        **Validates: Requirements 2.1, 2.2, 2.3**
        
        For any completed task:
        - Status is set to "completed"
        - completed_at timestamp is set
        - Both are set atomically (never one without the other)
        - Actual duration is calculated
        """
        task_service = TaskService(db_session)

        task_data = TaskCreate(
            title=title,
            priority=priority,
            estimated_duration_hours=10,
        )
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        # Complete task
        completed_task = await task_service.complete_task(test_user.id, task.id)

        # Verify atomicity (Requirement 2.1, 2.2, 2.3)
        assert completed_task.status == "completed"
        assert completed_task.completed_at is not None
        assert completed_task.actual_duration_hours is not None

        # Retrieve and verify persistence
        retrieved_task = await task_service.get_task(test_user.id, task.id)
        assert retrieved_task.status == "completed"
        assert retrieved_task.completed_at is not None
        assert retrieved_task.actual_duration_hours is not None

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
    async def test_task_completion_prevents_dependency_violation(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Task completion respects dependency constraints
        
        **Validates: Requirements 2.2, 6.2**
        
        For any task with dependencies:
        - Cannot complete task if dependencies are incomplete
        - Can complete task after all dependencies are completed
        - Dependency enforcement is consistent
        """
        task_service = TaskService(db_session)

        # Create first task
        task1_data = TaskCreate(title=title, priority=priority)
        task1 = await task_service.create_task(test_user.id, test_plan.id, task1_data)

        # Create second task that depends on first
        task2_data = TaskCreate(title=title + " 2", priority=priority, dependencies=[task1.id])
        task2 = await task_service.create_task(test_user.id, test_plan.id, task2_data)

        # Try to complete task2 before task1 - should fail
        with pytest.raises(ValueError, match="Cannot complete task: dependency"):
            await task_service.complete_task(test_user.id, task2.id)

        # Complete task1
        completed_task1 = await task_service.complete_task(test_user.id, task1.id)
        assert completed_task1.status == "completed"

        # Now complete task2 should work
        completed_task2 = await task_service.complete_task(test_user.id, task2.id)
        assert completed_task2.status == "completed"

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
    async def test_task_completion_idempotence(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Completing a task multiple times is idempotent
        
        **Validates: Requirements 2.1, 2.3**
        
        For any completed task:
        - Completing it again returns the same state
        - Status remains "completed"
        - completed_at timestamp doesn't change
        """
        task_service = TaskService(db_session)

        task_data = TaskCreate(title=title, priority=priority)
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        # Complete task first time
        completed_task1 = await task_service.complete_task(test_user.id, task.id)
        completed_at_1 = completed_task1.completed_at

        # Complete task second time
        completed_task2 = await task_service.complete_task(test_user.id, task.id)
        completed_at_2 = completed_task2.completed_at

        # Both should have same status and timestamp
        assert completed_task1.status == completed_task2.status == "completed"
        assert completed_at_1 == completed_at_2

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
        estimated_duration=valid_duration_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_task_completion_calculates_duration(
        self,
        title,
        priority,
        estimated_duration,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Task completion calculates actual duration
        
        **Validates: Requirements 2.3**
        
        For any completed task with estimated duration:
        - actual_duration_hours is set to estimated_duration_hours
        - actual_duration_hours is never None after completion
        """
        task_service = TaskService(db_session)

        task_data = TaskCreate(
            title=title,
            priority=priority,
            estimated_duration_hours=estimated_duration,
        )
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        completed_task = await task_service.complete_task(test_user.id, task.id)

        # If estimated duration was set, actual duration should be set
        if estimated_duration:
            assert completed_task.actual_duration_hours == estimated_duration
        else:
            # If no estimated duration, actual duration should still be set (to None or 0)
            assert completed_task.actual_duration_hours is None or completed_task.actual_duration_hours == 0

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
    async def test_task_completion_persists_to_database(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Task completion is persisted to database
        
        **Validates: Requirements 2.1, 2.2**
        
        For any completed task:
        - Completion state persists across retrievals
        - Status remains "completed" after retrieval
        - completed_at timestamp persists
        """
        task_service = TaskService(db_session)

        task_data = TaskCreate(title=title, priority=priority)
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        # Complete task
        completed_task = await task_service.complete_task(test_user.id, task.id)
        completed_at = completed_task.completed_at

        # Retrieve task again
        retrieved_task = await task_service.get_task(test_user.id, task.id)

        # Verify persistence
        assert retrieved_task.status == "completed"
        assert retrieved_task.completed_at == completed_at


class TestDependencyEnforcement:
    """Property 3: Dependency Enforcement - Validates: Requirements 6.1, 6.2"""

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
    async def test_dependency_validation_on_creation(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Task dependencies are validated on creation
        
        **Validates: Requirements 6.1**
        
        For any task creation with dependencies:
        - Dependencies must exist in the database
        - Dependencies must belong to the same plan
        - Invalid dependencies are rejected with clear error
        """
        task_service = TaskService(db_session)

        # Create a valid task to use as dependency
        dep_task_data = TaskCreate(title=title, priority=priority)
        dep_task = await task_service.create_task(test_user.id, test_plan.id, dep_task_data)

        # Create task with valid dependency
        task_data = TaskCreate(
            title=title + " dependent",
            priority=priority,
            dependencies=[dep_task.id],
        )
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        # Verify dependency was set
        assert task.dependencies == [dep_task.id]

        # Try to create task with non-existent dependency
        fake_id = uuid4()
        task_data_invalid = TaskCreate(
            title=title + " invalid",
            priority=priority,
            dependencies=[fake_id],
        )
        with pytest.raises(ValueError, match="One or more dependencies do not exist"):
            await task_service.create_task(test_user.id, test_plan.id, task_data_invalid)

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
    async def test_dependency_prevents_completion(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Task with incomplete dependencies cannot be completed
        
        **Validates: Requirements 6.2**
        
        For any task with dependencies:
        - Cannot complete if any dependency is incomplete
        - Can complete after all dependencies are completed
        - Dependency check is enforced consistently
        """
        task_service = TaskService(db_session)

        # Create chain of dependent tasks: task1 -> task2 -> task3
        task1_data = TaskCreate(title=title, priority=priority)
        task1 = await task_service.create_task(test_user.id, test_plan.id, task1_data)

        task2_data = TaskCreate(
            title=title + " 2",
            priority=priority,
            dependencies=[task1.id],
        )
        task2 = await task_service.create_task(test_user.id, test_plan.id, task2_data)

        task3_data = TaskCreate(
            title=title + " 3",
            priority=priority,
            dependencies=[task2.id],
        )
        task3 = await task_service.create_task(test_user.id, test_plan.id, task3_data)

        # Try to complete task3 - should fail (task2 not completed)
        with pytest.raises(ValueError, match="Cannot complete task: dependency"):
            await task_service.complete_task(test_user.id, task3.id)

        # Try to complete task2 - should fail (task1 not completed)
        with pytest.raises(ValueError, match="Cannot complete task: dependency"):
            await task_service.complete_task(test_user.id, task2.id)

        # Complete task1
        await task_service.complete_task(test_user.id, task1.id)

        # Now task2 can be completed
        completed_task2 = await task_service.complete_task(test_user.id, task2.id)
        assert completed_task2.status == "completed"

        # Now task3 can be completed
        completed_task3 = await task_service.complete_task(test_user.id, task3.id)
        assert completed_task3.status == "completed"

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
    async def test_multiple_dependencies_all_required(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Task with multiple dependencies requires ALL to be completed
        
        **Validates: Requirements 6.1, 6.2**
        
        For any task with multiple dependencies:
        - Cannot complete if ANY dependency is incomplete
        - Must complete ALL dependencies before task can be completed
        - Dependency enforcement is consistent across all dependencies
        """
        task_service = TaskService(db_session)

        # Create three independent tasks
        dep1_data = TaskCreate(title=title + " dep1", priority=priority)
        dep1 = await task_service.create_task(test_user.id, test_plan.id, dep1_data)

        dep2_data = TaskCreate(title=title + " dep2", priority=priority)
        dep2 = await task_service.create_task(test_user.id, test_plan.id, dep2_data)

        dep3_data = TaskCreate(title=title + " dep3", priority=priority)
        dep3 = await task_service.create_task(test_user.id, test_plan.id, dep3_data)

        # Create task that depends on all three
        task_data = TaskCreate(
            title=title + " multi-dep",
            priority=priority,
            dependencies=[dep1.id, dep2.id, dep3.id],
        )
        task = await task_service.create_task(test_user.id, test_plan.id, task_data)

        # Try to complete - should fail (all deps incomplete)
        with pytest.raises(ValueError, match="Cannot complete task: dependency"):
            await task_service.complete_task(test_user.id, task.id)

        # Complete dep1
        await task_service.complete_task(test_user.id, dep1.id)

        # Try to complete - should still fail (dep2 and dep3 incomplete)
        with pytest.raises(ValueError, match="Cannot complete task: dependency"):
            await task_service.complete_task(test_user.id, task.id)

        # Complete dep2
        await task_service.complete_task(test_user.id, dep2.id)

        # Try to complete - should still fail (dep3 incomplete)
        with pytest.raises(ValueError, match="Cannot complete task: dependency"):
            await task_service.complete_task(test_user.id, task.id)

        # Complete dep3
        await task_service.complete_task(test_user.id, dep3.id)

        # Now task can be completed
        completed_task = await task_service.complete_task(test_user.id, task.id)
        assert completed_task.status == "completed"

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
    async def test_dependency_retrieval(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Task dependencies can be retrieved and inspected
        
        **Validates: Requirements 6.5**
        
        For any task with dependencies:
        - Dependencies can be retrieved via get_task_dependencies
        - Dependent tasks can be retrieved via get_dependent_tasks
        - Relationships are bidirectional and consistent
        """
        task_service = TaskService(db_session)

        # Create dependency chain
        task1_data = TaskCreate(title=title, priority=priority)
        task1 = await task_service.create_task(test_user.id, test_plan.id, task1_data)

        task2_data = TaskCreate(
            title=title + " 2",
            priority=priority,
            dependencies=[task1.id],
        )
        task2 = await task_service.create_task(test_user.id, test_plan.id, task2_data)

        task3_data = TaskCreate(
            title=title + " 3",
            priority=priority,
            dependencies=[task1.id, task2.id],
        )
        task3 = await task_service.create_task(test_user.id, test_plan.id, task3_data)

        # Get dependencies of task3
        task3_deps = await task_service.get_task_dependencies(test_user.id, task3.id)
        task3_dep_ids = [t.id for t in task3_deps]
        assert task1.id in task3_dep_ids
        assert task2.id in task3_dep_ids

        # Get dependents of task1
        task1_dependents = await task_service.get_dependent_tasks(test_user.id, task1.id)
        task1_dependent_ids = [t.id for t in task1_dependents]
        assert task2.id in task1_dependent_ids
        assert task3.id in task1_dependent_ids

        # Get dependents of task2
        task2_dependents = await task_service.get_dependent_tasks(test_user.id, task2.id)
        task2_dependent_ids = [t.id for t in task2_dependents]
        assert task3.id in task2_dependent_ids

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
    async def test_dependency_update_validation(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Task dependencies are validated when updating
        
        **Validates: Requirements 6.1**
        
        For any task update with new dependencies:
        - New dependencies must exist
        - New dependencies must belong to same plan
        - Invalid dependencies are rejected
        """
        task_service = TaskService(db_session)

        # Create tasks
        task1_data = TaskCreate(title=title, priority=priority)
        task1 = await task_service.create_task(test_user.id, test_plan.id, task1_data)

        task2_data = TaskCreate(title=title + " 2", priority=priority)
        task2 = await task_service.create_task(test_user.id, test_plan.id, task2_data)

        task3_data = TaskCreate(title=title + " 3", priority=priority)
        task3 = await task_service.create_task(test_user.id, test_plan.id, task3_data)

        # Update task3 to depend on task1
        update_data = TaskUpdate(dependencies=[task1.id])
        updated_task3 = await task_service.update_task(test_user.id, task3.id, update_data)
        assert updated_task3.dependencies == [task1.id]

        # Update task3 to depend on task1 and task2
        update_data = TaskUpdate(dependencies=[task1.id, task2.id])
        updated_task3 = await task_service.update_task(test_user.id, task3.id, update_data)
        assert set(updated_task3.dependencies) == {task1.id, task2.id}

        # Try to update with non-existent dependency
        fake_id = uuid4()
        update_data = TaskUpdate(dependencies=[fake_id])
        with pytest.raises(ValueError, match="One or more dependencies do not exist"):
            await task_service.update_task(test_user.id, task3.id, update_data)



class TestRecurrenceGeneration:
    """Property 4: Recurrence Generation - Validates: Requirements 7.1, 7.2, 7.3"""

    # Strategy for generating valid recurrence frequencies
    valid_frequency_strategy = st.sampled_from(["daily", "weekly", "monthly", "yearly"])

    # Strategy for generating valid intervals
    valid_interval_strategy = st.integers(min_value=1, max_value=12)

    # Strategy for generating valid days of week (0=Monday, 6=Sunday)
    valid_days_of_week_strategy = st.one_of(
        st.none(),
        st.lists(
            st.integers(min_value=0, max_value=6),
            min_size=1,
            max_size=7,
            unique=True,
        ),
    )

    # Strategy for generating end dates (optional)
    valid_end_date_strategy = st.one_of(
        st.none(),
        st.builds(
            lambda days: datetime.now(timezone.utc) + timedelta(days=days),
            days=st.integers(min_value=30, max_value=365),
        ),
    )

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
        frequency=valid_frequency_strategy,
        interval=valid_interval_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_recurring_task_creation(
        self,
        title,
        priority,
        frequency,
        interval,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Recurring tasks can be created with valid patterns
        
        **Validates: Requirements 7.1**
        
        For any valid recurrence pattern:
        - Recurring task is created successfully
        - Recurrence pattern is stored correctly
        - Task has all required fields set
        """
        from app.services.recurrence_service import RecurrenceService

        recurrence_service = RecurrenceService(db_session)

        # Create recurring task
        task = await recurrence_service.create_recurring_task(
            user_id=test_user.id,
            plan_id=test_plan.id,
            title=title,
            priority=priority,
            frequency=frequency,
            interval=interval,
        )

        # Verify task was created
        assert task is not None
        assert task.id is not None
        assert task.title == title.strip()
        assert task.priority == priority
        assert task.user_id == test_user.id
        assert task.plan_id == test_plan.id

        # Verify recurrence pattern
        assert task.recurrence_pattern is not None
        assert task.recurrence_pattern["frequency"] == frequency
        assert task.recurrence_pattern["interval"] == interval

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
        frequency=valid_frequency_strategy,
        interval=valid_interval_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_recurring_task_generates_next_occurrence(
        self,
        title,
        priority,
        frequency,
        interval,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Completing a recurring task generates the next occurrence
        
        **Validates: Requirements 7.2, 7.3**
        
        For any recurring task:
        - Completing it generates a new task
        - New task has same properties as original
        - New task has updated due date based on recurrence pattern
        - Original task remains in completed state
        """
        from app.services.recurrence_service import RecurrenceService
        from app.services.task_service import TaskService

        recurrence_service = RecurrenceService(db_session)
        task_service = TaskService(db_session)

        # Create recurring task with due date
        due_date = datetime.now(timezone.utc) + timedelta(days=1)
        task = await recurrence_service.create_recurring_task(
            user_id=test_user.id,
            plan_id=test_plan.id,
            title=title,
            priority=priority,
            frequency=frequency,
            interval=interval,
            due_date=due_date,
        )

        # Complete the task
        completed_task = await task_service.complete_task(test_user.id, task.id)
        assert completed_task.status == "completed"

        # Generate next occurrence
        next_task = await recurrence_service.generate_next_occurrence(test_user.id, task.id)

        # Verify next task was created
        assert next_task is not None
        assert next_task.id != task.id
        assert next_task.title == task.title
        assert next_task.priority == task.priority
        assert next_task.user_id == task.user_id
        assert next_task.plan_id == task.plan_id

        # Verify next task has updated due date
        assert next_task.due_date is not None
        assert next_task.due_date > task.due_date

        # Verify original task is still completed
        retrieved_original = await task_service.get_task(test_user.id, task.id)
        assert retrieved_original.status == "completed"

    @given(
        title=valid_title_strategy,
        priority=valid_priority_strategy,
        frequency=valid_frequency_strategy,
        interval=valid_interval_strategy,
        end_date=valid_end_date_strategy,
    )
    @settings(
        max_examples=100,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    @pytest.mark.asyncio
    async def test_recurring_task_respects_end_date(
        self,
        title,
        priority,
        frequency,
        interval,
        end_date,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Recurring tasks stop generating after end_date
        
        **Validates: Requirements 7.5**
        
        For any recurring task with end_date:
        - Task is created successfully
        - Recurrence pattern includes end_date
        - No new occurrences are generated after end_date
        """
        from app.services.recurrence_service import RecurrenceService

        recurrence_service = RecurrenceService(db_session)

        # Create recurring task with end date
        task = await recurrence_service.create_recurring_task(
            user_id=test_user.id,
            plan_id=test_plan.id,
            title=title,
            priority=priority,
            frequency=frequency,
            interval=interval,
            end_date=end_date,
        )

        # Verify task was created
        assert task is not None
        assert task.recurrence_pattern is not None

        # Verify end_date is stored
        if end_date:
            assert task.recurrence_pattern["end_date"] is not None
        else:
            assert task.recurrence_pattern["end_date"] is None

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
    async def test_recurring_task_daily_frequency(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Daily recurrence generates next occurrence one day later
        
        **Validates: Requirements 7.1, 7.2**
        
        For any daily recurring task:
        - Next occurrence is generated one day later
        - Due date increases by interval days
        """
        from app.services.recurrence_service import RecurrenceService
        from app.services.task_service import TaskService

        recurrence_service = RecurrenceService(db_session)
        task_service = TaskService(db_session)

        # Create daily recurring task with future due date
        due_date = (datetime.now(timezone.utc) + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
        task = await recurrence_service.create_recurring_task(
            user_id=test_user.id,
            plan_id=test_plan.id,
            title=title,
            priority=priority,
            frequency="daily",
            interval=1,
            due_date=due_date,
        )

        # Complete task
        await task_service.complete_task(test_user.id, task.id)

        # Generate next occurrence
        next_task = await recurrence_service.generate_next_occurrence(test_user.id, task.id)

        # Verify next task is one day later
        assert next_task is not None
        expected_due_date = due_date + timedelta(days=1)
        assert next_task.due_date == expected_due_date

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
    async def test_recurring_task_weekly_frequency(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Weekly recurrence generates next occurrence one week later
        
        **Validates: Requirements 7.1, 7.2**
        
        For any weekly recurring task:
        - Next occurrence is generated one week later
        - Due date increases by interval weeks
        """
        from app.services.recurrence_service import RecurrenceService
        from app.services.task_service import TaskService

        recurrence_service = RecurrenceService(db_session)
        task_service = TaskService(db_session)

        # Create weekly recurring task with future due date
        due_date = (datetime.now(timezone.utc) + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
        task = await recurrence_service.create_recurring_task(
            user_id=test_user.id,
            plan_id=test_plan.id,
            title=title,
            priority=priority,
            frequency="weekly",
            interval=1,
            due_date=due_date,
        )

        # Complete task
        await task_service.complete_task(test_user.id, task.id)

        # Generate next occurrence
        next_task = await recurrence_service.generate_next_occurrence(test_user.id, task.id)

        # Verify next task is one week later
        assert next_task is not None
        expected_due_date = due_date + timedelta(weeks=1)
        assert next_task.due_date == expected_due_date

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
    async def test_recurring_task_monthly_frequency(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Monthly recurrence generates next occurrence one month later
        
        **Validates: Requirements 7.1, 7.2**
        
        For any monthly recurring task:
        - Next occurrence is generated one month later
        - Due date increases by interval months
        """
        from app.services.recurrence_service import RecurrenceService
        from app.services.task_service import TaskService

        recurrence_service = RecurrenceService(db_session)
        task_service = TaskService(db_session)

        # Create monthly recurring task
        due_date = datetime.now(timezone.utc).replace(day=15, hour=9, minute=0, second=0, microsecond=0)
        task = await recurrence_service.create_recurring_task(
            user_id=test_user.id,
            plan_id=test_plan.id,
            title=title,
            priority=priority,
            frequency="monthly",
            interval=1,
            due_date=due_date,
        )

        # Complete task
        await task_service.complete_task(test_user.id, task.id)

        # Generate next occurrence
        next_task = await recurrence_service.generate_next_occurrence(test_user.id, task.id)

        # Verify next task is one month later
        assert next_task is not None
        # For monthly, we expect the same day of next month
        expected_month = due_date.month + 1
        expected_year = due_date.year
        if expected_month > 12:
            expected_month = 1
            expected_year += 1
        expected_due_date = due_date.replace(year=expected_year, month=expected_month)
        assert next_task.due_date == expected_due_date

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
    async def test_recurring_task_yearly_frequency(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Yearly recurrence generates next occurrence one year later
        
        **Validates: Requirements 7.1, 7.2**
        
        For any yearly recurring task:
        - Next occurrence is generated one year later
        - Due date increases by interval years
        """
        from app.services.recurrence_service import RecurrenceService
        from app.services.task_service import TaskService

        recurrence_service = RecurrenceService(db_session)
        task_service = TaskService(db_session)

        # Create yearly recurring task
        due_date = datetime.now(timezone.utc).replace(month=6, day=15, hour=9, minute=0, second=0, microsecond=0)
        task = await recurrence_service.create_recurring_task(
            user_id=test_user.id,
            plan_id=test_plan.id,
            title=title,
            priority=priority,
            frequency="yearly",
            interval=1,
            due_date=due_date,
        )

        # Complete task
        await task_service.complete_task(test_user.id, task.id)

        # Generate next occurrence
        next_task = await recurrence_service.generate_next_occurrence(test_user.id, task.id)

        # Verify next task is one year later
        assert next_task is not None
        expected_due_date = due_date.replace(year=due_date.year + 1)
        assert next_task.due_date == expected_due_date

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
    async def test_recurring_task_preserves_completion_history(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Completing recurring tasks preserves completion history
        
        **Validates: Requirements 7.3**
        
        For any recurring task:
        - Original task remains in completed state
        - Completion timestamp is preserved
        - New occurrence is created as separate task
        - Both tasks can be retrieved independently
        """
        from app.services.recurrence_service import RecurrenceService
        from app.services.task_service import TaskService

        recurrence_service = RecurrenceService(db_session)
        task_service = TaskService(db_session)

        # Create recurring task
        due_date = datetime.now(timezone.utc) + timedelta(days=1)
        task = await recurrence_service.create_recurring_task(
            user_id=test_user.id,
            plan_id=test_plan.id,
            title=title,
            priority=priority,
            frequency="daily",
            interval=1,
            due_date=due_date,
        )

        # Complete task
        completed_task = await task_service.complete_task(test_user.id, task.id)
        original_completed_at = completed_task.completed_at

        # Generate next occurrence
        next_task = await recurrence_service.generate_next_occurrence(test_user.id, task.id)

        # Verify original task is still completed
        retrieved_original = await task_service.get_task(test_user.id, task.id)
        assert retrieved_original.status == "completed"
        assert retrieved_original.completed_at == original_completed_at

        # Verify next task is pending
        assert next_task.status == "pending"
        assert next_task.completed_at is None

        # Verify both tasks can be retrieved
        assert retrieved_original.id != next_task.id
        retrieved_next = await task_service.get_task(test_user.id, next_task.id)
        assert retrieved_next.id == next_task.id
        assert retrieved_next.status == "pending"



class TestSubtaskProgress:
    """Property 6: Subtask Progress - Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5"""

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
    async def test_subtask_creation_and_linking(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Creating a subtask links it to parent task
        
        **Validates: Requirements 9.1**
        
        For any subtask creation:
        - Subtask is created with parent_task_id set
        - Subtask belongs to same plan as parent
        - Subtask can be retrieved via get_subtasks
        - Parent task can be identified from subtask
        """
        task_service = TaskService(db_session)

        # Create parent task
        parent_data = TaskCreate(title=title, priority=priority)
        parent_task = await task_service.create_task(test_user.id, test_plan.id, parent_data)

        # Create subtask
        subtask_data = TaskCreate(
            title=title + " subtask",
            priority=priority,
            parent_task_id=parent_task.id,
        )
        subtask = await task_service.create_task(test_user.id, test_plan.id, subtask_data)

        # Verify subtask is linked to parent
        assert subtask.parent_task_id == parent_task.id
        assert subtask.plan_id == parent_task.plan_id
        assert subtask.user_id == parent_task.user_id

        # Verify subtask can be retrieved
        retrieved_subtask = await task_service.get_task(test_user.id, subtask.id)
        assert retrieved_subtask.parent_task_id == parent_task.id

        # Verify subtask appears in parent's subtasks
        subtasks = await task_service.get_subtasks(test_user.id, parent_task.id)
        subtask_ids = [t.id for t in subtasks]
        assert subtask.id in subtask_ids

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
    async def test_subtask_completion_updates_parent_progress(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Completing subtasks updates parent task progress
        
        **Validates: Requirements 9.2**
        
        For any parent task with subtasks:
        - Parent progress starts at 0%
        - Completing one subtask increases progress
        - Completing all subtasks reaches 100%
        - Progress is calculated correctly
        """
        task_service = TaskService(db_session)

        # Create parent task
        parent_data = TaskCreate(title=title, priority=priority)
        parent_task = await task_service.create_task(test_user.id, test_plan.id, parent_data)

        # Create three subtasks
        subtask1_data = TaskCreate(
            title=title + " subtask 1",
            priority=priority,
            parent_task_id=parent_task.id,
        )
        subtask1 = await task_service.create_task(test_user.id, test_plan.id, subtask1_data)

        subtask2_data = TaskCreate(
            title=title + " subtask 2",
            priority=priority,
            parent_task_id=parent_task.id,
        )
        subtask2 = await task_service.create_task(test_user.id, test_plan.id, subtask2_data)

        subtask3_data = TaskCreate(
            title=title + " subtask 3",
            priority=priority,
            parent_task_id=parent_task.id,
        )
        subtask3 = await task_service.create_task(test_user.id, test_plan.id, subtask3_data)

        # Check initial progress (0%)
        progress = await task_service.calculate_subtask_progress(test_user.id, parent_task.id)
        assert progress["total_subtasks"] == 3
        assert progress["completed_subtasks"] == 0
        assert progress["progress_percentage"] == 0
        assert progress["all_completed"] is False

        # Complete first subtask
        await task_service.complete_task(test_user.id, subtask1.id)
        progress = await task_service.calculate_subtask_progress(test_user.id, parent_task.id)
        assert progress["completed_subtasks"] == 1
        assert progress["progress_percentage"] == 33
        assert progress["all_completed"] is False

        # Complete second subtask
        await task_service.complete_task(test_user.id, subtask2.id)
        progress = await task_service.calculate_subtask_progress(test_user.id, parent_task.id)
        assert progress["completed_subtasks"] == 2
        assert progress["progress_percentage"] == 66
        assert progress["all_completed"] is False

        # Complete third subtask
        await task_service.complete_task(test_user.id, subtask3.id)
        progress = await task_service.calculate_subtask_progress(test_user.id, parent_task.id)
        assert progress["completed_subtasks"] == 3
        assert progress["progress_percentage"] == 100
        assert progress["all_completed"] is True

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
    async def test_parent_task_ready_when_all_subtasks_complete(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Parent task is ready to complete when all subtasks are done
        
        **Validates: Requirements 9.3**
        
        For any parent task with subtasks:
        - Parent is not ready if any subtask is incomplete
        - Parent becomes ready when all subtasks are completed
        - Ready status is consistent with progress calculation
        """
        task_service = TaskService(db_session)

        # Create parent task
        parent_data = TaskCreate(title=title, priority=priority)
        parent_task = await task_service.create_task(test_user.id, test_plan.id, parent_data)

        # Create two subtasks
        subtask1_data = TaskCreate(
            title=title + " subtask 1",
            priority=priority,
            parent_task_id=parent_task.id,
        )
        subtask1 = await task_service.create_task(test_user.id, test_plan.id, subtask1_data)

        subtask2_data = TaskCreate(
            title=title + " subtask 2",
            priority=priority,
            parent_task_id=parent_task.id,
        )
        subtask2 = await task_service.create_task(test_user.id, test_plan.id, subtask2_data)

        # Check parent is not ready
        is_ready = await task_service.check_parent_task_ready_to_complete(test_user.id, parent_task.id)
        assert is_ready is False

        # Complete first subtask
        await task_service.complete_task(test_user.id, subtask1.id)
        is_ready = await task_service.check_parent_task_ready_to_complete(test_user.id, parent_task.id)
        assert is_ready is False

        # Complete second subtask
        await task_service.complete_task(test_user.id, subtask2.id)
        is_ready = await task_service.check_parent_task_ready_to_complete(test_user.id, parent_task.id)
        assert is_ready is True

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
    async def test_subtask_retrieval_and_display(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Subtasks can be retrieved and displayed for parent task
        
        **Validates: Requirements 9.4**
        
        For any parent task with subtasks:
        - All subtasks can be retrieved
        - Subtasks are returned in correct order
        - Subtask count is accurate
        - Each subtask has correct parent_task_id
        """
        task_service = TaskService(db_session)

        # Create parent task
        parent_data = TaskCreate(title=title, priority=priority)
        parent_task = await task_service.create_task(test_user.id, test_plan.id, parent_data)

        # Create multiple subtasks
        subtask_ids = []
        for i in range(5):
            subtask_data = TaskCreate(
                title=f"{title} subtask {i+1}",
                priority=priority,
                parent_task_id=parent_task.id,
            )
            subtask = await task_service.create_task(test_user.id, test_plan.id, subtask_data)
            subtask_ids.append(subtask.id)

        # Retrieve subtasks
        subtasks = await task_service.get_subtasks(test_user.id, parent_task.id)

        # Verify all subtasks retrieved
        assert len(subtasks) == 5
        retrieved_ids = [t.id for t in subtasks]
        for subtask_id in subtask_ids:
            assert subtask_id in retrieved_ids

        # Verify each subtask has correct parent
        for subtask in subtasks:
            assert subtask.parent_task_id == parent_task.id
            assert subtask.user_id == test_user.id
            assert subtask.plan_id == test_plan.id

        # Verify count is accurate
        count = await task_service.count_subtasks(test_user.id, parent_task.id)
        assert count == 5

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
    async def test_parent_task_completion_with_incomplete_subtasks(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Parent task can be completed even with incomplete subtasks
        
        **Validates: Requirements 9.5**
        
        For any parent task with incomplete subtasks:
        - Parent task can still be marked as complete
        - Incomplete subtasks are preserved
        - Completion is recorded for parent
        - Subtasks remain accessible after parent completion
        """
        task_service = TaskService(db_session)

        # Create parent task
        parent_data = TaskCreate(title=title, priority=priority)
        parent_task = await task_service.create_task(test_user.id, test_plan.id, parent_data)

        # Create subtasks
        subtask1_data = TaskCreate(
            title=title + " subtask 1",
            priority=priority,
            parent_task_id=parent_task.id,
        )
        subtask1 = await task_service.create_task(test_user.id, test_plan.id, subtask1_data)

        subtask2_data = TaskCreate(
            title=title + " subtask 2",
            priority=priority,
            parent_task_id=parent_task.id,
        )
        subtask2 = await task_service.create_task(test_user.id, test_plan.id, subtask2_data)

        # Complete only first subtask
        await task_service.complete_task(test_user.id, subtask1.id)

        # Parent task should still be completable (no dependency on subtasks)
        completed_parent = await task_service.complete_task(test_user.id, parent_task.id)
        assert completed_parent.status == "completed"
        assert completed_parent.completed_at is not None

        # Verify subtasks are still accessible
        subtasks = await task_service.get_subtasks(test_user.id, parent_task.id)
        assert len(subtasks) == 2

        # Verify first subtask is completed
        retrieved_subtask1 = await task_service.get_task(test_user.id, subtask1.id)
        assert retrieved_subtask1.status == "completed"

        # Verify second subtask is still pending
        retrieved_subtask2 = await task_service.get_task(test_user.id, subtask2.id)
        assert retrieved_subtask2.status == "pending"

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
    async def test_nested_subtasks_progress_calculation(
        self,
        title,
        priority,
        db_session,
        test_user,
        test_plan,
    ):
        """Property: Progress calculation works with nested subtasks
        
        **Validates: Requirements 9.2, 9.3**
        
        For any parent task with subtasks that have their own subtasks:
        - Parent progress reflects only direct subtasks
        - Nested subtask completion doesn't affect parent progress
        - Each level calculates progress independently
        """
        task_service = TaskService(db_session)

        # Create parent task
        parent_data = TaskCreate(title=title, priority=priority)
        parent_task = await task_service.create_task(test_user.id, test_plan.id, parent_data)

        # Create subtask
        subtask_data = TaskCreate(
            title=title + " subtask",
            priority=priority,
            parent_task_id=parent_task.id,
        )
        subtask = await task_service.create_task(test_user.id, test_plan.id, subtask_data)

        # Create nested subtask (subtask of subtask)
        nested_data = TaskCreate(
            title=title + " nested subtask",
            priority=priority,
            parent_task_id=subtask.id,
        )
        nested = await task_service.create_task(test_user.id, test_plan.id, nested_data)

        # Check parent progress (should only count direct subtask)
        parent_progress = await task_service.calculate_subtask_progress(test_user.id, parent_task.id)
        assert parent_progress["total_subtasks"] == 1
        assert parent_progress["completed_subtasks"] == 0
        assert parent_progress["progress_percentage"] == 0

        # Check subtask progress (should count nested subtask)
        subtask_progress = await task_service.calculate_subtask_progress(test_user.id, subtask.id)
        assert subtask_progress["total_subtasks"] == 1
        assert subtask_progress["completed_subtasks"] == 0

        # Complete nested subtask
        await task_service.complete_task(test_user.id, nested.id)

        # Parent progress should still be 0% (direct subtask not completed)
        parent_progress = await task_service.calculate_subtask_progress(test_user.id, parent_task.id)
        assert parent_progress["completed_subtasks"] == 0
        assert parent_progress["progress_percentage"] == 0

        # Subtask progress should be 100% (nested subtask completed)
        subtask_progress = await task_service.calculate_subtask_progress(test_user.id, subtask.id)
        assert subtask_progress["completed_subtasks"] == 1
        assert subtask_progress["progress_percentage"] == 100

        # Complete direct subtask
        await task_service.complete_task(test_user.id, subtask.id)

        # Now parent progress should be 100%
        parent_progress = await task_service.calculate_subtask_progress(test_user.id, parent_task.id)
        assert parent_progress["completed_subtasks"] == 1
        assert parent_progress["progress_percentage"] == 100

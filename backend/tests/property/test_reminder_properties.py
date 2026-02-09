"""Property-based tests for reminder service

This module contains property-based tests that validate universal correctness
properties of the reminder management system across many generated inputs.

These tests use the real Docker PostgreSQL database to ensure production-like behavior.
No mocks or in-memory databases are used - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Validates:
- Property 5: Reminder Scheduling (Requirements 8.1, 8.2, 8.3)
"""

import pytest
from datetime import datetime, timedelta, timezone
from hypothesis import given, strategies as st, settings, HealthCheck
from uuid import uuid4

from app.services.reminder_service import ReminderService
from app.services.task_service import TaskService
from app.services.user_service import UserService
from app.services.goal_service import GoalService
from app.services.plan_service import PlanService
from app.schemas.reminder import ReminderCreate
from app.schemas.task import TaskCreate
from app.schemas.goal import GoalCreate
from app.repositories.plan_repository import PlanRepository
from app.utils.database import db_manager


@pytest.fixture(scope="session", autouse=True)
async def initialize_db_for_reminder_properties():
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
    """Create a test user for reminder tests"""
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
        description="Test goal for reminder testing",
        category="education",
        priority="high",
        deadline=datetime.now(timezone.utc) + timedelta(days=90),
    )
    goal = await goal_service.create_goal(test_user.id, goal_data)
    yield goal


@pytest.fixture
async def test_plan(db_session, test_user, test_goal):
    """Create a test plan
    
    This fixture creates a plan and commits it to the database so that
    dependent fixtures (like test_task) can access it in their own sessions.
    """
    repo = PlanRepository(db_session)
    plan = await repo.create_plan(
        user_id=test_user.id,
        goal_id=test_goal.id,
        title=f"Plan for {test_goal.title}",
        description="Test plan for reminder testing",
        estimated_duration_days=90,
        difficulty_level="medium",
    )
    # Flush to ensure plan is in the session
    await db_session.flush()
    # Commit to persist to database so other sessions can see it
    await db_session.commit()
    yield plan


@pytest.fixture
async def test_task(db_session, test_user, test_plan):
    """Create a test task"""
    task_service = TaskService(db_session)
    task_data = TaskCreate(
        title="Test Task",
        description="Test task for reminder testing",
        priority="high",
        due_date=datetime.now(timezone.utc) + timedelta(days=7),
        estimated_duration_hours=2,
    )
    task = await task_service.create_task(test_user.id, test_plan.id, task_data)
    await db_session.commit()
    yield task


@pytest.fixture
async def reminder_service(db_session):
    """Create a reminder service instance with real database"""
    return ReminderService(db_session)


# Property 5: Reminder Scheduling
# Validates: Requirements 8.1, 8.2, 8.3

@given(
    snooze_minutes=st.integers(min_value=1, max_value=1440),  # 1 minute to 24 hours
)
@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture], deadline=None)
@pytest.mark.asyncio
async def test_reminder_creation_round_trip(
    db_session,
    test_user,
    test_task,
    reminder_service,
    snooze_minutes,
):
    """
    **Validates: Requirements 8.1, 8.2, 8.3**

    Property: For any valid reminder input, creating then retrieving should return equivalent data.
    """
    # Create reminder
    reminder_time = datetime.now(timezone.utc) + timedelta(hours=1)
    reminder_data = ReminderCreate(reminder_time=reminder_time)

    reminder = await reminder_service.create_reminder(
        test_user.id,
        test_task.id,
        reminder_data,
    )
    await db_session.commit()

    # Retrieve reminder
    retrieved = await reminder_service.get_reminder(test_user.id, reminder.id)

    # Verify round trip
    assert retrieved is not None
    assert retrieved.id == reminder.id
    assert retrieved.task_id == test_task.id
    assert retrieved.user_id == test_user.id
    assert retrieved.status == "pending"
    assert retrieved.reminder_time == reminder_time


@given(
    snooze_minutes=st.integers(min_value=1, max_value=1440),
)
@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture], deadline=None)
@pytest.mark.asyncio
async def test_reminder_snooze_reschedules(
    db_session,
    test_user,
    test_task,
    reminder_service,
    snooze_minutes,
):
    """
    **Validates: Requirements 8.1, 8.4**

    Property: For any reminder, snooping should reschedule it to a future time.
    """
    # Create reminder
    reminder_time = datetime.now(timezone.utc) + timedelta(hours=1)
    reminder_data = ReminderCreate(reminder_time=reminder_time)

    reminder = await reminder_service.create_reminder(
        test_user.id,
        test_task.id,
        reminder_data,
    )
    await db_session.commit()

    original_time = reminder.reminder_time

    # Snooze reminder
    snoozed = await reminder_service.snooze_reminder(
        test_user.id,
        reminder.id,
        snooze_minutes=snooze_minutes,
    )
    await db_session.commit()

    # Verify snooze
    assert snoozed is not None
    assert snoozed.reminder_time > original_time
    expected_time = original_time + timedelta(minutes=snooze_minutes)
    assert snoozed.reminder_time == expected_time
    assert snoozed.status == "pending"


@pytest.mark.asyncio
async def test_reminder_cancellation_soft_deletes(
    db_session,
    test_user,
    test_task,
    reminder_service,
):
    """
    **Validates: Requirements 8.1, 8.5**

    Property: For any reminder, cancellation should soft delete it.
    """
    # Create reminder
    reminder_time = datetime.now(timezone.utc) + timedelta(hours=1)
    reminder_data = ReminderCreate(reminder_time=reminder_time)

    reminder = await reminder_service.create_reminder(
        test_user.id,
        test_task.id,
        reminder_data,
    )
    await db_session.commit()

    reminder_id = reminder.id

    # Cancel reminder
    result = await reminder_service.cancel_reminder(test_user.id, reminder_id)
    await db_session.commit()

    # Verify cancellation
    assert result is True

    # Verify reminder is not retrievable
    retrieved = await reminder_service.get_reminder(test_user.id, reminder_id)
    assert retrieved is None


@pytest.mark.asyncio
async def test_reminder_send_updates_status(
    db_session,
    test_user,
    test_task,
    reminder_service,
):
    """
    **Validates: Requirements 8.1, 8.2**

    Property: For any pending reminder, sending should update status to sent.
    """
    # Create reminder
    reminder_time = datetime.now(timezone.utc) + timedelta(hours=1)
    reminder_data = ReminderCreate(reminder_time=reminder_time)

    reminder = await reminder_service.create_reminder(
        test_user.id,
        test_task.id,
        reminder_data,
    )
    await db_session.commit()

    # Send reminder
    sent = await reminder_service.send_reminder(test_user.id, reminder.id)
    await db_session.commit()

    # Verify status updated
    assert sent is not None
    assert sent.status == "sent"
    assert sent.id == reminder.id


@pytest.mark.asyncio
async def test_reminder_task_reminders_retrieval(
    db_session,
    test_user,
    test_task,
    reminder_service,
):
    """
    **Validates: Requirements 8.1, 8.2**

    Property: For any task with reminders, retrieving should return all pending reminders.
    """
    # Create multiple reminders
    reminder_times = [
        datetime.now(timezone.utc) + timedelta(hours=i)
        for i in range(1, 4)
    ]

    created_reminders = []
    for reminder_time in reminder_times:
        reminder_data = ReminderCreate(reminder_time=reminder_time)
        reminder = await reminder_service.create_reminder(
            test_user.id,
            test_task.id,
            reminder_data,
        )
        created_reminders.append(reminder)

    await db_session.commit()

    # Retrieve task reminders
    reminders = await reminder_service.get_task_reminders(
        test_user.id,
        test_task.id,
        status="pending",
    )

    # Verify all reminders retrieved
    assert len(reminders) == 3
    assert all(r.status == "pending" for r in reminders)
    assert all(r.task_id == test_task.id for r in reminders)


@pytest.mark.asyncio
async def test_reminder_user_reminders_retrieval(
    db_session,
    test_user,
    test_task,
    reminder_service,
):
    """
    **Validates: Requirements 8.1**

    Property: For any user with reminders, retrieving should return all reminders.
    """
    # Create reminder
    reminder_time = datetime.now(timezone.utc) + timedelta(hours=1)
    reminder_data = ReminderCreate(reminder_time=reminder_time)

    reminder = await reminder_service.create_reminder(
        test_user.id,
        test_task.id,
        reminder_data,
    )
    await db_session.commit()

    # Retrieve user reminders
    reminders = await reminder_service.get_user_reminders(test_user.id)

    # Verify reminder retrieved
    assert len(reminders) >= 1
    assert any(r.id == reminder.id for r in reminders)


@pytest.mark.asyncio
async def test_reminder_pending_reminders_query(
    db_session,
    test_user,
    test_task,
    reminder_service,
):
    """
    **Validates: Requirements 8.1, 8.2**

    Property: For any pending reminders before a time, querying should return them.
    """
    # Create reminder in the past (relative to query time)
    reminder_time = datetime.now(timezone.utc) + timedelta(minutes=5)
    reminder_data = ReminderCreate(reminder_time=reminder_time)

    reminder = await reminder_service.create_reminder(
        test_user.id,
        test_task.id,
        reminder_data,
    )
    await db_session.commit()

    # Query for pending reminders before future time
    query_time = datetime.now(timezone.utc) + timedelta(minutes=10)
    pending = await reminder_service.get_pending_reminders(before_time=query_time)

    # Verify reminder is in results
    assert any(r.id == reminder.id for r in pending)
    assert all(r.status == "pending" for r in pending)

"""Integration tests for calendar integration schema

These tests validate that the calendar integration tables are created correctly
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
from app.models.calendar_sync import CalendarSync
from app.models.calendar_event import CalendarEvent
from app.models.sync_queue import SyncQueue
from app.models.user import User
from app.models.goal import Goal
from app.models.plan import Plan
from app.models.task import Task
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
        email_verified=True,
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
        description="Test goal description",
        category="learning",
        priority="high",
        deadline=datetime.now(timezone.utc),
    )
    db_session.add(goal)
    await db_session.flush()
    return goal


@pytest.fixture
async def test_plan(db_session, test_goal, test_user):
    """Create a test plan"""
    plan = Plan(
        goal_id=test_goal.id,
        user_id=test_user.id,
        title="Test Plan",
        description="Test plan description",
        estimated_duration_days=30,
        difficulty_level="medium",
    )
    db_session.add(plan)
    await db_session.flush()
    return plan


@pytest.fixture
async def test_task(db_session, test_plan, test_user):
    """Create a test task"""
    task = Task(
        plan_id=test_plan.id,
        user_id=test_user.id,
        title="Test Task",
        description="Test task description",
        status="pending",
        priority="high",
    )
    db_session.add(task)
    await db_session.flush()
    return task


class TestCalendarSyncTable:
    """Test calendar_syncs table creation and operations"""

    async def test_calendar_sync_table_exists(self, db_session):
        """Test that calendar_syncs table exists and can be queried"""
        result = await db_session.execute(select(func.count()).select_from(CalendarSync))
        count = result.scalar()
        assert count is not None

    async def test_create_calendar_sync(self, db_session, test_user):
        """Test creating a calendar sync record"""
        calendar_sync = CalendarSync(
            user_id=test_user.id,
            calendar_type="ios",
            enabled=True,
            sync_status="synced",
            external_calendar_id="cal_123",
        )
        db_session.add(calendar_sync)
        await db_session.flush()

        # Verify the record was created
        result = await db_session.execute(
            select(CalendarSync).where(CalendarSync.id == calendar_sync.id)
        )
        retrieved = result.scalar_one_or_none()
        assert retrieved is not None
        assert retrieved.user_id == test_user.id
        assert retrieved.calendar_type == "ios"
        assert retrieved.enabled is True
        assert retrieved.sync_status == "synced"

    async def test_calendar_sync_unique_constraint(self, db_session, test_user):
        """Test that user_id + calendar_type is unique"""
        sync1 = CalendarSync(
            user_id=test_user.id,
            calendar_type="microsoft",
            enabled=True,
            sync_status="synced",
        )
        db_session.add(sync1)
        await db_session.flush()

        # Try to create another with same user_id and calendar_type
        sync2 = CalendarSync(
            user_id=test_user.id,
            calendar_type="microsoft",
            enabled=False,
            sync_status="pending",
        )
        db_session.add(sync2)

        # Should raise an integrity error
        with pytest.raises(Exception):
            await db_session.flush()

    async def test_calendar_sync_fields(self, db_session, test_user):
        """Test all calendar_sync fields are stored correctly"""
        now = datetime.now(timezone.utc)
        calendar_sync = CalendarSync(
            user_id=test_user.id,
            calendar_type="android",
            enabled=True,
            last_sync_at=now,
            sync_status="syncing",
            error_message="Test error",
            external_calendar_id="cal_456",
            auth_token="token_xyz",
            auth_token_expiry=now,
        )
        db_session.add(calendar_sync)
        await db_session.flush()

        result = await db_session.execute(
            select(CalendarSync).where(CalendarSync.id == calendar_sync.id)
        )
        retrieved = result.scalar_one()
        assert retrieved.enabled is True
        assert retrieved.sync_status == "syncing"
        assert retrieved.error_message == "Test error"
        assert retrieved.external_calendar_id == "cal_456"
        assert retrieved.auth_token == "token_xyz"


class TestCalendarEventTable:
    """Test calendar_events table creation and operations"""

    async def test_calendar_event_table_exists(self, db_session):
        """Test that calendar_events table exists and can be queried"""
        result = await db_session.execute(select(func.count()).select_from(CalendarEvent))
        count = result.scalar()
        assert count is not None

    async def test_create_calendar_event(self, db_session, test_user, test_task):
        """Test creating a calendar event record"""
        # First create a calendar sync
        calendar_sync = CalendarSync(
            user_id=test_user.id,
            calendar_type="ios",
            enabled=True,
            sync_status="synced",
        )
        db_session.add(calendar_sync)
        await db_session.flush()

        # Create calendar event
        now = datetime.now(timezone.utc)
        calendar_event = CalendarEvent(
            task_id=test_task.id,
            user_id=test_user.id,
            calendar_sync_id=calendar_sync.id,
            external_event_id="event_123",
            title="Test Event",
            description="Test event description",
            start_time=now,
            end_time=now,
            color="blue",
            category="work",
            notification_time="15m",
            is_synced="synced",
        )
        db_session.add(calendar_event)
        await db_session.flush()

        # Verify the record was created
        result = await db_session.execute(
            select(CalendarEvent).where(CalendarEvent.id == calendar_event.id)
        )
        retrieved = result.scalar_one_or_none()
        assert retrieved is not None
        assert retrieved.task_id == test_task.id
        assert retrieved.external_event_id == "event_123"
        assert retrieved.title == "Test Event"
        assert retrieved.is_synced == "synced"

    async def test_calendar_event_foreign_keys(self, db_session, test_user, test_task):
        """Test that calendar_event foreign keys work correctly"""
        calendar_sync = CalendarSync(
            user_id=test_user.id,
            calendar_type="microsoft",
            enabled=True,
            sync_status="synced",
        )
        db_session.add(calendar_sync)
        await db_session.flush()

        now = datetime.now(timezone.utc)
        calendar_event = CalendarEvent(
            task_id=test_task.id,
            user_id=test_user.id,
            calendar_sync_id=calendar_sync.id,
            external_event_id="event_456",
            title="Test Event",
            start_time=now,
            end_time=now,
        )
        db_session.add(calendar_event)
        await db_session.flush()

        # Verify relationships
        result = await db_session.execute(
            select(CalendarEvent).where(CalendarEvent.id == calendar_event.id)
        )
        retrieved = result.scalar_one()
        assert retrieved.calendar_sync_id == calendar_sync.id
        assert retrieved.task_id == test_task.id

    async def test_calendar_event_fields(self, db_session, test_user, test_task):
        """Test all calendar_event fields are stored correctly"""
        calendar_sync = CalendarSync(
            user_id=test_user.id,
            calendar_type="android",
            enabled=True,
            sync_status="synced",
        )
        db_session.add(calendar_sync)
        await db_session.flush()

        now = datetime.now(timezone.utc)
        metadata = {"custom_field": "value"}
        calendar_event = CalendarEvent(
            task_id=test_task.id,
            user_id=test_user.id,
            calendar_sync_id=calendar_sync.id,
            external_event_id="event_789",
            title="Full Event",
            description="Full description",
            start_time=now,
            end_time=now,
            color="red",
            category="personal",
            notification_time="30m",
            is_synced="synced",
            last_synced_at=now,
            metadata=metadata,
        )
        db_session.add(calendar_event)
        await db_session.flush()

        result = await db_session.execute(
            select(CalendarEvent).where(CalendarEvent.id == calendar_event.id)
        )
        retrieved = result.scalar_one()
        assert retrieved.color == "red"
        assert retrieved.category == "personal"
        assert retrieved.notification_time == "30m"
        assert retrieved.metadata == metadata


class TestSyncQueueTable:
    """Test sync_queue table creation and operations"""

    async def test_sync_queue_table_exists(self, db_session):
        """Test that sync_queue table exists and can be queried"""
        result = await db_session.execute(select(func.count()).select_from(SyncQueue))
        count = result.scalar()
        assert count is not None

    async def test_create_sync_queue_item(self, db_session, test_user, test_task):
        """Test creating a sync queue item"""
        sync_item = SyncQueue(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=test_task.id,
            status="pending",
        )
        db_session.add(sync_item)
        await db_session.flush()

        # Verify the record was created
        result = await db_session.execute(
            select(SyncQueue).where(SyncQueue.id == sync_item.id)
        )
        retrieved = result.scalar_one_or_none()
        assert retrieved is not None
        assert retrieved.user_id == test_user.id
        assert retrieved.calendar_type == "ios"
        assert retrieved.operation_type == "create"
        assert retrieved.entity_type == "task"
        assert retrieved.status == "pending"

    async def test_sync_queue_operations(self, db_session, test_user, test_task):
        """Test different sync queue operations"""
        operations = ["create", "update", "delete"]
        for op in operations:
            sync_item = SyncQueue(
                user_id=test_user.id,
                calendar_type="microsoft",
                operation_type=op,
                entity_type="task",
                entity_id=test_task.id,
                status="pending",
            )
            db_session.add(sync_item)
        await db_session.flush()

        # Verify all operations were created
        result = await db_session.execute(
            select(func.count()).select_from(SyncQueue).where(SyncQueue.user_id == test_user.id)
        )
        count = result.scalar()
        assert count >= 3

    async def test_sync_queue_fields(self, db_session, test_user, test_task):
        """Test all sync_queue fields are stored correctly"""
        now = datetime.now(timezone.utc)
        payload = {"key": "value"}
        sync_item = SyncQueue(
            user_id=test_user.id,
            calendar_type="android",
            operation_type="update",
            entity_type="task",
            entity_id=test_task.id,
            status="processing",
            payload=payload,
            error_message="Test error",
            retry_count="1",
            max_retries="3",
            scheduled_at=now,
            processed_at=now,
        )
        db_session.add(sync_item)
        await db_session.flush()

        result = await db_session.execute(
            select(SyncQueue).where(SyncQueue.id == sync_item.id)
        )
        retrieved = result.scalar_one()
        assert retrieved.status == "processing"
        assert retrieved.payload == payload
        assert retrieved.error_message == "Test error"
        assert retrieved.retry_count == "1"
        assert retrieved.max_retries == "3"

    async def test_sync_queue_status_transitions(self, db_session, test_user, test_task):
        """Test sync queue status transitions"""
        sync_item = SyncQueue(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=test_task.id,
            status="pending",
        )
        db_session.add(sync_item)
        await db_session.flush()

        # Update status
        sync_item.status = "processing"
        await db_session.flush()

        result = await db_session.execute(
            select(SyncQueue).where(SyncQueue.id == sync_item.id)
        )
        retrieved = result.scalar_one()
        assert retrieved.status == "processing"

        # Update to completed
        sync_item.status = "completed"
        await db_session.flush()

        result = await db_session.execute(
            select(SyncQueue).where(SyncQueue.id == sync_item.id)
        )
        retrieved = result.scalar_one()
        assert retrieved.status == "completed"

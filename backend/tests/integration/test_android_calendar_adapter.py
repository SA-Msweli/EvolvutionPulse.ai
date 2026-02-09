"""Integration tests for Android Calendar Adapter

These tests use the real Docker PostgreSQL database to validate Android calendar sync operations.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Tests validate Requirements: 3.1, 3.2, 3.3, 3.4, 3.5
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.adapters.android_calendar_adapter import AndroidCalendarAdapter
from app.services.user_service import UserService
from app.services.goal_service import GoalService
from app.services.plan_service import PlanService
from app.services.task_service import TaskService
from app.repositories.calendar_sync_repository import CalendarSyncRepository
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.schemas.goal import GoalCreate
from app.schemas.task import TaskCreate, TaskUpdate
from app.utils.database import db_manager


@pytest.fixture(scope="session", autouse=True)
async def initialize_db():
    """Initialize database connection for all tests
    
    NOTE: This fixture is deprecated. Use the db_session fixture from conftest.py instead.
    The db_session fixture properly creates and drops tables for each test.
    """
    # This fixture is kept for backward compatibility but does nothing
    # The real database initialization happens in conftest.py's db_session fixture
    yield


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
async def android_adapter(db_session):
    """Create an Android calendar adapter instance with real database"""
    return AndroidCalendarAdapter(db_session)


@pytest.fixture
async def calendar_sync_repo(db_session):
    """Create a calendar sync repository instance"""
    return CalendarSyncRepository(db_session)


@pytest.fixture
async def calendar_event_repo(db_session):
    """Create a calendar event repository instance"""
    return CalendarEventRepository(db_session)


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
        title="Test Goal",
        description="Test goal for Android calendar testing",
        category="education",
        priority="high",
        deadline=datetime.now(timezone.utc) + timedelta(days=90),
    )
    goal = await goal_service.create_goal(test_user.id, goal_data)
    yield goal


@pytest.fixture
async def test_plan(test_user, test_goal, db_session):
    """Create a test plan directly in the database
    
    For testing purposes, we create a plan directly in the database
    without relying on the Gemini API, which may be rate-limited.
    This ensures tests are reliable and don't depend on external API quotas.
    """
    from app.models.plan import Plan
    from datetime import datetime, timezone
    from uuid import uuid4
    
    # Create a plan directly in the database
    plan = Plan(
        id=uuid4(),
        user_id=test_user.id,
        goal_id=test_goal.id,
        title="Test Plan",
        description="Test plan for calendar integration",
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
                "name": "Milestone 1",
                "date": "2026-03-10"
            }
        ],
        estimated_duration_days=90,
        difficulty_level="medium",
        status="draft",
        version=1,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )
    
    # Add to session and commit
    db_session.add(plan)
    await db_session.commit()
    
    # Refresh to ensure it's in the current session
    await db_session.refresh(plan)
    
    yield plan


@pytest.fixture
async def test_task(test_user, test_plan, db_session):
    """Create a test task directly in the database"""
    from app.models.task import Task
    from datetime import datetime, timezone, timedelta
    from uuid import uuid4
    
    # Create a task directly in the database
    task = Task(
        id=uuid4(),
        plan_id=test_plan.id,
        user_id=test_user.id,
        title="Test Task",
        description="Test task for Android calendar sync",
        priority="high",
        due_date=datetime.now(timezone.utc) + timedelta(days=7),
        estimated_duration_hours=2,
        status="pending",
    )
    
    # Add to session and commit
    db_session.add(task)
    await db_session.commit()
    
    # Refresh to ensure it's in the current session
    await db_session.refresh(task)
    
    yield task


@pytest.fixture
async def test_calendar_sync(calendar_sync_repo, test_user):
    """Create a test calendar sync"""
    sync = await calendar_sync_repo.create_sync(
        user_id=test_user.id,
        calendar_type="android",
        enabled=True,
        external_calendar_id="com.google.android.calendar",
    )
    yield sync


class TestAndroidCalendarAdapterCreateEvent:
    """Test Android Calendar Adapter create event functionality
    
    Requirement: 3.2 - WHEN a task is created, THE System SHALL create a calendar event
    """

    async def test_create_event_success(
        self,
        android_adapter,
        test_task,
        test_calendar_sync,
        test_user,
        calendar_event_repo,
    ):
        """Test successful calendar event creation"""
        # Create event
        event = await android_adapter.create_event(
            task=test_task,
            calendar_sync=test_calendar_sync,
            user_id=test_user.id,
        )

        # Verify event was created
        assert event is not None
        assert event.task_id == test_task.id
        assert event.user_id == test_user.id
        assert event.calendar_sync_id == test_calendar_sync.id
        assert event.title == test_task.title
        assert event.description == test_task.description
        assert event.is_synced == "synced"

        # Verify event is in database
        db_event = await calendar_event_repo.get_by_id(event.id)
        assert db_event is not None
        assert db_event.external_event_id.startswith(f"{test_task.id}_android_")

    async def test_create_event_with_disabled_sync(
        self,
        android_adapter,
        test_task,
        test_calendar_sync,
        test_user,
        calendar_sync_repo,
    ):
        """Test event creation fails when sync is disabled"""
        # Disable sync
        await calendar_sync_repo.disable_sync(test_calendar_sync.id)

        # Attempt to create event
        with pytest.raises(ValueError, match="Calendar sync is disabled"):
            await android_adapter.create_event(
                task=test_task,
                calendar_sync=test_calendar_sync,
                user_id=test_user.id,
            )

    async def test_create_event_with_none_task(
        self,
        android_adapter,
        test_calendar_sync,
        test_user,
    ):
        """Test event creation fails with None task"""
        with pytest.raises(ValueError, match="Task cannot be None"):
            await android_adapter.create_event(
                task=None,
                calendar_sync=test_calendar_sync,
                user_id=test_user.id,
            )

    async def test_create_event_with_none_sync(
        self,
        android_adapter,
        test_task,
        test_user,
    ):
        """Test event creation fails with None calendar sync"""
        with pytest.raises(ValueError, match="Calendar sync cannot be None"):
            await android_adapter.create_event(
                task=test_task,
                calendar_sync=None,
                user_id=test_user.id,
            )


class TestAndroidCalendarAdapterUpdateEvent:
    """Test Android Calendar Adapter update event functionality
    
    Requirement: 3.3 - WHEN a task is updated, THE System SHALL update the calendar event
    """

    async def test_update_event_success(
        self,
        android_adapter,
        test_task,
        test_calendar_sync,
        test_user,
        calendar_event_repo,
    ):
        """Test successful calendar event update"""
        # Create initial event
        event = await android_adapter.create_event(
            task=test_task,
            calendar_sync=test_calendar_sync,
            user_id=test_user.id,
        )

        # Update task
        test_task.title = "Updated Task Title"
        test_task.description = "Updated description"

        # Update event
        updated_event = await android_adapter.update_event(
            task=test_task,
            event=event,
        )

        # Verify event was updated
        assert updated_event is not None
        assert updated_event.title == "Updated Task Title"
        assert updated_event.description == "Updated description"
        assert updated_event.is_synced == "synced"

        # Verify update is in database
        db_event = await calendar_event_repo.get_by_id(updated_event.id)
        assert db_event.title == "Updated Task Title"

    async def test_update_event_with_none_task(
        self,
        android_adapter,
        test_task,
        test_calendar_sync,
        test_user,
    ):
        """Test event update fails with None task"""
        # Create initial event
        event = await android_adapter.create_event(
            task=test_task,
            calendar_sync=test_calendar_sync,
            user_id=test_user.id,
        )

        with pytest.raises(ValueError, match="Task cannot be None"):
            await android_adapter.update_event(task=None, event=event)

    async def test_update_event_with_none_event(
        self,
        android_adapter,
        test_task,
    ):
        """Test event update fails with None event"""
        with pytest.raises(ValueError, match="Calendar event cannot be None"):
            await android_adapter.update_event(task=test_task, event=None)


class TestAndroidCalendarAdapterDeleteEvent:
    """Test Android Calendar Adapter delete event functionality
    
    Requirement: 3.5 - WHEN a task is deleted, THE System SHALL delete the calendar event
    """

    async def test_delete_event_success(
        self,
        android_adapter,
        test_task,
        test_calendar_sync,
        test_user,
        calendar_event_repo,
    ):
        """Test successful calendar event deletion"""
        # Create event
        event = await android_adapter.create_event(
            task=test_task,
            calendar_sync=test_calendar_sync,
            user_id=test_user.id,
        )

        # Delete event
        success = await android_adapter.delete_event(event=event)

        # Verify deletion was successful
        assert success is True

        # Verify event is deleted from database
        db_event = await calendar_event_repo.get_by_id(event.id)
        assert db_event is None

    async def test_delete_event_with_none_event(
        self,
        android_adapter,
    ):
        """Test event deletion fails with None event"""
        with pytest.raises(ValueError, match="Calendar event cannot be None"):
            await android_adapter.delete_event(event=None)


class TestAndroidCalendarAdapterMarkEventAsDone:
    """Test Android Calendar Adapter mark event as done functionality
    
    Requirement: 3.4 - WHEN a task is completed, THE System SHALL mark the calendar event as done
    """

    async def test_mark_event_as_done_success(
        self,
        android_adapter,
        test_task,
        test_calendar_sync,
        test_user,
        calendar_event_repo,
    ):
        """Test successful marking of calendar event as done"""
        # Create event
        event = await android_adapter.create_event(
            task=test_task,
            calendar_sync=test_calendar_sync,
            user_id=test_user.id,
        )

        # Mark task as completed
        test_task.status = "completed"
        test_task.completed_at = datetime.now(timezone.utc)

        # Mark event as done
        updated_event = await android_adapter.mark_event_as_done(
            event=event,
            task=test_task,
        )

        # Verify event was marked as done
        assert updated_event is not None
        assert updated_event.is_synced == "completed"

        # Verify update is in database
        db_event = await calendar_event_repo.get_by_id(updated_event.id)
        assert db_event.is_synced == "completed"

    async def test_mark_event_as_done_with_none_event(
        self,
        android_adapter,
        test_task,
    ):
        """Test marking event as done fails with None event"""
        with pytest.raises(ValueError, match="Calendar event cannot be None"):
            await android_adapter.mark_event_as_done(event=None, task=test_task)

    async def test_mark_event_as_done_with_none_task(
        self,
        android_adapter,
        test_task,
        test_calendar_sync,
        test_user,
    ):
        """Test marking event as done fails with None task"""
        # Create event
        event = await android_adapter.create_event(
            task=test_task,
            calendar_sync=test_calendar_sync,
            user_id=test_user.id,
        )

        with pytest.raises(ValueError, match="Task cannot be None"):
            await android_adapter.mark_event_as_done(event=event, task=None)


class TestAndroidCalendarAdapterFetchEvents:
    """Test Android Calendar Adapter fetch events functionality"""

    async def test_fetch_events_success(
        self,
        android_adapter,
        test_task,
        test_calendar_sync,
        test_user,
    ):
        """Test successful fetching of calendar events"""
        # Create multiple events
        event1 = await android_adapter.create_event(
            task=test_task,
            calendar_sync=test_calendar_sync,
            user_id=test_user.id,
        )

        # Fetch events
        events = await android_adapter.fetch_events(
            user_id=test_user.id,
            calendar_sync=test_calendar_sync,
        )

        # Verify events were fetched
        assert len(events) >= 1
        assert any(e.id == event1.id for e in events)

    async def test_fetch_events_with_none_user_id(
        self,
        android_adapter,
        test_calendar_sync,
    ):
        """Test fetching events fails with None user ID"""
        with pytest.raises(ValueError, match="User ID cannot be None"):
            await android_adapter.fetch_events(
                user_id=None,
                calendar_sync=test_calendar_sync,
            )

    async def test_fetch_events_with_none_sync(
        self,
        android_adapter,
        test_user,
    ):
        """Test fetching events fails with None calendar sync"""
        with pytest.raises(ValueError, match="Calendar sync cannot be None"):
            await android_adapter.fetch_events(
                user_id=test_user.id,
                calendar_sync=None,
            )


class TestAndroidCalendarAdapterSyncTaskToCalendar:
    """Test Android Calendar Adapter sync task to calendar functionality"""

    async def test_sync_task_to_calendar_creates_new_event(
        self,
        android_adapter,
        test_task,
        test_calendar_sync,
        test_user,
        calendar_event_repo,
    ):
        """Test syncing task creates new calendar event"""
        # Sync task to calendar
        event = await android_adapter.sync_task_to_calendar(
            task_id=test_task.id,
            user_id=test_user.id,
            calendar_sync=test_calendar_sync,
        )

        # Verify event was created
        assert event is not None
        assert event.task_id == test_task.id

        # Verify event is in database
        db_event = await calendar_event_repo.get_by_task_id(test_task.id)
        assert db_event is not None

    async def test_sync_task_to_calendar_updates_existing_event(
        self,
        android_adapter,
        test_task,
        test_calendar_sync,
        test_user,
    ):
        """Test syncing task updates existing calendar event"""
        # Create initial event
        event1 = await android_adapter.create_event(
            task=test_task,
            calendar_sync=test_calendar_sync,
            user_id=test_user.id,
        )

        # Update task
        test_task.title = "Updated Task"

        # Sync task to calendar
        event2 = await android_adapter.sync_task_to_calendar(
            task_id=test_task.id,
            user_id=test_user.id,
            calendar_sync=test_calendar_sync,
        )

        # Verify same event was updated
        assert event2.id == event1.id
        assert event2.title == "Updated Task"

    async def test_sync_task_to_calendar_with_invalid_task(
        self,
        android_adapter,
        test_calendar_sync,
        test_user,
    ):
        """Test syncing invalid task fails"""
        with pytest.raises(ValueError, match="Task .* not found"):
            await android_adapter.sync_task_to_calendar(
                task_id=uuid4(),
                user_id=test_user.id,
                calendar_sync=test_calendar_sync,
            )


class TestAndroidCalendarAdapterSyncCompletedTask:
    """Test Android Calendar Adapter sync completed task functionality"""

    async def test_sync_completed_task_to_calendar(
        self,
        android_adapter,
        test_task,
        test_calendar_sync,
        test_user,
        calendar_event_repo,
    ):
        """Test syncing completed task marks event as done"""
        # Create event
        event = await android_adapter.create_event(
            task=test_task,
            calendar_sync=test_calendar_sync,
            user_id=test_user.id,
        )

        # Mark task as completed
        test_task.status = "completed"
        test_task.completed_at = datetime.now(timezone.utc)

        # Sync completed task
        updated_event = await android_adapter.sync_completed_task_to_calendar(
            task_id=test_task.id,
            user_id=test_user.id,
        )

        # Verify event was marked as done
        assert updated_event is not None
        assert updated_event.is_synced == "completed"

        # Verify update is in database
        db_event = await calendar_event_repo.get_by_id(updated_event.id)
        assert db_event.is_synced == "completed"


class TestAndroidCalendarAdapterSyncDeletedTask:
    """Test Android Calendar Adapter sync deleted task functionality"""

    async def test_sync_deleted_task_to_calendar(
        self,
        android_adapter,
        test_task,
        test_calendar_sync,
        test_user,
        calendar_event_repo,
    ):
        """Test syncing deleted task deletes calendar event"""
        # Create event
        event = await android_adapter.create_event(
            task=test_task,
            calendar_sync=test_calendar_sync,
            user_id=test_user.id,
        )

        # Sync deleted task
        success = await android_adapter.sync_deleted_task_to_calendar(
            task_id=test_task.id,
        )

        # Verify deletion was successful
        assert success is True

        # Verify event is deleted from database
        db_event = await calendar_event_repo.get_by_id(event.id)
        assert db_event is None


class TestAndroidCalendarAdapterGetSyncStatus:
    """Test Android Calendar Adapter get sync status functionality"""

    async def test_get_sync_status_enabled(
        self,
        android_adapter,
        test_user,
        test_calendar_sync,
    ):
        """Test getting sync status for enabled sync"""
        status = await android_adapter.get_sync_status(user_id=test_user.id)

        assert status is not None
        assert status["calendar_type"] == "android"
        assert status["enabled"] is True
        assert status["sync_status"] == "pending"

    async def test_get_sync_status_not_configured(
        self,
        android_adapter,
    ):
        """Test getting sync status for user with no sync configured"""
        status = await android_adapter.get_sync_status(user_id=uuid4())

        assert status is not None
        assert status["calendar_type"] == "android"
        assert status["enabled"] is False
        assert status["sync_status"] == "not_configured"

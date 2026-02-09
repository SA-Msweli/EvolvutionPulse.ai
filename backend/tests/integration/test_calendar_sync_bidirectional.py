"""Integration tests for bi-directional calendar sync

These tests use the real Docker PostgreSQL database to validate bi-directional sync operations.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Tests cover:
- Calendar event completion → task completion (Req 4.1)
- Calendar event update → task update (Req 4.2)
- Calendar event deletion → task deletion (Req 4.3)
- Calendar event creation with metadata → task creation (Req 4.4)
- Conflict resolution (Req 4.5)
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.services.calendar_sync_manager import CalendarSyncManager
from app.services.user_service import UserService
from app.services.goal_service import GoalService
from app.services.plan_service import PlanService
from app.services.task_service import TaskService
from app.schemas.goal import GoalCreate
from app.schemas.task import TaskCreate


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
async def calendar_sync_manager(db_session):
    """Create a calendar sync manager instance with real database"""
    return CalendarSyncManager(db_session)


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
        description="Test goal for calendar sync testing",
        category="education",
        priority="high",
        deadline=datetime.now(timezone.utc) + timedelta(days=90),
    )
    goal = await goal_service.create_goal(test_user.id, goal_data)
    yield goal


@pytest.fixture
async def test_plan(test_user, test_goal, db_session):
    """Create a test plan - uses same db_session as test"""
    from app.models.plan import Plan
    
    plan = Plan(
        id=uuid4(),
        goal_id=test_goal.id,
        user_id=test_user.id,
        title="Test Plan",
        description="Test plan for calendar sync",
        estimated_duration_days=30,
        difficulty_level="medium",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db_session.add(plan)
    await db_session.flush()  # Flush to get the ID, but don't commit yet
    yield plan


@pytest.fixture
async def test_task(test_user, test_plan, db_session):
    """Create a test task - uses same db_session as test_plan"""
    from app.models.task import Task
    
    task = Task(
        id=uuid4(),
        plan_id=test_plan.id,
        user_id=test_user.id,
        title="Test Task",
        description="Test task for calendar sync",
        priority="high",
        due_date=datetime.now(timezone.utc) + timedelta(days=7),
        estimated_duration_hours=2,
        status="pending",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db_session.add(task)
    await db_session.flush()  # Flush to get the ID
    yield task


@pytest.fixture
async def test_calendar_sync(calendar_sync_manager, test_user, db_session):
    """Create a test calendar sync"""
    sync = await calendar_sync_manager.enable_calendar_sync(
        test_user.id,
        "ios",
        external_calendar_id="test-calendar-123",
    )
    yield sync
    # Cleanup
    try:
        await calendar_sync_manager.disable_calendar_sync(test_user.id, "ios")
    except Exception:
        pass


class TestCalendarEventCompletion:
    """Tests for calendar event completion → task completion (Req 4.1)"""

    @pytest.mark.asyncio
    async def test_sync_calendar_event_completion_marks_task_complete(
        self,
        calendar_sync_manager,
        test_user,
        test_task,
        test_calendar_sync,
        db_session,
    ):
        """Test that marking calendar event as done marks task as completed"""
        # Create calendar event for task
        from app.models.calendar_event import CalendarEvent
        
        event = CalendarEvent(
            id=uuid4(),
            task_id=test_task.id,
            user_id=test_user.id,
            calendar_sync_id=test_calendar_sync.id,
            external_event_id=f"event-{test_task.id}",
            title=test_task.title,
            description=test_task.description,
            start_time=test_task.due_date,
            end_time=test_task.due_date,
            event_metadata={"completed": False},
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        db_session.add(event)
        await db_session.flush()

        # Sync completion status
        updated_task = await calendar_sync_manager.sync_calendar_event_completion(
            event.id, test_user.id, is_completed=True
        )

        # Assert task is marked as completed
        assert updated_task is not None
        assert updated_task.status == "completed"
        assert updated_task.completed_at is not None

    @pytest.mark.asyncio
    async def test_sync_calendar_event_completion_marks_task_pending(
        self,
        calendar_sync_manager,
        test_user,
        test_task,
        test_calendar_sync,
        db_session,
    ):
        """Test that unmarking calendar event as done marks task as pending"""
        from app.models.calendar_event import CalendarEvent
        
        # Mark task as completed first
        test_task.status = "completed"
        test_task.completed_at = datetime.now(timezone.utc)
        await db_session.flush()

        # Create calendar event for task
        event = CalendarEvent(
            id=uuid4(),
            task_id=test_task.id,
            user_id=test_user.id,
            calendar_sync_id=test_calendar_sync.id,
            external_event_id=f"event-{test_task.id}",
            title=test_task.title,
            description=test_task.description,
            start_time=test_task.due_date,
            end_time=test_task.due_date,
            event_metadata={"completed": True},
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        db_session.add(event)
        await db_session.flush()

        # Sync completion status (mark as not completed)
        updated_task = await calendar_sync_manager.sync_calendar_event_completion(
            event.id, test_user.id, is_completed=False
        )

        # Assert task is marked as pending
        assert updated_task is not None
        assert updated_task.status == "pending"
        assert updated_task.completed_at is None


class TestCalendarEventUpdate:
    """Tests for calendar event update → task update (Req 4.2)"""

    @pytest.mark.asyncio
    async def test_sync_from_calendar_updates_task_title(
        self,
        calendar_sync_manager,
        test_user,
        test_task,
        test_calendar_sync,
        db_session,
    ):
        """Test that updating calendar event title updates task title"""
        from app.models.calendar_event import CalendarEvent
        
        # Create calendar event for task
        event = CalendarEvent(
            id=uuid4(),
            task_id=test_task.id,
            user_id=test_user.id,
            calendar_sync_id=test_calendar_sync.id,
            external_event_id=f"event-{test_task.id}",
            title="Updated Event Title",
            description=test_task.description,
            start_time=test_task.due_date,
            end_time=test_task.due_date,
            event_metadata={"completed": False},
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        db_session.add(event)
        await db_session.flush()

        # Sync from calendar
        updated_tasks = await calendar_sync_manager.sync_from_calendar("ios", test_user.id)

        # Assert task title is updated
        assert len(updated_tasks) > 0
        updated_task = next((t for t in updated_tasks if t.id == test_task.id), None)
        assert updated_task is not None
        assert updated_task.title == "Updated Event Title"

    @pytest.mark.asyncio
    async def test_sync_from_calendar_updates_task_due_date(
        self,
        calendar_sync_manager,
        test_user,
        test_task,
        test_calendar_sync,
        db_session,
    ):
        """Test that updating calendar event due date updates task due date"""
        from app.models.calendar_event import CalendarEvent
        
        new_due_date = datetime.now(timezone.utc) + timedelta(days=14)
        
        # Create calendar event for task
        event = CalendarEvent(
            id=uuid4(),
            task_id=test_task.id,
            user_id=test_user.id,
            calendar_sync_id=test_calendar_sync.id,
            external_event_id=f"event-{test_task.id}",
            title=test_task.title,
            description=test_task.description,
            start_time=new_due_date,
            end_time=new_due_date,
            event_metadata={"completed": False},
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        db_session.add(event)
        await db_session.flush()

        # Sync from calendar
        updated_tasks = await calendar_sync_manager.sync_from_calendar("ios", test_user.id)

        # Assert task due date is updated
        assert len(updated_tasks) > 0
        updated_task = next((t for t in updated_tasks if t.id == test_task.id), None)
        assert updated_task is not None
        assert updated_task.due_date == new_due_date


class TestCalendarEventDeletion:
    """Tests for calendar event deletion → task deletion (Req 4.3)"""

    @pytest.mark.asyncio
    async def test_handle_calendar_event_deletion_deletes_task(
        self,
        calendar_sync_manager,
        test_user,
        test_task,
        test_calendar_sync,
        db_session,
    ):
        """Test that deleting calendar event deletes corresponding task"""
        from app.models.calendar_event import CalendarEvent
        
        # Create calendar event for task
        event = CalendarEvent(
            id=uuid4(),
            task_id=test_task.id,
            user_id=test_user.id,
            calendar_sync_id=test_calendar_sync.id,
            external_event_id=f"event-{test_task.id}",
            title=test_task.title,
            description=test_task.description,
            start_time=test_task.due_date,
            end_time=test_task.due_date,
            event_metadata={"completed": False},
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        db_session.add(event)
        await db_session.flush()

        # Handle event deletion
        result = await calendar_sync_manager.handle_calendar_event_deletion(
            event.id, test_user.id
        )

        # Assert task was deleted
        assert result is True


class TestCalendarEventCreation:
    """Tests for calendar event creation with metadata → task creation (Req 4.4)"""

    @pytest.mark.asyncio
    async def test_handle_calendar_event_creation_creates_task(
        self,
        calendar_sync_manager,
        test_user,
        test_plan,
        test_calendar_sync,
    ):
        """Test that creating calendar event with metadata creates task"""
        event_title = "New Calendar Event"
        event_description = "Event created from calendar"
        event_start_time = datetime.now(timezone.utc) + timedelta(days=5)

        # Handle event creation
        created_task = await calendar_sync_manager.handle_calendar_event_creation(
            calendar_type="ios",
            user_id=test_user.id,
            external_event_id=f"external-event-{uuid4()}",
            title=event_title,
            description=event_description,
            start_time=event_start_time,
            end_time=event_start_time,
            event_metadata={
                "task_metadata": {
                    "priority": "high",
                    "estimated_duration_hours": 3,
                }
            },
            plan_id=test_plan.id,
        )

        # Assert task was created
        assert created_task is not None
        assert created_task.title == event_title
        assert created_task.description == event_description
        assert created_task.due_date == event_start_time
        assert created_task.priority == "high"


class TestConflictResolution:
    """Tests for conflict resolution (Req 4.5)"""

    @pytest.mark.asyncio
    async def test_handle_conflict_last_write_wins_task_newer(
        self,
        calendar_sync_manager,
        test_user,
        test_task,
        test_calendar_sync,
        db_session,
    ):
        """Test conflict resolution with last-write-wins (task newer)"""
        from app.models.calendar_event import CalendarEvent
        
        # Create calendar event (older)
        event = CalendarEvent(
            id=uuid4(),
            task_id=test_task.id,
            user_id=test_user.id,
            calendar_sync_id=test_calendar_sync.id,
            external_event_id=f"event-{test_task.id}",
            title="Old Event Title",
            description="Old description",
            start_time=datetime.now(timezone.utc) + timedelta(days=1),
            end_time=datetime.now(timezone.utc) + timedelta(days=1),
            event_metadata={"completed": False},
            created_at=datetime.now(timezone.utc) - timedelta(hours=1),
            updated_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        db_session.add(event)
        await db_session.flush()

        # Update task (make it newer)
        test_task.title = "New Task Title"
        test_task.description = "New description"
        test_task.updated_at = datetime.now(timezone.utc)
        await db_session.flush()

        # Handle conflict
        resolved_task = await calendar_sync_manager.handle_conflict(
            test_task.id, event.id, "last-write-wins"
        )

        # Assert task data is preserved (task is newer)
        assert resolved_task.title == "New Task Title"
        assert resolved_task.description == "New description"

    @pytest.mark.asyncio
    async def test_handle_conflict_task_priority(
        self,
        calendar_sync_manager,
        test_user,
        test_task,
        test_calendar_sync,
        db_session,
    ):
        """Test conflict resolution with task-priority strategy"""
        from app.models.calendar_event import CalendarEvent
        
        # Create calendar event
        event = CalendarEvent(
            id=uuid4(),
            task_id=test_task.id,
            user_id=test_user.id,
            calendar_sync_id=test_calendar_sync.id,
            external_event_id=f"event-{test_task.id}",
            title="Event Title",
            description="Event description",
            start_time=datetime.now(timezone.utc) + timedelta(days=1),
            end_time=datetime.now(timezone.utc) + timedelta(days=1),
            event_metadata={"completed": False},
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        db_session.add(event)
        await db_session.flush()

        # Handle conflict with task-priority
        resolved_task = await calendar_sync_manager.handle_conflict(
            test_task.id, event.id, "task-priority"
        )

        # Assert task data is used
        assert resolved_task.title == test_task.title
        assert resolved_task.description == test_task.description

    @pytest.mark.asyncio
    async def test_handle_conflict_calendar_priority(
        self,
        calendar_sync_manager,
        test_user,
        test_task,
        test_calendar_sync,
        db_session,
    ):
        """Test conflict resolution with calendar-priority strategy"""
        from app.models.calendar_event import CalendarEvent
        
        # Create calendar event
        event = CalendarEvent(
            id=uuid4(),
            task_id=test_task.id,
            user_id=test_user.id,
            calendar_sync_id=test_calendar_sync.id,
            external_event_id=f"event-{test_task.id}",
            title="Calendar Event Title",
            description="Calendar event description",
            start_time=datetime.now(timezone.utc) + timedelta(days=1),
            end_time=datetime.now(timezone.utc) + timedelta(days=1),
            event_metadata={"completed": False},
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        db_session.add(event)
        await db_session.flush()

        # Handle conflict with calendar-priority
        resolved_task = await calendar_sync_manager.handle_conflict(
            test_task.id, event.id, "calendar-priority"
        )

        # Assert calendar event data is used
        assert resolved_task.title == "Calendar Event Title"
        assert resolved_task.description == "Calendar event description"

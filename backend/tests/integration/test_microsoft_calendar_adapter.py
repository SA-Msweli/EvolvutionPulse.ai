"""Integration tests for Microsoft Calendar Adapter

These tests use the real Docker PostgreSQL database to validate Microsoft Outlook calendar sync operations.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Tests validate Requirements: 2.1, 2.2, 2.3, 2.4, 2.5
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from unittest.mock import AsyncMock, patch, MagicMock

from app.adapters.microsoft_calendar_adapter import MicrosoftCalendarAdapter
from app.services.user_service import UserService
from app.services.goal_service import GoalService
from app.services.plan_service import PlanService
from app.services.task_service import TaskService
from app.repositories.calendar_sync_repository import CalendarSyncRepository
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.schemas.goal import GoalCreate
from app.schemas.task import TaskCreate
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
async def microsoft_adapter(db_session):
    """Create a Microsoft calendar adapter instance with real database"""
    return MicrosoftCalendarAdapter(
        db_session,
        client_id="test-client-id",
        client_secret="test-client-secret"
    )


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
        description="Test goal for Microsoft calendar testing",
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
        description="Test task for Microsoft calendar sync",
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
    """Create a test calendar sync with authentication token"""
    sync = await calendar_sync_repo.create_sync(
        user_id=test_user.id,
        calendar_type="microsoft",
        enabled=True,
        external_calendar_id="calendar@outlook.com",
        auth_token="test-access-token",
        auth_token_expiry=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    yield sync


class TestMicrosoftCalendarAdapterAuthenticate:
    """Test Microsoft Calendar Adapter OAuth authentication functionality
    
    Requirement: 2.1 - WHEN a user enables Microsoft calendar sync, THE System SHALL authenticate with Microsoft
    """

    @patch('app.adapters.microsoft_calendar_adapter.httpx.AsyncClient.post')
    async def test_authenticate_success(
        self,
        mock_post,
        microsoft_adapter,
        test_user,
        calendar_sync_repo,
    ):
        """Test successful Microsoft OAuth authentication"""
        # Mock Microsoft token response
        mock_response = AsyncMock()
        mock_response.status_code = 200
        # json() is a synchronous method, not async
        mock_response.json = MagicMock(return_value={
            "access_token": "test-access-token",
            "expires_in": 3600,
            "token_type": "Bearer",
        })
        mock_post.return_value = mock_response

        # Authenticate
        calendar_sync = await microsoft_adapter.authenticate(
            user_id=test_user.id,
            auth_code="test-auth-code",
            redirect_uri="http://localhost:3000/callback",
        )

        # Verify authentication was successful
        assert calendar_sync is not None
        assert calendar_sync.user_id == test_user.id
        assert calendar_sync.calendar_type == "microsoft"
        assert calendar_sync.enabled is True
        assert calendar_sync.auth_token == "test-access-token"

        # Verify sync is in database
        db_sync = await calendar_sync_repo.get_by_user_and_type(
            test_user.id, "microsoft"
        )
        assert db_sync is not None
        assert db_sync.auth_token == "test-access-token"

    @patch('app.adapters.microsoft_calendar_adapter.httpx.AsyncClient.post')
    async def test_authenticate_failure(
        self,
        mock_post,
        microsoft_adapter,
        test_user,
    ):
        """Test Microsoft OAuth authentication failure"""
        # Mock Microsoft error response
        mock_response = AsyncMock()
        mock_response.status_code = 400
        # json() is a synchronous method, not async
        mock_response.json = MagicMock(return_value={
            "error": "invalid_grant",
            "error_description": "The provided authorization code is invalid",
        })
        mock_post.return_value = mock_response

        # Attempt to authenticate
        with pytest.raises(ValueError, match="Failed to authenticate with Microsoft"):
            await microsoft_adapter.authenticate(
                user_id=test_user.id,
                auth_code="invalid-auth-code",
                redirect_uri="http://localhost:3000/callback",
            )

    async def test_authenticate_with_empty_auth_code(
        self,
        microsoft_adapter,
        test_user,
    ):
        """Test authentication fails with empty auth code"""
        with pytest.raises(ValueError, match="Authorization code cannot be empty"):
            await microsoft_adapter.authenticate(
                user_id=test_user.id,
                auth_code="",
                redirect_uri="http://localhost:3000/callback",
            )

    async def test_authenticate_with_empty_redirect_uri(
        self,
        microsoft_adapter,
        test_user,
    ):
        """Test authentication fails with empty redirect URI"""
        with pytest.raises(ValueError, match="Redirect URI cannot be empty"):
            await microsoft_adapter.authenticate(
                user_id=test_user.id,
                auth_code="test-auth-code",
                redirect_uri="",
            )


class TestMicrosoftCalendarAdapterCreateEvent:
    """Test Microsoft Calendar Adapter create event functionality
    
    Requirement: 2.2 - WHEN a task is created, THE System SHALL create an Outlook event
    """

    @patch('app.adapters.microsoft_calendar_adapter.httpx.AsyncClient.post')
    async def test_create_event_success(
        self,
        mock_post,
        microsoft_adapter,
        test_task,
        test_calendar_sync,
        test_user,
        calendar_event_repo,
    ):
        """Test successful Outlook calendar event creation"""
        # Mock Microsoft Graph API response
        mock_response = MagicMock()
        mock_response.status_code = 201
        # json() is a synchronous method, not async
        mock_response.json = MagicMock(return_value={
            "id": "outlook-event-id-123",
            "subject": test_task.title,
        })
        mock_post.return_value = mock_response

        # Create event
        event = await microsoft_adapter.create_event(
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
        assert event.external_event_id == "outlook-event-id-123"
        assert event.is_synced == "synced"

        # Verify event is in database
        db_event = await calendar_event_repo.get_by_id(event.id)
        assert db_event is not None
        assert db_event.external_event_id == "outlook-event-id-123"

    @patch('app.adapters.microsoft_calendar_adapter.httpx.AsyncClient.post')
    async def test_create_event_api_failure(
        self,
        mock_post,
        microsoft_adapter,
        test_task,
        test_calendar_sync,
        test_user,
    ):
        """Test event creation fails when Microsoft API fails"""
        # Mock Microsoft Graph API error response
        mock_response = MagicMock()
        mock_response.status_code = 400
        # json() is a synchronous method, not async
        mock_response.json = MagicMock(return_value={
            "error": {
                "message": "Invalid request body"
            }
        })
        mock_post.return_value = mock_response

        # Attempt to create event
        with pytest.raises(ValueError, match="Failed to create Outlook event"):
            await microsoft_adapter.create_event(
                task=test_task,
                calendar_sync=test_calendar_sync,
                user_id=test_user.id,
            )

    async def test_create_event_with_disabled_sync(
        self,
        microsoft_adapter,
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
            await microsoft_adapter.create_event(
                task=test_task,
                calendar_sync=test_calendar_sync,
                user_id=test_user.id,
            )

    async def test_create_event_with_none_task(
        self,
        microsoft_adapter,
        test_calendar_sync,
        test_user,
    ):
        """Test event creation fails with None task"""
        with pytest.raises(ValueError, match="Task cannot be None"):
            await microsoft_adapter.create_event(
                task=None,
                calendar_sync=test_calendar_sync,
                user_id=test_user.id,
            )

    async def test_create_event_with_none_sync(
        self,
        microsoft_adapter,
        test_task,
        test_user,
    ):
        """Test event creation fails with None calendar sync"""
        with pytest.raises(ValueError, match="Calendar sync cannot be None"):
            await microsoft_adapter.create_event(
                task=test_task,
                calendar_sync=None,
                user_id=test_user.id,
            )


class TestMicrosoftCalendarAdapterUpdateEvent:
    """Test Microsoft Calendar Adapter update event functionality
    
    Requirement: 2.3 - WHEN a task is updated, THE System SHALL update the Outlook event
    """

    @patch('app.adapters.microsoft_calendar_adapter.httpx.AsyncClient.post')
    @patch('app.adapters.microsoft_calendar_adapter.httpx.AsyncClient.patch')
    async def test_update_event_success(
        self,
        mock_patch,
        mock_post,
        microsoft_adapter,
        test_task,
        test_calendar_sync,
        test_user,
        calendar_event_repo,
    ):
        """Test successful Outlook calendar event update"""
        # Mock create response
        mock_create_response = MagicMock()
        mock_create_response.status_code = 201
        mock_create_response.json = MagicMock(return_value={
            "id": "outlook-event-id-123",
        })
        mock_post.return_value = mock_create_response

        # Create initial event
        event = await microsoft_adapter.create_event(
            task=test_task,
            calendar_sync=test_calendar_sync,
            user_id=test_user.id,
        )

        # Mock update response
        mock_update_response = MagicMock()
        mock_update_response.status_code = 200
        mock_patch.return_value = mock_update_response

        # Update task
        test_task.title = "Updated Task Title"
        test_task.description = "Updated description"

        # Update event
        updated_event = await microsoft_adapter.update_event(
            task=test_task,
            event=event,
            calendar_sync=test_calendar_sync,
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
        microsoft_adapter,
        test_task,
        test_calendar_sync,
        test_user,
    ):
        """Test event update fails with None task"""
        # Create initial event (mock the API call)
        with patch('app.adapters.microsoft_calendar_adapter.httpx.AsyncClient.post') as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 201
            # json() is a synchronous method, not async
            mock_response.json = MagicMock(return_value={"id": "outlook-event-id-123"})
            mock_post.return_value = mock_response

            event = await microsoft_adapter.create_event(
                task=test_task,
                calendar_sync=test_calendar_sync,
                user_id=test_user.id,
            )

        with pytest.raises(ValueError, match="Task cannot be None"):
            await microsoft_adapter.update_event(
                task=None,
                event=event,
                calendar_sync=test_calendar_sync,
            )

    async def test_update_event_with_none_event(
        self,
        microsoft_adapter,
        test_task,
        test_calendar_sync,
    ):
        """Test event update fails with None event"""
        with pytest.raises(ValueError, match="Calendar event cannot be None"):
            await microsoft_adapter.update_event(
                task=test_task,
                event=None,
                calendar_sync=test_calendar_sync,
            )


class TestMicrosoftCalendarAdapterDeleteEvent:
    """Test Microsoft Calendar Adapter delete event functionality
    
    Requirement: 2.5 - WHEN a task is deleted, THE System SHALL delete the Outlook event
    """

    @patch('app.adapters.microsoft_calendar_adapter.httpx.AsyncClient.post')
    @patch('app.adapters.microsoft_calendar_adapter.httpx.AsyncClient.delete')
    async def test_delete_event_success(
        self,
        mock_delete,
        mock_post,
        microsoft_adapter,
        test_task,
        test_calendar_sync,
        test_user,
        calendar_event_repo,
    ):
        """Test successful Outlook calendar event deletion"""
        # Mock create response
        mock_create_response = MagicMock()
        mock_create_response.status_code = 201
        mock_create_response.json = MagicMock(return_value={
            "id": "outlook-event-id-123",
        })
        mock_post.return_value = mock_create_response

        # Create event
        event = await microsoft_adapter.create_event(
            task=test_task,
            calendar_sync=test_calendar_sync,
            user_id=test_user.id,
        )

        # Mock delete response
        mock_delete_response = MagicMock()
        mock_delete_response.status_code = 204
        mock_delete.return_value = mock_delete_response

        # Delete event
        success = await microsoft_adapter.delete_event(
            event=event,
            calendar_sync=test_calendar_sync,
        )

        # Verify deletion was successful
        assert success is True

        # Verify event is deleted from database
        db_event = await calendar_event_repo.get_by_id(event.id)
        assert db_event is None

    async def test_delete_event_with_none_event(
        self,
        microsoft_adapter,
        test_calendar_sync,
    ):
        """Test event deletion fails with None event"""
        with pytest.raises(ValueError, match="Calendar event cannot be None"):
            await microsoft_adapter.delete_event(
                event=None,
                calendar_sync=test_calendar_sync,
            )


class TestMicrosoftCalendarAdapterMarkEventAsDone:
    """Test Microsoft Calendar Adapter mark event as done functionality
    
    Requirement: 2.4 - WHEN a task is completed, THE System SHALL mark the Outlook event as done
    """

    @patch('app.adapters.microsoft_calendar_adapter.httpx.AsyncClient.post')
    @patch('app.adapters.microsoft_calendar_adapter.httpx.AsyncClient.patch')
    async def test_mark_event_as_done_success(
        self,
        mock_patch,
        mock_post,
        microsoft_adapter,
        test_task,
        test_calendar_sync,
        test_user,
        calendar_event_repo,
    ):
        """Test successful marking of Outlook calendar event as done"""
        # Mock create response
        mock_create_response = MagicMock()
        mock_create_response.status_code = 201
        mock_create_response.json.return_value = {
            "id": "outlook-event-id-123",
        }
        mock_post.return_value = mock_create_response

        # Create event
        event = await microsoft_adapter.create_event(
            task=test_task,
            calendar_sync=test_calendar_sync,
            user_id=test_user.id,
        )

        # Mock mark as done response
        mock_mark_response = MagicMock()
        mock_mark_response.status_code = 200
        mock_patch.return_value = mock_mark_response

        # Mark task as completed
        test_task.status = "completed"
        test_task.completed_at = datetime.now(timezone.utc)

        # Mark event as done
        updated_event = await microsoft_adapter.mark_event_as_done(
            event=event,
            task=test_task,
            calendar_sync=test_calendar_sync,
        )

        # Verify event was marked as done
        assert updated_event is not None
        assert updated_event.is_synced == "completed"

        # Verify update is in database
        db_event = await calendar_event_repo.get_by_id(updated_event.id)
        assert db_event.is_synced == "completed"

    async def test_mark_event_as_done_with_none_event(
        self,
        microsoft_adapter,
        test_task,
        test_calendar_sync,
    ):
        """Test marking event as done fails with None event"""
        with pytest.raises(ValueError, match="Calendar event cannot be None"):
            await microsoft_adapter.mark_event_as_done(
                event=None,
                task=test_task,
                calendar_sync=test_calendar_sync,
            )

    async def test_mark_event_as_done_with_none_task(
        self,
        microsoft_adapter,
        test_task,
        test_calendar_sync,
        test_user,
    ):
        """Test marking event as done fails with None task"""
        # Create event (mock the API call)
        with patch('app.adapters.microsoft_calendar_adapter.httpx.AsyncClient.post') as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 201
            # json() is a synchronous method, not async
            mock_response.json = MagicMock(return_value={"id": "outlook-event-id-123"})
            mock_post.return_value = mock_response

            event = await microsoft_adapter.create_event(
                task=test_task,
                calendar_sync=test_calendar_sync,
                user_id=test_user.id,
            )

        with pytest.raises(ValueError, match="Task cannot be None"):
            await microsoft_adapter.mark_event_as_done(
                event=event,
                task=None,
                calendar_sync=test_calendar_sync,
            )


class TestMicrosoftCalendarAdapterFetchEvents:
    """Test Microsoft Calendar Adapter fetch events functionality"""

    @patch('app.adapters.microsoft_calendar_adapter.httpx.AsyncClient.post')
    async def test_fetch_events_success(
        self,
        mock_post,
        microsoft_adapter,
        test_task,
        test_calendar_sync,
        test_user,
    ):
        """Test successful fetching of Outlook calendar events"""
        # Mock create response
        mock_response = AsyncMock()
        mock_response.status_code = 201
        # json() is a synchronous method, not async
        mock_response.json = MagicMock(return_value={
            "id": "outlook-event-id-123",
        })
        mock_post.return_value = mock_response

        # Create event
        event = await microsoft_adapter.create_event(
            task=test_task,
            calendar_sync=test_calendar_sync,
            user_id=test_user.id,
        )

        # Fetch events
        events = await microsoft_adapter.fetch_events(
            user_id=test_user.id,
            calendar_sync=test_calendar_sync,
        )

        # Verify events were fetched
        assert len(events) >= 1
        assert any(e.id == event.id for e in events)

    async def test_fetch_events_with_none_user_id(
        self,
        microsoft_adapter,
        test_calendar_sync,
    ):
        """Test fetching events fails with None user ID"""
        with pytest.raises(ValueError, match="User ID cannot be None"):
            await microsoft_adapter.fetch_events(
                user_id=None,
                calendar_sync=test_calendar_sync,
            )

    async def test_fetch_events_with_none_sync(
        self,
        microsoft_adapter,
        test_user,
    ):
        """Test fetching events fails with None calendar sync"""
        with pytest.raises(ValueError, match="Calendar sync cannot be None"):
            await microsoft_adapter.fetch_events(
                user_id=test_user.id,
                calendar_sync=None,
            )


class TestMicrosoftCalendarAdapterGetSyncStatus:
    """Test Microsoft Calendar Adapter get sync status functionality"""

    async def test_get_sync_status_enabled(
        self,
        microsoft_adapter,
        test_user,
        test_calendar_sync,
    ):
        """Test getting sync status for enabled sync"""
        status = await microsoft_adapter.get_sync_status(user_id=test_user.id)

        assert status is not None
        assert status["calendar_type"] == "microsoft"
        assert status["enabled"] is True
        assert status["sync_status"] == "pending"
        assert status["token_expired"] is False

    async def test_get_sync_status_not_configured(
        self,
        microsoft_adapter,
    ):
        """Test getting sync status for user with no sync configured"""
        status = await microsoft_adapter.get_sync_status(user_id=uuid4())

        assert status is not None
        assert status["calendar_type"] == "microsoft"
        assert status["enabled"] is False
        assert status["sync_status"] == "not_configured"

    async def test_get_sync_status_token_expired(
        self,
        microsoft_adapter,
        test_user,
        calendar_sync_repo,
    ):
        """Test getting sync status with expired token"""
        # Create sync with expired token
        sync = await calendar_sync_repo.create_sync(
            user_id=test_user.id,
            calendar_type="microsoft",
            enabled=True,
            auth_token="expired-token",
            auth_token_expiry=datetime.now(timezone.utc) - timedelta(hours=1),
        )

        status = await microsoft_adapter.get_sync_status(user_id=test_user.id)

        assert status is not None
        assert status["token_expired"] is True

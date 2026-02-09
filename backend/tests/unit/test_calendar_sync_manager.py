"""Unit tests for calendar sync manager service

These tests validate the core logic of calendar synchronization without database dependencies.
"""

import pytest
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.calendar_sync_manager import CalendarSyncManager
from app.models.calendar_sync import CalendarSync
from app.models.calendar_event import CalendarEvent
from app.models.sync_queue import SyncQueue
from app.models.task import Task


@pytest.fixture
def mock_db():
    """Create a mock database session"""
    return AsyncMock()


@pytest.fixture
def calendar_sync_manager(mock_db):
    """Create a calendar sync manager with mock database"""
    manager = CalendarSyncManager(mock_db)
    # Mock the repositories
    manager.calendar_sync_repo = AsyncMock()
    manager.calendar_event_repo = AsyncMock()
    manager.sync_queue_repo = AsyncMock()
    manager.task_repo = AsyncMock()
    return manager


class TestSyncToCalendar:
    """Tests for sync_to_calendar method"""

    @pytest.mark.asyncio
    async def test_sync_to_calendar_creates_new_event(self, calendar_sync_manager):
        """Test creating a new calendar event from task"""
        task_id = uuid4()
        user_id = uuid4()
        calendar_type = "ios"
        sync_id = uuid4()

        # Mock task
        task = MagicMock(spec=Task)
        task.id = task_id
        task.title = "Learn Spanish"
        task.description = "Become fluent"
        task.due_date = datetime.now(timezone.utc)

        # Mock calendar sync
        calendar_sync = MagicMock(spec=CalendarSync)
        calendar_sync.id = sync_id
        calendar_sync.enabled = True

        # Mock calendar event
        calendar_event = MagicMock(spec=CalendarEvent)
        calendar_event.id = uuid4()

        # Setup mocks
        calendar_sync_manager.task_repo.get_by_id = AsyncMock(return_value=task)
        calendar_sync_manager.calendar_sync_repo.get_by_user_and_type = AsyncMock(
            return_value=calendar_sync
        )
        calendar_sync_manager.calendar_event_repo.get_by_task_id = AsyncMock(return_value=None)
        calendar_sync_manager.calendar_event_repo.create_event = AsyncMock(
            return_value=calendar_event
        )
        calendar_sync_manager.calendar_sync_repo.update_sync_status = AsyncMock()

        # Execute
        result = await calendar_sync_manager.sync_to_calendar(task_id, calendar_type, user_id)

        # Assert
        assert result == calendar_event
        calendar_sync_manager.calendar_event_repo.create_event.assert_called_once()
        calendar_sync_manager.calendar_sync_repo.update_sync_status.assert_called_once()

    @pytest.mark.asyncio
    async def test_sync_to_calendar_updates_existing_event(self, calendar_sync_manager):
        """Test updating an existing calendar event"""
        task_id = uuid4()
        user_id = uuid4()
        calendar_type = "microsoft"
        sync_id = uuid4()

        # Mock task
        task = MagicMock(spec=Task)
        task.id = task_id
        task.title = "Updated Title"
        task.description = "Updated description"
        task.due_date = datetime.now(timezone.utc)

        # Mock calendar sync
        calendar_sync = MagicMock(spec=CalendarSync)
        calendar_sync.id = sync_id
        calendar_sync.enabled = True

        # Mock existing calendar event
        existing_event = MagicMock(spec=CalendarEvent)
        existing_event.id = uuid4()

        # Mock updated event
        updated_event = MagicMock(spec=CalendarEvent)
        updated_event.id = existing_event.id

        # Setup mocks
        calendar_sync_manager.task_repo.get_by_id = AsyncMock(return_value=task)
        calendar_sync_manager.calendar_sync_repo.get_by_user_and_type = AsyncMock(
            return_value=calendar_sync
        )
        calendar_sync_manager.calendar_event_repo.get_by_task_id = AsyncMock(
            return_value=existing_event
        )
        calendar_sync_manager.calendar_event_repo.update_event = AsyncMock(
            return_value=updated_event
        )
        calendar_sync_manager.calendar_sync_repo.update_sync_status = AsyncMock()

        # Execute
        result = await calendar_sync_manager.sync_to_calendar(task_id, calendar_type, user_id)

        # Assert
        assert result == updated_event
        calendar_sync_manager.calendar_event_repo.update_event.assert_called_once()

    @pytest.mark.asyncio
    async def test_sync_to_calendar_raises_when_task_not_found(self, calendar_sync_manager):
        """Test error when task not found"""
        task_id = uuid4()
        user_id = uuid4()
        calendar_type = "android"

        # Setup mocks
        calendar_sync_manager.task_repo.get_by_id = AsyncMock(return_value=None)

        # Execute and assert
        with pytest.raises(ValueError, match="Task .* not found"):
            await calendar_sync_manager.sync_to_calendar(task_id, calendar_type, user_id)

    @pytest.mark.asyncio
    async def test_sync_to_calendar_raises_when_sync_not_found(self, calendar_sync_manager):
        """Test error when calendar sync not found"""
        task_id = uuid4()
        user_id = uuid4()
        calendar_type = "ios"

        # Mock task
        task = MagicMock(spec=Task)
        task.id = task_id

        # Setup mocks
        calendar_sync_manager.task_repo.get_by_id = AsyncMock(return_value=task)
        calendar_sync_manager.calendar_sync_repo.get_by_user_and_type = AsyncMock(
            return_value=None
        )

        # Execute and assert
        with pytest.raises(ValueError, match="Calendar sync not found"):
            await calendar_sync_manager.sync_to_calendar(task_id, calendar_type, user_id)


class TestSyncFromCalendar:
    """Tests for sync_from_calendar method"""

    @pytest.mark.asyncio
    async def test_sync_from_calendar_updates_tasks(self, calendar_sync_manager):
        """Test syncing calendar events back to tasks"""
        user_id = uuid4()
        calendar_type = "microsoft"
        sync_id = uuid4()

        # Mock calendar sync
        calendar_sync = MagicMock(spec=CalendarSync)
        calendar_sync.id = sync_id
        calendar_sync.enabled = True

        # Mock calendar events
        event1 = MagicMock(spec=CalendarEvent)
        event1.id = uuid4()
        event1.task_id = uuid4()
        event1.title = "Event 1"
        event1.description = "Description 1"
        event1.start_time = datetime.now(timezone.utc)
        event1.event_metadata = {"completed": False}

        # Mock tasks
        task1 = MagicMock(spec=Task)
        task1.id = event1.task_id
        task1.title = "Old Title"
        task1.description = "Old Description"
        task1.due_date = datetime.now(timezone.utc) - timedelta(days=1)
        task1.status = "pending"

        # Setup mocks
        calendar_sync_manager.calendar_sync_repo.get_by_user_and_type = AsyncMock(
            return_value=calendar_sync
        )
        calendar_sync_manager.calendar_event_repo.get_by_sync_id = AsyncMock(
            return_value=[event1]
        )
        calendar_sync_manager.task_repo.get_by_id = AsyncMock(return_value=task1)
        calendar_sync_manager.task_repo.update_task = AsyncMock(return_value=task1)
        calendar_sync_manager.calendar_sync_repo.update_sync_status = AsyncMock()

        # Execute
        result = await calendar_sync_manager.sync_from_calendar(calendar_type, user_id)

        # Assert
        assert len(result) == 1
        assert result[0] == task1
        calendar_sync_manager.calendar_sync_repo.update_sync_status.assert_called_once()


class TestHandleConflict:
    """Tests for handle_conflict method"""

    @pytest.mark.asyncio
    async def test_handle_conflict_last_write_wins_task_newer(self, calendar_sync_manager):
        """Test conflict resolution with last-write-wins strategy (task newer)"""
        task_id = uuid4()
        event_id = uuid4()

        # Mock task (newer)
        task = MagicMock(spec=Task)
        task.id = task_id
        task.title = "Task Title"
        task.description = "Task Description"
        task.due_date = datetime.now(timezone.utc)
        task.updated_at = datetime.now(timezone.utc)

        # Mock event (older)
        event = MagicMock(spec=CalendarEvent)
        event.id = event_id
        event.title = "Event Title"
        event.description = "Event Description"
        event.start_time = datetime.now(timezone.utc)
        event.updated_at = datetime(2024, 1, 1, tzinfo=timezone.utc)

        # Setup mocks
        calendar_sync_manager.task_repo.get_by_id = AsyncMock(return_value=task)
        calendar_sync_manager.calendar_event_repo.get_by_id = AsyncMock(return_value=event)

        # Execute
        result = await calendar_sync_manager.handle_conflict(
            task_id, event_id, "last-write-wins"
        )

        # Assert
        assert result == task

    @pytest.mark.asyncio
    async def test_handle_conflict_task_priority(self, calendar_sync_manager):
        """Test conflict resolution with task-priority strategy"""
        task_id = uuid4()
        event_id = uuid4()

        # Mock task
        task = MagicMock(spec=Task)
        task.id = task_id
        task.title = "Task Title"
        task.description = "Task Description"
        task.due_date = datetime.now(timezone.utc)

        # Mock event
        event = MagicMock(spec=CalendarEvent)
        event.id = event_id
        event.title = "Event Title"
        event.description = "Event Description"
        event.start_time = datetime.now(timezone.utc)

        # Setup mocks
        calendar_sync_manager.task_repo.get_by_id = AsyncMock(return_value=task)
        calendar_sync_manager.calendar_event_repo.get_by_id = AsyncMock(return_value=event)

        # Execute
        result = await calendar_sync_manager.handle_conflict(
            task_id, event_id, "task-priority"
        )

        # Assert
        assert result == task
        assert event.title == task.title


class TestGetSyncStatus:
    """Tests for get_sync_status method"""

    @pytest.mark.asyncio
    async def test_get_sync_status_returns_all_syncs(self, calendar_sync_manager):
        """Test getting sync status for all calendars"""
        user_id = uuid4()

        # Mock calendar syncs
        sync1 = MagicMock(spec=CalendarSync)
        sync1.id = uuid4()
        sync1.calendar_type = "ios"
        sync1.enabled = True
        sync1.sync_status = "synced"
        sync1.last_sync_at = datetime.now(timezone.utc)
        sync1.error_message = None
        sync1.external_calendar_id = "cal-123"

        sync2 = MagicMock(spec=CalendarSync)
        sync2.id = uuid4()
        sync2.calendar_type = "microsoft"
        sync2.enabled = False
        sync2.sync_status = "pending"
        sync2.last_sync_at = None
        sync2.error_message = None
        sync2.external_calendar_id = None

        # Setup mocks
        calendar_sync_manager.calendar_sync_repo.get_by_user = AsyncMock(
            return_value=[sync1, sync2]
        )
        calendar_sync_manager.sync_queue_repo.get_pending_operations = AsyncMock(return_value=[])

        # Execute
        result = await calendar_sync_manager.get_sync_status(user_id)

        # Assert
        assert result["user_id"] == str(user_id)
        assert len(result["syncs"]) == 2
        assert result["pending_operations"] == 0


class TestQueueSyncOperation:
    """Tests for queue_sync_operation method"""

    @pytest.mark.asyncio
    async def test_queue_sync_operation_creates_operation(self, calendar_sync_manager):
        """Test queuing a sync operation"""
        user_id = uuid4()
        entity_id = uuid4()

        # Mock operation
        operation = MagicMock(spec=SyncQueue)
        operation.id = uuid4()

        # Setup mocks
        calendar_sync_manager.sync_queue_repo.create_operation = AsyncMock(
            return_value=operation
        )

        # Execute
        result = await calendar_sync_manager.queue_sync_operation(
            user_id, "ios", "create", "task", entity_id
        )

        # Assert
        assert result == operation
        calendar_sync_manager.sync_queue_repo.create_operation.assert_called_once()


class TestProcessQueuedOperations:
    """Tests for process_queued_operations method"""

    @pytest.mark.asyncio
    async def test_process_queued_operations_processes_all(self, calendar_sync_manager):
        """Test processing queued operations"""
        user_id = uuid4()

        # Mock operations
        op1 = MagicMock(spec=SyncQueue)
        op1.id = uuid4()
        op1.operation_type = "create"
        op1.entity_type = "task"
        op1.entity_id = uuid4()

        # Setup mocks
        calendar_sync_manager.sync_queue_repo.get_pending_operations = AsyncMock(
            return_value=[op1]
        )
        calendar_sync_manager.sync_queue_repo.mark_as_processed = AsyncMock()

        # Execute
        result = await calendar_sync_manager.process_queued_operations(user_id)

        # Assert
        assert len(result) == 1
        calendar_sync_manager.sync_queue_repo.mark_as_processed.assert_called_once()


class TestEnableCalendarSync:
    """Tests for enable_calendar_sync method"""

    @pytest.mark.asyncio
    async def test_enable_calendar_sync_creates_new_sync(self, calendar_sync_manager):
        """Test enabling calendar sync (new)"""
        user_id = uuid4()
        calendar_type = "ios"

        # Mock sync
        sync = MagicMock(spec=CalendarSync)
        sync.id = uuid4()
        sync.enabled = True

        # Setup mocks
        calendar_sync_manager.calendar_sync_repo.get_by_user_and_type = AsyncMock(
            return_value=None
        )
        calendar_sync_manager.calendar_sync_repo.create_sync = AsyncMock(return_value=sync)

        # Execute
        result = await calendar_sync_manager.enable_calendar_sync(user_id, calendar_type)

        # Assert
        assert result == sync
        calendar_sync_manager.calendar_sync_repo.create_sync.assert_called_once()

    @pytest.mark.asyncio
    async def test_enable_calendar_sync_enables_existing_sync(self, calendar_sync_manager):
        """Test enabling calendar sync (existing)"""
        user_id = uuid4()
        calendar_type = "microsoft"

        # Mock existing sync
        existing_sync = MagicMock(spec=CalendarSync)
        existing_sync.id = uuid4()

        # Mock enabled sync
        enabled_sync = MagicMock(spec=CalendarSync)
        enabled_sync.id = existing_sync.id
        enabled_sync.enabled = True

        # Setup mocks
        calendar_sync_manager.calendar_sync_repo.get_by_user_and_type = AsyncMock(
            return_value=existing_sync
        )
        calendar_sync_manager.calendar_sync_repo.enable_sync = AsyncMock(
            return_value=enabled_sync
        )

        # Execute
        result = await calendar_sync_manager.enable_calendar_sync(user_id, calendar_type)

        # Assert
        assert result == enabled_sync
        calendar_sync_manager.calendar_sync_repo.enable_sync.assert_called_once()


class TestDisableCalendarSync:
    """Tests for disable_calendar_sync method"""

    @pytest.mark.asyncio
    async def test_disable_calendar_sync_disables_sync(self, calendar_sync_manager):
        """Test disabling calendar sync"""
        user_id = uuid4()
        calendar_type = "android"

        # Mock sync
        sync = MagicMock(spec=CalendarSync)
        sync.id = uuid4()

        # Mock disabled sync
        disabled_sync = MagicMock(spec=CalendarSync)
        disabled_sync.id = sync.id
        disabled_sync.enabled = False

        # Setup mocks
        calendar_sync_manager.calendar_sync_repo.get_by_user_and_type = AsyncMock(
            return_value=sync
        )
        calendar_sync_manager.calendar_sync_repo.disable_sync = AsyncMock(
            return_value=disabled_sync
        )

        # Execute
        result = await calendar_sync_manager.disable_calendar_sync(user_id, calendar_type)

        # Assert
        assert result == disabled_sync
        calendar_sync_manager.calendar_sync_repo.disable_sync.assert_called_once()

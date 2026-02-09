"""Integration tests for sync scheduler

These tests use the real Docker PostgreSQL database to validate sync scheduler operations.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Tests cover:
- 5-minute sync interval (Req 6.1)
- Offline queue processing (Req 6.2, 6.3)
- Manual sync triggering (Req 6.4)
- Sync status tracking (Req 6.5)
"""

import pytest
import asyncio
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.services.sync_scheduler import SyncScheduler, get_sync_scheduler
from app.services.calendar_sync_manager import CalendarSyncManager
from app.models.calendar_sync import CalendarSync
from app.models.sync_queue import SyncQueue
from app.repositories.calendar_sync_repository import CalendarSyncRepository
from app.repositories.sync_queue_repository import SyncQueueRepository


@pytest.fixture
async def calendar_sync_manager(db_session):
    """Create a calendar sync manager instance with real database"""
    return CalendarSyncManager(db_session)


@pytest.fixture
async def calendar_sync_repo(db_session):
    """Create a calendar sync repository instance"""
    return CalendarSyncRepository(db_session)


@pytest.fixture
async def sync_queue_repo(db_session):
    """Create a sync queue repository instance"""
    return SyncQueueRepository(db_session)


@pytest.fixture
async def test_calendar_sync(db_session, test_user, calendar_sync_repo):
    """Create a test calendar sync"""
    sync = CalendarSync(
        id=uuid4(),
        user_id=test_user.id,
        calendar_type="ios",
        enabled=True,
        sync_status="idle",
        last_sync_at=None,
        error_message=None,
    )
    db_session.add(sync)
    await db_session.flush()
    return sync


@pytest.mark.requires_db
class TestSyncScheduler:
    """Test suite for sync scheduler"""

    async def test_scheduler_initialization(self):
        """Test that scheduler can be initialized
        
        Requirement: 6.1 - Sync scheduler initialization
        """
        scheduler = SyncScheduler()
        assert scheduler is not None
        assert scheduler.is_running is False
        assert scheduler.SYNC_INTERVAL == 300  # 5 minutes
        assert scheduler.MAX_CONCURRENT_SYNCS == 10

    async def test_scheduler_status(self):
        """Test getting scheduler status
        
        Requirement: 6.1 - Scheduler status tracking
        """
        scheduler = SyncScheduler()
        status = await scheduler.get_scheduler_status()
        
        assert status is not None
        assert "is_running" in status
        assert "active_syncs" in status
        assert "sync_interval_seconds" in status
        assert "max_concurrent_syncs" in status
        assert status["sync_interval_seconds"] == 300
        assert status["max_concurrent_syncs"] == 10

    async def test_manual_sync_trigger_no_syncs(self, db_session, test_user):
        """Test manual sync trigger when no syncs are configured
        
        Requirement: 6.4 - Manual sync triggering
        """
        scheduler = SyncScheduler()
        await scheduler.initialize()
        
        try:
            result = await scheduler.trigger_manual_sync(
                user_id=test_user.id,
                calendar_type="ios",
                db=db_session,
            )
            
            assert result is not None
            assert result["success"] is False
            assert "error" in result
            assert result["user_id"] == str(test_user.id)
        finally:
            await scheduler.shutdown()

    async def test_manual_sync_trigger_with_sync(
        self, db_session, test_user, test_calendar_sync, calendar_sync_repo
    ):
        """Test manual sync trigger with configured sync
        
        Requirement: 6.4 - Manual sync triggering
        """
        scheduler = SyncScheduler()
        await scheduler.initialize()
        
        try:
            result = await scheduler.trigger_manual_sync(
                user_id=test_user.id,
                calendar_type="ios",
                db=db_session,
            )
            
            assert result is not None
            assert result["success"] is True
            assert result["user_id"] == str(test_user.id)
            assert "results" in result
            assert len(result["results"]) > 0
            
            # Verify sync status was updated
            sync = await calendar_sync_repo.get_by_user_and_type(test_user.id, "ios")
            assert sync is not None
            assert sync.sync_status in ["synced", "failed"]
        finally:
            await scheduler.shutdown()

    async def test_manual_sync_trigger_specific_type(
        self, db_session, test_user, test_calendar_sync
    ):
        """Test manual sync trigger for specific calendar type
        
        Requirement: 6.4 - Manual sync triggering with type filtering
        """
        scheduler = SyncScheduler()
        await scheduler.initialize()
        
        try:
            result = await scheduler.trigger_manual_sync(
                user_id=test_user.id,
                calendar_type="ios",
                db=db_session,
            )
            
            assert result is not None
            assert result["success"] is True
            assert result["calendar_type"] == "ios"
        finally:
            await scheduler.shutdown()

    async def test_process_offline_queue_empty(self, db_session, test_user):
        """Test processing offline queue when empty
        
        Requirement: 6.2, 6.3 - Offline queue processing
        """
        scheduler = SyncScheduler()
        await scheduler.initialize()
        
        try:
            processed = await scheduler.process_offline_queue(
                user_id=test_user.id,
                db=db_session,
            )
            
            assert processed is not None
            assert isinstance(processed, list)
            assert len(processed) == 0
        finally:
            await scheduler.shutdown()

    async def test_process_offline_queue_with_operations(
        self, db_session, test_user, sync_queue_repo
    ):
        """Test processing offline queue with pending operations
        
        Requirement: 6.2, 6.3 - Offline queue processing
        """
        # Create pending operations
        op1 = SyncQueue(
            id=uuid4(),
            user_id=test_user.id,
            operation_type="create",
            entity_type="task",
            entity_id=uuid4(),
            calendar_type="ios",
            payload={},
            processed_at=None,
            retry_count="0",
            status="pending",
        )
        op2 = SyncQueue(
            id=uuid4(),
            user_id=test_user.id,
            operation_type="update",
            entity_type="task",
            entity_id=uuid4(),
            calendar_type="ios",
            payload={},
            processed_at=None,
            retry_count="0",
            status="pending",
        )
        db_session.add(op1)
        db_session.add(op2)
        await db_session.flush()
        
        scheduler = SyncScheduler()
        await scheduler.initialize()
        
        try:
            processed = await scheduler.process_offline_queue(
                user_id=test_user.id,
                db=db_session,
            )
            
            assert processed is not None
            assert isinstance(processed, list)
            assert len(processed) == 2
            
            # Verify operations were marked as processed
            for op in processed:
                assert op.processed_at is not None
        finally:
            await scheduler.shutdown()

    async def test_process_offline_queue_specific_type(
        self, db_session, test_user, sync_queue_repo
    ):
        """Test processing offline queue for specific calendar type
        
        Requirement: 6.2, 6.3 - Offline queue filtering by type
        """
        # Create operations for different calendar types
        ios_op = SyncQueue(
            id=uuid4(),
            user_id=test_user.id,
            operation_type="create",
            entity_type="task",
            entity_id=uuid4(),
            calendar_type="ios",
            payload={},
            processed_at=None,
            retry_count="0",
            status="pending",
        )
        microsoft_op = SyncQueue(
            id=uuid4(),
            user_id=test_user.id,
            operation_type="create",
            entity_type="task",
            entity_id=uuid4(),
            calendar_type="microsoft",
            payload={},
            processed_at=None,
            retry_count="0",
            status="pending",
        )
        db_session.add(ios_op)
        db_session.add(microsoft_op)
        await db_session.flush()
        
        scheduler = SyncScheduler()
        await scheduler.initialize()
        
        try:
            # Process only iOS operations
            processed = await scheduler.process_offline_queue(
                user_id=test_user.id,
                calendar_type="ios",
                db=db_session,
            )
            
            assert processed is not None
            assert len(processed) == 1
            assert processed[0].calendar_type == "ios"
        finally:
            await scheduler.shutdown()

    async def test_scheduler_sync_interval(self):
        """Test that scheduler has correct sync interval
        
        Requirement: 6.1 - 5-minute sync interval
        """
        scheduler = SyncScheduler()
        
        # Verify sync interval is 5 minutes (300 seconds)
        assert scheduler.SYNC_INTERVAL == 300
        
        # Verify it's used in status
        status = await scheduler.get_scheduler_status()
        assert status["sync_interval_seconds"] == 300

    async def test_scheduler_concurrent_sync_limit(self):
        """Test that scheduler respects concurrent sync limit
        
        Requirement: 6.1 - Concurrent sync management
        """
        scheduler = SyncScheduler()
        
        # Verify max concurrent syncs is set
        assert scheduler.MAX_CONCURRENT_SYNCS == 10
        
        # Verify it's used in status
        status = await scheduler.get_scheduler_status()
        assert status["max_concurrent_syncs"] == 10

    async def test_get_sync_scheduler_singleton(self):
        """Test that get_sync_scheduler returns singleton instance
        
        Requirement: 6.1 - Scheduler singleton pattern
        """
        scheduler1 = get_sync_scheduler()
        scheduler2 = get_sync_scheduler()
        
        # Should be the same instance
        assert scheduler1 is scheduler2

    async def test_scheduler_initialization_and_shutdown(self):
        """Test scheduler initialization and shutdown
        
        Requirement: 6.1 - Scheduler lifecycle management
        """
        scheduler = SyncScheduler()
        
        # Initialize
        await scheduler.initialize()
        assert scheduler.db_engine is not None
        assert scheduler.async_session_maker is not None
        
        # Shutdown
        await scheduler.shutdown()
        assert scheduler.is_running is False

    async def test_manual_sync_updates_sync_status(
        self, db_session, test_user, test_calendar_sync, calendar_sync_repo
    ):
        """Test that manual sync updates calendar sync status
        
        Requirement: 6.4, 6.5 - Sync status tracking
        """
        # Verify initial status
        sync = await calendar_sync_repo.get_by_user_and_type(test_user.id, "ios")
        assert sync.sync_status == "idle"
        
        scheduler = SyncScheduler()
        await scheduler.initialize()
        
        try:
            # Trigger manual sync
            result = await scheduler.trigger_manual_sync(
                user_id=test_user.id,
                calendar_type="ios",
                db=db_session,
            )
            
            assert result["success"] is True
            
            # Verify status was updated
            sync = await calendar_sync_repo.get_by_user_and_type(test_user.id, "ios")
            assert sync.sync_status in ["synced", "failed"]
        finally:
            await scheduler.shutdown()

    async def test_offline_queue_retry_count(
        self, db_session, test_user, sync_queue_repo
    ):
        """Test that offline queue tracks retry count
        
        Requirement: 6.2, 6.3 - Offline queue retry management
        """
        # Create operation with retry count
        op = SyncQueue(
            id=uuid4(),
            user_id=test_user.id,
            operation_type="create",
            entity_type="task",
            entity_id=uuid4(),
            calendar_type="ios",
            payload={},
            processed_at=None,
            retry_count="0",
            status="pending",
        )
        db_session.add(op)
        await db_session.flush()
        
        # Verify initial retry count
        assert op.retry_count == "0"
        
        # Increment retry count
        await sync_queue_repo.increment_retry_count(op.id)
        
        # Verify retry count was incremented
        updated_op = await sync_queue_repo.get_by_id(op.id)
        assert updated_op.retry_count == "1"

    async def test_multiple_users_sync_isolation(
        self, db_session, test_user, calendar_sync_repo
    ):
        """Test that syncs for different users are isolated
        
        Requirement: 6.1 - User isolation in sync operations
        """
        from app.models.user import User
        
        # Create another user
        other_user = User(
            id=uuid4(),
            email=f"test-{uuid4()}@example.com",
            name=f"Test User {uuid4()}",
            password_hash="hashed_password",
            email_verified=False,
        )
        db_session.add(other_user)
        await db_session.flush()
        
        # Create syncs for both users
        sync1 = CalendarSync(
            id=uuid4(),
            user_id=test_user.id,
            calendar_type="ios",
            enabled=True,
            sync_status="idle",
            last_sync_at=None,
            error_message=None,
        )
        sync2 = CalendarSync(
            id=uuid4(),
            user_id=other_user.id,
            calendar_type="ios",
            enabled=True,
            sync_status="idle",
            last_sync_at=None,
            error_message=None,
        )
        db_session.add(sync1)
        db_session.add(sync2)
        await db_session.flush()
        
        scheduler = SyncScheduler()
        await scheduler.initialize()
        
        try:
            # Trigger manual sync for first user
            result = await scheduler.trigger_manual_sync(
                user_id=test_user.id,
                calendar_type="ios",
                db=db_session,
            )
            
            assert result["success"] is True
            
            # Verify only first user's sync was updated
            sync1_updated = await calendar_sync_repo.get_by_user_and_type(test_user.id, "ios")
            sync2_updated = await calendar_sync_repo.get_by_user_and_type(other_user.id, "ios")
            
            assert sync1_updated.sync_status in ["synced", "failed"]
            assert sync2_updated.sync_status == "idle"  # Should not be updated
        finally:
            await scheduler.shutdown()

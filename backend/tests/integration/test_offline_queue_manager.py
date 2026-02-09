"""Integration tests for offline queue manager

These tests use the real Docker PostgreSQL database to validate offline queue operations.
No mocks are used for database operations - all tests validate against actual database state.

Requirements:
- Docker containers must be running (see docker-compose.yml)
- PostgreSQL must be accessible at localhost:5432
- Database credentials: user=evopulse, password=evopulse, database=evopulse

Tests cover:
- Queuing operations when offline (Req 9.1, 9.2)
- Processing queued operations when online (Req 9.3)
- Retry logic for failed operations (Req 9.4)
- Data integrity during offline operations (Req 9.5)
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.services.offline_queue_manager import OfflineQueueManager
from app.services.user_service import UserService
from app.services.goal_service import GoalService
from app.services.plan_service import PlanService
from app.services.task_service import TaskService
from app.schemas.goal import GoalCreate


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
async def offline_queue_manager(db_session):
    """Create an offline queue manager instance with real database"""
    return OfflineQueueManager(db_session)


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
        description="Test goal for offline queue testing",
        category="education",
        priority="high",
        deadline=datetime.now(timezone.utc) + timedelta(days=90),
    )
    goal = await goal_service.create_goal(test_user.id, goal_data)
    yield goal


@pytest.fixture
async def test_plan(test_user, test_goal, db_session):
    """Create a test plan"""
    from app.models.plan import Plan
    
    plan = Plan(
        id=uuid4(),
        goal_id=test_goal.id,
        user_id=test_user.id,
        title="Test Plan",
        description="Test plan for offline queue",
        estimated_duration_days=30,
        difficulty_level="medium",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db_session.add(plan)
    await db_session.flush()
    yield plan


@pytest.fixture
async def test_task(test_user, test_plan, db_session):
    """Create a test task"""
    from app.models.task import Task
    
    task = Task(
        id=uuid4(),
        plan_id=test_plan.id,
        user_id=test_user.id,
        title="Test Task",
        description="Test task for offline queue",
        priority="high",
        due_date=datetime.now(timezone.utc) + timedelta(days=7),
        estimated_duration_hours=2,
        status="pending",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db_session.add(task)
    await db_session.flush()
    yield task


class TestQueueOperations:
    """Tests for queuing operations when offline (Req 9.1, 9.2)"""

    @pytest.mark.asyncio
    async def test_queue_create_task_operation(
        self,
        offline_queue_manager,
        test_user,
        test_task,
    ):
        """Test queuing a create task operation"""
        operation = await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=test_task.id,
            payload={
                "title": test_task.title,
                "description": test_task.description,
                "due_date": test_task.due_date.isoformat(),
            },
        )

        assert operation is not None
        assert operation.user_id == test_user.id
        assert operation.calendar_type == "ios"
        assert operation.operation_type == "create"
        assert operation.entity_type == "task"
        assert operation.entity_id == test_task.id
        assert operation.status == "pending"
        assert operation.retry_count == "0"

    @pytest.mark.asyncio
    async def test_queue_update_task_operation(
        self,
        offline_queue_manager,
        test_user,
        test_task,
    ):
        """Test queuing an update task operation"""
        operation = await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="microsoft",
            operation_type="update",
            entity_type="task",
            entity_id=test_task.id,
            payload={
                "updates": {
                    "title": "Updated Title",
                    "status": "completed",
                }
            },
        )

        assert operation is not None
        assert operation.operation_type == "update"
        assert operation.payload["updates"]["title"] == "Updated Title"

    @pytest.mark.asyncio
    async def test_queue_delete_task_operation(
        self,
        offline_queue_manager,
        test_user,
        test_task,
    ):
        """Test queuing a delete task operation"""
        operation = await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="android",
            operation_type="delete",
            entity_type="task",
            entity_id=test_task.id,
        )

        assert operation is not None
        assert operation.operation_type == "delete"
        assert operation.status == "pending"

    @pytest.mark.asyncio
    async def test_queue_operation_with_scheduled_time(
        self,
        offline_queue_manager,
        test_user,
        test_task,
    ):
        """Test queuing an operation with scheduled processing time"""
        scheduled_time = datetime.now(timezone.utc) + timedelta(hours=1)
        
        operation = await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=test_task.id,
            scheduled_at=scheduled_time,
        )

        assert operation is not None
        assert operation.scheduled_at == scheduled_time

    @pytest.mark.asyncio
    async def test_queue_multiple_operations(
        self,
        offline_queue_manager,
        test_user,
        test_task,
        db_session,
    ):
        """Test queuing multiple operations for same user"""
        from app.models.task import Task
        
        # Create another task
        task2 = Task(
            id=uuid4(),
            plan_id=test_task.plan_id,
            user_id=test_user.id,
            title="Task 2",
            description="Second task",
            priority="medium",
            due_date=datetime.now(timezone.utc) + timedelta(days=5),
            estimated_duration_hours=1,
            status="pending",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        db_session.add(task2)
        await db_session.flush()

        # Queue operations for both tasks
        op1 = await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=test_task.id,
        )

        op2 = await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=task2.id,
        )

        assert op1 is not None
        assert op2 is not None
        assert op1.id != op2.id


class TestProcessQueue:
    """Tests for processing queued operations when online (Req 9.3)"""

    @pytest.mark.asyncio
    async def test_process_queue_empty(
        self,
        offline_queue_manager,
        test_user,
    ):
        """Test processing empty queue"""
        result = await offline_queue_manager.process_queue(test_user.id)

        assert result["total_operations"] == 0
        assert result["processed"] == 0
        assert result["failed"] == 0
        assert result["retried"] == 0

    @pytest.mark.asyncio
    async def test_process_queue_single_create_operation(
        self,
        offline_queue_manager,
        test_user,
        test_task,
    ):
        """Test processing a single create operation"""
        # Queue operation
        await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=test_task.id,
        )

        # Process queue
        result = await offline_queue_manager.process_queue(test_user.id)

        assert result["total_operations"] == 1
        assert result["processed"] == 1
        assert result["failed"] == 0
        assert result["retried"] == 0

    @pytest.mark.asyncio
    async def test_process_queue_multiple_operations(
        self,
        offline_queue_manager,
        test_user,
        test_task,
        db_session,
    ):
        """Test processing multiple operations"""
        from app.models.task import Task
        
        # Create another task
        task2 = Task(
            id=uuid4(),
            plan_id=test_task.plan_id,
            user_id=test_user.id,
            title="Task 2",
            description="Second task",
            priority="medium",
            due_date=datetime.now(timezone.utc) + timedelta(days=5),
            estimated_duration_hours=1,
            status="pending",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        db_session.add(task2)
        await db_session.flush()

        # Queue multiple operations
        await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=test_task.id,
        )

        await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=task2.id,
        )

        # Process queue
        result = await offline_queue_manager.process_queue(test_user.id)

        assert result["total_operations"] == 2
        assert result["processed"] == 2
        assert result["failed"] == 0

    @pytest.mark.asyncio
    async def test_process_queue_specific_calendar_type(
        self,
        offline_queue_manager,
        test_user,
        test_task,
    ):
        """Test processing queue for specific calendar type"""
        # Queue operations for different calendar types
        await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=test_task.id,
        )

        await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="microsoft",
            operation_type="create",
            entity_type="task",
            entity_id=test_task.id,
        )

        # Process only iOS queue
        result = await offline_queue_manager.process_queue(
            test_user.id,
            calendar_type="ios",
        )

        assert result["total_operations"] == 1
        assert result["processed"] == 1


class TestQueueStatus:
    """Tests for getting queue status (Req 9.1, 9.2)"""

    @pytest.mark.asyncio
    async def test_get_queue_status_empty(
        self,
        offline_queue_manager,
        test_user,
    ):
        """Test getting status of empty queue"""
        status = await offline_queue_manager.get_queue_status(test_user.id)

        assert status["pending_count"] == 0
        assert status["failed_count"] == 0
        assert status["total_count"] == 0
        assert status["oldest_operation_age_seconds"] == 0

    @pytest.mark.asyncio
    async def test_get_queue_status_with_pending_operations(
        self,
        offline_queue_manager,
        test_user,
        test_task,
    ):
        """Test getting status with pending operations"""
        # Queue operation
        await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=test_task.id,
        )

        # Get status
        status = await offline_queue_manager.get_queue_status(test_user.id)

        assert status["pending_count"] == 1
        assert status["failed_count"] == 0
        assert status["total_count"] == 1
        assert status["oldest_operation_age_seconds"] >= 0
        assert len(status["pending_operations"]) == 1

    @pytest.mark.asyncio
    async def test_get_queue_status_operation_details(
        self,
        offline_queue_manager,
        test_user,
        test_task,
    ):
        """Test that queue status includes operation details"""
        # Queue operation
        await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=test_task.id,
        )

        # Get status
        status = await offline_queue_manager.get_queue_status(test_user.id)

        assert len(status["pending_operations"]) == 1
        op = status["pending_operations"][0]
        assert op["operation_type"] == "create"
        assert op["entity_type"] == "task"
        assert op["entity_id"] == str(test_task.id)
        assert op["retry_count"] == 0


class TestRetryLogic:
    """Tests for retry logic (Req 9.4)"""

    @pytest.mark.asyncio
    async def test_retry_count_increments(
        self,
        offline_queue_manager,
        test_user,
        test_task,
        db_session,
    ):
        """Test that retry count increments on failed processing"""
        # Queue operation for non-existent task (will fail)
        fake_task_id = uuid4()
        await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=fake_task_id,
        )

        # Get initial status
        status_before = await offline_queue_manager.get_queue_status(test_user.id)
        assert status_before["pending_operations"][0]["retry_count"] == 0

        # Process queue (will fail and retry)
        result = await offline_queue_manager.process_queue(test_user.id, max_retries=3)

        # Check that operation was retried
        assert result["retried"] == 1

        # Get updated status
        status_after = await offline_queue_manager.get_queue_status(test_user.id)
        assert status_after["pending_operations"][0]["retry_count"] == 1

    @pytest.mark.asyncio
    async def test_max_retries_exceeded(
        self,
        offline_queue_manager,
        test_user,
        db_session,
    ):
        """Test that operations fail after max retries exceeded"""
        from app.models.sync_queue import SyncQueue
        
        # Create operation with retry count at max
        fake_task_id = uuid4()
        op = SyncQueue(
            id=uuid4(),
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=fake_task_id,
            status="pending",
            retry_count="3",  # Already at max
            max_retries="3",
        )
        db_session.add(op)
        await db_session.flush()

        # Process queue
        result = await offline_queue_manager.process_queue(test_user.id, max_retries=3)

        # Check that operation failed
        assert result["failed"] == 1
        assert result["processed"] == 0


class TestDataIntegrity:
    """Tests for data integrity during offline operations (Req 9.5)"""

    @pytest.mark.asyncio
    async def test_queued_operation_preserves_payload(
        self,
        offline_queue_manager,
        test_user,
        test_task,
    ):
        """Test that queued operations preserve payload data"""
        payload = {
            "title": "Updated Title",
            "description": "Updated description",
            "priority": "high",
        }

        operation = await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="update",
            entity_type="task",
            entity_id=test_task.id,
            payload=payload,
        )

        assert operation.payload == payload

    @pytest.mark.asyncio
    async def test_queue_operation_transaction_rollback(
        self,
        offline_queue_manager,
        test_user,
        db_session,
    ):
        """Test that failed queue operations are rolled back"""
        # This test verifies that if an error occurs during queueing,
        # the transaction is rolled back and no partial data is saved
        
        # Try to queue with invalid data (should fail gracefully)
        try:
            await offline_queue_manager.queue_operation(
                user_id=test_user.id,
                calendar_type="ios",
                operation_type="create",
                entity_type="task",
                entity_id=None,  # Invalid: None entity_id
            )
        except Exception:
            pass  # Expected to fail

        # Verify no operations were created
        status = await offline_queue_manager.get_queue_status(test_user.id)
        assert status["total_count"] == 0

    @pytest.mark.asyncio
    async def test_process_queue_maintains_consistency(
        self,
        offline_queue_manager,
        test_user,
        test_task,
        db_session,
    ):
        """Test that processing queue maintains data consistency"""
        # Queue multiple operations
        await offline_queue_manager.queue_operation(
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=test_task.id,
        )

        # Process queue
        result = await offline_queue_manager.process_queue(test_user.id)

        # Verify operation was marked as processed
        status = await offline_queue_manager.get_queue_status(test_user.id)
        assert status["pending_count"] == 0


class TestClearAndRetryOperations:
    """Tests for clearing and retrying failed operations"""

    @pytest.mark.asyncio
    async def test_clear_failed_operations(
        self,
        offline_queue_manager,
        test_user,
        db_session,
    ):
        """Test clearing failed operations"""
        from app.models.sync_queue import SyncQueue
        
        # Create failed operation
        op = SyncQueue(
            id=uuid4(),
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=uuid4(),
            status="failed",
            error_message="Test error",
            retry_count="3",
            max_retries="3",
        )
        db_session.add(op)
        await db_session.flush()

        # Clear failed operations
        deleted_count = await offline_queue_manager.clear_failed_operations(test_user.id)

        assert deleted_count == 1

        # Verify operation was deleted
        status = await offline_queue_manager.get_queue_status(test_user.id)
        assert status["failed_count"] == 0

    @pytest.mark.asyncio
    async def test_retry_failed_operations(
        self,
        offline_queue_manager,
        test_user,
        test_task,
        db_session,
    ):
        """Test retrying failed operations"""
        from app.models.sync_queue import SyncQueue
        
        # Create failed operation
        op = SyncQueue(
            id=uuid4(),
            user_id=test_user.id,
            calendar_type="ios",
            operation_type="create",
            entity_type="task",
            entity_id=test_task.id,
            status="failed",
            error_message="Test error",
            retry_count="3",
            max_retries="3",
        )
        db_session.add(op)
        await db_session.flush()

        # Retry failed operations
        retried_count = await offline_queue_manager.retry_failed_operations(test_user.id)

        assert retried_count == 1

        # Verify operation status was reset
        status = await offline_queue_manager.get_queue_status(test_user.id)
        assert status["pending_count"] == 1
        assert status["pending_operations"][0]["retry_count"] == 0

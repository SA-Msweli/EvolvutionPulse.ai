"""Integration tests for StreakTracker service

Tests use real Docker PostgreSQL database - NO MOCKS ALLOWED

Docker Requirements:
- Docker containers must be running: docker-compose up -d
- PostgreSQL credentials: user=evopulse, password=evopulse, database=evopulse
- Tests will be skipped if Docker is not available (asyncpg not installed)
"""

import pytest
from datetime import datetime, timedelta, UTC, date
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.goal import Goal
from app.models.plan import Plan
from app.models.task import Task
from app.models.streak import Streak
from app.services.streak_tracker import StreakTracker


@pytest.mark.asyncio
class TestStreakTracker:
    """Test suite for StreakTracker service"""

    async def test_calculate_current_streak_no_completions(self, db_session: AsyncSession, test_user: User):
        """Test current streak calculation with no task completions"""
        tracker = StreakTracker(db_session)
        
        # Calculate streak for user with no completed tasks
        current_streak = await tracker.calculate_current_streak(test_user.id)
        
        # Should be 0 when no tasks completed
        assert current_streak == 0

    async def test_calculate_current_streak_single_day(self, db_session: AsyncSession, test_user: User):
        """Test current streak calculation with single day of completions"""
        # Create goal and plan
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        plan = Plan(
            user_id=test_user.id,
            goal_id=goal.id,
            title="Test Plan",
            estimated_duration_days=30,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Create task completed today
        today = datetime.now(UTC)
        task = Task(
            user_id=test_user.id,
            plan_id=plan.id,
            title="Task 1",
            description="Task 1 description",
            completed_at=today,
        )
        db_session.add(task)
        await db_session.flush()
        
        # Calculate streak
        tracker = StreakTracker(db_session)
        current_streak = await tracker.calculate_current_streak(test_user.id)
        
        # Should be 1 for single day
        assert current_streak == 1

    async def test_calculate_current_streak_consecutive_days(self, db_session: AsyncSession, test_user: User):
        """Test current streak calculation with consecutive days of completions"""
        # Create goal and plan
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        plan = Plan(
            user_id=test_user.id,
            goal_id=goal.id,
            title="Test Plan",
            estimated_duration_days=30,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Create tasks for 5 consecutive days
        base_date = datetime.now(UTC)
        for i in range(5):
            completion_date = base_date - timedelta(days=4-i)  # 4 days ago to today
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=completion_date,
            )
            db_session.add(task)
        await db_session.flush()
        
        # Calculate streak
        tracker = StreakTracker(db_session)
        current_streak = await tracker.calculate_current_streak(test_user.id)
        
        # Should be 5 for 5 consecutive days
        assert current_streak == 5

    async def test_calculate_current_streak_with_gap(self, db_session: AsyncSession, test_user: User):
        """Test current streak calculation with gap in completions"""
        # Create goal and plan
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        plan = Plan(
            user_id=test_user.id,
            goal_id=goal.id,
            title="Test Plan",
            estimated_duration_days=30,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Create tasks: 3 days, gap, 2 days
        base_date = datetime.now(UTC)
        
        # First 3 days
        for i in range(3):
            completion_date = base_date - timedelta(days=6-i)  # 6, 5, 4 days ago
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=completion_date,
            )
            db_session.add(task)
        
        # Gap on day 3 (3 days ago)
        
        # Last 2 days
        for i in range(2):
            completion_date = base_date - timedelta(days=1-i)  # 1 day ago, today
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+4}",
                description=f"Task {i+4} description",
                completed_at=completion_date,
            )
            db_session.add(task)
        await db_session.flush()
        
        # Calculate streak
        tracker = StreakTracker(db_session)
        current_streak = await tracker.calculate_current_streak(test_user.id)
        
        # Should be 2 (most recent consecutive days)
        assert current_streak == 2

    async def test_calculate_longest_streak_no_completions(self, db_session: AsyncSession, test_user: User):
        """Test longest streak calculation with no task completions"""
        tracker = StreakTracker(db_session)
        
        # Calculate longest streak for user with no completed tasks
        longest_streak = await tracker.calculate_longest_streak(test_user.id)
        
        # Should be 0 when no tasks completed
        assert longest_streak == 0

    async def test_calculate_longest_streak_single_streak(self, db_session: AsyncSession, test_user: User):
        """Test longest streak calculation with single streak"""
        # Create goal and plan
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        plan = Plan(
            user_id=test_user.id,
            goal_id=goal.id,
            title="Test Plan",
            estimated_duration_days=30,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Create tasks for 7 consecutive days
        base_date = datetime.now(UTC)
        for i in range(7):
            completion_date = base_date - timedelta(days=6-i)
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=completion_date,
            )
            db_session.add(task)
        await db_session.flush()
        
        # Calculate longest streak
        tracker = StreakTracker(db_session)
        longest_streak = await tracker.calculate_longest_streak(test_user.id)
        
        # Should be 7
        assert longest_streak == 7

    async def test_calculate_longest_streak_multiple_streaks(self, db_session: AsyncSession, test_user: User):
        """Test longest streak calculation with multiple streaks"""
        # Create goal and plan
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        plan = Plan(
            user_id=test_user.id,
            goal_id=goal.id,
            title="Test Plan",
            estimated_duration_days=30,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Create tasks: 3 days, gap, 5 days, gap, 2 days
        base_date = datetime.now(UTC)
        
        # First streak: 3 days
        for i in range(3):
            completion_date = base_date - timedelta(days=12-i)  # 12, 11, 10 days ago
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=completion_date,
            )
            db_session.add(task)
        
        # Second streak: 5 days (longest)
        for i in range(5):
            completion_date = base_date - timedelta(days=7-i)  # 7, 6, 5, 4, 3 days ago
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+4}",
                description=f"Task {i+4} description",
                completed_at=completion_date,
            )
            db_session.add(task)
        
        # Third streak: 2 days
        for i in range(2):
            completion_date = base_date - timedelta(days=1-i)  # 1 day ago, today
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+9}",
                description=f"Task {i+9} description",
                completed_at=completion_date,
            )
            db_session.add(task)
        await db_session.flush()
        
        # Calculate longest streak
        tracker = StreakTracker(db_session)
        longest_streak = await tracker.calculate_longest_streak(test_user.id)
        
        # Should be 5 (the longest streak)
        assert longest_streak == 5

    async def test_get_last_activity_date_no_completions(self, db_session: AsyncSession, test_user: User):
        """Test getting last activity date with no completions"""
        tracker = StreakTracker(db_session)
        
        # Get last activity date for user with no completed tasks
        last_activity = await tracker.get_last_activity_date(test_user.id)
        
        # Should be None
        assert last_activity is None

    async def test_get_last_activity_date_with_completions(self, db_session: AsyncSession, test_user: User):
        """Test getting last activity date with completions"""
        # Create goal and plan
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        plan = Plan(
            user_id=test_user.id,
            goal_id=goal.id,
            title="Test Plan",
            estimated_duration_days=30,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Create tasks on different days
        base_date = datetime.now(UTC)
        dates = [
            base_date - timedelta(days=5),
            base_date - timedelta(days=3),
            base_date - timedelta(days=1),
        ]
        
        for i, completion_date in enumerate(dates):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=completion_date,
            )
            db_session.add(task)
        await db_session.flush()
        
        # Get last activity date
        tracker = StreakTracker(db_session)
        last_activity = await tracker.get_last_activity_date(test_user.id)
        
        # Should be the most recent date
        assert last_activity is not None
        assert last_activity == (base_date - timedelta(days=1)).date()

    async def test_track_daily_completions_no_completions(self, db_session: AsyncSession, test_user: User):
        """Test tracking daily completions with no completions"""
        tracker = StreakTracker(db_session)
        
        # Track daily completions for user with no completed tasks
        daily_completions = await tracker.track_daily_completions(test_user.id)
        
        # Should be empty
        assert daily_completions == {}

    async def test_track_daily_completions_with_completions(self, db_session: AsyncSession, test_user: User):
        """Test tracking daily completions with multiple completions"""
        # Create goal and plan
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        plan = Plan(
            user_id=test_user.id,
            goal_id=goal.id,
            title="Test Plan",
            estimated_duration_days=30,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Create tasks: 3 on day 1, 2 on day 2, 1 on day 3
        base_date = datetime.now(UTC)
        
        # Day 1: 3 tasks
        for i in range(3):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=base_date - timedelta(days=2),
            )
            db_session.add(task)
        
        # Day 2: 2 tasks
        for i in range(2):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+4}",
                description=f"Task {i+4} description",
                completed_at=base_date - timedelta(days=1),
            )
            db_session.add(task)
        
        # Day 3: 1 task
        task = Task(
            user_id=test_user.id,
            plan_id=plan.id,
            title="Task 6",
            description="Task 6 description",
            completed_at=base_date,
        )
        db_session.add(task)
        await db_session.flush()
        
        # Track daily completions
        tracker = StreakTracker(db_session)
        daily_completions = await tracker.track_daily_completions(test_user.id)
        
        # Should have 3 days with correct counts
        assert len(daily_completions) == 3
        assert daily_completions[(base_date - timedelta(days=2)).date()] == 3
        assert daily_completions[(base_date - timedelta(days=1)).date()] == 2
        assert daily_completions[base_date.date()] == 1

    async def test_update_streak_record_create_new(self, db_session: AsyncSession, test_user: User):
        """Test creating a new streak record"""
        tracker = StreakTracker(db_session)
        
        # Update streak record (should create new)
        last_activity = datetime.now(UTC)
        streak = await tracker.update_streak_record(
            user_id=test_user.id,
            current_streak=5,
            longest_streak=10,
            last_activity_date=last_activity,
        )
        
        # Verify record was created
        assert streak is not None
        assert streak.user_id == test_user.id
        assert streak.current_streak == 5
        assert streak.longest_streak == 10
        assert streak.last_activity_date == last_activity

    async def test_update_streak_record_update_existing(self, db_session: AsyncSession, test_user: User):
        """Test updating an existing streak record"""
        # Create initial streak record
        initial_streak = Streak(
            user_id=test_user.id,
            current_streak=3,
            longest_streak=5,
            last_activity_date=datetime.now(UTC) - timedelta(days=1),
        )
        db_session.add(initial_streak)
        await db_session.flush()
        
        # Update streak record
        tracker = StreakTracker(db_session)
        new_last_activity = datetime.now(UTC)
        updated_streak = await tracker.update_streak_record(
            user_id=test_user.id,
            current_streak=4,
            longest_streak=6,
            last_activity_date=new_last_activity,
        )
        
        # Verify record was updated
        assert updated_streak.id == initial_streak.id
        assert updated_streak.current_streak == 4
        assert updated_streak.longest_streak == 6
        assert updated_streak.last_activity_date == new_last_activity

    async def test_get_streak_record_not_found(self, db_session: AsyncSession, test_user: User):
        """Test getting streak record that doesn't exist"""
        tracker = StreakTracker(db_session)
        
        # Get streak record for user with no record
        streak = await tracker.get_streak_record(test_user.id)
        
        # Should be None
        assert streak is None

    async def test_get_streak_record_found(self, db_session: AsyncSession, test_user: User):
        """Test getting existing streak record"""
        # Create streak record
        streak_record = Streak(
            user_id=test_user.id,
            current_streak=5,
            longest_streak=10,
            last_activity_date=datetime.now(UTC),
        )
        db_session.add(streak_record)
        await db_session.flush()
        
        # Get streak record
        tracker = StreakTracker(db_session)
        retrieved_streak = await tracker.get_streak_record(test_user.id)
        
        # Verify record was retrieved
        assert retrieved_streak is not None
        assert retrieved_streak.id == streak_record.id
        assert retrieved_streak.current_streak == 5
        assert retrieved_streak.longest_streak == 10

    async def test_calculate_all_streaks(self, db_session: AsyncSession, test_user: User):
        """Test calculating all streak metrics at once"""
        # Create goal and plan
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        plan = Plan(
            user_id=test_user.id,
            goal_id=goal.id,
            title="Test Plan",
            estimated_duration_days=30,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Create tasks for 5 consecutive days
        base_date = datetime.now(UTC)
        for i in range(5):
            completion_date = base_date - timedelta(days=4-i)
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=completion_date,
            )
            db_session.add(task)
        await db_session.flush()
        
        # Calculate all streaks
        tracker = StreakTracker(db_session)
        result = await tracker.calculate_all_streaks(test_user.id)
        
        # Verify all metrics
        assert result["user_id"] == test_user.id
        assert result["current_streak"] == 5
        assert result["longest_streak"] == 5
        assert result["last_activity_date"] is not None
        assert result["last_activity_date"] == base_date.date()

    async def test_calculate_all_streaks_no_completions(self, db_session: AsyncSession, test_user: User):
        """Test calculating all streak metrics with no completions"""
        tracker = StreakTracker(db_session)
        
        # Calculate all streaks for user with no completed tasks
        result = await tracker.calculate_all_streaks(test_user.id)
        
        # Verify all metrics are zero/None
        assert result["user_id"] == test_user.id
        assert result["current_streak"] == 0
        assert result["longest_streak"] == 0
        assert result["last_activity_date"] is None

    async def test_streak_ignores_deleted_tasks(self, db_session: AsyncSession, test_user: User):
        """Test that deleted tasks are ignored in streak calculations"""
        # Create goal and plan
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        plan = Plan(
            user_id=test_user.id,
            goal_id=goal.id,
            title="Test Plan",
            estimated_duration_days=30,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Create 3 tasks, mark 2 as deleted
        base_date = datetime.now(UTC)
        for i in range(3):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=base_date - timedelta(days=2-i),
            )
            if i < 2:
                task.deleted_at = datetime.now(UTC)
            db_session.add(task)
        await db_session.flush()
        
        # Calculate streak
        tracker = StreakTracker(db_session)
        current_streak = await tracker.calculate_current_streak(test_user.id)
        
        # Should only count the non-deleted task
        assert current_streak == 1

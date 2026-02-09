"""Integration tests for ProgressCalculator service

Tests use real Docker PostgreSQL database - NO MOCKS ALLOWED

Docker Requirements:
- Docker containers must be running: docker-compose up -d
- PostgreSQL credentials: user=evopulse, password=evopulse, database=evopulse
- Tests will be skipped if Docker is not available (asyncpg not installed)
"""

import pytest
from datetime import datetime, timedelta, UTC
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.goal import Goal
from app.models.plan import Plan
from app.models.task import Task
from app.models.progress_metric import ProgressMetric
from app.models.streak import Streak
from app.services.progress_calculator import ProgressCalculator


@pytest.mark.asyncio
class TestProgressCalculator:
    """Test suite for ProgressCalculator service"""

    async def test_calculate_goal_progress_no_tasks(self, db_session: AsyncSession, test_user: User):
        """Test goal progress calculation with no tasks"""
        # Create goal
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        # Create plan with no tasks
        plan = Plan(
            user_id=test_user.id,
            goal_id=goal.id,
            title="Test Plan",
            estimated_duration_days=30,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Calculate progress
        calculator = ProgressCalculator(db_session)
        result = await calculator.calculate_goal_progress(goal.id, test_user.id)
        
        # Verify
        assert result["progress_percentage"] == 0.0
        assert result["tasks_completed"] == 0
        assert result["tasks_total"] == 0
        assert result["goal_id"] == goal.id
        assert result["user_id"] == test_user.id

    async def test_calculate_goal_progress_partial_completion(self, db_session: AsyncSession, test_user: User):
        """Test goal progress calculation with partial task completion"""
        # Create goal
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        # Create plan
        plan = Plan(
            user_id=test_user.id,
            goal_id=goal.id,
            title="Test Plan",
            estimated_duration_days=30,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Create 4 tasks, complete 2
        for i in range(4):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
            )
            if i < 2:
                task.completed_at = datetime.now(UTC)
            db_session.add(task)
        await db_session.flush()
        
        # Calculate progress
        calculator = ProgressCalculator(db_session)
        result = await calculator.calculate_goal_progress(goal.id, test_user.id)
        
        # Verify: 2/4 = 50%
        assert result["progress_percentage"] == 50.0
        assert result["tasks_completed"] == 2
        assert result["tasks_total"] == 4

    async def test_calculate_goal_progress_full_completion(self, db_session: AsyncSession, test_user: User):
        """Test goal progress calculation with all tasks completed"""
        # Create goal
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        # Create plan
        plan = Plan(
            user_id=test_user.id,
            goal_id=goal.id,
            title="Test Plan",
            estimated_duration_days=30,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Create 3 tasks, complete all
        for i in range(3):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=datetime.now(UTC),
            )
            db_session.add(task)
        await db_session.flush()
        
        # Calculate progress
        calculator = ProgressCalculator(db_session)
        result = await calculator.calculate_goal_progress(goal.id, test_user.id)
        
        # Verify: 3/3 = 100%
        assert result["progress_percentage"] == 100.0
        assert result["tasks_completed"] == 3
        assert result["tasks_total"] == 3

    async def test_calculate_plan_progress(self, db_session: AsyncSession, test_user: User):
        """Test plan progress calculation"""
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
        
        # Create 5 tasks, complete 3
        for i in range(5):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
            )
            if i < 3:
                task.completed_at = datetime.now(UTC)
            db_session.add(task)
        await db_session.flush()
        
        # Calculate progress
        calculator = ProgressCalculator(db_session)
        result = await calculator.calculate_plan_progress(plan.id, test_user.id)
        
        # Verify: 3/5 = 60%
        assert result["progress_percentage"] == 60.0
        assert result["tasks_completed"] == 3
        assert result["tasks_total"] == 5
        assert result["plan_id"] == plan.id

    async def test_calculate_success_rate_no_goals(self, db_session: AsyncSession, test_user: User):
        """Test success rate calculation with no goals"""
        calculator = ProgressCalculator(db_session)
        result = await calculator.calculate_success_rate(test_user.id)
        
        # Verify
        assert result["success_rate_percentage"] == 0.0
        assert result["goals_completed"] == 0
        assert result["goals_total"] == 0

    async def test_calculate_success_rate_partial_completion(self, db_session: AsyncSession, test_user: User):
        """Test success rate calculation with partial goal completion"""
        # Create 5 goals, complete 2
        for i in range(5):
            goal = Goal(
                user_id=test_user.id,
                title=f"Goal {i+1}",
                description=f"Goal {i+1} description",
                status="completed" if i < 2 else "active",
            )
            db_session.add(goal)
        await db_session.flush()
        
        # Calculate success rate
        calculator = ProgressCalculator(db_session)
        result = await calculator.calculate_success_rate(test_user.id)
        
        # Verify: 2/5 = 40%
        assert result["success_rate_percentage"] == 40.0
        assert result["goals_completed"] == 2
        assert result["goals_total"] == 5

    async def test_calculate_success_rate_all_completed(self, db_session: AsyncSession, test_user: User):
        """Test success rate calculation with all goals completed"""
        # Create 3 goals, complete all
        for i in range(3):
            goal = Goal(
                user_id=test_user.id,
                title=f"Goal {i+1}",
                description=f"Goal {i+1} description",
                status="completed",
            )
            db_session.add(goal)
        await db_session.flush()
        
        # Calculate success rate
        calculator = ProgressCalculator(db_session)
        result = await calculator.calculate_success_rate(test_user.id)
        
        # Verify: 3/3 = 100%
        assert result["success_rate_percentage"] == 100.0
        assert result["goals_completed"] == 3
        assert result["goals_total"] == 3

    async def test_calculate_streaks_no_completions(self, db_session: AsyncSession, test_user: User):
        """Test streak calculation with no task completions"""
        calculator = ProgressCalculator(db_session)
        result = await calculator.calculate_streaks(test_user.id)
        
        # Verify
        assert result["current_streak"] == 0
        assert result["longest_streak"] == 0
        assert result["last_activity_date"] is None

    async def test_calculate_streaks_single_day(self, db_session: AsyncSession, test_user: User):
        """Test streak calculation with single day completion"""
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
        task = Task(
            user_id=test_user.id,
            plan_id=plan.id,
            title="Task 1",
            description="Task 1 description",
            completed_at=datetime.now(UTC),
        )
        db_session.add(task)
        await db_session.flush()
        
        # Calculate streaks
        calculator = ProgressCalculator(db_session)
        result = await calculator.calculate_streaks(test_user.id)
        
        # Verify: 1 day streak
        assert result["current_streak"] == 1
        assert result["longest_streak"] == 1
        assert result["last_activity_date"] is not None

    async def test_calculate_streaks_consecutive_days(self, db_session: AsyncSession, test_user: User):
        """Test streak calculation with consecutive day completions"""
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
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=base_date - timedelta(days=4-i),
            )
            db_session.add(task)
        await db_session.flush()
        
        # Calculate streaks
        calculator = ProgressCalculator(db_session)
        result = await calculator.calculate_streaks(test_user.id)
        
        # Verify: 5 day streak
        assert result["current_streak"] == 5
        assert result["longest_streak"] == 5

    async def test_calculate_streaks_with_gap(self, db_session: AsyncSession, test_user: User):
        """Test streak calculation with gap in completions"""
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
        
        # Create tasks: 3 consecutive days, gap, 2 consecutive days
        base_date = datetime.now(UTC)
        
        # First streak: 3 days
        for i in range(3):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=base_date - timedelta(days=6-i),
            )
            db_session.add(task)
        
        # Gap: 1 day (day 3 has no task)
        
        # Second streak: 2 days
        for i in range(2):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+4}",
                description=f"Task {i+4} description",
                completed_at=base_date - timedelta(days=2-i),
            )
            db_session.add(task)
        
        await db_session.flush()
        
        # Calculate streaks
        calculator = ProgressCalculator(db_session)
        result = await calculator.calculate_streaks(test_user.id)
        
        # Verify: current streak is 2, longest is 3
        assert result["current_streak"] == 2
        assert result["longest_streak"] == 3

    async def test_record_progress_metric(self, db_session: AsyncSession, test_user: User):
        """Test recording a progress metric"""
        # Create goal
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        # Record metric
        calculator = ProgressCalculator(db_session)
        metric = await calculator.record_progress_metric(
            user_id=test_user.id,
            goal_id=goal.id,
            progress_percentage=50.0,
            tasks_completed=2,
            tasks_total=4,
        )
        
        # Verify
        assert metric.user_id == test_user.id
        assert metric.goal_id == goal.id
        assert metric.progress_percentage == 50.0
        assert metric.tasks_completed == 2
        assert metric.tasks_total == 4
        assert metric.recorded_at is not None

    async def test_update_streak_create_new(self, db_session: AsyncSession, test_user: User):
        """Test creating a new streak record"""
        calculator = ProgressCalculator(db_session)
        
        today = datetime.now(UTC).date()
        streak = await calculator.update_streak(
            user_id=test_user.id,
            current_streak=5,
            longest_streak=10,
            last_activity_date=today,
        )
        
        # Verify
        assert streak.user_id == test_user.id
        assert streak.current_streak == 5
        assert streak.longest_streak == 10
        assert streak.last_activity_date == today

    async def test_update_streak_update_existing(self, db_session: AsyncSession, test_user: User):
        """Test updating an existing streak record"""
        # Create initial streak
        initial_streak = Streak(
            user_id=test_user.id,
            current_streak=3,
            longest_streak=5,
        )
        db_session.add(initial_streak)
        await db_session.flush()
        
        # Update streak
        calculator = ProgressCalculator(db_session)
        today = datetime.now(UTC).date()
        updated_streak = await calculator.update_streak(
            user_id=test_user.id,
            current_streak=4,
            longest_streak=6,
            last_activity_date=today,
        )
        
        # Verify
        assert updated_streak.user_id == test_user.id
        assert updated_streak.current_streak == 4
        assert updated_streak.longest_streak == 6
        assert updated_streak.last_activity_date == today

    async def test_calculate_goal_progress_invalid_goal(self, db_session: AsyncSession, test_user: User):
        """Test goal progress calculation with invalid goal"""
        calculator = ProgressCalculator(db_session)
        
        # Try to calculate progress for non-existent goal
        with pytest.raises(ValueError, match="Goal .* not found"):
            await calculator.calculate_goal_progress(uuid4(), test_user.id)

    async def test_calculate_plan_progress_invalid_plan(self, db_session: AsyncSession, test_user: User):
        """Test plan progress calculation with invalid plan"""
        calculator = ProgressCalculator(db_session)
        
        # Try to calculate progress for non-existent plan
        with pytest.raises(ValueError, match="Plan .* not found"):
            await calculator.calculate_plan_progress(uuid4(), test_user.id)

    async def test_calculate_goal_progress_multiple_plans(self, db_session: AsyncSession, test_user: User):
        """Test goal progress calculation with multiple plans"""
        # Create goal
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        # Create 2 plans
        for p in range(2):
            plan = Plan(
                user_id=test_user.id,
                goal_id=goal.id,
                title=f"Plan {p+1}",
                estimated_duration_days=30,
            )
            db_session.add(plan)
        await db_session.flush()
        
        # Get plans
        from sqlalchemy import select
        plans_stmt = select(Plan).where(Plan.goal_id == goal.id)
        plans_result = await db_session.execute(plans_stmt)
        plans = plans_result.scalars().all()
        
        # Create tasks in both plans: 2 in plan 1, 3 in plan 2
        # Complete: 1 in plan 1, 2 in plan 2
        for plan_idx, plan in enumerate(plans):
            task_count = 2 if plan_idx == 0 else 3
            for i in range(task_count):
                task = Task(
                    user_id=test_user.id,
                    plan_id=plan.id,
                    title=f"Task {i+1}",
                    description=f"Task {i+1} description",
                )
                if (plan_idx == 0 and i == 0) or (plan_idx == 1 and i < 2):
                    task.completed_at = datetime.now(UTC)
                db_session.add(task)
        await db_session.flush()
        
        # Calculate progress
        calculator = ProgressCalculator(db_session)
        result = await calculator.calculate_goal_progress(goal.id, test_user.id)
        
        # Verify: (1+2)/(2+3) = 3/5 = 60%
        assert result["progress_percentage"] == 60.0
        assert result["tasks_completed"] == 3
        assert result["tasks_total"] == 5

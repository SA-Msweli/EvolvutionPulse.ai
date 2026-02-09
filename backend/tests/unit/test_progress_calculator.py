"""Unit tests for progress calculator service

These tests validate the core logic of progress calculation without database dependencies.
"""

import pytest
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.progress_calculator import ProgressCalculator
from app.models.task import Task
from app.models.goal import Goal
from app.models.plan import Plan
from app.models.streak import Streak
from app.models.progress_metric import ProgressMetric


@pytest.fixture
def mock_db():
    """Create a mock database session"""
    return AsyncMock()


@pytest.fixture
def progress_calculator(mock_db):
    """Create a progress calculator with mock database"""
    return ProgressCalculator(mock_db)


class TestCalculateGoalProgress:
    """Tests for calculate_goal_progress method"""

    @pytest.mark.asyncio
    async def test_calculate_goal_progress_with_no_tasks(self, progress_calculator, mock_db):
        """Test progress calculation when goal has no tasks"""
        goal_id = uuid4()
        user_id = uuid4()
        goal = MagicMock(spec=Goal)
        goal.id = goal_id

        # Mock database queries - need to handle both scalar and execute calls
        mock_result_goal = MagicMock()
        mock_result_goal.scalar_one_or_none = MagicMock(return_value=goal)
        
        mock_result_count = MagicMock()
        mock_result_count.scalar = MagicMock(return_value=0)
        
        # First call returns goal, subsequent calls return counts
        mock_db.execute = AsyncMock(side_effect=[
            mock_result_goal,  # Goal lookup
            mock_result_count,  # Total tasks count
            mock_result_count,  # Completed tasks count
        ])

        progress = await progress_calculator.calculate_goal_progress(goal_id, user_id)

        assert progress["progress_percentage"] == 0.0

    @pytest.mark.asyncio
    async def test_calculate_goal_progress_with_all_completed_tasks(
        self, progress_calculator, mock_db
    ):
        """Test progress calculation when all tasks are completed"""
        goal_id = uuid4()
        user_id = uuid4()
        goal = MagicMock(spec=Goal)
        goal.id = goal_id

        # Mock database queries
        mock_result_goal = MagicMock()
        mock_result_goal.scalar_one_or_none = MagicMock(return_value=goal)
        
        mock_result_count = MagicMock()
        mock_result_count.scalar = MagicMock(return_value=5)
        
        # First call returns goal, subsequent calls return counts
        mock_db.execute = AsyncMock(side_effect=[
            mock_result_goal,  # Goal lookup
            mock_result_count,  # Total tasks count
            mock_result_count,  # Completed tasks count
        ])

        progress = await progress_calculator.calculate_goal_progress(goal_id, user_id)

        assert progress["progress_percentage"] == 100.0

    @pytest.mark.asyncio
    async def test_calculate_goal_progress_with_partial_completion(
        self, progress_calculator, mock_db
    ):
        """Test progress calculation with partial task completion"""
        goal_id = uuid4()
        user_id = uuid4()
        goal = MagicMock(spec=Goal)
        goal.id = goal_id

        # Mock database queries
        mock_result_goal = MagicMock()
        mock_result_goal.scalar_one_or_none = MagicMock(return_value=goal)
        
        mock_result_total = MagicMock()
        mock_result_total.scalar = MagicMock(return_value=5)
        
        mock_result_completed = MagicMock()
        mock_result_completed.scalar = MagicMock(return_value=3)
        
        # First call returns goal, second returns total, third returns completed
        mock_db.execute = AsyncMock(side_effect=[
            mock_result_goal,      # Goal lookup
            mock_result_total,     # Total tasks count
            mock_result_completed, # Completed tasks count
        ])

        progress = await progress_calculator.calculate_goal_progress(goal_id, user_id)

        assert progress["progress_percentage"] == 60.0

    @pytest.mark.asyncio
    async def test_calculate_goal_progress_goal_not_found(self, progress_calculator, mock_db):
        """Test progress calculation when goal doesn't exist"""
        goal_id = uuid4()
        user_id = uuid4()
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none = MagicMock(return_value=None)
        mock_db.execute = AsyncMock(return_value=mock_result)

        with pytest.raises(ValueError, match="Goal .* not found"):
            await progress_calculator.calculate_goal_progress(goal_id, user_id)


class TestCalculatePlanProgress:
    """Tests for calculate_plan_progress method"""

    @pytest.mark.asyncio
    async def test_calculate_plan_progress_with_no_tasks(self, progress_calculator, mock_db):
        """Test progress calculation when plan has no tasks"""
        plan_id = uuid4()
        user_id = uuid4()
        plan = MagicMock(spec=Plan)
        plan.id = plan_id

        # Mock database queries
        mock_result_plan = MagicMock()
        mock_result_plan.scalar_one_or_none = MagicMock(return_value=plan)
        
        mock_result_count = MagicMock()
        mock_result_count.scalar = MagicMock(return_value=0)
        
        # First call returns plan, subsequent calls return counts
        mock_db.execute = AsyncMock(side_effect=[
            mock_result_plan,  # Plan lookup
            mock_result_count,  # Total tasks count
            mock_result_count,  # Completed tasks count
        ])

        progress = await progress_calculator.calculate_plan_progress(plan_id, user_id)

        assert progress["progress_percentage"] == 0.0

    @pytest.mark.asyncio
    async def test_calculate_plan_progress_with_all_completed_tasks(
        self, progress_calculator, mock_db
    ):
        """Test progress calculation when all tasks are completed"""
        plan_id = uuid4()
        user_id = uuid4()
        plan = MagicMock(spec=Plan)
        plan.id = plan_id

        # Mock database queries
        mock_result_plan = MagicMock()
        mock_result_plan.scalar_one_or_none = MagicMock(return_value=plan)
        
        mock_result_count = MagicMock()
        mock_result_count.scalar = MagicMock(return_value=10)
        
        # First call returns plan, subsequent calls return counts
        mock_db.execute = AsyncMock(side_effect=[
            mock_result_plan,  # Plan lookup
            mock_result_count,  # Total tasks count
            mock_result_count,  # Completed tasks count
        ])

        progress = await progress_calculator.calculate_plan_progress(plan_id, user_id)

        assert progress["progress_percentage"] == 100.0

    @pytest.mark.asyncio
    async def test_calculate_plan_progress_plan_not_found(self, progress_calculator, mock_db):
        """Test progress calculation when plan doesn't exist"""
        plan_id = uuid4()
        user_id = uuid4()
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none = MagicMock(return_value=None)
        mock_db.execute = AsyncMock(return_value=mock_result)

        with pytest.raises(ValueError, match="Plan .* not found"):
            await progress_calculator.calculate_plan_progress(plan_id, user_id)


class TestCalculateSuccessRate:
    """Tests for calculate_success_rate method"""

    @pytest.mark.asyncio
    async def test_calculate_success_rate_with_no_goals(self, progress_calculator, mock_db):
        """Test success rate calculation when user has no goals"""
        user_id = uuid4()
        
        # Mock execute to return 0 for both total and completed goals
        mock_result = MagicMock()
        mock_result.scalar = MagicMock(return_value=0)
        mock_db.execute = AsyncMock(return_value=mock_result)

        success_rate = await progress_calculator.calculate_success_rate(user_id)

        assert success_rate["success_rate_percentage"] == 0.0

    @pytest.mark.asyncio
    async def test_calculate_success_rate_with_all_completed_goals(
        self, progress_calculator, mock_db
    ):
        """Test success rate calculation when all goals are completed"""
        user_id = uuid4()

        # Mock execute to return 5 for both total and completed goals
        mock_result = MagicMock()
        mock_result.scalar = MagicMock(return_value=5)
        mock_db.execute = AsyncMock(return_value=mock_result)

        success_rate = await progress_calculator.calculate_success_rate(user_id)

        assert success_rate["success_rate_percentage"] == 100.0

    @pytest.mark.asyncio
    async def test_calculate_success_rate_with_partial_completion(
        self, progress_calculator, mock_db
    ):
        """Test success rate calculation with partial goal completion"""
        user_id = uuid4()

        # Mock execute to return different values for total and completed
        # First call returns 5 (total), second call returns 2 (completed)
        mock_result_total = MagicMock()
        mock_result_total.scalar = MagicMock(return_value=5)
        
        mock_result_completed = MagicMock()
        mock_result_completed.scalar = MagicMock(return_value=2)
        
        mock_db.execute = AsyncMock(side_effect=[mock_result_total, mock_result_completed])

        success_rate = await progress_calculator.calculate_success_rate(user_id)

        assert success_rate["success_rate_percentage"] == 40.0


class TestCalculateStreaks:
    """Tests for calculate_streaks method"""

    @pytest.mark.asyncio
    async def test_calculate_streaks_new_user(self, progress_calculator, mock_db):
        """Test streak calculation for new user with no completed tasks"""
        user_id = uuid4()
        
        # Mock execute to return empty list (no completion dates)
        mock_result = MagicMock()
        mock_result.fetchall = MagicMock(return_value=[])
        mock_db.execute = AsyncMock(return_value=mock_result)

        result = await progress_calculator.calculate_streaks(user_id)

        assert result["current_streak"] == 0
        assert result["longest_streak"] == 0
        assert result["last_activity_date"] is None

    @pytest.mark.asyncio
    async def test_calculate_streaks_existing_user(self, progress_calculator, mock_db):
        """Test streak calculation for user with completed tasks"""
        user_id = uuid4()
        today = datetime.now(timezone.utc).date()
        yesterday = today - timedelta(days=1)
        
        # Mock execute to return consecutive dates
        mock_result = MagicMock()
        mock_result.fetchall = MagicMock(return_value=[(yesterday,), (today,)])
        mock_db.execute = AsyncMock(return_value=mock_result)

        result = await progress_calculator.calculate_streaks(user_id)

        assert result["current_streak"] == 2
        assert result["longest_streak"] == 2
        assert result["last_activity_date"] == today


class TestUpdateStreak:
    """Tests for update_streak method"""

    @pytest.mark.asyncio
    async def test_update_streak_new_user(self, progress_calculator, mock_db):
        """Test streak update for new user"""
        user_id = uuid4()
        
        # Mock scalar to return None (no existing streak)
        mock_db.execute = AsyncMock(return_value=MagicMock(scalar_one_or_none=MagicMock(return_value=None)))
        mock_db.add = MagicMock()
        mock_db.flush = AsyncMock()

        result = await progress_calculator.update_streak(
            user_id=user_id,
            current_streak=1,
            longest_streak=1,
            last_activity_date=datetime.now(timezone.utc).date()
        )

        assert result.current_streak == 1
        assert result.longest_streak == 1

    @pytest.mark.asyncio
    async def test_update_streak_consecutive_day(self, progress_calculator, mock_db):
        """Test streak update for consecutive day completion"""
        user_id = uuid4()
        yesterday = datetime.now(timezone.utc).date() - timedelta(days=1)

        streak = MagicMock(spec=Streak)
        streak.current_streak = 5
        streak.longest_streak = 5
        streak.last_activity_date = yesterday

        mock_db.execute = AsyncMock(return_value=MagicMock(scalar_one_or_none=MagicMock(return_value=streak)))
        mock_db.flush = AsyncMock()

        result = await progress_calculator.update_streak(
            user_id=user_id,
            current_streak=6,
            longest_streak=6,
            last_activity_date=datetime.now(timezone.utc).date()
        )

        assert result.current_streak == 6
        assert result.longest_streak == 6

    @pytest.mark.asyncio
    async def test_update_streak_missed_day(self, progress_calculator, mock_db):
        """Test streak reset when user misses a day"""
        user_id = uuid4()
        two_days_ago = datetime.now(timezone.utc).date() - timedelta(days=2)

        streak = MagicMock(spec=Streak)
        streak.current_streak = 5
        streak.longest_streak = 10
        streak.last_activity_date = two_days_ago

        mock_db.execute = AsyncMock(return_value=MagicMock(scalar_one_or_none=MagicMock(return_value=streak)))
        mock_db.flush = AsyncMock()

        result = await progress_calculator.update_streak(
            user_id=user_id,
            current_streak=1,
            longest_streak=10,
            last_activity_date=datetime.now(timezone.utc).date()
        )

        assert result.current_streak == 1
        assert result.longest_streak == 10

"""Unit tests for HabitTracker service

Tests the habit formation support functionality including:
- Habit formation guidance
- Streak encouragement
- Recovery guidance
- Milestone celebrations
- Habit statistics
"""

import pytest
from datetime import datetime, UTC, timedelta
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.habit_tracker import HabitTracker
from app.models.task import Task
from app.models.coaching_message import CoachingMessage


@pytest.fixture
def mock_gemini_client():
    """Create a mock Gemini client"""
    client = AsyncMock()
    client.generate = AsyncMock(return_value={"text": "Test guidance message"})
    return client


@pytest.fixture
def mock_db_session():
    """Create a mock database session"""
    session = MagicMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    return session


@pytest.fixture
def habit_tracker(mock_gemini_client, mock_db_session):
    """Create a HabitTracker instance with mocked dependencies"""
    return HabitTracker(mock_gemini_client, mock_db_session)


class TestProvideHabitGuidance:
    """Tests for provide_habit_guidance method"""

    @pytest.mark.asyncio
    async def test_provide_habit_guidance_success(self, habit_tracker, mock_gemini_client, mock_db_session):
        """Test successful habit guidance generation"""
        user_id = uuid4()
        task_id = uuid4()
        task_title = "Morning Exercise"
        recurrence_pattern = {"frequency": "daily"}

        # Mock the database flush
        mock_db_session.flush = AsyncMock()

        # Call the method
        result = await habit_tracker.provide_habit_guidance(
            user_id=user_id,
            task_id=task_id,
            task_title=task_title,
            recurrence_pattern=recurrence_pattern,
        )

        # Verify the result
        assert result["success"] is True
        assert "guidance" in result
        assert result["task_id"] == str(task_id)
        assert result["coaching_message_id"] is not None

        # Verify Gemini was called
        mock_gemini_client.generate.assert_called_once()

        # Verify database session was used
        mock_db_session.add.assert_called_once()
        mock_db_session.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_provide_habit_guidance_with_none_recurrence(self, habit_tracker, mock_gemini_client, mock_db_session):
        """Test habit guidance with None recurrence pattern"""
        user_id = uuid4()
        task_id = uuid4()
        task_title = "Read"

        mock_db_session.flush = AsyncMock()

        result = await habit_tracker.provide_habit_guidance(
            user_id=user_id,
            task_id=task_id,
            task_title=task_title,
            recurrence_pattern=None,
        )

        assert result["success"] is True
        mock_gemini_client.generate.assert_called_once()

    @pytest.mark.asyncio
    async def test_provide_habit_guidance_gemini_error(self, habit_tracker, mock_gemini_client, mock_db_session):
        """Test habit guidance when Gemini fails"""
        user_id = uuid4()
        task_id = uuid4()
        task_title = "Morning Exercise"

        # Mock Gemini to raise an error
        mock_gemini_client.generate.side_effect = Exception("Gemini API error")

        # Verify the exception is raised
        with pytest.raises(Exception):
            await habit_tracker.provide_habit_guidance(
                user_id=user_id,
                task_id=task_id,
                task_title=task_title,
            )


class TestProvideStreakEncouragement:
    """Tests for provide_streak_encouragement method"""

    @pytest.mark.asyncio
    async def test_provide_streak_encouragement_success(self, habit_tracker, mock_gemini_client, mock_db_session):
        """Test successful streak encouragement generation"""
        user_id = uuid4()
        task_id = uuid4()
        task_title = "Morning Exercise"
        current_streak = 7

        mock_db_session.flush = AsyncMock()

        result = await habit_tracker.provide_streak_encouragement(
            user_id=user_id,
            task_id=task_id,
            task_title=task_title,
            current_streak=current_streak,
        )

        assert result["success"] is True
        assert "encouragement" in result
        assert result["current_streak"] == current_streak
        mock_gemini_client.generate.assert_called_once()

    @pytest.mark.asyncio
    async def test_provide_streak_encouragement_long_streak(self, habit_tracker, mock_gemini_client, mock_db_session):
        """Test streak encouragement for a long streak"""
        user_id = uuid4()
        task_id = uuid4()
        task_title = "Meditation"
        current_streak = 45

        mock_db_session.flush = AsyncMock()

        result = await habit_tracker.provide_streak_encouragement(
            user_id=user_id,
            task_id=task_id,
            task_title=task_title,
            current_streak=current_streak,
        )

        assert result["success"] is True
        assert result["current_streak"] == 45
        # Verify the prompt mentions milestones
        call_args = mock_gemini_client.generate.call_args
        assert "30 days" in call_args[0][0] or "66 days" in call_args[0][0]


class TestProvideRecoveryGuidance:
    """Tests for provide_recovery_guidance method"""

    @pytest.mark.asyncio
    async def test_provide_recovery_guidance_success(self, habit_tracker, mock_gemini_client, mock_db_session):
        """Test successful recovery guidance generation"""
        user_id = uuid4()
        task_id = uuid4()
        task_title = "Morning Exercise"
        previous_streak = 14

        mock_db_session.flush = AsyncMock()

        result = await habit_tracker.provide_recovery_guidance(
            user_id=user_id,
            task_id=task_id,
            task_title=task_title,
            previous_streak=previous_streak,
        )

        assert result["success"] is True
        assert "recovery_guidance" in result
        assert result["previous_streak"] == previous_streak
        mock_gemini_client.generate.assert_called_once()

    @pytest.mark.asyncio
    async def test_provide_recovery_guidance_long_streak_broken(self, habit_tracker, mock_gemini_client, mock_db_session):
        """Test recovery guidance when a long streak is broken"""
        user_id = uuid4()
        task_id = uuid4()
        task_title = "Meditation"
        previous_streak = 60

        mock_db_session.flush = AsyncMock()

        result = await habit_tracker.provide_recovery_guidance(
            user_id=user_id,
            task_id=task_id,
            task_title=task_title,
            previous_streak=previous_streak,
        )

        assert result["success"] is True
        assert result["previous_streak"] == 60
        # Verify the prompt is compassionate
        call_args = mock_gemini_client.generate.call_args
        assert "compassionate" in call_args[0][0].lower() or "normalizes" in call_args[0][0].lower()


class TestCelebrateMilestone:
    """Tests for celebrate_milestone method"""

    @pytest.mark.asyncio
    async def test_celebrate_30_day_milestone(self, habit_tracker, mock_gemini_client, mock_db_session):
        """Test celebration for 30-day milestone"""
        user_id = uuid4()
        task_id = uuid4()
        task_title = "Morning Exercise"
        days_completed = 30

        mock_db_session.flush = AsyncMock()

        result = await habit_tracker.celebrate_milestone(
            user_id=user_id,
            task_id=task_id,
            task_title=task_title,
            days_completed=days_completed,
        )

        assert result["success"] is True
        assert result["milestone_type"] == "30_days"
        assert result["milestone_name"] == "30-Day Habit Master"
        assert result["days_completed"] == 30
        mock_gemini_client.generate.assert_called_once()

    @pytest.mark.asyncio
    async def test_celebrate_66_day_milestone(self, habit_tracker, mock_gemini_client, mock_db_session):
        """Test celebration for 66-day milestone"""
        user_id = uuid4()
        task_id = uuid4()
        task_title = "Meditation"
        days_completed = 66

        mock_db_session.flush = AsyncMock()

        result = await habit_tracker.celebrate_milestone(
            user_id=user_id,
            task_id=task_id,
            task_title=task_title,
            days_completed=days_completed,
        )

        assert result["success"] is True
        assert result["milestone_type"] == "66_days"
        assert result["milestone_name"] == "66-Day Habit Expert"
        assert result["days_completed"] == 66

    @pytest.mark.asyncio
    async def test_celebrate_custom_milestone(self, habit_tracker, mock_gemini_client, mock_db_session):
        """Test celebration for custom milestone"""
        user_id = uuid4()
        task_id = uuid4()
        task_title = "Reading"
        days_completed = 50

        mock_db_session.flush = AsyncMock()

        result = await habit_tracker.celebrate_milestone(
            user_id=user_id,
            task_id=task_id,
            task_title=task_title,
            days_completed=days_completed,
        )

        assert result["success"] is True
        assert result["milestone_type"] == "custom"
        assert "50-Day Milestone" in result["milestone_name"]


class TestCheckHabitMilestones:
    """Tests for check_habit_milestones method"""

    @pytest.mark.asyncio
    async def test_check_habit_milestones_no_task(self, habit_tracker, mock_db_session):
        """Test checking milestones when task doesn't exist"""
        user_id = uuid4()
        task_id = uuid4()

        # Mock the database to return None
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute.return_value = mock_result

        result = await habit_tracker.check_habit_milestones(user_id, task_id)

        assert result is None

    @pytest.mark.asyncio
    async def test_check_habit_milestones_no_completions(self, habit_tracker, mock_db_session):
        """Test checking milestones when task has no completions"""
        user_id = uuid4()
        task_id = uuid4()

        # Mock task retrieval
        task = MagicMock()
        task.id = task_id
        task.title = "Morning Exercise"
        task.recurrence_pattern = {"frequency": "daily"}

        # Mock the database calls
        mock_result1 = AsyncMock()
        mock_result1.scalar_one_or_none.return_value = task

        mock_result2 = AsyncMock()
        mock_result2.fetchall.return_value = []

        mock_db_session.execute.side_effect = [mock_result1, mock_result2]

        result = await habit_tracker.check_habit_milestones(user_id, task_id)

        assert result is None


class TestGetHabitStats:
    """Tests for get_habit_stats method"""

    @pytest.mark.asyncio
    async def test_get_habit_stats_no_habits(self, habit_tracker, mock_db_session):
        """Test getting habit stats when user has no habits"""
        user_id = uuid4()

        # Mock the database to return no tasks
        mock_result = AsyncMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db_session.execute.return_value = mock_result

        result = await habit_tracker.get_habit_stats(user_id)

        assert result["user_id"] == str(user_id)
        assert result["total_habits"] == 0
        assert result["active_streaks"] == 0
        assert result["milestones_reached"] == 0
        assert result["habits"] == []

    @pytest.mark.asyncio
    async def test_get_habit_stats_with_habits(self, habit_tracker, mock_db_session):
        """Test getting habit stats with multiple habits"""
        user_id = uuid4()

        # Create mock tasks
        task1 = MagicMock()
        task1.id = uuid4()
        task1.title = "Morning Exercise"
        task1.recurrence_pattern = {"frequency": "daily"}

        task2 = MagicMock()
        task2.id = uuid4()
        task2.title = "Meditation"
        task2.recurrence_pattern = {"frequency": "daily"}

        # Mock the database calls
        mock_result1 = MagicMock()
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = [task1, task2]
        mock_result1.scalars.return_value = mock_scalars

        # Mock completion dates for task1 (7-day streak)
        mock_result2 = MagicMock()
        today = datetime.now(UTC).date()
        completion_dates = [today - timedelta(days=i) for i in range(7)]
        mock_result2.fetchall.return_value = [(d,) for d in reversed(completion_dates)]

        # Mock completion dates for task2 (no streak)
        mock_result3 = MagicMock()
        mock_result3.fetchall.return_value = []

        mock_db_session.execute = AsyncMock(side_effect=[mock_result1, mock_result2, mock_result3])

        result = await habit_tracker.get_habit_stats(user_id)

        assert result["user_id"] == str(user_id)
        assert result["total_habits"] == 2
        assert result["active_streaks"] == 1  # Only task1 has a streak
        assert len(result["habits"]) == 2

    @pytest.mark.asyncio
    async def test_get_habit_stats_error_handling(self, habit_tracker, mock_db_session):
        """Test error handling in get_habit_stats"""
        user_id = uuid4()

        # Mock the database to raise an error
        mock_db_session.execute.side_effect = Exception("Database error")

        result = await habit_tracker.get_habit_stats(user_id)

        assert result["user_id"] == str(user_id)
        assert result["total_habits"] == 0
        assert "error" in result


class TestMilestoneConstants:
    """Tests for milestone constants"""

    def test_milestone_constants(self, habit_tracker):
        """Test that milestone constants are correctly defined"""
        assert habit_tracker.MILESTONE_30_DAYS == 30
        assert habit_tracker.MILESTONE_66_DAYS == 66

"""Unit tests for DifficultyAdapter

These tests validate the core logic of difficulty adaptation without database dependencies.
"""

import pytest
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock, patch
import json

from app.adapters.difficulty_adapter import DifficultyAdapter
from app.models.plan import Plan
from app.models.task import Task
from app.models.goal import Goal


@pytest.fixture
def mock_db():
    """Create a mock database session"""
    return AsyncMock()


@pytest.fixture
def mock_gemini_client():
    """Create a mock Gemini client"""
    return AsyncMock()


@pytest.fixture
def difficulty_adapter(mock_db, mock_gemini_client):
    """Create a DifficultyAdapter with mock dependencies"""
    return DifficultyAdapter(mock_db, mock_gemini_client)


class TestCalculatePerformanceScore:
    """Tests for calculatePerformanceScore method"""

    @pytest.mark.asyncio
    async def test_calculate_performance_score_all_tasks_completed_on_time(
        self, difficulty_adapter, mock_db
    ):
        """Test performance score when all tasks completed on time"""
        user_id = uuid4()
        plan_id = uuid4()
        
        # Create plan
        plan = MagicMock(spec=Plan)
        plan.id = plan_id
        plan.user_id = user_id
        
        # Create tasks completed on time
        tasks = []
        for i in range(5):
            task = MagicMock(spec=Task)
            task.plan_id = plan_id
            task.user_id = user_id
            task.due_date = datetime.now(timezone.utc)
            task.completed_at = datetime.now(timezone.utc)
            task.created_at = datetime.now(timezone.utc) - timedelta(days=30)
            task.deleted_at = None
            tasks.append(task)
        
        # Mock repository methods
        difficulty_adapter.plan_repo.get_by_id = AsyncMock(return_value=plan)
        
        # Mock database query - properly handle async
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = tasks
        mock_execute = MagicMock()
        mock_execute.scalars.return_value = mock_scalars
        mock_db.execute = AsyncMock(return_value=mock_execute)
        
        performance_score = await difficulty_adapter.calculatePerformanceScore(user_id, plan_id)
        
        # All tasks completed on time: 100% completion * 0.6 + 100% time * 0.4 = 1.0
        assert performance_score == 1.0

    @pytest.mark.asyncio
    async def test_calculate_performance_score_no_tasks(
        self, difficulty_adapter, mock_db
    ):
        """Test performance score when plan has no tasks"""
        user_id = uuid4()
        plan_id = uuid4()
        
        plan = MagicMock(spec=Plan)
        plan.id = plan_id
        plan.user_id = user_id
        
        difficulty_adapter.plan_repo.get_by_id = AsyncMock(return_value=plan)
        
        # Mock database query returning empty list - properly handle async
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = []
        mock_execute = MagicMock()
        mock_execute.scalars.return_value = mock_scalars
        mock_db.execute = AsyncMock(return_value=mock_execute)
        
        performance_score = await difficulty_adapter.calculatePerformanceScore(user_id, plan_id)
        
        # No tasks: neutral score of 0.5
        assert performance_score == 0.5

    @pytest.mark.asyncio
    async def test_calculate_performance_score_partial_completion(
        self, difficulty_adapter, mock_db
    ):
        """Test performance score with partial task completion"""
        user_id = uuid4()
        plan_id = uuid4()
        
        plan = MagicMock(spec=Plan)
        plan.id = plan_id
        plan.user_id = user_id
        
        # Create 3 completed tasks, 2 pending
        tasks = []
        for i in range(3):
            task = MagicMock(spec=Task)
            task.plan_id = plan_id
            task.user_id = user_id
            task.due_date = datetime.now(timezone.utc)
            task.completed_at = datetime.now(timezone.utc)
            task.created_at = datetime.now(timezone.utc) - timedelta(days=30)
            task.deleted_at = None
            tasks.append(task)
        
        for i in range(2):
            task = MagicMock(spec=Task)
            task.plan_id = plan_id
            task.user_id = user_id
            task.due_date = datetime.now(timezone.utc)
            task.completed_at = None
            task.created_at = datetime.now(timezone.utc) - timedelta(days=30)
            task.deleted_at = None
            tasks.append(task)
        
        difficulty_adapter.plan_repo.get_by_id = AsyncMock(return_value=plan)
        
        # Mock database query - properly handle async
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = tasks
        mock_execute = MagicMock()
        mock_execute.scalars.return_value = mock_scalars
        mock_db.execute = AsyncMock(return_value=mock_execute)
        
        performance_score = await difficulty_adapter.calculatePerformanceScore(user_id, plan_id)
        
        # 60% completion * 0.6 + 100% time * 0.4 = 0.36 + 0.4 = 0.76
        assert performance_score == pytest.approx(0.76, 0.01)

    @pytest.mark.asyncio
    async def test_calculate_performance_score_plan_not_found(
        self, difficulty_adapter
    ):
        """Test performance score when plan doesn't exist"""
        user_id = uuid4()
        plan_id = uuid4()
        
        difficulty_adapter.plan_repo.get_by_id = AsyncMock(return_value=None)
        
        with pytest.raises(ValueError, match="Plan .* not found"):
            await difficulty_adapter.calculatePerformanceScore(user_id, plan_id)


class TestAdjustDifficulty:
    """Tests for adjustDifficulty method"""

    @pytest.mark.asyncio
    async def test_adjust_difficulty_increase(
        self, difficulty_adapter
    ):
        """Test difficulty increase when performance is high"""
        user_id = uuid4()
        plan_id = uuid4()
        
        # Mock calculatePerformanceScore to return high score
        difficulty_adapter.calculatePerformanceScore = AsyncMock(return_value=0.90)
        
        new_difficulty = await difficulty_adapter.adjustDifficulty(
            user_id, plan_id, "medium"
        )
        
        # Performance 0.90 > 0.85 threshold: increase from medium to hard
        assert new_difficulty == "hard"

    @pytest.mark.asyncio
    async def test_adjust_difficulty_decrease(
        self, difficulty_adapter
    ):
        """Test difficulty decrease when performance is low"""
        user_id = uuid4()
        plan_id = uuid4()
        
        # Mock calculatePerformanceScore to return low score
        difficulty_adapter.calculatePerformanceScore = AsyncMock(return_value=0.50)
        
        new_difficulty = await difficulty_adapter.adjustDifficulty(
            user_id, plan_id, "medium"
        )
        
        # Performance 0.50 < 0.60 threshold: decrease from medium to easy
        assert new_difficulty == "easy"

    @pytest.mark.asyncio
    async def test_adjust_difficulty_maintain(
        self, difficulty_adapter
    ):
        """Test difficulty maintained when performance is moderate"""
        user_id = uuid4()
        plan_id = uuid4()
        
        # Mock calculatePerformanceScore to return moderate score
        difficulty_adapter.calculatePerformanceScore = AsyncMock(return_value=0.72)
        
        new_difficulty = await difficulty_adapter.adjustDifficulty(
            user_id, plan_id, "medium"
        )
        
        # Performance 0.72 between 0.60-0.85: maintain medium
        assert new_difficulty == "medium"

    @pytest.mark.asyncio
    async def test_adjust_difficulty_hard_cannot_increase(
        self, difficulty_adapter
    ):
        """Test that hard difficulty cannot be increased further"""
        user_id = uuid4()
        plan_id = uuid4()
        
        # Mock calculatePerformanceScore to return very high score
        difficulty_adapter.calculatePerformanceScore = AsyncMock(return_value=0.95)
        
        new_difficulty = await difficulty_adapter.adjustDifficulty(
            user_id, plan_id, "hard"
        )
        
        # Already at hard: stays hard
        assert new_difficulty == "hard"

    @pytest.mark.asyncio
    async def test_adjust_difficulty_easy_cannot_decrease(
        self, difficulty_adapter
    ):
        """Test that easy difficulty cannot be decreased further"""
        user_id = uuid4()
        plan_id = uuid4()
        
        # Mock calculatePerformanceScore to return very low score
        difficulty_adapter.calculatePerformanceScore = AsyncMock(return_value=0.10)
        
        new_difficulty = await difficulty_adapter.adjustDifficulty(
            user_id, plan_id, "easy"
        )
        
        # Already at easy: stays easy
        assert new_difficulty == "easy"

    @pytest.mark.asyncio
    async def test_adjust_difficulty_invalid_difficulty(
        self, difficulty_adapter
    ):
        """Test adjustment with invalid difficulty level"""
        user_id = uuid4()
        plan_id = uuid4()
        
        with pytest.raises(ValueError, match="Invalid difficulty level"):
            await difficulty_adapter.adjustDifficulty(
                user_id, plan_id, "invalid"
            )


class TestRegeneratePlanWithDifficulty:
    """Tests for regeneratePlanWithDifficulty method"""

    @pytest.mark.asyncio
    async def test_regenerate_plan_with_difficulty(
        self, difficulty_adapter, mock_db
    ):
        """Test plan regeneration with new difficulty"""
        user_id = uuid4()
        plan_id = uuid4()
        goal_id = uuid4()
        
        # Create plan
        plan = MagicMock(spec=Plan)
        plan.id = plan_id
        plan.user_id = user_id
        plan.goal_id = goal_id
        plan.tasks = []
        plan.milestones = []
        plan.difficulty_level = "medium"
        plan.version = 1
        plan.estimated_duration_days = 90
        
        # Create goal
        goal = MagicMock(spec=Goal)
        goal.id = goal_id
        goal.title = "Learn Spanish"
        goal.description = "Become fluent in Spanish"
        
        # Mock repositories
        difficulty_adapter.plan_repo.get_by_id = AsyncMock(return_value=plan)
        
        # Mock Gemini response
        gemini_response = {
            "text": json.dumps({
                "tasks": [
                    {"title": "Task 1", "description": "Desc 1", "duration_hours": 2, "priority": "high"},
                    {"title": "Task 2", "description": "Desc 2", "duration_hours": 3, "priority": "medium"},
                ],
                "milestones": [
                    {"name": "Milestone 1", "date": "2024-03-26"},
                ],
                "estimated_duration_days": 90,
                "difficulty_level": "hard",
            })
        }
        difficulty_adapter.gemini_client.generate = AsyncMock(return_value=gemini_response)
        
        # Mock GoalRepository at the import location
        goal_repo_mock = AsyncMock()
        goal_repo_mock.get_by_id = AsyncMock(return_value=goal)
        
        with patch('app.repositories.goal_repository.GoalRepository', return_value=goal_repo_mock):
            result = await difficulty_adapter.regeneratePlanWithDifficulty(
                user_id, plan_id, "hard"
            )
            
            # Verify result - check actual keys returned by implementation
            assert result["id"] == str(plan_id)
            assert result["goal_id"] == str(goal_id)
            assert result["difficulty_level"] == "hard"
            assert result["version"] == 2
            assert len(result["tasks"]) == 2
            assert len(result["milestones"]) == 1

    @pytest.mark.asyncio
    async def test_regenerate_plan_invalid_difficulty(
        self, difficulty_adapter
    ):
        """Test plan regeneration with invalid difficulty"""
        user_id = uuid4()
        plan_id = uuid4()
        
        with pytest.raises(ValueError, match="Invalid difficulty level"):
            await difficulty_adapter.regeneratePlanWithDifficulty(
                user_id, plan_id, "invalid"
            )

    @pytest.mark.asyncio
    async def test_regenerate_plan_not_found(
        self, difficulty_adapter
    ):
        """Test plan regeneration when plan doesn't exist"""
        user_id = uuid4()
        plan_id = uuid4()
        
        difficulty_adapter.plan_repo.get_by_id = AsyncMock(return_value=None)
        
        with pytest.raises(ValueError, match="Plan .* not found"):
            await difficulty_adapter.regeneratePlanWithDifficulty(
                user_id, plan_id, "hard"
            )


class TestTrackEarlyCompletion:
    """Tests for trackEarlyCompletion method"""

    @pytest.mark.asyncio
    async def test_track_early_completion(
        self, difficulty_adapter
    ):
        """Test tracking early task completion"""
        user_id = uuid4()
        task_id = uuid4()
        
        task = MagicMock(spec=Task)
        task.id = task_id
        task.user_id = user_id
        
        difficulty_adapter.task_repo.get_by_id = AsyncMock(return_value=task)
        
        result = await difficulty_adapter.trackEarlyCompletion(user_id, task_id, 2)
        
        assert result["task_id"] == str(task_id)
        assert result["days_early"] == 2
        assert result["performance_boost"] == 0.1


class TestTrackMissedDeadline:
    """Tests for trackMissedDeadline method"""

    @pytest.mark.asyncio
    async def test_track_missed_deadline(
        self, difficulty_adapter
    ):
        """Test tracking missed task deadline"""
        user_id = uuid4()
        task_id = uuid4()
        
        task = MagicMock(spec=Task)
        task.id = task_id
        task.user_id = user_id
        
        difficulty_adapter.task_repo.get_by_id = AsyncMock(return_value=task)
        
        result = await difficulty_adapter.trackMissedDeadline(user_id, task_id, 3)
        
        assert result["task_id"] == str(task_id)
        assert result["days_late"] == 3
        assert result["performance_penalty"] == -0.25


class TestCalculateTimePerformance:
    """Tests for _calculateTimePerformance method"""

    def test_calculate_time_performance_early_completion(
        self, difficulty_adapter
    ):
        """Test time performance calculation for early completion"""
        task = MagicMock(spec=Task)
        task.due_date = datetime(2024, 1, 26, tzinfo=timezone.utc)
        task.completed_at = datetime(2024, 1, 24, tzinfo=timezone.utc)  # 2 days early
        
        score = difficulty_adapter._calculateTimePerformance([task])
        
        # Early completion: 1.0 + 0.1 = 1.1, clamped to 1.0
        assert score == 1.0

    def test_calculate_time_performance_on_time(
        self, difficulty_adapter
    ):
        """Test time performance calculation for on-time completion"""
        task = MagicMock(spec=Task)
        task.due_date = datetime(2024, 1, 26, tzinfo=timezone.utc)
        task.completed_at = datetime(2024, 1, 26, tzinfo=timezone.utc)
        
        score = difficulty_adapter._calculateTimePerformance([task])
        
        # On time: 1.0
        assert score == 1.0

    def test_calculate_time_performance_late_completion(
        self, difficulty_adapter
    ):
        """Test time performance calculation for late completion"""
        task = MagicMock(spec=Task)
        task.due_date = datetime(2024, 1, 26, tzinfo=timezone.utc)
        task.completed_at = datetime(2024, 1, 28, tzinfo=timezone.utc)  # 2 days late
        
        score = difficulty_adapter._calculateTimePerformance([task])
        
        # Late (within 3 days): 1.0 - 0.15 = 0.85
        assert score == 0.85

    def test_calculate_time_performance_missed_deadline(
        self, difficulty_adapter
    ):
        """Test time performance calculation for missed deadline"""
        task = MagicMock(spec=Task)
        task.due_date = datetime(2024, 1, 26, tzinfo=timezone.utc)
        task.completed_at = datetime(2024, 2, 2, tzinfo=timezone.utc)  # 7 days late
        
        score = difficulty_adapter._calculateTimePerformance([task])
        
        # Very late: 1.0 - 0.25 = 0.75
        assert score == 0.75

    def test_calculate_time_performance_no_tasks(
        self, difficulty_adapter
    ):
        """Test time performance calculation with no tasks"""
        score = difficulty_adapter._calculateTimePerformance([])
        
        # No tasks: neutral score of 0.5
        assert score == 0.5

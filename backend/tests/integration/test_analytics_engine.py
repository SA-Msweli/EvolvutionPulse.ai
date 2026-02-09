"""Integration tests for AnalyticsEngine service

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
from app.services.analytics_engine import AnalyticsEngine


@pytest.mark.asyncio
class TestAnalyticsEngine:
    """Test suite for AnalyticsEngine service"""

    async def test_get_time_based_analytics_no_tasks(self, db_session: AsyncSession, test_user: User):
        """Test time-based analytics with no completed tasks"""
        engine = AnalyticsEngine(db_session)
        
        result = await engine.get_time_based_analytics(test_user.id, period="month")
        
        # Verify
        assert result["period"] == "month"
        assert result["total_tasks_completed"] == 0
        assert result["tasks_completed_per_period"] == []
        assert result["average_completion_time_hours"] == 0.0
        assert result["trend"] == "stable"
        assert result["user_id"] == test_user.id

    async def test_get_time_based_analytics_daily_period(self, db_session: AsyncSession, test_user: User):
        """Test time-based analytics with daily period"""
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
        
        # Create tasks completed on different days
        base_date = datetime.now(UTC)
        for i in range(3):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=base_date - timedelta(days=2-i),
                actual_duration_hours=2,
            )
            db_session.add(task)
        await db_session.flush()
        
        # Get analytics
        engine = AnalyticsEngine(db_session)
        result = await engine.get_time_based_analytics(test_user.id, period="day")
        
        # Verify
        assert result["period"] == "day"
        assert result["total_tasks_completed"] == 3
        assert len(result["tasks_completed_per_period"]) == 3
        assert result["average_completion_time_hours"] == 2.0
        assert result["trend"] in ("improving", "declining", "stable")

    async def test_get_time_based_analytics_weekly_period(self, db_session: AsyncSession, test_user: User):
        """Test time-based analytics with weekly period"""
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
        
        # Create tasks completed in different weeks
        base_date = datetime.now(UTC)
        for i in range(4):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=base_date - timedelta(days=7*i),
                actual_duration_hours=1,
            )
            db_session.add(task)
        await db_session.flush()
        
        # Get analytics
        engine = AnalyticsEngine(db_session)
        result = await engine.get_time_based_analytics(test_user.id, period="week")
        
        # Verify
        assert result["period"] == "week"
        assert result["total_tasks_completed"] == 4
        assert len(result["tasks_completed_per_period"]) >= 1

    async def test_get_time_based_analytics_monthly_period(self, db_session: AsyncSession, test_user: User):
        """Test time-based analytics with monthly period"""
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
            estimated_duration_days=90,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Create tasks completed in different months
        base_date = datetime.now(UTC)
        # Use a wider date range to capture all tasks
        start_date = base_date - timedelta(days=90)
        end_date = base_date
        
        for i in range(3):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=base_date - timedelta(days=30*i),
                actual_duration_hours=3,
            )
            db_session.add(task)
        await db_session.flush()
        
        # Get analytics with explicit date range
        engine = AnalyticsEngine(db_session)
        result = await engine.get_time_based_analytics(
            test_user.id,
            period="month",
            start_date=start_date,
            end_date=end_date,
        )
        
        # Verify
        assert result["period"] == "month"
        assert result["total_tasks_completed"] == 3
        assert result["average_completion_time_hours"] == 3.0

    async def test_get_time_based_analytics_invalid_period(self, db_session: AsyncSession, test_user: User):
        """Test time-based analytics with invalid period"""
        engine = AnalyticsEngine(db_session)
        
        with pytest.raises(ValueError, match="Invalid period"):
            await engine.get_time_based_analytics(test_user.id, period="invalid")

    async def test_get_category_analytics_no_goals(self, db_session: AsyncSession, test_user: User):
        """Test category analytics with no goals"""
        engine = AnalyticsEngine(db_session)
        
        result = await engine.get_category_analytics(test_user.id)
        
        # Verify
        assert result == []

    async def test_get_category_analytics_single_category(self, db_session: AsyncSession, test_user: User):
        """Test category analytics with single category"""
        # Create goal with category
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            category="fitness",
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
        
        # Create tasks: 4 total, 2 completed
        for i in range(4):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                actual_duration_hours=1,
            )
            if i < 2:
                task.completed_at = datetime.now(UTC)
            db_session.add(task)
        await db_session.flush()
        
        # Get analytics
        engine = AnalyticsEngine(db_session)
        result = await engine.get_category_analytics(test_user.id)
        
        # Verify
        assert len(result) == 1
        assert result[0]["category"] == "fitness"
        assert result[0]["progress_percentage"] == 50.0
        assert result[0]["task_count"] == 4
        assert result[0]["completed_task_count"] == 2
        assert result[0]["goal_count"] == 1
        assert result[0]["completed_goal_count"] == 0

    async def test_get_category_analytics_multiple_categories(self, db_session: AsyncSession, test_user: User):
        """Test category analytics with multiple categories"""
        # Create goals with different categories
        categories = ["fitness", "learning", "health"]
        for cat in categories:
            goal = Goal(
                user_id=test_user.id,
                title=f"Goal {cat}",
                description=f"Goal {cat} description",
                category=cat,
                status="active",
            )
            db_session.add(goal)
        await db_session.flush()
        
        # Get analytics
        engine = AnalyticsEngine(db_session)
        result = await engine.get_category_analytics(test_user.id)
        
        # Verify
        assert len(result) == 3
        result_categories = [r["category"] for r in result]
        assert sorted(result_categories) == sorted(categories)

    async def test_get_category_analytics_uncategorized(self, db_session: AsyncSession, test_user: User):
        """Test category analytics with uncategorized goals"""
        # Create goal without category
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            category=None,
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        # Get analytics
        engine = AnalyticsEngine(db_session)
        result = await engine.get_category_analytics(test_user.id)
        
        # Verify
        assert len(result) == 1
        assert result[0]["category"] == "uncategorized"

    async def test_get_comparative_analytics(self, db_session: AsyncSession, test_user: User):
        """Test comparative analytics between two periods"""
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
            estimated_duration_days=60,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Create tasks in two periods
        now = datetime.now(UTC)
        
        # Period 1: 30 days ago to 15 days ago (2 tasks)
        for i in range(2):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task P1-{i+1}",
                description=f"Task P1-{i+1} description",
                completed_at=now - timedelta(days=22-i),
                actual_duration_hours=2,
            )
            db_session.add(task)
        
        # Period 2: 14 days ago to today (4 tasks)
        for i in range(4):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task P2-{i+1}",
                description=f"Task P2-{i+1} description",
                completed_at=now - timedelta(days=14-i),
                actual_duration_hours=1,
            )
            db_session.add(task)
        
        await db_session.flush()
        
        # Get comparative analytics
        engine = AnalyticsEngine(db_session)
        period1_start = now - timedelta(days=30)
        period1_end = now - timedelta(days=15)
        period2_start = now - timedelta(days=14)
        period2_end = now
        
        result = await engine.get_comparative_analytics(
            test_user.id,
            period1_start,
            period1_end,
            period2_start,
            period2_end,
        )
        
        # Verify
        assert "period1" in result
        assert "period2" in result
        assert "comparison" in result
        assert result["period1"]["total_tasks_completed"] == 2
        assert result["period2"]["total_tasks_completed"] == 4
        assert result["comparison"]["tasks_completed_change"] == 2

    async def test_get_comparative_analytics_with_completed_goals(self, db_session: AsyncSession, test_user: User):
        """Test comparative analytics with completed goals"""
        now = datetime.now(UTC)
        
        # Create 2 goals, complete 1 in period 1, 1 in period 2
        for i in range(2):
            goal = Goal(
                user_id=test_user.id,
                title=f"Goal {i+1}",
                description=f"Goal {i+1} description",
                status="completed",
                completed_at=now - timedelta(days=22-i*7),
            )
            db_session.add(goal)
        
        await db_session.flush()
        
        # Get comparative analytics
        engine = AnalyticsEngine(db_session)
        period1_start = now - timedelta(days=30)
        period1_end = now - timedelta(days=15)
        period2_start = now - timedelta(days=14)
        period2_end = now
        
        result = await engine.get_comparative_analytics(
            test_user.id,
            period1_start,
            period1_end,
            period2_start,
            period2_end,
        )
        
        # Verify
        assert "comparison" in result
        assert "improvements" in result["comparison"]
        assert "areas_needing_attention" in result["comparison"]

    async def test_get_time_based_analytics_with_date_range(self, db_session: AsyncSession, test_user: User):
        """Test time-based analytics with custom date range"""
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
        
        # Create tasks
        now = datetime.now(UTC)
        for i in range(5):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=now - timedelta(days=4-i),
                actual_duration_hours=1,
            )
            db_session.add(task)
        await db_session.flush()
        
        # Get analytics with custom date range
        engine = AnalyticsEngine(db_session)
        start_date = now - timedelta(days=2)
        end_date = now
        
        result = await engine.get_time_based_analytics(
            test_user.id,
            period="day",
            start_date=start_date,
            end_date=end_date,
        )
        
        # Verify: should only include tasks from last 2 days
        assert result["total_tasks_completed"] == 3
        assert result["start_date"] == start_date
        assert result["end_date"] == end_date

    async def test_get_category_analytics_success_rate(self, db_session: AsyncSession, test_user: User):
        """Test category analytics calculates success rate correctly"""
        # Create 3 goals in fitness category, complete 2
        for i in range(3):
            goal = Goal(
                user_id=test_user.id,
                title=f"Fitness Goal {i+1}",
                description=f"Fitness goal {i+1} description",
                category="fitness",
                status="completed" if i < 2 else "active",
            )
            db_session.add(goal)
        await db_session.flush()
        
        # Get analytics
        engine = AnalyticsEngine(db_session)
        result = await engine.get_category_analytics(test_user.id)
        
        # Verify
        assert len(result) == 1
        assert result[0]["category"] == "fitness"
        assert result[0]["success_rate_percentage"] == pytest.approx(66.67, rel=0.01)
        assert result[0]["goal_count"] == 3
        assert result[0]["completed_goal_count"] == 2

    async def test_get_time_based_analytics_trend_improving(self, db_session: AsyncSession, test_user: User):
        """Test time-based analytics trend calculation - improving"""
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
        
        # Create tasks: 1 per day for 10 days, then 3 per day for 5 days
        now = datetime.now(UTC)
        
        # First half: 1 task per day
        for i in range(10):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=now - timedelta(days=14-i),
            )
            db_session.add(task)
        
        # Second half: 3 tasks per day
        for i in range(5):
            for j in range(3):
                task = Task(
                    user_id=test_user.id,
                    plan_id=plan.id,
                    title=f"Task {10+i*3+j+1}",
                    description=f"Task {10+i*3+j+1} description",
                    completed_at=now - timedelta(days=4-i),
                )
                db_session.add(task)
        
        await db_session.flush()
        
        # Get analytics
        engine = AnalyticsEngine(db_session)
        result = await engine.get_time_based_analytics(test_user.id, period="day")
        
        # Verify trend is improving
        assert result["trend"] == "improving"

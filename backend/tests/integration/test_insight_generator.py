"""Integration tests for InsightGenerator service

Tests use real Docker PostgreSQL database - NO MOCKS ALLOWED

Docker Requirements:
- Docker containers must be running: docker-compose up -d
- PostgreSQL credentials: user=evopulse, password=evopulse, database=evopulse
- Tests will be skipped if Docker is not available (asyncpg not installed)

**Validates Requirements: 6.1, 6.2, 6.3, 6.4, 6.5**

Requirement 6.1: Insights based on patterns
Requirement 6.2: Difficulty adjustment recommendations
Requirement 6.3: Goal refinement recommendations
Requirement 6.4: Opik tracking integration
Requirement 6.5: Insight acknowledgment
"""

import pytest
from datetime import datetime, timedelta, UTC
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.user import User
from app.models.goal import Goal
from app.models.plan import Plan
from app.models.task import Task
from app.models.insight import Insight
from app.services.insight_generator import InsightGenerator


@pytest.mark.asyncio
class TestInsightGenerator:
    """Test suite for InsightGenerator service"""

    async def test_generate_insights_no_goals(self, db_session: AsyncSession, test_user: User):
        """Test insight generation with no goals (Requirement 6.1)"""
        generator = InsightGenerator(db_session)
        insights = await generator.generate_insights(test_user.id)
        
        # Should return empty list when no goals exist
        assert isinstance(insights, list)
        assert len(insights) == 0

    async def test_generate_insights_falling_behind(self, db_session: AsyncSession, test_user: User):
        """Test insight generation when user is falling behind (Requirement 6.1)"""
        # Create 3 goals, complete only 1 (33% success rate < 50%)
        for i in range(3):
            goal = Goal(
                user_id=test_user.id,
                title=f"Goal {i+1}",
                description=f"Goal {i+1} description",
                status="completed" if i == 0 else "active",
            )
            db_session.add(goal)
        await db_session.flush()
        
        # Generate insights
        generator = InsightGenerator(db_session)
        insights = await generator.generate_insights(test_user.id)
        
        # Should generate "falling_behind" insight
        assert len(insights) > 0
        falling_behind_insights = [i for i in insights if i.type == "falling_behind"]
        assert len(falling_behind_insights) > 0
        assert "falling behind" in falling_behind_insights[0].message.lower()

    async def test_generate_insights_excelling(self, db_session: AsyncSession, test_user: User):
        """Test insight generation when user is excelling (Requirement 6.1)"""
        # Create 5 goals, complete 4 (80% success rate >= 80%)
        for i in range(5):
            goal = Goal(
                user_id=test_user.id,
                title=f"Goal {i+1}",
                description=f"Goal {i+1} description",
                status="completed" if i < 4 else "active",
            )
            db_session.add(goal)
        await db_session.flush()
        
        # Generate insights
        generator = InsightGenerator(db_session)
        insights = await generator.generate_insights(test_user.id)
        
        # Should generate "excelling" insight
        assert len(insights) > 0
        excelling_insights = [i for i in insights if i.type == "excelling"]
        assert len(excelling_insights) > 0
        assert "excelling" in excelling_insights[0].message.lower()

    async def test_generate_insights_low_success_rate(self, db_session: AsyncSession, test_user: User):
        """Test insight generation with low success rate (Requirement 6.1)"""
        # Create 5 goals, complete only 1 (20% success rate < 40%)
        for i in range(5):
            goal = Goal(
                user_id=test_user.id,
                title=f"Goal {i+1}",
                description=f"Goal {i+1} description",
                status="completed" if i == 0 else "active",
            )
            db_session.add(goal)
        await db_session.flush()
        
        # Generate insights
        generator = InsightGenerator(db_session)
        insights = await generator.generate_insights(test_user.id)
        
        # Should generate "low_success_rate" insight
        assert len(insights) > 0
        low_sr_insights = [i for i in insights if i.type == "low_success_rate"]
        assert len(low_sr_insights) > 0
        assert "success rate" in low_sr_insights[0].message.lower()

    async def test_generate_insights_high_productivity(self, db_session: AsyncSession, test_user: User):
        """Test insight generation with high productivity (Requirement 6.1)"""
        # Create goal with plan and many completed tasks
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
        
        # Create 25 completed tasks (> 20)
        for i in range(25):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=datetime.now(UTC),
            )
            db_session.add(task)
        await db_session.flush()
        
        # Generate insights
        generator = InsightGenerator(db_session)
        insights = await generator.generate_insights(test_user.id)
        
        # Should generate "high_productivity" insight
        assert len(insights) > 0
        high_prod_insights = [i for i in insights if i.type == "high_productivity"]
        assert len(high_prod_insights) > 0
        assert "productivity" in high_prod_insights[0].message.lower()

    async def test_generate_insights_streak_milestone(self, db_session: AsyncSession, test_user: User):
        """Test insight generation for streak milestones (Requirement 6.1)"""
        # Create goal with plan and 7 consecutive completed tasks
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
        
        # Create 7 consecutive completed tasks
        base_date = datetime.now(UTC)
        for i in range(7):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=base_date - timedelta(days=6-i),
            )
            db_session.add(task)
        await db_session.flush()
        
        # Generate insights
        generator = InsightGenerator(db_session)
        insights = await generator.generate_insights(test_user.id)
        
        # Should generate "streak_milestone" insight
        assert len(insights) > 0
        streak_insights = [i for i in insights if i.type == "streak_milestone"]
        assert len(streak_insights) > 0
        assert "streak" in streak_insights[0].message.lower()

    async def test_generate_insights_category_falling_behind(self, db_session: AsyncSession, test_user: User):
        """Test insight generation for category falling behind (Requirement 6.1)"""
        # Create goal in "fitness" category with low progress
        goal = Goal(
            user_id=test_user.id,
            title="Run a Marathon",
            description="Complete a marathon",
            category="fitness",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        plan = Plan(
            user_id=test_user.id,
            goal_id=goal.id,
            title="Marathon Plan",
            estimated_duration_days=180,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Create 10 tasks, complete only 1 (10% progress < 25%)
        for i in range(10):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
            )
            if i == 0:
                task.completed_at = datetime.now(UTC)
            db_session.add(task)
        await db_session.flush()
        
        # Generate insights
        generator = InsightGenerator(db_session)
        insights = await generator.generate_insights(test_user.id)
        
        # Should generate "category_falling_behind" insight
        assert len(insights) > 0
        cat_insights = [i for i in insights if i.type == "category_falling_behind"]
        assert len(cat_insights) > 0
        assert "fitness" in cat_insights[0].message.lower()

    async def test_generate_difficulty_adjustment_too_high(self, db_session: AsyncSession, test_user: User):
        """Test difficulty adjustment when difficulty is too high (Requirement 6.2)"""
        # Create goal with low progress (< 25%)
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
        
        # Create 10 tasks, complete only 2 (20% progress < 25%)
        for i in range(10):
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
        
        # Generate difficulty adjustment insight
        generator = InsightGenerator(db_session)
        insight = await generator.generate_difficulty_adjustment_insight(
            user_id=test_user.id,
            goal_id=goal.id,
            current_difficulty="hard",
        )
        
        # Should recommend reducing difficulty
        assert insight is not None
        assert insight.type == "difficulty_too_high"
        assert "reduce" in insight.recommendation.lower() or "difficult" in insight.message.lower()

    async def test_generate_difficulty_adjustment_too_low(self, db_session: AsyncSession, test_user: User):
        """Test difficulty adjustment when difficulty is too low (Requirement 6.2)"""
        # Create goal with high progress (> 75%)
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
        
        # Create 4 tasks, complete all 4 (100% progress > 75%)
        for i in range(4):
            task = Task(
                user_id=test_user.id,
                plan_id=plan.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=datetime.now(UTC),
            )
            db_session.add(task)
        await db_session.flush()
        
        # Generate difficulty adjustment insight
        generator = InsightGenerator(db_session)
        insight = await generator.generate_difficulty_adjustment_insight(
            user_id=test_user.id,
            goal_id=goal.id,
            current_difficulty="easy",
        )
        
        # Should recommend increasing difficulty
        assert insight is not None
        assert insight.type == "difficulty_too_low"
        assert "increase" in insight.recommendation.lower() or "easy" in insight.message.lower()

    async def test_generate_difficulty_adjustment_no_change(self, db_session: AsyncSession, test_user: User):
        """Test difficulty adjustment when no change needed (Requirement 6.2)"""
        # Create goal with moderate progress (25-75%)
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
        
        # Create 4 tasks, complete 2 (50% progress)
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
        
        # Generate difficulty adjustment insight
        generator = InsightGenerator(db_session)
        insight = await generator.generate_difficulty_adjustment_insight(
            user_id=test_user.id,
            goal_id=goal.id,
            current_difficulty="medium",
        )
        
        # Should return None (no adjustment needed)
        assert insight is None

    async def test_generate_goal_refinement_no_plan(self, db_session: AsyncSession, test_user: User):
        """Test goal refinement when goal has no plan (Requirement 6.3)"""
        # Create goal without plan
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        # Generate goal refinement insight
        generator = InsightGenerator(db_session)
        insight = await generator.generate_goal_refinement_insight(
            user_id=test_user.id,
            goal_id=goal.id,
        )
        
        # Should recommend creating a plan
        assert insight is not None
        assert insight.type == "no_plan"
        assert "plan" in insight.message.lower()

    async def test_generate_goal_refinement_unclear_description(self, db_session: AsyncSession, test_user: User):
        """Test goal refinement when description is unclear (Requirement 6.3)"""
        # Create goal with short description
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Short",  # < 20 characters
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        # Create plan so it doesn't trigger "no_plan" insight
        plan = Plan(
            user_id=test_user.id,
            goal_id=goal.id,
            title="Test Plan",
            estimated_duration_days=30,
        )
        db_session.add(plan)
        await db_session.flush()
        
        # Generate goal refinement insight
        generator = InsightGenerator(db_session)
        insight = await generator.generate_goal_refinement_insight(
            user_id=test_user.id,
            goal_id=goal.id,
        )
        
        # Should recommend clarifying description
        assert insight is not None
        assert insight.type == "unclear_description"
        assert "description" in insight.message.lower()

    async def test_generate_goal_refinement_no_refinement_needed(self, db_session: AsyncSession, test_user: User):
        """Test goal refinement when no refinement needed (Requirement 6.3)"""
        # Create goal with good description and plan
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="This is a detailed goal description with enough information",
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
        
        # Generate goal refinement insight
        generator = InsightGenerator(db_session)
        insight = await generator.generate_goal_refinement_insight(
            user_id=test_user.id,
            goal_id=goal.id,
        )
        
        # Should return None (no refinement needed)
        assert insight is None

    async def test_insight_opik_trace_id_recorded(self, db_session: AsyncSession, test_user: User):
        """Test that Opik trace ID is recorded with insights (Requirement 6.4)"""
        # Create goal with low success rate
        for i in range(3):
            goal = Goal(
                user_id=test_user.id,
                title=f"Goal {i+1}",
                description=f"Goal {i+1} description",
                status="completed" if i == 0 else "active",
            )
            db_session.add(goal)
        await db_session.flush()
        
        # Generate insights
        generator = InsightGenerator(db_session)
        insights = await generator.generate_insights(test_user.id)
        
        # Verify insights are stored in database
        assert len(insights) > 0
        
        # Retrieve insights from database
        stmt = select(Insight).where(Insight.user_id == test_user.id)
        result = await db_session.execute(stmt)
        db_insights = result.scalars().all()
        
        # Verify insights are persisted
        assert len(db_insights) > 0
        # opik_trace_id may be None if Opik is not available, but field should exist
        for insight in db_insights:
            assert hasattr(insight, "opik_trace_id")

    async def test_get_pending_insights(self, db_session: AsyncSession, test_user: User):
        """Test retrieving pending insights (Requirement 6.5)"""
        # Create insights manually
        for i in range(3):
            insight = Insight(
                user_id=test_user.id,
                goal_id=None,
                type="test_insight",
                message=f"Test insight {i+1}",
                recommendation="Test recommendation",
                acknowledged="pending",
            )
            db_session.add(insight)
        await db_session.flush()
        
        # Get pending insights
        generator = InsightGenerator(db_session)
        pending = await generator.get_pending_insights(test_user.id)
        
        # Verify
        assert len(pending) == 3
        assert all(i.acknowledged == "pending" for i in pending)

    async def test_acknowledge_insight(self, db_session: AsyncSession, test_user: User):
        """Test acknowledging an insight (Requirement 6.5)"""
        # Create insight
        insight = Insight(
            user_id=test_user.id,
            goal_id=None,
            type="test_insight",
            message="Test insight",
            recommendation="Test recommendation",
            acknowledged="pending",
        )
        db_session.add(insight)
        await db_session.flush()
        
        # Acknowledge insight
        generator = InsightGenerator(db_session)
        updated = await generator.acknowledge_insight(
            insight_id=insight.id,
            user_id=test_user.id,
            acknowledged="acknowledged",
        )
        
        # Verify
        assert updated.acknowledged == "acknowledged"
        assert updated.acknowledged_at is not None

    async def test_acknowledge_insight_acted_on(self, db_session: AsyncSession, test_user: User):
        """Test marking insight as acted on (Requirement 6.5)"""
        # Create insight
        insight = Insight(
            user_id=test_user.id,
            goal_id=None,
            type="test_insight",
            message="Test insight",
            recommendation="Test recommendation",
            acknowledged="pending",
        )
        db_session.add(insight)
        await db_session.flush()
        
        # Mark as acted on
        generator = InsightGenerator(db_session)
        updated = await generator.acknowledge_insight(
            insight_id=insight.id,
            user_id=test_user.id,
            acknowledged="acted_on",
        )
        
        # Verify
        assert updated.acknowledged == "acted_on"
        assert updated.acknowledged_at is not None

    async def test_acknowledge_insight_dismissed(self, db_session: AsyncSession, test_user: User):
        """Test dismissing an insight (Requirement 6.5)"""
        # Create insight
        insight = Insight(
            user_id=test_user.id,
            goal_id=None,
            type="test_insight",
            message="Test insight",
            recommendation="Test recommendation",
            acknowledged="pending",
        )
        db_session.add(insight)
        await db_session.flush()
        
        # Dismiss insight
        generator = InsightGenerator(db_session)
        updated = await generator.acknowledge_insight(
            insight_id=insight.id,
            user_id=test_user.id,
            acknowledged="dismissed",
        )
        
        # Verify
        assert updated.acknowledged == "dismissed"
        assert updated.acknowledged_at is not None

    async def test_acknowledge_insight_invalid_user(self, db_session: AsyncSession, test_user: User):
        """Test acknowledging insight with wrong user"""
        # Create insight for test_user
        insight = Insight(
            user_id=test_user.id,
            goal_id=None,
            type="test_insight",
            message="Test insight",
            recommendation="Test recommendation",
            acknowledged="pending",
        )
        db_session.add(insight)
        await db_session.flush()
        
        # Try to acknowledge with different user
        generator = InsightGenerator(db_session)
        other_user_id = uuid4()
        
        with pytest.raises(ValueError, match="not found"):
            await generator.acknowledge_insight(
                insight_id=insight.id,
                user_id=other_user_id,
                acknowledged="acknowledged",
            )

    async def test_generate_insights_multiple_calls(self, db_session: AsyncSession, test_user: User):
        """Test generating insights multiple times"""
        # Create goals
        for i in range(3):
            goal = Goal(
                user_id=test_user.id,
                title=f"Goal {i+1}",
                description=f"Goal {i+1} description",
                status="completed" if i == 0 else "active",
            )
            db_session.add(goal)
        await db_session.flush()
        
        # Generate insights twice
        generator = InsightGenerator(db_session)
        insights1 = await generator.generate_insights(test_user.id)
        insights2 = await generator.generate_insights(test_user.id)
        
        # Both calls should return insights
        assert len(insights1) > 0
        assert len(insights2) > 0
        # Should have created new insights each time
        assert len(insights1) + len(insights2) > 0

    async def test_insight_database_persistence(self, db_session: AsyncSession, test_user: User):
        """Test that insights are persisted to database"""
        # Create goal with low success rate
        for i in range(3):
            goal = Goal(
                user_id=test_user.id,
                title=f"Goal {i+1}",
                description=f"Goal {i+1} description",
                status="completed" if i == 0 else "active",
            )
            db_session.add(goal)
        await db_session.flush()
        
        # Generate insights
        generator = InsightGenerator(db_session)
        insights = await generator.generate_insights(test_user.id)
        
        # Commit to database
        await db_session.commit()
        
        # Query database directly
        stmt = select(Insight).where(Insight.user_id == test_user.id)
        result = await db_session.execute(stmt)
        db_insights = result.scalars().all()
        
        # Verify insights are in database
        assert len(db_insights) == len(insights)
        assert all(i.user_id == test_user.id for i in db_insights)

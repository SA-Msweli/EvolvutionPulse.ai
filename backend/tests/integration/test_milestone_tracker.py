"""Integration tests for MilestoneTracker service

Tests use real Docker PostgreSQL database - NO MOCKS ALLOWED

Docker Requirements:
- Docker containers must be running: docker-compose up -d
- PostgreSQL credentials: user=evopulse, password=evopulse, database=evopulse
- Tests will be skipped if Docker is not available (asyncpg not installed)
"""

import pytest
from datetime import datetime, UTC
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.goal import Goal
from app.models.plan import Plan
from app.models.task import Task
from app.models.milestone import Milestone
from app.services.milestone_tracker import MilestoneTracker


@pytest.mark.asyncio
class TestMilestoneTracker:
    """Test suite for MilestoneTracker service"""

    async def test_check_milestones_no_tasks(self, db_session: AsyncSession, test_user: User):
        """Test milestone checking with no tasks (0% progress)"""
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
        
        # Check milestones
        tracker = MilestoneTracker(db_session)
        newly_achieved = await tracker.check_milestones(goal.id, test_user.id)
        
        # Verify no milestones achieved
        assert len(newly_achieved) == 0
        
        # Verify no milestones in database
        milestones = await tracker.get_milestones(goal.id, test_user.id)
        assert len(milestones) == 0

    async def test_check_milestones_25_percent(self, db_session: AsyncSession, test_user: User):
        """Test milestone checking at 25% progress"""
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
        
        # Create 4 tasks, complete 1 (25%)
        for i in range(4):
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
        
        # Check milestones
        tracker = MilestoneTracker(db_session)
        newly_achieved = await tracker.check_milestones(goal.id, test_user.id)
        
        # Verify 25% milestone achieved
        assert len(newly_achieved) == 1
        assert newly_achieved[0].progress_percentage == 25
        assert newly_achieved[0].name == "25% Complete"
        assert newly_achieved[0].notification_sent == "pending"

    async def test_check_milestones_50_percent(self, db_session: AsyncSession, test_user: User):
        """Test milestone checking at 50% progress"""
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
        
        # Create 4 tasks, complete 2 (50%)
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
        
        # Check milestones
        tracker = MilestoneTracker(db_session)
        newly_achieved = await tracker.check_milestones(goal.id, test_user.id)
        
        # Verify 25% and 50% milestones achieved
        assert len(newly_achieved) == 2
        progress_percentages = sorted([m.progress_percentage for m in newly_achieved])
        assert progress_percentages == [25, 50]

    async def test_check_milestones_75_percent(self, db_session: AsyncSession, test_user: User):
        """Test milestone checking at 75% progress"""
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
        
        # Create 4 tasks, complete 3 (75%)
        for i in range(4):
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
        
        # Check milestones
        tracker = MilestoneTracker(db_session)
        newly_achieved = await tracker.check_milestones(goal.id, test_user.id)
        
        # Verify 25%, 50%, and 75% milestones achieved
        assert len(newly_achieved) == 3
        progress_percentages = sorted([m.progress_percentage for m in newly_achieved])
        assert progress_percentages == [25, 50, 75]

    async def test_check_milestones_100_percent(self, db_session: AsyncSession, test_user: User):
        """Test milestone checking at 100% progress"""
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
        
        # Create 4 tasks, complete all (100%)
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
        
        # Check milestones
        tracker = MilestoneTracker(db_session)
        newly_achieved = await tracker.check_milestones(goal.id, test_user.id)
        
        # Verify all milestones achieved
        assert len(newly_achieved) == 4
        progress_percentages = sorted([m.progress_percentage for m in newly_achieved])
        assert progress_percentages == [25, 50, 75, 100]

    async def test_check_milestones_idempotent(self, db_session: AsyncSession, test_user: User):
        """Test that checking milestones multiple times doesn't create duplicates"""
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
        
        # Create 4 tasks, complete 2 (50%)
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
        
        # Check milestones first time
        tracker = MilestoneTracker(db_session)
        newly_achieved_1 = await tracker.check_milestones(goal.id, test_user.id)
        assert len(newly_achieved_1) == 2
        
        # Check milestones second time
        newly_achieved_2 = await tracker.check_milestones(goal.id, test_user.id)
        assert len(newly_achieved_2) == 0  # No new milestones
        
        # Verify total milestones is still 2
        all_milestones = await tracker.get_milestones(goal.id, test_user.id)
        assert len(all_milestones) == 2

    async def test_record_milestone(self, db_session: AsyncSession, test_user: User):
        """Test recording a milestone"""
        # Create goal
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        # Record milestone
        tracker = MilestoneTracker(db_session)
        milestone = await tracker.record_milestone(
            goal_id=goal.id,
            user_id=test_user.id,
            progress_percentage=50,
        )
        
        # Verify milestone
        assert milestone.goal_id == goal.id
        assert milestone.user_id == test_user.id
        assert milestone.progress_percentage == 50
        assert milestone.name == "50% Complete"
        assert milestone.achieved_at is not None
        assert milestone.notification_sent == "pending"

    async def test_record_milestone_with_plan(self, db_session: AsyncSession, test_user: User):
        """Test recording a milestone with plan reference"""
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
        
        # Record milestone with plan
        tracker = MilestoneTracker(db_session)
        milestone = await tracker.record_milestone(
            goal_id=goal.id,
            user_id=test_user.id,
            progress_percentage=75,
            plan_id=plan.id,
        )
        
        # Verify milestone
        assert milestone.plan_id == plan.id
        assert milestone.progress_percentage == 75

    async def test_get_milestones(self, db_session: AsyncSession, test_user: User):
        """Test retrieving milestones for a goal"""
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
        
        # Create 4 tasks, complete all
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
        
        # Check milestones to create them
        tracker = MilestoneTracker(db_session)
        await tracker.check_milestones(goal.id, test_user.id)
        
        # Get milestones
        milestones = await tracker.get_milestones(goal.id, test_user.id)
        
        # Verify
        assert len(milestones) == 4
        progress_percentages = [m.progress_percentage for m in milestones]
        assert progress_percentages == [25, 50, 75, 100]

    async def test_get_user_milestones(self, db_session: AsyncSession, test_user: User):
        """Test retrieving all milestones for a user"""
        # Create two goals
        goal1 = Goal(
            user_id=test_user.id,
            title="Goal 1",
            description="Goal 1 description",
            status="active",
        )
        goal2 = Goal(
            user_id=test_user.id,
            title="Goal 2",
            description="Goal 2 description",
            status="active",
        )
        db_session.add(goal1)
        db_session.add(goal2)
        await db_session.flush()
        
        # Create plans
        plan1 = Plan(
            user_id=test_user.id,
            goal_id=goal1.id,
            title="Plan 1",
            estimated_duration_days=30,
        )
        plan2 = Plan(
            user_id=test_user.id,
            goal_id=goal2.id,
            title="Plan 2",
            estimated_duration_days=30,
        )
        db_session.add(plan1)
        db_session.add(plan2)
        await db_session.flush()
        
        # Create tasks for goal1 (complete 2 of 4 = 50%)
        for i in range(4):
            task = Task(
                user_id=test_user.id,
                plan_id=plan1.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
            )
            if i < 2:
                task.completed_at = datetime.now(UTC)
            db_session.add(task)
        
        # Create tasks for goal2 (complete all 4 = 100%)
        for i in range(4):
            task = Task(
                user_id=test_user.id,
                plan_id=plan2.id,
                title=f"Task {i+1}",
                description=f"Task {i+1} description",
                completed_at=datetime.now(UTC),
            )
            db_session.add(task)
        await db_session.flush()
        
        # Check milestones for both goals
        tracker = MilestoneTracker(db_session)
        await tracker.check_milestones(goal1.id, test_user.id)
        await tracker.check_milestones(goal2.id, test_user.id)
        
        # Get all user milestones
        milestones = await tracker.get_user_milestones(test_user.id)
        
        # Verify
        assert len(milestones) == 6  # 2 for goal1 (25%, 50%) + 4 for goal2 (25%, 50%, 75%, 100%)
        
        # Verify goal1 milestones
        goal1_milestones = [m for m in milestones if m.goal_id == goal1.id]
        assert len(goal1_milestones) == 2
        
        # Verify goal2 milestones
        goal2_milestones = [m for m in milestones if m.goal_id == goal2.id]
        assert len(goal2_milestones) == 4

    async def test_mark_notification_sent(self, db_session: AsyncSession, test_user: User):
        """Test marking a milestone notification as sent"""
        # Create goal
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        # Record milestone
        tracker = MilestoneTracker(db_session)
        milestone = await tracker.record_milestone(
            goal_id=goal.id,
            user_id=test_user.id,
            progress_percentage=50,
        )
        
        # Verify initial state
        assert milestone.notification_sent == "pending"
        
        # Mark notification as sent
        updated_milestone = await tracker.mark_notification_sent(milestone.id)
        
        # Verify updated state
        assert updated_milestone.notification_sent == "sent"

    async def test_check_milestones_invalid_goal(self, db_session: AsyncSession, test_user: User):
        """Test checking milestones for non-existent goal"""
        tracker = MilestoneTracker(db_session)
        
        # Try to check milestones for non-existent goal
        with pytest.raises(ValueError, match="Goal .* not found"):
            await tracker.check_milestones(uuid4(), test_user.id)

    async def test_record_milestone_invalid_goal(self, db_session: AsyncSession, test_user: User):
        """Test recording milestone for non-existent goal"""
        tracker = MilestoneTracker(db_session)
        
        # Try to record milestone for non-existent goal
        with pytest.raises(ValueError, match="Goal .* not found"):
            await tracker.record_milestone(
                goal_id=uuid4(),
                user_id=test_user.id,
                progress_percentage=50,
            )

    async def test_get_milestones_invalid_goal(self, db_session: AsyncSession, test_user: User):
        """Test getting milestones for non-existent goal"""
        tracker = MilestoneTracker(db_session)
        
        # Try to get milestones for non-existent goal
        with pytest.raises(ValueError, match="Goal .* not found"):
            await tracker.get_milestones(uuid4(), test_user.id)

    async def test_mark_notification_sent_invalid_milestone(self, db_session: AsyncSession):
        """Test marking notification sent for non-existent milestone"""
        tracker = MilestoneTracker(db_session)
        
        # Try to mark notification for non-existent milestone
        with pytest.raises(ValueError, match="Milestone .* not found"):
            await tracker.mark_notification_sent(uuid4())

    async def test_milestone_descriptions(self, db_session: AsyncSession, test_user: User):
        """Test milestone descriptions for different progress levels"""
        # Create goal
        goal = Goal(
            user_id=test_user.id,
            title="Test Goal",
            description="Test goal description",
            status="active",
        )
        db_session.add(goal)
        await db_session.flush()
        
        # Record milestones at different progress levels
        tracker = MilestoneTracker(db_session)
        
        milestone_25 = await tracker.record_milestone(
            goal_id=goal.id,
            user_id=test_user.id,
            progress_percentage=25,
        )
        
        milestone_50 = await tracker.record_milestone(
            goal_id=goal.id,
            user_id=test_user.id,
            progress_percentage=50,
        )
        
        milestone_75 = await tracker.record_milestone(
            goal_id=goal.id,
            user_id=test_user.id,
            progress_percentage=75,
        )
        
        milestone_100 = await tracker.record_milestone(
            goal_id=goal.id,
            user_id=test_user.id,
            progress_percentage=100,
        )
        
        # Verify descriptions
        assert "1/4" in milestone_25.description
        assert "Halfway" in milestone_50.description
        assert "Almost done" in milestone_75.description
        assert "Congratulations" in milestone_100.description

"""Plan repository for database operations on plans"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.plan import Plan
from app.models.plan_version import PlanVersion


class PlanRepository:
    """Repository for plan database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize repository with database session"""
        self.db = db

    async def create_plan(
        self,
        user_id: UUID,
        goal_id: UUID,
        title: str,
        description: Optional[str] = None,
        tasks: Optional[dict] = None,
        milestones: Optional[dict] = None,
        estimated_duration_days: Optional[int] = None,
        difficulty_level: str = "medium",
        status: str = "draft",
    ) -> Plan:
        """Create a new plan"""
        plan = Plan(
            user_id=user_id,
            goal_id=goal_id,
            title=title,
            description=description,
            tasks=tasks or {},
            milestones=milestones or {},
            estimated_duration_days=estimated_duration_days,
            difficulty_level=difficulty_level,
            status=status,
            version=1,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.db.add(plan)
        await self.db.flush()
        return plan

    async def get_plan_by_id(self, plan_id: UUID) -> Optional[Plan]:
        """Get plan by ID (excludes deleted plans)"""
        stmt = select(Plan).where(
            and_(
                Plan.id == plan_id,
                Plan.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_plans(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
        status: Optional[str] = None,
    ) -> list[Plan]:
        """Get user's plans with optional filtering"""
        conditions = [
            Plan.user_id == user_id,
            Plan.deleted_at.is_(None),
        ]

        if status:
            conditions.append(Plan.status == status)

        stmt = (
            select(Plan)
            .where(and_(*conditions))
            .order_by(Plan.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_goal_plans(
        self,
        goal_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Plan]:
        """Get all plans for a goal"""
        stmt = (
            select(Plan)
            .where(
                and_(
                    Plan.goal_id == goal_id,
                    Plan.deleted_at.is_(None),
                )
            )
            .order_by(Plan.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_user_plans(
        self,
        user_id: UUID,
        status: Optional[str] = None,
    ) -> int:
        """Count user's plans with optional filtering"""
        conditions = [
            Plan.user_id == user_id,
            Plan.deleted_at.is_(None),
        ]

        if status:
            conditions.append(Plan.status == status)

        stmt = select(Plan).where(and_(*conditions))
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def update_plan(
        self,
        plan_id: UUID,
        updates: dict,
    ) -> Optional[Plan]:
        """Update plan fields"""
        plan = await self.get_plan_by_id(plan_id)
        if not plan:
            return None

        # Update allowed fields
        allowed_fields = {
            "title",
            "description",
            "tasks",
            "milestones",
            "estimated_duration_days",
            "actual_duration_days",
            "difficulty_level",
            "status",
            "completed_at",
        }

        for field, value in updates.items():
            if field in allowed_fields:
                setattr(plan, field, value)

        plan.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        
        # Refresh the object to ensure it's synchronized with the database
        await self.db.refresh(plan)
        
        return plan

    async def delete_plan(self, plan_id: UUID) -> bool:
        """Soft delete a plan"""
        plan = await self.get_plan_by_id(plan_id)
        if not plan:
            return False

        plan.deleted_at = datetime.now(timezone.utc)
        plan.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return True

    async def increment_version(self, plan_id: UUID) -> Optional[Plan]:
        """Increment plan version"""
        plan = await self.get_plan_by_id(plan_id)
        if not plan:
            return None

        plan.version += 1
        plan.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        await self.db.refresh(plan)
        
        return plan

    async def create_version(
        self,
        plan_id: UUID,
        version_number: int,
        title: str,
        description: Optional[str] = None,
        tasks: Optional[dict] = None,
        milestones: Optional[dict] = None,
        estimated_duration_days: Optional[int] = None,
        difficulty_level: Optional[str] = None,
        status: str = "draft",
        change_summary: Optional[str] = None,
    ) -> PlanVersion:
        """Create a new plan version"""
        version = PlanVersion(
            plan_id=plan_id,
            version_number=version_number,
            title=title,
            description=description,
            tasks=tasks or {},
            milestones=milestones or {},
            estimated_duration_days=estimated_duration_days,
            difficulty_level=difficulty_level,
            status=status,
            change_summary=change_summary,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.db.add(version)
        await self.db.flush()
        return version

    async def get_plan_versions(
        self,
        plan_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[PlanVersion]:
        """Get all versions of a plan"""
        stmt = (
            select(PlanVersion)
            .where(PlanVersion.plan_id == plan_id)
            .order_by(PlanVersion.version_number.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_plan_version(
        self,
        plan_id: UUID,
        version_number: int,
    ) -> Optional[PlanVersion]:
        """Get a specific version of a plan"""
        stmt = select(PlanVersion).where(
            and_(
                PlanVersion.plan_id == plan_id,
                PlanVersion.version_number == version_number,
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def count_plan_versions(self, plan_id: UUID) -> int:
        """Count versions of a plan"""
        stmt = select(PlanVersion).where(PlanVersion.plan_id == plan_id)
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

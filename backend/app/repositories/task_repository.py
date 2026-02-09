"""Task repository for database operations on tasks"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task import Task


class TaskRepository:
    """Repository for task database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize repository with database session"""
        self.db = db

    async def create_task(
        self,
        plan_id: UUID,
        user_id: UUID,
        title: str,
        description: Optional[str] = None,
        priority: str = "medium",
        due_date: Optional[datetime] = None,
        estimated_duration_hours: Optional[int] = None,
        dependencies: Optional[list[UUID]] = None,
        parent_task_id: Optional[UUID] = None,
        recurrence_pattern: Optional[dict] = None,
    ) -> Task:
        """Create a new task"""
        task = Task(
            plan_id=plan_id,
            user_id=user_id,
            title=title,
            description=description,
            priority=priority,
            due_date=due_date,
            estimated_duration_hours=estimated_duration_hours,
            dependencies=dependencies or [],
            parent_task_id=parent_task_id,
            recurrence_pattern=recurrence_pattern,
            status="pending",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.db.add(task)
        await self.db.flush()
        return task

    async def get_task_by_id(self, task_id: UUID) -> Optional[Task]:
        """Get task by ID (excludes deleted tasks)"""
        stmt = select(Task).where(
            and_(
                Task.id == task_id,
                Task.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id(self, task_id: UUID) -> Optional[Task]:
        """Get task by ID (alias for get_task_by_id for compatibility)"""
        return await self.get_task_by_id(task_id)

    async def get_user_tasks(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        plan_id: Optional[UUID] = None,
    ) -> list[Task]:
        """Get user's tasks with optional filtering"""
        conditions = [
            Task.user_id == user_id,
            Task.deleted_at.is_(None),
        ]

        if status:
            conditions.append(Task.status == status)
        if priority:
            conditions.append(Task.priority == priority)
        if plan_id:
            conditions.append(Task.plan_id == plan_id)

        stmt = (
            select(Task)
            .where(and_(*conditions))
            .order_by(Task.due_date.asc(), Task.priority.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_user_tasks(
        self,
        user_id: UUID,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        plan_id: Optional[UUID] = None,
    ) -> int:
        """Count user's tasks with optional filtering"""
        conditions = [
            Task.user_id == user_id,
            Task.deleted_at.is_(None),
        ]

        if status:
            conditions.append(Task.status == status)
        if priority:
            conditions.append(Task.priority == priority)
        if plan_id:
            conditions.append(Task.plan_id == plan_id)

        stmt = select(Task).where(and_(*conditions))
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def update_task(
        self,
        task_id: UUID,
        updates: dict,
    ) -> Optional[Task]:
        """Update a task"""
        task = await self.get_task_by_id(task_id)
        if not task:
            return None

        # Update fields
        for key, value in updates.items():
            if hasattr(task, key):
                setattr(task, key, value)

        # Update timestamp
        task.updated_at = datetime.now(timezone.utc)

        await self.db.flush()
        return task

    async def delete_task(self, task_id: UUID) -> bool:
        """Soft delete a task"""
        task = await self.get_task_by_id(task_id)
        if not task:
            return False

        task.deleted_at = datetime.now(timezone.utc)
        task.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return True

    async def get_plan_tasks(
        self,
        plan_id: UUID,
        skip: int = 0,
        limit: int = 20,
        status: Optional[str] = None,
    ) -> list[Task]:
        """Get all tasks for a plan"""
        conditions = [
            Task.plan_id == plan_id,
            Task.deleted_at.is_(None),
        ]

        if status:
            conditions.append(Task.status == status)

        stmt = (
            select(Task)
            .where(and_(*conditions))
            .order_by(Task.due_date.asc(), Task.priority.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_plan_tasks(
        self,
        plan_id: UUID,
        status: Optional[str] = None,
    ) -> int:
        """Count tasks for a plan"""
        conditions = [
            Task.plan_id == plan_id,
            Task.deleted_at.is_(None),
        ]

        if status:
            conditions.append(Task.status == status)

        stmt = select(Task).where(and_(*conditions))
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def get_subtasks(
        self,
        parent_task_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Task]:
        """Get all subtasks for a parent task"""
        stmt = (
            select(Task)
            .where(
                and_(
                    Task.parent_task_id == parent_task_id,
                    Task.deleted_at.is_(None),
                )
            )
            .order_by(Task.due_date.asc(), Task.priority.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_subtasks(self, parent_task_id: UUID) -> int:
        """Count subtasks for a parent task"""
        stmt = select(Task).where(
            and_(
                Task.parent_task_id == parent_task_id,
                Task.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def get_tasks_by_ids(self, task_ids: list[UUID]) -> list[Task]:
        """Get multiple tasks by IDs"""
        if not task_ids:
            return []

        stmt = select(Task).where(
            and_(
                Task.id.in_(task_ids),
                Task.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_dependent_tasks(self, task_id: UUID) -> list[Task]:
        """Get all tasks that depend on this task"""
        # Tasks that have this task_id in their dependencies array
        stmt = select(Task).where(
            and_(
                Task.dependencies.contains([task_id]),
                Task.deleted_at.is_(None),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

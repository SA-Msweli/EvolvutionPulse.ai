"""Task share repository for database operations on task shares"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task_share import TaskShare


class TaskShareRepository:
    """Repository for task share database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize repository with database session"""
        self.db = db

    async def create_share(
        self,
        task_id: UUID,
        owner_id: UUID,
        shared_with_id: UUID,
        permission: str = "view",
    ) -> TaskShare:
        """Create a new task share"""
        share = TaskShare(
            task_id=task_id,
            owner_id=owner_id,
            shared_with_id=shared_with_id,
            permission=permission,
            shared_at=datetime.now(timezone.utc),
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.db.add(share)
        await self.db.flush()
        return share

    async def get_share_by_id(self, share_id: UUID) -> Optional[TaskShare]:
        """Get share by ID"""
        stmt = select(TaskShare).where(TaskShare.id == share_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_task_shares(self, task_id: UUID) -> list[TaskShare]:
        """Get all shares for a task"""
        stmt = select(TaskShare).where(TaskShare.task_id == task_id)
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_user_shares(self, user_id: UUID) -> list[TaskShare]:
        """Get all shares created by a user"""
        stmt = select(TaskShare).where(TaskShare.owner_id == user_id)
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_shared_with_user(
        self,
        task_id: UUID,
        shared_with_id: UUID,
    ) -> Optional[TaskShare]:
        """Get share for a specific user"""
        stmt = select(TaskShare).where(
            and_(
                TaskShare.task_id == task_id,
                TaskShare.shared_with_id == shared_with_id,
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def delete_share(self, share_id: UUID) -> bool:
        """Delete a share"""
        share = await self.get_share_by_id(share_id)
        if not share:
            return False

        await self.db.delete(share)
        await self.db.flush()
        return True

    async def count_task_shares(self, task_id: UUID) -> int:
        """Count shares for a task"""
        stmt = select(TaskShare).where(TaskShare.task_id == task_id)
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

    async def check_user_has_access(
        self,
        task_id: UUID,
        user_id: UUID,
    ) -> bool:
        """Check if a user has access to a task through sharing"""
        stmt = select(TaskShare).where(
            and_(
                TaskShare.task_id == task_id,
                TaskShare.shared_with_id == user_id,
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def get_user_access_permission(
        self,
        task_id: UUID,
        user_id: UUID,
    ) -> Optional[str]:
        """Get the permission level a user has for a task"""
        share = await self.get_shared_with_user(task_id, user_id)
        if not share:
            return None
        return share.permission

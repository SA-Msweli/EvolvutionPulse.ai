"""Goal share repository for database operations on goal shares"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.goal_share import GoalShare


class GoalShareRepository:
    """Repository for goal share database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize repository with database session"""
        self.db = db

    async def create_share(
        self,
        goal_id: UUID,
        shared_by_user_id: UUID,
        permissions: str,
        share_token: str,
        shared_with_user_id: Optional[UUID] = None,
        expires_at: Optional[datetime] = None,
    ) -> GoalShare:
        """Create a new goal share"""
        share = GoalShare(
            goal_id=goal_id,
            shared_by_user_id=shared_by_user_id,
            shared_with_user_id=shared_with_user_id,
            permissions=permissions,
            share_token=share_token,
            expires_at=expires_at,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.db.add(share)
        await self.db.flush()
        return share

    async def get_share_by_token(self, share_token: str) -> Optional[GoalShare]:
        """Get share by token"""
        stmt = select(GoalShare).where(GoalShare.share_token == share_token)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_share_by_id(self, share_id: UUID) -> Optional[GoalShare]:
        """Get share by ID"""
        stmt = select(GoalShare).where(GoalShare.id == share_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_goal_shares(self, goal_id: UUID) -> list[GoalShare]:
        """Get all shares for a goal"""
        stmt = select(GoalShare).where(GoalShare.goal_id == goal_id)
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_user_shares(self, user_id: UUID) -> list[GoalShare]:
        """Get all shares created by a user"""
        stmt = select(GoalShare).where(GoalShare.shared_by_user_id == user_id)
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def delete_share(self, share_id: UUID) -> bool:
        """Delete a share"""
        share = await self.get_share_by_id(share_id)
        if not share:
            return False

        await self.db.delete(share)
        await self.db.flush()
        return True

    async def is_share_expired(self, share: GoalShare) -> bool:
        """Check if a share has expired"""
        if share.expires_at is None:
            return False
        return datetime.now(timezone.utc) > share.expires_at

    async def count_goal_shares(self, goal_id: UUID) -> int:
        """Count shares for a goal"""
        stmt = select(GoalShare).where(GoalShare.goal_id == goal_id)
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

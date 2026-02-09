"""User repository for database operations on users"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


class UserRepository:
    """Repository for user database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize repository with database session"""
        self.db = db

    async def create_user(
        self,
        email: str,
        password_hash: str,
        name: str,
    ) -> User:
        """Create a new user"""
        user = User(
            email=email.lower(),
            password_hash=password_hash,
            name=name,
            email_verified=False,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.db.add(user)
        await self.db.flush()
        return user

    async def get_user_by_id(self, user_id: UUID) -> Optional[User]:
        """Get user by ID"""
        stmt = select(User).where(
            User.id == user_id,
            User.deleted_at.is_(None),
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_by_email(self, email: str) -> Optional[User]:
        """Get user by email"""
        stmt = select(User).where(
            User.email == email.lower(),
            User.deleted_at.is_(None),
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def update_user(
        self,
        user_id: UUID,
        updates: dict,
    ) -> Optional[User]:
        """Update user fields"""
        # Get the user first
        user = await self.get_user_by_id(user_id)
        if not user:
            return None

        # Update allowed fields
        allowed_fields = {"name", "email", "email_verified"}
        for field, value in updates.items():
            if field in allowed_fields:
                if field == "email":
                    value = value.lower()
                setattr(user, field, value)

        user.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return user

    async def delete_user(self, user_id: UUID) -> bool:
        """Soft delete a user"""
        user = await self.get_user_by_id(user_id)
        if not user:
            return False

        user.deleted_at = datetime.now(timezone.utc)
        user.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return True

    async def verify_email(self, user_id: UUID) -> bool:
        """Mark user's email as verified"""
        user = await self.get_user_by_id(user_id)
        if not user:
            return False

        user.email_verified = True
        user.updated_at = datetime.now(timezone.utc)
        await self.db.flush()
        return True

    async def get_all_users(
        self,
        skip: int = 0,
        limit: int = 20,
    ) -> list[User]:
        """Get all non-deleted users with pagination"""
        stmt = (
            select(User)
            .where(User.deleted_at.is_(None))
            .order_by(User.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_users(self) -> int:
        """Count all non-deleted users"""
        stmt = select(User).where(User.deleted_at.is_(None))
        result = await self.db.execute(stmt)
        return len(result.scalars().all())

"""Session repository for database operations on sessions"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.session import Session


class SessionRepository:
    """Repository for session database operations"""

    def __init__(self, db: AsyncSession):
        """Initialize repository with database session"""
        self.db = db

    async def create_session(
        self,
        user_id: UUID,
        token_hash: str,
        ip_address: Optional[str],
        user_agent: Optional[str],
        expires_at: datetime,
    ) -> Session:
        """Create a new session"""
        session = Session(
            user_id=user_id,
            token_hash=token_hash,
            ip_address=ip_address,
            user_agent=user_agent,
            expires_at=expires_at,
            last_activity_at=datetime.now(timezone.utc),
        )
        self.db.add(session)
        await self.db.flush()
        return session

    async def get_session_by_token_hash(self, token_hash: str) -> Optional[Session]:
        """Get session by token hash"""
        stmt = select(Session).where(Session.token_hash == token_hash)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_session_by_user_id(self, user_id: UUID) -> list[Session]:
        """Get all active sessions for a user"""
        stmt = select(Session).where(
            Session.user_id == user_id,
            Session.expires_at > datetime.now(timezone.utc),
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def update_last_activity(self, session_id: UUID) -> bool:
        """Update last activity timestamp for a session"""
        stmt = select(Session).where(Session.id == session_id)
        result = await self.db.execute(stmt)
        session = result.scalar_one_or_none()

        if not session:
            return False

        session.last_activity_at = datetime.now(timezone.utc)
        await self.db.flush()
        return True

    async def delete_session(self, session_id: UUID) -> bool:
        """Delete a session"""
        stmt = delete(Session).where(Session.id == session_id)
        result = await self.db.execute(stmt)
        await self.db.flush()
        return result.rowcount > 0

    async def delete_expired_sessions(self) -> int:
        """Delete all expired sessions"""
        stmt = delete(Session).where(Session.expires_at <= datetime.now(timezone.utc))
        result = await self.db.execute(stmt)
        await self.db.flush()
        return result.rowcount

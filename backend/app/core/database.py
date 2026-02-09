"""Database dependency for FastAPI"""

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.utils.database import db_manager


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Get database session for dependency injection"""
    async for session in db_manager.get_session():
        yield session

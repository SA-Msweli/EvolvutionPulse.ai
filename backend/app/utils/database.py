"""Database utilities and connection management"""

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    create_async_engine,
    async_sessionmaker,
)
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.utils.logger import Logger

logger = Logger(__name__)


class DatabaseManager:
    """Manages database connections and sessions"""

    def __init__(self):
        self.engine = None
        self.async_session_maker = None

    async def initialize(self) -> None:
        """Initialize database connection pool"""
        try:
            # Convert postgresql:// to postgresql+asyncpg://
            database_url = settings.database_url.replace(
                "postgresql://", "postgresql+asyncpg://"
            )

            self.engine = create_async_engine(
                database_url,
                echo=settings.debug,
                pool_size=settings.database_pool_size,
                max_overflow=settings.database_max_overflow,
                pool_recycle=settings.database_pool_recycle,
                pool_pre_ping=True,
            )

            self.async_session_maker = async_sessionmaker(
                self.engine,
                class_=AsyncSession,
                expire_on_commit=False,
            )

            logger.info("Database connection pool initialized")
        except Exception as e:
            logger.error("Failed to initialize database", error=e)
            raise

    async def close(self) -> None:
        """Close database connection pool"""
        if self.engine:
            await self.engine.dispose()
            logger.info("Database connection pool closed")

    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get a database session"""
        if not self.async_session_maker:
            raise RuntimeError("Database not initialized")

        async with self.async_session_maker() as session:
            try:
                yield session
            except Exception as e:
                await session.rollback()
                logger.error("Database session error", error=e)
                raise
            finally:
                await session.close()

    async def health_check(self) -> bool:
        """Check database connectivity"""
        try:
            if not self.engine:
                return False

            async with self.engine.begin() as conn:
                await conn.execute("SELECT 1")
            return True
        except Exception as e:
            logger.error("Database health check failed", error=e)
            return False


# Global database manager instance
db_manager = DatabaseManager()

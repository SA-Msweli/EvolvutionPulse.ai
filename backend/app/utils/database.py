"""Database utilities and connection management"""

from typing import AsyncGenerator
import os

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    create_async_engine,
    async_sessionmaker,
)
from sqlalchemy.pool import NullPool
from sqlalchemy import text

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
            # Skip migrations in test environments to avoid blocking
            # Tests will create tables via fixtures
            is_test = os.getenv("PYTEST_CURRENT_TEST") is not None
            
            # Run migrations if AUTO_MIGRATE is enabled and not in test
            if not is_test and os.getenv("AUTO_MIGRATE", "true").lower() == "true":
                try:
                    self._run_migrations()
                except Exception as e:
                    logger.warning(f"Failed to run migrations: {e}")
                    # Don't fail startup if migrations fail - allow manual recovery

            # Convert postgresql:// to postgresql+asyncpg://
            database_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")

            # Use NullPool in test environments to avoid connection pooling issues
            pool_class = NullPool if is_test else None

            engine_kwargs = {
                "echo": settings.debug,
                "pool_pre_ping": True,
            }

            if pool_class:
                engine_kwargs["poolclass"] = pool_class
            else:
                engine_kwargs["pool_size"] = settings.database_pool_size
                engine_kwargs["max_overflow"] = settings.database_max_overflow
                engine_kwargs["pool_recycle"] = settings.database_pool_recycle

            self.engine = create_async_engine(database_url, **engine_kwargs)

            self.async_session_maker = async_sessionmaker(
                self.engine,
                class_=AsyncSession,
                expire_on_commit=False,
            )

            logger.info("Database connection pool initialized")
        except Exception as e:
            logger.error("Failed to initialize database", error=e)
            raise

    def _run_migrations(self) -> None:
        """Run pending database migrations"""
        try:
            from app.utils.migrations import migration_runner

            logger.info("Running database migrations")
            migration_runner.upgrade("head")
            logger.info("Database migrations completed successfully")
        except ImportError as e:
            logger.warning(f"Migration runner not available: {e}")
            # Don't fail - migrations are optional
        except Exception as e:
            logger.error("Failed to run migrations", error=e)
            # Don't raise - allow app to start even if migrations fail
            # This allows for manual migration recovery
            logger.warning("Continuing startup despite migration failure")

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
                # Commit the transaction after the request completes
                await session.commit()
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
                logger.error("Database health check failed: engine is None")
                return False

            async with self.engine.begin() as conn:
                await conn.execute(text("SELECT 1"))
            return True
        except Exception as e:
            logger.error("Database health check failed", error=str(e), error_type=type(e).__name__)
            return False


# Global database manager instance
db_manager = DatabaseManager()

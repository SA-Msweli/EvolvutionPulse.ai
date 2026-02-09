"""Database migration utilities"""

import os
import sys
from pathlib import Path
from typing import Optional

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.core.config import settings
from app.utils.logger import Logger

logger = Logger(__name__)


class MigrationRunner:
    """Manages database migrations using Alembic"""

    def __init__(self):
        """Initialize migration runner"""
        # Get the path to alembic.ini
        backend_dir = Path(__file__).parent.parent.parent
        self.alembic_ini_path = backend_dir / "alembic.ini"
        self.migrations_dir = backend_dir / "migrations"

        if not self.alembic_ini_path.exists():
            raise FileNotFoundError(f"alembic.ini not found at {self.alembic_ini_path}")

        if not self.migrations_dir.exists():
            raise FileNotFoundError(f"migrations directory not found at {self.migrations_dir}")

    def get_config(self) -> Config:
        """Get Alembic configuration"""
        config = Config(str(self.alembic_ini_path))

        # Set database URL from environment
        database_url = settings.database_url
        if database_url.startswith("postgresql://"):
            # Convert to psycopg2 for sync operations
            database_url = database_url.replace("postgresql://", "postgresql+psycopg2://")

        config.set_main_option("sqlalchemy.url", database_url)

        return config

    def upgrade(self, revision: str = "head") -> None:
        """Run migrations up to specified revision (default: head)"""
        try:
            logger.info(f"Running migrations up to {revision}")
            config = self.get_config()
            command.upgrade(config, revision)
            logger.info(f"Successfully upgraded to {revision}")
        except Exception as e:
            logger.error(f"Migration upgrade failed: {str(e)}", error=e)
            raise

    def downgrade(self, revision: str) -> None:
        """Downgrade migrations to specified revision"""
        try:
            logger.info(f"Downgrading migrations to {revision}")
            config = self.get_config()
            command.downgrade(config, revision)
            logger.info(f"Successfully downgraded to {revision}")
        except Exception as e:
            logger.error(f"Migration downgrade failed: {str(e)}", error=e)
            raise

    def current(self) -> Optional[str]:
        """Get current migration revision"""
        try:
            config = self.get_config()
            # Get current revision
            from alembic.runtime.migration import MigrationContext
            from sqlalchemy import create_engine

            # Create sync engine for migration check
            database_url = settings.database_url
            if database_url.startswith("postgresql://"):
                database_url = database_url.replace("postgresql://", "postgresql+psycopg2://")

            engine = create_engine(database_url)
            with engine.begin() as connection:
                mc = MigrationContext.configure(connection)
                current_rev = mc.get_current_revision()
            engine.dispose()
            return current_rev
        except Exception as e:
            logger.error(f"Failed to get current migration: {str(e)}", error=e)
            return None

    def history(self) -> None:
        """Show migration history"""
        try:
            config = self.get_config()
            command.history(config)
        except Exception as e:
            logger.error(f"Failed to show migration history: {str(e)}", error=e)
            raise

    def create_migration(self, message: str, autogenerate: bool = False) -> None:
        """Create a new migration"""
        try:
            logger.info(f"Creating migration: {message}")
            config = self.get_config()
            command.revision(config, message=message, autogenerate=autogenerate)
            logger.info(f"Successfully created migration: {message}")
        except Exception as e:
            logger.error(f"Failed to create migration: {str(e)}", error=e)
            raise


# Global migration runner instance
migration_runner = MigrationRunner()

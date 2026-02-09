"""Create calendar integration tables

Revision ID: 006
Revises: 005
Create Date: 2024-01-26 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "006"
down_revision: Union[str, Sequence[str], None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - create calendar_syncs, calendar_events, and sync_queue tables."""
    # Create calendar_syncs table
    op.create_table(
        "calendar_syncs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("calendar_type", sa.String(50), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sync_status", sa.String(50), nullable=False, server_default="pending"),
        sa.Column("error_message", sa.String(500), nullable=True),
        sa.Column("external_calendar_id", sa.String(255), nullable=True),
        sa.Column("auth_token", sa.String(2000), nullable=True),
        sa.Column("auth_token_expiry", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on calendar_syncs table
    op.create_index("idx_calendar_syncs_user_id", "calendar_syncs", ["user_id"], unique=False)
    op.create_index("idx_calendar_syncs_calendar_type", "calendar_syncs", ["calendar_type"], unique=False)
    op.create_index(
        "idx_calendar_syncs_user_calendar_type",
        "calendar_syncs",
        ["user_id", "calendar_type"],
        unique=True,
    )
    op.create_index("idx_calendar_syncs_sync_status", "calendar_syncs", ["sync_status"], unique=False)
    op.create_index("idx_calendar_syncs_created_at", "calendar_syncs", ["created_at"], unique=False)

    # Create calendar_events table
    op.create_table(
        "calendar_events",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "task_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "calendar_sync_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("external_event_id", sa.String(255), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("color", sa.String(50), nullable=True),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("notification_time", sa.String(50), nullable=True),
        sa.Column("is_synced", sa.String(50), nullable=False, server_default="synced"),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.id"],
            name="fk_calendar_events_task_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_calendar_events_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["calendar_sync_id"],
            ["calendar_syncs.id"],
            name="fk_calendar_events_calendar_sync_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on calendar_events table
    op.create_index("idx_calendar_events_task_id", "calendar_events", ["task_id"], unique=False)
    op.create_index("idx_calendar_events_user_id", "calendar_events", ["user_id"], unique=False)
    op.create_index("idx_calendar_events_calendar_sync_id", "calendar_events", ["calendar_sync_id"], unique=False)
    op.create_index("idx_calendar_events_external_event_id", "calendar_events", ["external_event_id"], unique=False)
    op.create_index("idx_calendar_events_is_synced", "calendar_events", ["is_synced"], unique=False)
    op.create_index("idx_calendar_events_start_time", "calendar_events", ["start_time"], unique=False)
    op.create_index("idx_calendar_events_created_at", "calendar_events", ["created_at"], unique=False)

    # Create sync_queue table
    op.create_table(
        "sync_queue",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("calendar_type", sa.String(50), nullable=False),
        sa.Column("operation_type", sa.String(50), nullable=False),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column(
            "entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("status", sa.String(50), nullable=False, server_default="pending"),
        sa.Column("payload", postgresql.JSONB(), nullable=True),
        sa.Column("error_message", sa.String(500), nullable=True),
        sa.Column("retry_count", sa.String(50), nullable=False, server_default="0"),
        sa.Column("max_retries", sa.String(50), nullable=False, server_default="3"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on sync_queue table
    op.create_index("idx_sync_queue_user_id", "sync_queue", ["user_id"], unique=False)
    op.create_index("idx_sync_queue_calendar_type", "sync_queue", ["calendar_type"], unique=False)
    op.create_index("idx_sync_queue_status", "sync_queue", ["status"], unique=False)
    op.create_index("idx_sync_queue_operation_type", "sync_queue", ["operation_type"], unique=False)
    op.create_index("idx_sync_queue_entity_type", "sync_queue", ["entity_type"], unique=False)
    op.create_index("idx_sync_queue_entity_id", "sync_queue", ["entity_id"], unique=False)
    op.create_index("idx_sync_queue_scheduled_at", "sync_queue", ["scheduled_at"], unique=False)
    op.create_index("idx_sync_queue_created_at", "sync_queue", ["created_at"], unique=False)


def downgrade() -> None:
    """Downgrade schema - drop calendar_syncs, calendar_events, and sync_queue tables."""
    # Drop sync_queue table
    op.drop_index("idx_sync_queue_created_at", table_name="sync_queue")
    op.drop_index("idx_sync_queue_scheduled_at", table_name="sync_queue")
    op.drop_index("idx_sync_queue_entity_id", table_name="sync_queue")
    op.drop_index("idx_sync_queue_entity_type", table_name="sync_queue")
    op.drop_index("idx_sync_queue_operation_type", table_name="sync_queue")
    op.drop_index("idx_sync_queue_status", table_name="sync_queue")
    op.drop_index("idx_sync_queue_calendar_type", table_name="sync_queue")
    op.drop_index("idx_sync_queue_user_id", table_name="sync_queue")
    op.drop_table("sync_queue")

    # Drop calendar_events table
    op.drop_index("idx_calendar_events_created_at", table_name="calendar_events")
    op.drop_index("idx_calendar_events_start_time", table_name="calendar_events")
    op.drop_index("idx_calendar_events_is_synced", table_name="calendar_events")
    op.drop_index("idx_calendar_events_external_event_id", table_name="calendar_events")
    op.drop_index("idx_calendar_events_calendar_sync_id", table_name="calendar_events")
    op.drop_index("idx_calendar_events_user_id", table_name="calendar_events")
    op.drop_index("idx_calendar_events_task_id", table_name="calendar_events")
    op.drop_table("calendar_events")

    # Drop calendar_syncs table
    op.drop_index("idx_calendar_syncs_created_at", table_name="calendar_syncs")
    op.drop_index("idx_calendar_syncs_sync_status", table_name="calendar_syncs")
    op.drop_index("idx_calendar_syncs_user_calendar_type", table_name="calendar_syncs")
    op.drop_index("idx_calendar_syncs_calendar_type", table_name="calendar_syncs")
    op.drop_index("idx_calendar_syncs_user_id", table_name="calendar_syncs")
    op.drop_table("calendar_syncs")

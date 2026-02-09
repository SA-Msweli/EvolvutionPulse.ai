"""Create notifications, notification_preferences, and notification_history tables

Revision ID: 007
Revises: 006
Create Date: 2024-01-26 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "007"
down_revision: Union[str, Sequence[str], None] = "006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - create notifications, notification_preferences, and notification_history tables."""
    # Create notifications table
    op.create_table(
        "notifications",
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
        sa.Column("type", sa.String(100), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("data", postgresql.JSONB(), nullable=True, server_default="{}"),
        sa.Column(
            "channels",
            postgresql.ARRAY(sa.String(50)),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("status", sa.String(50), nullable=False, server_default="pending"),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivery_status", postgresql.JSONB(), nullable=True, server_default="{}"),
        sa.Column("retry_count", sa.String(50), nullable=False, server_default="0"),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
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
            ["user_id"],
            ["users.id"],
            name="fk_notifications_user_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on notifications table
    op.create_index("idx_notifications_user_id", "notifications", ["user_id"], unique=False)
    op.create_index("idx_notifications_status", "notifications", ["status"], unique=False)
    op.create_index("idx_notifications_type", "notifications", ["type"], unique=False)
    op.create_index("idx_notifications_created_at", "notifications", ["created_at"], unique=False)
    op.create_index("idx_notifications_sent_at", "notifications", ["sent_at"], unique=False)
    op.create_index("idx_notifications_scheduled_for", "notifications", ["scheduled_for"], unique=False)

    # Create notification_preferences table
    op.create_table(
        "notification_preferences",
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
            unique=True,
        ),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column(
            "channels",
            postgresql.ARRAY(sa.String(50)),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("quiet_hours_start", sa.String(5), nullable=True),
        sa.Column("quiet_hours_end", sa.String(5), nullable=True),
        sa.Column("notification_types", postgresql.JSONB(), nullable=True, server_default="{}"),
        sa.Column("frequency", sa.String(50), nullable=False, server_default="immediate"),
        sa.Column("timezone", sa.String(100), nullable=False, server_default="UTC"),
        sa.Column("language", sa.String(10), nullable=False, server_default="en"),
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
            ["user_id"],
            ["users.id"],
            name="fk_notification_preferences_user_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on notification_preferences table
    op.create_index(
        "idx_notification_preferences_user_id",
        "notification_preferences",
        ["user_id"],
        unique=True,
    )
    op.create_index("idx_notification_preferences_enabled", "notification_preferences", ["enabled"], unique=False)
    op.create_index("idx_notification_preferences_created_at", "notification_preferences", ["created_at"], unique=False)

    # Create notification_history table
    op.create_table(
        "notification_history",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "notification_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("channel", sa.String(50), nullable=False),
        sa.Column("delivery_status", sa.String(50), nullable=False),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("clicked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("snoozed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("snooze_duration_minutes", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("metadata", postgresql.JSONB(), nullable=True, server_default="{}"),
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
            ["notification_id"],
            ["notifications.id"],
            name="fk_notification_history_notification_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_notification_history_user_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on notification_history table
    op.create_index("idx_notification_history_notification_id", "notification_history", ["notification_id"], unique=False)
    op.create_index("idx_notification_history_user_id", "notification_history", ["user_id"], unique=False)
    op.create_index("idx_notification_history_channel", "notification_history", ["channel"], unique=False)
    op.create_index("idx_notification_history_delivery_status", "notification_history", ["delivery_status"], unique=False)
    op.create_index("idx_notification_history_created_at", "notification_history", ["created_at"], unique=False)
    op.create_index("idx_notification_history_delivered_at", "notification_history", ["delivered_at"], unique=False)
    op.create_index("idx_notification_history_opened_at", "notification_history", ["opened_at"], unique=False)


def downgrade() -> None:
    """Downgrade schema - drop notifications, notification_preferences, and notification_history tables."""
    # Drop notification_history table
    op.drop_index("idx_notification_history_opened_at", table_name="notification_history")
    op.drop_index("idx_notification_history_delivered_at", table_name="notification_history")
    op.drop_index("idx_notification_history_created_at", table_name="notification_history")
    op.drop_index("idx_notification_history_delivery_status", table_name="notification_history")
    op.drop_index("idx_notification_history_channel", table_name="notification_history")
    op.drop_index("idx_notification_history_user_id", table_name="notification_history")
    op.drop_index("idx_notification_history_notification_id", table_name="notification_history")
    op.drop_table("notification_history")

    # Drop notification_preferences table
    op.drop_index("idx_notification_preferences_created_at", table_name="notification_preferences")
    op.drop_index("idx_notification_preferences_enabled", table_name="notification_preferences")
    op.drop_index("idx_notification_preferences_user_id", table_name="notification_preferences")
    op.drop_table("notification_preferences")

    # Drop notifications table
    op.drop_index("idx_notifications_scheduled_for", table_name="notifications")
    op.drop_index("idx_notifications_sent_at", table_name="notifications")
    op.drop_index("idx_notifications_created_at", table_name="notifications")
    op.drop_index("idx_notifications_type", table_name="notifications")
    op.drop_index("idx_notifications_status", table_name="notifications")
    op.drop_index("idx_notifications_user_id", table_name="notifications")
    op.drop_table("notifications")

"""Create tasks, reminders, and task_shares tables

Revision ID: 004
Revises: 003
Create Date: 2024-01-26 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "004"
down_revision: Union[str, Sequence[str], None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - create tasks, reminders, and task_shares tables."""
    # Create tasks table
    op.create_table(
        "tasks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "plan_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="pending"),
        sa.Column("priority", sa.String(50), nullable=False, server_default="medium"),
        sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("estimated_duration_hours", sa.Integer(), nullable=True),
        sa.Column("actual_duration_hours", sa.Integer(), nullable=True),
        sa.Column(
            "dependencies",
            postgresql.ARRAY(postgresql.UUID(as_uuid=True)),
            nullable=True,
            server_default="{}",
        ),
        sa.Column(
            "parent_task_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column("recurrence_pattern", postgresql.JSONB(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
            ["plan_id"],
            ["plans.id"],
            name="fk_tasks_plan_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_tasks_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["parent_task_id"],
            ["tasks.id"],
            name="fk_tasks_parent_task_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on tasks table
    op.create_index("idx_tasks_plan_id", "tasks", ["plan_id"], unique=False)
    op.create_index("idx_tasks_user_id", "tasks", ["user_id"], unique=False)
    op.create_index("idx_tasks_status", "tasks", ["status"], unique=False)
    op.create_index("idx_tasks_due_date", "tasks", ["due_date"], unique=False)
    op.create_index("idx_tasks_priority", "tasks", ["priority"], unique=False)
    op.create_index("idx_tasks_parent_task_id", "tasks", ["parent_task_id"], unique=False)
    op.create_index("idx_tasks_created_at", "tasks", ["created_at"], unique=False)

    # Create reminders table
    op.create_table(
        "reminders",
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
        sa.Column("reminder_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(50), nullable=False, server_default="pending"),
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
            name="fk_reminders_task_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_reminders_user_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on reminders table
    op.create_index("idx_reminders_task_id", "reminders", ["task_id"], unique=False)
    op.create_index("idx_reminders_user_id", "reminders", ["user_id"], unique=False)
    op.create_index("idx_reminders_status", "reminders", ["status"], unique=False)
    op.create_index("idx_reminders_reminder_time", "reminders", ["reminder_time"], unique=False)
    op.create_index("idx_reminders_created_at", "reminders", ["created_at"], unique=False)

    # Create task_shares table
    op.create_table(
        "task_shares",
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
            "owner_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "shared_with_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("permission", sa.String(50), nullable=False, server_default="view"),
        sa.Column("shared_at", sa.DateTime(timezone=True), nullable=False),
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
            name="fk_task_shares_task_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name="fk_task_shares_owner_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["shared_with_id"],
            ["users.id"],
            name="fk_task_shares_shared_with_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on task_shares table
    op.create_index("idx_task_shares_task_id", "task_shares", ["task_id"], unique=False)
    op.create_index("idx_task_shares_owner_id", "task_shares", ["owner_id"], unique=False)
    op.create_index("idx_task_shares_shared_with_id", "task_shares", ["shared_with_id"], unique=False)
    op.create_index("idx_task_shares_permission", "task_shares", ["permission"], unique=False)
    op.create_index("idx_task_shares_created_at", "task_shares", ["created_at"], unique=False)


def downgrade() -> None:
    """Downgrade schema - drop tasks, reminders, and task_shares tables."""
    # Drop task_shares table
    op.drop_index("idx_task_shares_created_at", table_name="task_shares")
    op.drop_index("idx_task_shares_permission", table_name="task_shares")
    op.drop_index("idx_task_shares_shared_with_id", table_name="task_shares")
    op.drop_index("idx_task_shares_owner_id", table_name="task_shares")
    op.drop_index("idx_task_shares_task_id", table_name="task_shares")
    op.drop_table("task_shares")

    # Drop reminders table
    op.drop_index("idx_reminders_created_at", table_name="reminders")
    op.drop_index("idx_reminders_reminder_time", table_name="reminders")
    op.drop_index("idx_reminders_status", table_name="reminders")
    op.drop_index("idx_reminders_user_id", table_name="reminders")
    op.drop_index("idx_reminders_task_id", table_name="reminders")
    op.drop_table("reminders")

    # Drop tasks table
    op.drop_index("idx_tasks_created_at", table_name="tasks")
    op.drop_index("idx_tasks_parent_task_id", table_name="tasks")
    op.drop_index("idx_tasks_priority", table_name="tasks")
    op.drop_index("idx_tasks_due_date", table_name="tasks")
    op.drop_index("idx_tasks_status", table_name="tasks")
    op.drop_index("idx_tasks_user_id", table_name="tasks")
    op.drop_index("idx_tasks_plan_id", table_name="tasks")
    op.drop_table("tasks")

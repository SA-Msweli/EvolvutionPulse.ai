"""Create progress tracking tables

Revision ID: 005
Revises: 004
Create Date: 2024-01-26 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "005"
down_revision: Union[str, Sequence[str], None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - create progress tracking tables."""
    # Create progress_metrics table
    op.create_table(
        "progress_metrics",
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
        sa.Column(
            "goal_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "plan_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column("progress_percentage", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("tasks_completed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tasks_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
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
            name="fk_progress_metrics_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["goal_id"],
            ["goals.id"],
            name="fk_progress_metrics_goal_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["plans.id"],
            name="fk_progress_metrics_plan_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on progress_metrics table
    op.create_index("idx_progress_metrics_user_id", "progress_metrics", ["user_id"], unique=False)
    op.create_index("idx_progress_metrics_goal_id", "progress_metrics", ["goal_id"], unique=False)
    op.create_index("idx_progress_metrics_plan_id", "progress_metrics", ["plan_id"], unique=False)
    op.create_index("idx_progress_metrics_recorded_at", "progress_metrics", ["recorded_at"], unique=False)
    op.create_index("idx_progress_metrics_user_goal", "progress_metrics", ["user_id", "goal_id"], unique=False)
    op.create_index("idx_progress_metrics_created_at", "progress_metrics", ["created_at"], unique=False)

    # Create streaks table
    op.create_table(
        "streaks",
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
        sa.Column("current_streak", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("longest_streak", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_activity_date", sa.DateTime(timezone=True), nullable=True),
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
            name="fk_streaks_user_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on streaks table
    op.create_index("idx_streaks_user_id", "streaks", ["user_id"], unique=True)
    op.create_index("idx_streaks_current_streak", "streaks", ["current_streak"], unique=False)
    op.create_index("idx_streaks_longest_streak", "streaks", ["longest_streak"], unique=False)
    op.create_index("idx_streaks_last_activity_date", "streaks", ["last_activity_date"], unique=False)
    op.create_index("idx_streaks_created_at", "streaks", ["created_at"], unique=False)

    # Create milestones table
    op.create_table(
        "milestones",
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
        sa.Column(
            "goal_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "plan_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("progress_percentage", sa.Integer(), nullable=False),
        sa.Column("achieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notification_sent", sa.String(50), nullable=False, server_default="pending"),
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
            name="fk_milestones_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["goal_id"],
            ["goals.id"],
            name="fk_milestones_goal_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["plans.id"],
            name="fk_milestones_plan_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on milestones table
    op.create_index("idx_milestones_user_id", "milestones", ["user_id"], unique=False)
    op.create_index("idx_milestones_goal_id", "milestones", ["goal_id"], unique=False)
    op.create_index("idx_milestones_plan_id", "milestones", ["plan_id"], unique=False)
    op.create_index("idx_milestones_progress_percentage", "milestones", ["progress_percentage"], unique=False)
    op.create_index("idx_milestones_achieved_at", "milestones", ["achieved_at"], unique=False)
    op.create_index("idx_milestones_notification_sent", "milestones", ["notification_sent"], unique=False)
    op.create_index("idx_milestones_user_goal", "milestones", ["user_id", "goal_id"], unique=False)
    op.create_index("idx_milestones_created_at", "milestones", ["created_at"], unique=False)

    # Create insights table
    op.create_table(
        "insights",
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
        sa.Column(
            "goal_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "plan_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column("type", sa.String(50), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("recommendation", sa.Text(), nullable=True),
        sa.Column("opik_trace_id", sa.String(255), nullable=True),
        sa.Column("acknowledged", sa.String(50), nullable=False, server_default="pending"),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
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
            name="fk_insights_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["goal_id"],
            ["goals.id"],
            name="fk_insights_goal_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["plans.id"],
            name="fk_insights_plan_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on insights table
    op.create_index("idx_insights_user_id", "insights", ["user_id"], unique=False)
    op.create_index("idx_insights_goal_id", "insights", ["goal_id"], unique=False)
    op.create_index("idx_insights_plan_id", "insights", ["plan_id"], unique=False)
    op.create_index("idx_insights_type", "insights", ["type"], unique=False)
    op.create_index("idx_insights_acknowledged", "insights", ["acknowledged"], unique=False)
    op.create_index("idx_insights_opik_trace_id", "insights", ["opik_trace_id"], unique=False)
    op.create_index("idx_insights_user_goal", "insights", ["user_id", "goal_id"], unique=False)
    op.create_index("idx_insights_created_at", "insights", ["created_at"], unique=False)


def downgrade() -> None:
    """Downgrade schema - drop progress tracking tables."""
    # Drop insights table
    op.drop_index("idx_insights_created_at", table_name="insights")
    op.drop_index("idx_insights_user_goal", table_name="insights")
    op.drop_index("idx_insights_opik_trace_id", table_name="insights")
    op.drop_index("idx_insights_acknowledged", table_name="insights")
    op.drop_index("idx_insights_type", table_name="insights")
    op.drop_index("idx_insights_plan_id", table_name="insights")
    op.drop_index("idx_insights_goal_id", table_name="insights")
    op.drop_index("idx_insights_user_id", table_name="insights")
    op.drop_table("insights")

    # Drop milestones table
    op.drop_index("idx_milestones_created_at", table_name="milestones")
    op.drop_index("idx_milestones_user_goal", table_name="milestones")
    op.drop_index("idx_milestones_notification_sent", table_name="milestones")
    op.drop_index("idx_milestones_achieved_at", table_name="milestones")
    op.drop_index("idx_milestones_progress_percentage", table_name="milestones")
    op.drop_index("idx_milestones_plan_id", table_name="milestones")
    op.drop_index("idx_milestones_goal_id", table_name="milestones")
    op.drop_index("idx_milestones_user_id", table_name="milestones")
    op.drop_table("milestones")

    # Drop streaks table
    op.drop_index("idx_streaks_created_at", table_name="streaks")
    op.drop_index("idx_streaks_last_activity_date", table_name="streaks")
    op.drop_index("idx_streaks_longest_streak", table_name="streaks")
    op.drop_index("idx_streaks_current_streak", table_name="streaks")
    op.drop_index("idx_streaks_user_id", table_name="streaks")
    op.drop_table("streaks")

    # Drop progress_metrics table
    op.drop_index("idx_progress_metrics_created_at", table_name="progress_metrics")
    op.drop_index("idx_progress_metrics_user_goal", table_name="progress_metrics")
    op.drop_index("idx_progress_metrics_recorded_at", table_name="progress_metrics")
    op.drop_index("idx_progress_metrics_plan_id", table_name="progress_metrics")
    op.drop_index("idx_progress_metrics_goal_id", table_name="progress_metrics")
    op.drop_index("idx_progress_metrics_user_id", table_name="progress_metrics")
    op.drop_table("progress_metrics")

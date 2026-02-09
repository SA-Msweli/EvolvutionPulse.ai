"""Create plans, plan_versions, and plan_feedback tables

Revision ID: 003
Revises: 002
Create Date: 2024-01-26 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "003"
down_revision: Union[str, Sequence[str], None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - create plans, plan_versions, and plan_feedback tables."""
    # Create plans table
    op.create_table(
        "plans",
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
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("tasks", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("milestones", postgresql.JSONB(), nullable=True, server_default="{}"),
        sa.Column("estimated_duration_days", sa.Integer(), nullable=True),
        sa.Column("actual_duration_days", sa.Integer(), nullable=True),
        sa.Column("difficulty_level", sa.String(50), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="draft"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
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
            ["user_id"],
            ["users.id"],
            name="fk_plans_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["goal_id"],
            ["goals.id"],
            name="fk_plans_goal_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on plans table
    op.create_index("idx_plans_user_id", "plans", ["user_id"], unique=False)
    op.create_index("idx_plans_goal_id", "plans", ["goal_id"], unique=False)
    op.create_index("idx_plans_status", "plans", ["status"], unique=False)
    op.create_index("idx_plans_created_at", "plans", ["created_at"], unique=False)

    # Create plan_versions table
    op.create_table(
        "plan_versions",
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
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("tasks", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("milestones", postgresql.JSONB(), nullable=True, server_default="{}"),
        sa.Column("estimated_duration_days", sa.Integer(), nullable=True),
        sa.Column("difficulty_level", sa.String(50), nullable=True),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("change_summary", sa.Text(), nullable=True),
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
            name="fk_plan_versions_plan_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on plan_versions table
    op.create_index("idx_plan_versions_plan_id", "plan_versions", ["plan_id"], unique=False)
    op.create_index("idx_plan_versions_version_number", "plan_versions", ["version_number"], unique=False)
    op.create_index("idx_plan_versions_created_at", "plan_versions", ["created_at"], unique=False)

    # Create plan_feedback table
    op.create_table(
        "plan_feedback",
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
        sa.Column("rating", sa.Integer(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("effectiveness_score", sa.Integer(), nullable=True),
        sa.Column("completion_status", sa.String(50), nullable=True),
        sa.Column("time_to_complete_days", sa.Integer(), nullable=True),
        sa.Column("helpful", sa.String(50), nullable=True),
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
            name="fk_plan_feedback_plan_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_plan_feedback_user_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on plan_feedback table
    op.create_index("idx_plan_feedback_plan_id", "plan_feedback", ["plan_id"], unique=False)
    op.create_index("idx_plan_feedback_user_id", "plan_feedback", ["user_id"], unique=False)
    op.create_index("idx_plan_feedback_created_at", "plan_feedback", ["created_at"], unique=False)


def downgrade() -> None:
    """Downgrade schema - drop plans, plan_versions, and plan_feedback tables."""
    # Drop plan_feedback table
    op.drop_index("idx_plan_feedback_created_at", table_name="plan_feedback")
    op.drop_index("idx_plan_feedback_user_id", table_name="plan_feedback")
    op.drop_index("idx_plan_feedback_plan_id", table_name="plan_feedback")
    op.drop_table("plan_feedback")

    # Drop plan_versions table
    op.drop_index("idx_plan_versions_created_at", table_name="plan_versions")
    op.drop_index("idx_plan_versions_version_number", table_name="plan_versions")
    op.drop_index("idx_plan_versions_plan_id", table_name="plan_versions")
    op.drop_table("plan_versions")

    # Drop plans table
    op.drop_index("idx_plans_created_at", table_name="plans")
    op.drop_index("idx_plans_status", table_name="plans")
    op.drop_index("idx_plans_goal_id", table_name="plans")
    op.drop_index("idx_plans_user_id", table_name="plans")
    op.drop_table("plans")

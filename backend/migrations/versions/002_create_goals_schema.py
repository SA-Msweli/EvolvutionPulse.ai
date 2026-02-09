"""Create goals and goal_shares tables

Revision ID: 002
Revises: 001
Create Date: 2024-01-26 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "002"
down_revision: Union[str, Sequence[str], None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - create goals and goal_shares tables."""
    # Create goals table
    op.create_table(
        "goals",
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
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(50), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="active"),
        sa.Column("priority", sa.String(50), nullable=False, server_default="medium"),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "parent_goal_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column("tags", postgresql.ARRAY(sa.String()), nullable=True, server_default="{}"),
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
            name="fk_goals_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["parent_goal_id"],
            ["goals.id"],
            name="fk_goals_parent_goal_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on goals table
    op.create_index("idx_goals_user_id", "goals", ["user_id"], unique=False)
    op.create_index("idx_goals_status", "goals", ["status"], unique=False)
    op.create_index("idx_goals_category", "goals", ["category"], unique=False)
    op.create_index("idx_goals_deadline", "goals", ["deadline"], unique=False)
    op.create_index("idx_goals_parent_goal_id", "goals", ["parent_goal_id"], unique=False)
    op.create_index("idx_goals_created_at", "goals", ["created_at"], unique=False)

    # Create goal_shares table
    op.create_table(
        "goal_shares",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "goal_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "shared_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "shared_with_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column("permissions", sa.String(50), nullable=False),
        sa.Column("share_token", sa.String(255), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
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
            ["goal_id"],
            ["goals.id"],
            name="fk_goal_shares_goal_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["shared_by_user_id"],
            ["users.id"],
            name="fk_goal_shares_shared_by_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["shared_with_user_id"],
            ["users.id"],
            name="fk_goal_shares_shared_with_user_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("share_token", name="uq_goal_shares_share_token"),
    )
    # Create indexes on goal_shares table
    op.create_index("idx_goal_shares_goal_id", "goal_shares", ["goal_id"], unique=False)
    op.create_index("idx_goal_shares_shared_by_user_id", "goal_shares", ["shared_by_user_id"], unique=False)
    op.create_index("idx_goal_shares_shared_with_user_id", "goal_shares", ["shared_with_user_id"], unique=False)
    op.create_index("idx_goal_shares_share_token", "goal_shares", ["share_token"], unique=False)
    op.create_index("idx_goal_shares_created_at", "goal_shares", ["created_at"], unique=False)


def downgrade() -> None:
    """Downgrade schema - drop goals and goal_shares tables."""
    # Drop goal_shares table
    op.drop_index("idx_goal_shares_created_at", table_name="goal_shares")
    op.drop_index("idx_goal_shares_share_token", table_name="goal_shares")
    op.drop_index("idx_goal_shares_shared_with_user_id", table_name="goal_shares")
    op.drop_index("idx_goal_shares_shared_by_user_id", table_name="goal_shares")
    op.drop_index("idx_goal_shares_goal_id", table_name="goal_shares")
    op.drop_table("goal_shares")

    # Drop goals table
    op.drop_index("idx_goals_created_at", table_name="goals")
    op.drop_index("idx_goals_parent_goal_id", table_name="goals")
    op.drop_index("idx_goals_deadline", table_name="goals")
    op.drop_index("idx_goals_category", table_name="goals")
    op.drop_index("idx_goals_status", table_name="goals")
    op.drop_index("idx_goals_user_id", table_name="goals")
    op.drop_table("goals")

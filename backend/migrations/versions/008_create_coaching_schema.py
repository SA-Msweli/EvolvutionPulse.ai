"""Create recommendations, coaching_messages, and performance_analysis tables

Revision ID: 008
Revises: 007
Create Date: 2024-01-26 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "008"
down_revision: Union[str, Sequence[str], None] = "007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - create recommendations, coaching_messages, and performance_analysis tables."""
    # Create recommendations table
    op.create_table(
        "recommendations",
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
        sa.Column("type", sa.String(100), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("action", sa.String(255), nullable=True),
        sa.Column("context", postgresql.JSONB(), nullable=True, server_default="{}"),
        sa.Column("rating", sa.Integer(), nullable=True),
        sa.Column("effectiveness_score", sa.Float(), nullable=True),
        sa.Column("is_acted_upon", sa.String(50), nullable=True),
        sa.Column("acted_upon_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("meta_data", postgresql.JSONB(), nullable=True, server_default="{}"),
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
            name="fk_recommendations_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["goal_id"],
            ["goals.id"],
            name="fk_recommendations_goal_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on recommendations table
    op.create_index("idx_recommendation_user_id", "recommendations", ["user_id"], unique=False)
    op.create_index("idx_recommendation_goal_id", "recommendations", ["goal_id"], unique=False)
    op.create_index("idx_recommendation_plan_id", "recommendations", ["plan_id"], unique=False)
    op.create_index("idx_recommendation_type", "recommendations", ["type"], unique=False)
    op.create_index("idx_recommendation_created_at", "recommendations", ["created_at"], unique=False)
    op.create_index("idx_recommendation_rating", "recommendations", ["rating"], unique=False)

    # Create coaching_messages table
    op.create_table(
        "coaching_messages",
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
        sa.Column("type", sa.String(100), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("context", postgresql.JSONB(), nullable=True, server_default="{}"),
        sa.Column("tone", sa.String(50), nullable=True),
        sa.Column("difficulty_adjustment", sa.String(50), nullable=True),
        sa.Column("confidence_score", sa.String(50), nullable=True),
        sa.Column("meta_data", postgresql.JSONB(), nullable=True, server_default="{}"),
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
            name="fk_coaching_messages_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["goal_id"],
            ["goals.id"],
            name="fk_coaching_messages_goal_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on coaching_messages table
    op.create_index("idx_coaching_message_user_id", "coaching_messages", ["user_id"], unique=False)
    op.create_index("idx_coaching_message_goal_id", "coaching_messages", ["goal_id"], unique=False)
    op.create_index("idx_coaching_message_plan_id", "coaching_messages", ["plan_id"], unique=False)
    op.create_index("idx_coaching_message_type", "coaching_messages", ["type"], unique=False)
    op.create_index("idx_coaching_message_created_at", "coaching_messages", ["created_at"], unique=False)

    # Create performance_analysis table
    op.create_table(
        "performance_analysis",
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
        sa.Column("overall_score", sa.Float(), nullable=True),
        sa.Column("productivity_pattern", sa.Text(), nullable=True),
        sa.Column("success_pattern", sa.Text(), nullable=True),
        sa.Column("failure_pattern", sa.Text(), nullable=True),
        sa.Column(
            "recommendations",
            postgresql.ARRAY(sa.String()),
            nullable=True,
            server_default="{}",
        ),
        sa.Column(
            "strengths",
            postgresql.ARRAY(sa.String()),
            nullable=True,
            server_default="{}",
        ),
        sa.Column(
            "weaknesses",
            postgresql.ARRAY(sa.String()),
            nullable=True,
            server_default="{}",
        ),
        sa.Column("analysis_period_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("analysis_period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("meta_data", postgresql.JSONB(), nullable=True, server_default="{}"),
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
            name="fk_performance_analysis_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["goal_id"],
            ["goals.id"],
            name="fk_performance_analysis_goal_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # Create indexes on performance_analysis table
    op.create_index("idx_performance_analysis_user_id", "performance_analysis", ["user_id"], unique=False)
    op.create_index("idx_performance_analysis_goal_id", "performance_analysis", ["goal_id"], unique=False)
    op.create_index("idx_performance_analysis_plan_id", "performance_analysis", ["plan_id"], unique=False)
    op.create_index("idx_performance_analysis_created_at", "performance_analysis", ["created_at"], unique=False)
    op.create_index("idx_performance_analysis_overall_score", "performance_analysis", ["overall_score"], unique=False)


def downgrade() -> None:
    """Downgrade schema - drop recommendations, coaching_messages, and performance_analysis tables."""
    # Drop performance_analysis table
    op.drop_index("idx_performance_analysis_overall_score", table_name="performance_analysis")
    op.drop_index("idx_performance_analysis_created_at", table_name="performance_analysis")
    op.drop_index("idx_performance_analysis_plan_id", table_name="performance_analysis")
    op.drop_index("idx_performance_analysis_goal_id", table_name="performance_analysis")
    op.drop_index("idx_performance_analysis_user_id", table_name="performance_analysis")
    op.drop_table("performance_analysis")

    # Drop coaching_messages table
    op.drop_index("idx_coaching_message_created_at", table_name="coaching_messages")
    op.drop_index("idx_coaching_message_type", table_name="coaching_messages")
    op.drop_index("idx_coaching_message_plan_id", table_name="coaching_messages")
    op.drop_index("idx_coaching_message_goal_id", table_name="coaching_messages")
    op.drop_index("idx_coaching_message_user_id", table_name="coaching_messages")
    op.drop_table("coaching_messages")

    # Drop recommendations table
    op.drop_index("idx_recommendation_rating", table_name="recommendations")
    op.drop_index("idx_recommendation_created_at", table_name="recommendations")
    op.drop_index("idx_recommendation_type", table_name="recommendations")
    op.drop_index("idx_recommendation_plan_id", table_name="recommendations")
    op.drop_index("idx_recommendation_goal_id", table_name="recommendations")
    op.drop_index("idx_recommendation_user_id", table_name="recommendations")
    op.drop_table("recommendations")

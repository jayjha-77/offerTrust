"""Add profile privacy, richer profiles, preferences, and professional updates.

Revision ID: 71e83155c0bd
Revises: 26200e7519d1
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "71e83155c0bd"
down_revision: Union[str, Sequence[str], None] = "26200e7519d1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    is_sqlite = op.get_bind().dialect.name == "sqlite"
    json_type = postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")
    profile_visibility = postgresql.ENUM(
        "PUBLIC",
        "VERIFIED_ONLY",
        "PRIVATE",
        name="profile_visibility",
        create_type=False,
    )

    for table_name in ("candidate_profiles", "recruiter_profiles"):
        op.add_column(
            table_name,
            sa.Column("avatar_storage_key", sa.String(length=512), nullable=True),
        )
        op.add_column(
            table_name,
            sa.Column(
                "languages",
                json_type,
                nullable=False,
                server_default=sa.text("'[]'"),
            ),
        )
        op.add_column(
            table_name,
            sa.Column(
                "tool_stack",
                json_type,
                nullable=False,
                server_default=sa.text("'[]'"),
            ),
        )
        op.add_column(
            table_name,
            sa.Column(
                "work_experience",
                json_type,
                nullable=False,
                server_default=sa.text("'[]'"),
            ),
        )

    op.add_column(
        "recruiter_profiles",
        sa.Column("location", sa.String(length=150), nullable=True),
    )
    op.add_column(
        "recruiter_profiles",
        sa.Column(
            "profile_visibility",
            profile_visibility,
            nullable=False,
            server_default="PUBLIC",
        ),
    )
    op.create_index(
        op.f("ix_recruiter_profiles_location"),
        "recruiter_profiles",
        ["location"],
        unique=False,
    )
    op.add_column(
        "organizations",
        sa.Column("logo_storage_key", sa.String(length=512), nullable=True),
    )

    op.create_table(
        "user_preferences",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("theme", sa.String(length=10), nullable=False, server_default="system"),
        sa.Column("email_updates", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("network_updates", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("theme IN ('light', 'dark', 'system')", name="ck_user_preferences_theme_allowed"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_table(
        "profile_updates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("author_id", sa.Uuid(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("update_type", sa.String(length=20), nullable=False, server_default="general"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "update_type IN ('general', 'career', 'project', 'learning')",
            name="ck_profile_updates_update_type_allowed",
        ),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_profile_updates_author_created",
        "profile_updates",
        ["author_id", "created_at"],
        unique=False,
    )

    if not is_sqlite:
        op.alter_column("candidate_profiles", "languages", server_default=None)
        op.alter_column("candidate_profiles", "tool_stack", server_default=None)
        op.alter_column("candidate_profiles", "work_experience", server_default=None)
        op.alter_column("recruiter_profiles", "languages", server_default=None)
        op.alter_column("recruiter_profiles", "tool_stack", server_default=None)
        op.alter_column("recruiter_profiles", "work_experience", server_default=None)
        op.alter_column("recruiter_profiles", "profile_visibility", server_default=None)
        op.alter_column("user_preferences", "theme", server_default=None)
        op.alter_column("user_preferences", "email_updates", server_default=None)
        op.alter_column("user_preferences", "network_updates", server_default=None)
        op.alter_column("profile_updates", "update_type", server_default=None)


def downgrade() -> None:
    op.drop_index("ix_profile_updates_author_created", table_name="profile_updates")
    op.drop_table("profile_updates")
    op.drop_table("user_preferences")
    op.drop_column("organizations", "logo_storage_key")
    op.drop_index(op.f("ix_recruiter_profiles_location"), table_name="recruiter_profiles")
    op.drop_column("recruiter_profiles", "profile_visibility")
    op.drop_column("recruiter_profiles", "location")
    for table_name in ("recruiter_profiles", "candidate_profiles"):
        op.drop_column(table_name, "work_experience")
        op.drop_column(table_name, "tool_stack")
        op.drop_column(table_name, "languages")
        op.drop_column(table_name, "avatar_storage_key")

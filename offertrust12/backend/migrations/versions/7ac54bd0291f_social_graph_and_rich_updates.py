"""Add follows, rich updates, and update verification metadata.

Revision ID: 7ac54bd0291f
Revises: 71e83155c0bd
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "7ac54bd0291f"
down_revision: str | Sequence[str] | None = "71e83155c0bd"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    is_sqlite = op.get_bind().dialect.name == "sqlite"
    json_type = postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")
    verification_status = postgresql.ENUM(
        name="verification_status",
        create_type=False,
    )

    op.create_table(
        "user_follows",
        sa.Column("follower_id", sa.Uuid(), nullable=False),
        sa.Column("followed_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "follower_id != followed_id",
            name=op.f("ck_user_follows_no_self_follow"),
        ),
        sa.ForeignKeyConstraint(
            ["follower_id"],
            ["users.id"],
            name=op.f("fk_user_follows_follower_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["followed_id"],
            ["users.id"],
            name=op.f("fk_user_follows_followed_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "follower_id",
            "followed_id",
            name=op.f("pk_user_follows"),
        ),
    )
    op.create_index(
        "ix_user_follows_followed_created",
        "user_follows",
        ["followed_id", "created_at"],
    )
    op.create_index(
        "ix_user_follows_follower_created",
        "user_follows",
        ["follower_id", "created_at"],
    )

    op.add_column(
        "candidate_profiles",
        sa.Column(
            "projects",
            json_type,
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )
    with op.batch_alter_table("profile_updates") as batch_op:
        batch_op.drop_constraint(
            op.f("ck_profile_updates_ck_profile_updates_update_type_allowed"),
            type_="check",
        )
        batch_op.create_check_constraint(
            op.f("ck_profile_updates_update_type_allowed"),
            "update_type IN ('general', 'career', 'project', 'learning', 'internship', 'quick')",
        )
    op.add_column(
        "profile_updates",
        sa.Column(
            "metadata_json",
            json_type,
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
    )
    op.add_column(
        "profile_updates",
        sa.Column("media_storage_key", sa.String(length=512), nullable=True),
    )
    op.add_column(
        "profile_updates",
        sa.Column("media_type", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "profile_updates",
        sa.Column(
            "verification_status",
            verification_status,
            nullable=False,
            server_default="NOT_SUBMITTED",
        ),
    )
    op.create_index(
        "ix_profile_updates_verification_status",
        "profile_updates",
        ["verification_status"],
    )

    if not is_sqlite:
        op.alter_column("candidate_profiles", "projects", server_default=None)
        op.alter_column("profile_updates", "metadata_json", server_default=None)
        op.alter_column("profile_updates", "verification_status", server_default=None)


def downgrade() -> None:
    bind = op.get_bind()
    has_new_update_types = bind.execute(
        sa.text(
            "SELECT 1 FROM profile_updates "
            "WHERE update_type IN ('internship', 'quick') LIMIT 1"
        )
    ).first()
    if has_new_update_types:
        raise RuntimeError(
            "Cannot downgrade while internship or quick updates exist; preserve these updates before retrying."
        )
    has_featured_projects = bind.execute(
        sa.text(
            "SELECT 1 FROM candidate_profiles "
            "WHERE projects IS NOT NULL AND projects != '[]' LIMIT 1"
        )
    ).first()
    if has_featured_projects:
        raise RuntimeError(
            "Cannot downgrade while featured projects exist; export or remove them before retrying."
        )

    op.drop_column("candidate_profiles", "projects")
    op.drop_index(
        "ix_profile_updates_verification_status",
        table_name="profile_updates",
    )
    op.drop_column("profile_updates", "verification_status")
    op.drop_column("profile_updates", "media_type")
    op.drop_column("profile_updates", "media_storage_key")
    op.drop_column("profile_updates", "metadata_json")
    with op.batch_alter_table("profile_updates") as batch_op:
        batch_op.drop_constraint(
            op.f("ck_profile_updates_update_type_allowed"),
            type_="check",
        )
        batch_op.create_check_constraint(
            op.f("ck_profile_updates_ck_profile_updates_update_type_allowed"),
            "update_type IN ('general', 'career', 'project', 'learning')",
        )
    op.drop_index(
        "ix_user_follows_follower_created",
        table_name="user_follows",
    )
    op.drop_index(
        "ix_user_follows_followed_created",
        table_name="user_follows",
    )
    op.drop_table("user_follows")

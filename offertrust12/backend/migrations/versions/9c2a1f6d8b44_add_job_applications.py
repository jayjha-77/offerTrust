"""Add job application lifecycle records.

Revision ID: 9c2a1f6d8b44
Revises: 26200e7519d1
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "9c2a1f6d8b44"
down_revision: Union[str, Sequence[str], None] = "7ac54bd0291f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        application_status = postgresql.ENUM(
            "APPLIED", "UNDER_REVIEW", "SHORTLISTED", "SELECTED", "REJECTED", "WITHDRAWN",
            name="application_status",
            create_type=False,
        )
        application_status.create(bind, checkfirst=True)
        status_column = application_status
    else:
        status_column = sa.String(length=20)

    op.create_table(
        "job_applications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("candidate_id", sa.Uuid(), nullable=False),
        sa.Column("status", status_column, nullable=False),
        sa.Column("cover_letter", sa.Text(), nullable=True),
        sa.Column("recruiter_notes", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["candidate_id"], ["users.id"], name=op.f("fk_job_applications_candidate_id_users"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], name=op.f("fk_job_applications_job_id_jobs"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_applications")),
        sa.UniqueConstraint("job_id", "candidate_id", name=op.f("uq_job_applications_job_candidate")),
    )
    op.create_index(op.f("ix_job_applications_candidate_status"), "job_applications", ["candidate_id", "status"], unique=False)
    op.create_index(op.f("ix_job_applications_job_status"), "job_applications", ["job_id", "status"], unique=False)
    op.create_index(op.f("ix_job_applications_job_id"), "job_applications", ["job_id"], unique=False)
    op.create_index(op.f("ix_job_applications_candidate_id"), "job_applications", ["candidate_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_job_applications_candidate_id"), table_name="job_applications")
    op.drop_index(op.f("ix_job_applications_job_status"), table_name="job_applications")
    op.drop_index(op.f("ix_job_applications_candidate_status"), table_name="job_applications")
    op.drop_index(op.f("ix_job_applications_job_id"), table_name="job_applications")
    op.drop_table("job_applications")

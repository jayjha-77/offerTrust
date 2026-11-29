"""sync database schema with models

Revision ID: 26200e7519d1
Revises: df1153901e9d
Create Date: 2026-11-29 14:36:06.251131

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '26200e7519d1'
down_revision: Union[str, Sequence[str], None] = 'df1153901e9d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    """Upgrade schema."""
    is_sqlite = op.get_bind().dialect.name == "sqlite"

    # Reuse existing PostgreSQL enum types.
    fraud_target_type = postgresql.ENUM(
        "CANDIDATE", "RECRUITER", "ORGANIZATION", "OFFER", "JOB",
        name="fraud_target_type",
        create_type=False,
    )

    verification_status = postgresql.ENUM(
        "NOT_SUBMITTED", "PENDING", "IN_REVIEW", "VERIFIED",
        "REJECTED", "NEEDS_INFORMATION", "EXPIRED",
        name="verification_status",
        create_type=False,
    )

    offer_employment_status = postgresql.ENUM(
        "OFFERED", "ACCEPTED", "DECLINED", "WITHDRAWN", "JOINED",
        name="offer_employment_status",
        create_type=False,
    )

    skill_proficiency = postgresql.ENUM(
        "BEGINNER", "INTERMEDIATE", "ADVANCED", "EXPERT",
        name="skill_proficiency",
        create_type=False,
    )

    # This enum does not exist yet, so create it explicitly.
    blacklist_status = postgresql.ENUM(
        "ACTIVE", "APPEALED", "REVOKED", "EXPIRED",
        name="blacklist_status",
        create_type=False,
    )
    blacklist_status.create(op.get_bind(), checkfirst=True)

    # ---------------------------------------------------------
    # New tables
    # ---------------------------------------------------------

    op.create_table(
        "blacklist_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("subject_type", fraud_target_type, nullable=False),
        sa.Column("subject_id", sa.Uuid(), nullable=False),
        sa.Column("investigation_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("evidence_reference", sa.String(length=512), nullable=True),
        sa.Column("approved_by", sa.Uuid(), nullable=False),
        sa.Column("status", blacklist_status, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["approved_by"], ["users.id"],
            name=op.f("fk_blacklist_entries_approved_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["investigation_id"], ["investigations.id"],
            name=op.f("fk_blacklist_entries_investigation_id_investigations"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_blacklist_entries")),
    )

    op.create_index(
        op.f("ix_blacklist_entries_investigation_id"),
        "blacklist_entries",
        ["investigation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_blacklist_entries_status"),
        "blacklist_entries",
        ["status"],
        unique=False,
    )
    op.create_index(
        "ix_blacklist_entries_subject",
        "blacklist_entries",
        ["subject_type", "subject_id", "status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_blacklist_entries_subject_id"),
        "blacklist_entries",
        ["subject_id"],
        unique=False,
    )

    op.create_table(
        "offer_status_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("offer_id", sa.Uuid(), nullable=False),
        sa.Column("changed_by", sa.Uuid(), nullable=True),
        sa.Column("previous_verification_status", verification_status, nullable=True),
        sa.Column("new_verification_status", verification_status, nullable=True),
        sa.Column("previous_employment_status", offer_employment_status, nullable=True),
        sa.Column("new_employment_status", offer_employment_status, nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["changed_by"], ["users.id"],
            name=op.f("fk_offer_status_history_changed_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["offer_id"], ["offers.id"],
            name=op.f("fk_offer_status_history_offer_id_offers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_offer_status_history")),
    )

    op.create_index(
        op.f("ix_offer_status_history_created_at"),
        "offer_status_history",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_offer_status_history_offer_id"),
        "offer_status_history",
        ["offer_id"],
        unique=False,
    )

    op.create_table(
        "verification_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("verification_case_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_id", sa.Uuid(), nullable=False),
        sa.Column("decision", verification_status, nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["reviewer_id"], ["users.id"],
            name=op.f("fk_verification_reviews_reviewer_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["verification_case_id"], ["verification_cases.id"],
            name=op.f("fk_verification_reviews_verification_case_id_verification_cases"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_verification_reviews")),
    )

    op.create_index(
        op.f("ix_verification_reviews_created_at"),
        "verification_reviews",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_verification_reviews_reviewer_id"),
        "verification_reviews",
        ["reviewer_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_verification_reviews_verification_case_id"),
        "verification_reviews",
        ["verification_case_id"],
        unique=False,
    )

    # ---------------------------------------------------------
    # Candidate profiles
    # ---------------------------------------------------------

    op.add_column(
        "candidate_profiles",
        sa.Column("experience_years", sa.Integer(), nullable=False),
    )
    op.add_column(
        "candidate_profiles",
        sa.Column("current_company", sa.String(length=200), nullable=True),
    )
    op.add_column(
        "candidate_profiles",
        sa.Column("github_url", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "candidate_profiles",
        sa.Column("linkedin_url", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "candidate_profiles",
        sa.Column("portfolio_url", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "candidate_profiles",
        sa.Column("resume_storage_key", sa.String(length=512), nullable=True),
    )

    # ---------------------------------------------------------
    # Consent requests
    # ---------------------------------------------------------

    op.add_column(
        "consent_requests",
        sa.Column("organization_id", sa.Uuid(), nullable=True),
    )
    op.create_index(
        op.f("ix_consent_requests_organization_id"),
        "consent_requests",
        ["organization_id"],
        unique=False,
    )
    if not is_sqlite:
        op.create_foreign_key(
            op.f("fk_consent_requests_organization_id_organizations"),
            "consent_requests",
            "organizations",
            ["organization_id"],
            ["id"],
            ondelete="SET NULL",
        )

    # ---------------------------------------------------------
    # Job matches and skills
    # ---------------------------------------------------------

    op.add_column(
        "job_matches",
        sa.Column(
            "match_details",
            postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite"),
            nullable=True,
        ),
    )
    op.add_column(
        "job_matches",
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.add_column(
        "job_skills",
        sa.Column("minimum_proficiency", skill_proficiency, nullable=True),
    )

    # ---------------------------------------------------------
    # Jobs
    # ---------------------------------------------------------

    op.add_column(
        "jobs",
        sa.Column("experience_min", sa.Integer(), nullable=True),
    )
    op.add_column(
        "jobs",
        sa.Column("experience_max", sa.Integer(), nullable=True),
    )
    op.add_column(
        "jobs",
        sa.Column("application_deadline", sa.Date(), nullable=True),
    )

    # ---------------------------------------------------------
    # Notifications
    # ---------------------------------------------------------

    op.add_column(
        "notifications",
        sa.Column("resource_type", sa.String(length=80), nullable=True),
    )
    op.add_column(
        "notifications",
        sa.Column("resource_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "notifications",
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
    )

    # ---------------------------------------------------------
    # Offers
    # ---------------------------------------------------------

    op.add_column(
        "offers",
        sa.Column("job_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "offers",
        sa.Column("bonus", sa.Numeric(precision=14, scale=2), nullable=False),
    )
    op.add_column(
        "offers",
        sa.Column("equity_value", sa.Numeric(precision=14, scale=2), nullable=True),
    )

    # Change offer number uniqueness from global to organization-scoped.
    op.drop_index(op.f("ix_offers_offer_number"), table_name="offers")
    op.create_index(
        op.f("ix_offers_offer_number"),
        "offers",
        ["offer_number"],
        unique=False,
    )
    op.create_index(
        op.f("ix_offers_job_id"),
        "offers",
        ["job_id"],
        unique=False,
    )
    if not is_sqlite:
        op.create_unique_constraint(
            "uq_offers_org_offer_number",
            "offers",
            ["organization_id", "offer_number"],
        )
        op.create_foreign_key(
            op.f("fk_offers_job_id_jobs"),
            "offers",
            "jobs",
            ["job_id"],
            ["id"],
            ondelete="SET NULL",
        )

    # ---------------------------------------------------------
    # Organizations
    # ---------------------------------------------------------

    op.add_column(
        "organizations",
        sa.Column("industry", sa.String(length=150), nullable=True),
    )
    op.add_column(
        "organizations",
        sa.Column("description", sa.Text(), nullable=True),
    )
    op.add_column(
        "organizations",
        sa.Column("country", sa.String(length=100), nullable=True),
    )
    op.create_index(
        op.f("ix_organizations_industry"),
        "organizations",
        ["industry"],
        unique=False,
    )

    # ---------------------------------------------------------
    # Users
    # ---------------------------------------------------------

    op.add_column(
        "users",
        sa.Column("full_name", sa.String(length=150), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("email_verification_token_hash", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("email_verification_expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("password_reset_token_hash", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("password_reset_expires_at", sa.DateTime(timezone=True), nullable=True),
    )



def downgrade() -> None:
    """Downgrade schema."""
    is_sqlite = op.get_bind().dialect.name == "sqlite"
    # ### commands auto generated by Alembic - please adjust! ###
    op.drop_column('users', 'password_reset_expires_at')
    op.drop_column('users', 'password_reset_token_hash')
    op.drop_column('users', 'email_verification_expires_at')
    op.drop_column('users', 'email_verification_token_hash')
    op.drop_column('users', 'last_login_at')
    op.drop_column('users', 'full_name')
    op.drop_index(op.f('ix_organizations_industry'), table_name='organizations')
    op.drop_column('organizations', 'country')
    op.drop_column('organizations', 'description')
    op.drop_column('organizations', 'industry')
    if not is_sqlite:
        op.drop_constraint(op.f('fk_offers_job_id_jobs'), 'offers', type_='foreignkey')
        op.drop_constraint('uq_offers_org_offer_number', 'offers', type_='unique')
    op.drop_index(op.f('ix_offers_job_id'), table_name='offers')
    op.drop_index(op.f('ix_offers_offer_number'), table_name='offers')
    op.create_index(op.f('ix_offers_offer_number'), 'offers', ['offer_number'], unique=True)
    op.drop_column('offers', 'equity_value')
    op.drop_column('offers', 'bonus')
    op.drop_column('offers', 'job_id')
    op.drop_column('notifications', 'read_at')
    op.drop_column('notifications', 'resource_id')
    op.drop_column('notifications', 'resource_type')
    op.drop_column('jobs', 'application_deadline')
    op.drop_column('jobs', 'experience_max')
    op.drop_column('jobs', 'experience_min')
    op.drop_column('job_skills', 'minimum_proficiency')
    op.drop_column('job_matches', 'updated_at')
    op.drop_column('job_matches', 'match_details')
    if not is_sqlite:
        op.drop_constraint(op.f('fk_consent_requests_organization_id_organizations'), 'consent_requests', type_='foreignkey')
    op.drop_index(op.f('ix_consent_requests_organization_id'), table_name='consent_requests')
    op.drop_column('consent_requests', 'organization_id')
    op.drop_column('candidate_profiles', 'resume_storage_key')
    op.drop_column('candidate_profiles', 'portfolio_url')
    op.drop_column('candidate_profiles', 'linkedin_url')
    op.drop_column('candidate_profiles', 'github_url')
    op.drop_column('candidate_profiles', 'current_company')
    op.drop_column('candidate_profiles', 'experience_years')
    op.drop_index(op.f('ix_verification_reviews_verification_case_id'), table_name='verification_reviews')
    op.drop_index(op.f('ix_verification_reviews_reviewer_id'), table_name='verification_reviews')
    op.drop_index(op.f('ix_verification_reviews_created_at'), table_name='verification_reviews')
    op.drop_table('verification_reviews')
    op.drop_index(op.f('ix_offer_status_history_offer_id'), table_name='offer_status_history')
    op.drop_index(op.f('ix_offer_status_history_created_at'), table_name='offer_status_history')
    op.drop_table('offer_status_history')
    op.drop_index(op.f('ix_blacklist_entries_subject_id'), table_name='blacklist_entries')
    op.drop_index('ix_blacklist_entries_subject', table_name='blacklist_entries')
    op.drop_index(op.f('ix_blacklist_entries_status'), table_name='blacklist_entries')
    op.drop_index(op.f('ix_blacklist_entries_investigation_id'), table_name='blacklist_entries')
    op.drop_table('blacklist_entries')
    postgresql.ENUM(
    name="blacklist_status"
).drop(op.get_bind(), checkfirst=True)
    # ### end Alembic commands ###

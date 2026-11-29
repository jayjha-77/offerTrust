from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType, utc_now
from app.models.enums import EmploymentType, JobStatus, SkillProficiency

if TYPE_CHECKING:
    from app.models.organization import Organization
    from app.models.skill import Skill
    from app.models.user import User


class Job(Base):
    """Job opportunity published by an authorized recruiter for a verified organization."""

    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("salary_min IS NULL OR salary_min >= 0", name="salary_min_nonnegative"),
        CheckConstraint("salary_max IS NULL OR salary_max >= 0", name="salary_max_nonnegative"),
        CheckConstraint(
            "salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max",
            name="salary_range_valid",
        ),
        CheckConstraint("experience_min IS NULL OR experience_min >= 0", name="experience_min_nonnegative"),
        CheckConstraint("experience_max IS NULL OR experience_max >= 0", name="experience_max_nonnegative"),
        CheckConstraint(
            "experience_min IS NULL OR experience_max IS NULL OR experience_min <= experience_max",
            name="experience_range_valid",
        ),
        Index("ix_jobs_status_published", "status", "published_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_by: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    employment_type: Mapped[EmploymentType] = mapped_column(
        SAEnum(EmploymentType, name="employment_type"),
        nullable=False,
    )
    location: Mapped[str | None] = mapped_column(String(150), nullable=True)
    remote_allowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    experience_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    experience_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_min: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    salary_max: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    status: Mapped[JobStatus] = mapped_column(
        SAEnum(JobStatus, name="job_status"),
        default=JobStatus.DRAFT,
        nullable=False,
        index=True,
    )
    application_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now, nullable=False)

    organization: Mapped["Organization"] = relationship(back_populates="jobs")
    creator: Mapped["User"] = relationship(foreign_keys=[created_by])
    skills: Mapped[list["JobSkill"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
    )
    tags: Mapped[list["JobTag"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
    )
    matches: Mapped[list["JobMatch"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
    )


class JobSkill(Base):
    """Required or preferred canonical skill with matching weight for a job."""

    __tablename__ = "job_skills"
    __table_args__ = (
        CheckConstraint("weight > 0", name="weight_positive"),
    )

    job_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        primary_key=True,
    )
    skill_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("skills.id", ondelete="CASCADE"),
        primary_key=True,
    )
    is_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    minimum_proficiency: Mapped[SkillProficiency | None] = mapped_column(
        SAEnum(SkillProficiency, name="skill_proficiency"),
        nullable=True,
    )

    job: Mapped["Job"] = relationship(back_populates="skills")
    skill: Mapped["Skill"] = relationship(back_populates="job_skills")


class JobTag(Base):
    """Normalized hashtag presentation layer generated from canonical job skills & metadata."""

    __tablename__ = "job_tags"
    __table_args__ = (
        UniqueConstraint("job_id", "tag", name="uq_job_tags_job_tag"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    job_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tag: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    is_auto_generated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    job: Mapped["Job"] = relationship(back_populates="tags")


class JobMatch(Base):
    """Precomputed weighted skill-matching score between a job and a candidate."""

    __tablename__ = "job_matches"
    __table_args__ = (
        UniqueConstraint("job_id", "candidate_id", name="uq_job_matches_job_candidate"),
        CheckConstraint("match_score >= 0 AND match_score <= 100", name="match_score_range"),
        Index("ix_job_matches_job_score", "job_id", "match_score"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    job_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    candidate_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    match_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    matched_skills: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    match_details: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now, nullable=False)

    job: Mapped["Job"] = relationship(back_populates="matches")
    candidate: Mapped["User"] = relationship(foreign_keys=[candidate_id])

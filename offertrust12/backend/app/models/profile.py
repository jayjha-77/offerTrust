from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType, utc_now
from app.models.enums import ProfileVisibility, VerificationStatus

if TYPE_CHECKING:
    from app.models.skill import UserSkill, UserTag
    from app.models.user import User


class CandidateProfile(Base):
    """Candidate-specific profile, academic metadata, and visibility preferences."""

    __tablename__ = "candidate_profiles"
    __table_args__ = (
        CheckConstraint(
            "graduation_year IS NULL OR (graduation_year >= 1950 AND graduation_year <= 2100)",
            name="graduation_year_range",
        ),
        CheckConstraint(
            "experience_years >= 0",
            name="experience_years_nonnegative",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    headline: Mapped[str | None] = mapped_column(String(200), nullable=True)
    college_name: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    graduation_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    location: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    experience_years: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_company: Mapped[str | None] = mapped_column(String(200), nullable=True)
    avatar_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    languages: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    tool_stack: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    work_experience: Mapped[list[dict]] = mapped_column(JSONType, default=list, nullable=False)
    projects: Mapped[list[dict]] = mapped_column(JSONType, default=list, nullable=False)
    github_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    linkedin_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    portfolio_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    resume_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    preferred_roles: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    interests: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    profile_visibility: Mapped[ProfileVisibility] = mapped_column(
        SAEnum(ProfileVisibility, name="profile_visibility"),
        default=ProfileVisibility.PUBLIC,
        nullable=False,
    )
    identity_verification_status: Mapped[VerificationStatus] = mapped_column(
        SAEnum(VerificationStatus, name="verification_status"),
        default=VerificationStatus.NOT_SUBMITTED,
        nullable=False,
    )
    student_verification_status: Mapped[VerificationStatus] = mapped_column(
        SAEnum(VerificationStatus, name="verification_status"),
        default=VerificationStatus.NOT_SUBMITTED,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now, nullable=False)

    user: Mapped["User"] = relationship(back_populates="candidate_profile")
    skills: Mapped[list["UserSkill"]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
    )
    tags: Mapped[list["UserTag"]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
    )


class RecruiterProfile(Base):
    """Recruiter-specific profile. Company affiliation lives in organization_members."""

    __tablename__ = "recruiter_profiles"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    designation: Mapped[str | None] = mapped_column(String(150), nullable=True)
    professional_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    location: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)
    avatar_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    languages: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    tool_stack: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    work_experience: Mapped[list[dict]] = mapped_column(JSONType, default=list, nullable=False)
    profile_visibility: Mapped[ProfileVisibility] = mapped_column(
        SAEnum(ProfileVisibility, name="profile_visibility"),
        default=ProfileVisibility.PUBLIC,
        nullable=False,
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        SAEnum(VerificationStatus, name="verification_status"),
        default=VerificationStatus.NOT_SUBMITTED,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now, nullable=False)

    user: Mapped["User"] = relationship(back_populates="recruiter_profile")

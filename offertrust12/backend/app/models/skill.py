from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utc_now
from app.models.enums import SkillProficiency, VerificationStatus

if TYPE_CHECKING:
    from app.models.job import JobSkill
    from app.models.profile import CandidateProfile


class Skill(Base):
    """Canonical dictionary of normalized skills used for matching and tags."""

    __tablename__ = "skills"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)

    aliases: Mapped[list["SkillAlias"]] = relationship(
        back_populates="skill",
        cascade="all, delete-orphan",
    )
    user_skills: Mapped[list["UserSkill"]] = relationship(
        back_populates="skill",
        cascade="all, delete-orphan",
    )
    job_skills: Mapped[list["JobSkill"]] = relationship(
        back_populates="skill",
        cascade="all, delete-orphan",
    )


class SkillAlias(Base):
    """Maps alternative spellings or abbreviations to a canonical skill."""

    __tablename__ = "skill_aliases"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    skill_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    alias: Mapped[str] = mapped_column(String(100), nullable=False)
    normalized_alias: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)

    skill: Mapped["Skill"] = relationship(back_populates="aliases")


class UserSkill(Base):
    """Connects a candidate profile with a canonical skill and proficiency."""

    __tablename__ = "user_skills"
    __table_args__ = (
        CheckConstraint("experience_months >= 0", name="experience_months_nonnegative"),
    )

    profile_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("candidate_profiles.id", ondelete="CASCADE"),
        primary_key=True,
    )
    skill_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("skills.id", ondelete="CASCADE"),
        primary_key=True,
    )
    proficiency: Mapped[SkillProficiency] = mapped_column(
        SAEnum(SkillProficiency, name="skill_proficiency"),
        default=SkillProficiency.INTERMEDIATE,
        nullable=False,
    )
    experience_months: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        SAEnum(VerificationStatus, name="verification_status"),
        default=VerificationStatus.NOT_SUBMITTED,
        nullable=False,
    )
    added_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)

    profile: Mapped["CandidateProfile"] = relationship(back_populates="skills")
    skill: Mapped["Skill"] = relationship(back_populates="user_skills")


class UserTag(Base):
    """Normalized hashtag presentation layer derived from candidate profile & skills."""

    __tablename__ = "user_tags"
    __table_args__ = (
        UniqueConstraint("profile_id", "tag", name="uq_user_tags_profile_tag"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    profile_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("candidate_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tag: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    is_auto_generated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    profile: Mapped["CandidateProfile"] = relationship(back_populates="tags")

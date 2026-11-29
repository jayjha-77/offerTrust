from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType, utc_now
from app.models.enums import (
    VerificationStatus,
    VerificationSubjectType,
    VerificationType,
)

if TYPE_CHECKING:
    from app.models.offer import Offer
    from app.models.organization import Organization
    from app.models.user import User


class VerificationCase(Base):
    """Tracks a single verification workflow for a candidate, recruiter, organization, or offer."""

    __tablename__ = "verification_cases"
    __table_args__ = (
        CheckConstraint(
            "("
            "CASE WHEN candidate_user_id IS NOT NULL THEN 1 ELSE 0 END + "
            "CASE WHEN recruiter_user_id IS NOT NULL THEN 1 ELSE 0 END + "
            "CASE WHEN organization_id IS NOT NULL THEN 1 ELSE 0 END + "
            "CASE WHEN offer_id IS NOT NULL THEN 1 ELSE 0 END"
            ") = 1",
            name="exactly_one_subject",
        ),
        CheckConstraint(
            "reviewer_id IS NULL OR ("
            "(candidate_user_id IS NULL OR reviewer_id != candidate_user_id) AND "
            "(recruiter_user_id IS NULL OR reviewer_id != recruiter_user_id)"
            ")",
            name="no_self_review",
        ),
        Index("ix_verification_cases_type_status", "subject_type", "status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    subject_type: Mapped[VerificationSubjectType] = mapped_column(
        SAEnum(VerificationSubjectType, name="verification_subject_type"),
        nullable=False,
    )
    candidate_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    recruiter_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    organization_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    offer_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("offers.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    verification_type: Mapped[VerificationType] = mapped_column(
        SAEnum(VerificationType, name="verification_type"),
        nullable=False,
    )
    status: Mapped[VerificationStatus] = mapped_column(
        SAEnum(VerificationStatus, name="verification_status"),
        default=VerificationStatus.PENDING,
        nullable=False,
        index=True,
    )
    reviewer_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    automated_checks: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now, nullable=False)

    candidate_user: Mapped["User | None"] = relationship(foreign_keys=[candidate_user_id])
    recruiter_user: Mapped["User | None"] = relationship(foreign_keys=[recruiter_user_id])
    organization: Mapped["Organization | None"] = relationship(
        back_populates="verification_cases",
        foreign_keys=[organization_id],
    )
    offer: Mapped["Offer | None"] = relationship(
        back_populates="verification_cases",
        foreign_keys=[offer_id],
    )
    reviewer: Mapped["User | None"] = relationship(foreign_keys=[reviewer_id])
    evidence: Mapped[list["VerificationEvidence"]] = relationship(
        back_populates="verification_case",
        cascade="all, delete-orphan",
    )
    reviews: Mapped[list["VerificationReview"]] = relationship(
        back_populates="verification_case",
        cascade="all, delete-orphan",
        order_by="VerificationReview.created_at.asc()",
    )


class VerificationEvidence(Base):
    """Private storage reference for supporting evidence attached to a verification case."""

    __tablename__ = "verification_evidence"
    __table_args__ = (
        CheckConstraint("file_size IS NULL OR file_size > 0", name="evidence_file_size_positive"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    verification_case_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("verification_cases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    uploaded_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    evidence_type: Mapped[str] = mapped_column(String(100), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    file_size: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    sha256: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)

    verification_case: Mapped["VerificationCase"] = relationship(back_populates="evidence")
    uploader: Mapped["User | None"] = relationship(foreign_keys=[uploaded_by])


class VerificationReview(Base):
    """Immutable audit log of human reviewer decisions on a verification case."""

    __tablename__ = "verification_reviews"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    verification_case_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("verification_cases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    decision: Mapped[VerificationStatus] = mapped_column(
        SAEnum(VerificationStatus, name="verification_status"),
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False, index=True)

    verification_case: Mapped["VerificationCase"] = relationship(back_populates="reviews")
    reviewer: Mapped["User"] = relationship(foreign_keys=[reviewer_id])

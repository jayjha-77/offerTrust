from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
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
from app.models.enums import (
    DocumentScanStatus,
    OfferEmploymentStatus,
    VerificationStatus,
)

if TYPE_CHECKING:
    from app.models.consent import ConsentRequest
    from app.models.organization import Organization
    from app.models.user import User
    from app.models.verification import VerificationCase


class Offer(Base):
    """Employment offer record with separated verification and employment lifecycles."""

    __tablename__ = "offers"
    __table_args__ = (
        UniqueConstraint("organization_id", "offer_number", name="uq_offers_org_offer_number"),
        CheckConstraint("ctc >= 0", name="ctc_nonnegative"),
        CheckConstraint("fixed_compensation >= 0", name="fixed_comp_nonnegative"),
        CheckConstraint("variable_compensation >= 0", name="variable_comp_nonnegative"),
        CheckConstraint("bonus >= 0", name="bonus_nonnegative"),
        CheckConstraint("equity_value IS NULL OR equity_value >= 0", name="equity_nonnegative"),
        CheckConstraint(
            "fixed_compensation + variable_compensation <= ctc",
            name="comp_breakdown_within_ctc",
        ),
        CheckConstraint(
            "expiry_date IS NULL OR issue_date IS NULL OR expiry_date >= issue_date",
            name="expiry_after_issue",
        ),
        Index("ix_offers_candidate_verification", "candidate_id", "verification_status"),
        Index("ix_offers_org_verification", "organization_id", "verification_status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    candidate_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    created_by: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    job_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jobs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    offer_number: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    job_title: Mapped[str] = mapped_column(String(200), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    ctc: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    fixed_compensation: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    variable_compensation: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), nullable=False
    )
    bonus: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), nullable=False
    )
    equity_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        SAEnum(VerificationStatus, name="verification_status"),
        default=VerificationStatus.NOT_SUBMITTED,
        nullable=False,
        index=True,
    )
    employment_status: Mapped[OfferEmploymentStatus] = mapped_column(
        SAEnum(OfferEmploymentStatus, name="offer_employment_status"),
        default=OfferEmploymentStatus.OFFERED,
        nullable=False,
        index=True,
    )
    is_duplicate_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now, nullable=False)

    candidate: Mapped["User"] = relationship(
        back_populates="offers",
        foreign_keys=[candidate_id],
    )
    creator: Mapped["User"] = relationship(foreign_keys=[created_by])
    organization: Mapped["Organization"] = relationship(back_populates="offers")
    documents: Mapped[list["OfferDocument"]] = relationship(
        back_populates="offer",
        cascade="all, delete-orphan",
    )
    verification_cases: Mapped[list["VerificationCase"]] = relationship(
        back_populates="offer",
        foreign_keys="VerificationCase.offer_id",
        cascade="all, delete-orphan",
    )
    consent_requests: Mapped[list["ConsentRequest"]] = relationship(
        back_populates="offer",
        cascade="all, delete-orphan",
    )
    status_history: Mapped[list["OfferStatusHistory"]] = relationship(
        back_populates="offer",
        cascade="all, delete-orphan",
        order_by="OfferStatusHistory.created_at.asc()",
    )


class OfferDocument(Base):
    """Private object storage reference, SHA-256 fingerprint, and OCR metadata for an offer."""

    __tablename__ = "offer_documents"
    __table_args__ = (
        CheckConstraint("file_size > 0", name="file_size_positive"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    offer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("offers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    uploaded_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    storage_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sha256: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    scan_status: Mapped[DocumentScanStatus] = mapped_column(
        SAEnum(DocumentScanStatus, name="document_scan_status"),
        default=DocumentScanStatus.PENDING,
        nullable=False,
    )
    ocr_extracted_data: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    ocr_processor_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)

    offer: Mapped["Offer"] = relationship(back_populates="documents")
    uploader: Mapped["User | None"] = relationship(foreign_keys=[uploaded_by])


class OfferStatusHistory(Base):
    """Immutable log of verification and employment status transitions on an offer."""

    __tablename__ = "offer_status_history"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    offer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("offers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    changed_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    previous_verification_status: Mapped[VerificationStatus | None] = mapped_column(
        SAEnum(VerificationStatus, name="verification_status"),
        nullable=True,
    )
    new_verification_status: Mapped[VerificationStatus | None] = mapped_column(
        SAEnum(VerificationStatus, name="verification_status"),
        nullable=True,
    )
    previous_employment_status: Mapped[OfferEmploymentStatus | None] = mapped_column(
        SAEnum(OfferEmploymentStatus, name="offer_employment_status"),
        nullable=True,
    )
    new_employment_status: Mapped[OfferEmploymentStatus | None] = mapped_column(
        SAEnum(OfferEmploymentStatus, name="offer_employment_status"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False, index=True)

    offer: Mapped["Offer"] = relationship(back_populates="status_history")
    actor: Mapped["User | None"] = relationship(foreign_keys=[changed_by])

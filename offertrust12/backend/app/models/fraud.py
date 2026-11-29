from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, Uuid
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType, utc_now
from app.models.enums import (
    AppealStatus,
    BlacklistStatus,
    FraudReportStatus,
    FraudTargetType,
    InvestigationDecision,
)

if TYPE_CHECKING:
    from app.models.user import User


class FraudReport(Base):
    """User-submitted allegation of fake offers, impersonation, or misleading claims."""

    __tablename__ = "fraud_reports"
    __table_args__ = (
        Index("ix_fraud_reports_target", "target_type", "target_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    reporter_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    target_type: Mapped[FraudTargetType] = mapped_column(
        SAEnum(FraudTargetType, name="fraud_target_type"),
        nullable=False,
    )
    target_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_metadata: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    status: Mapped[FraudReportStatus] = mapped_column(
        SAEnum(FraudReportStatus, name="fraud_report_status"),
        default=FraudReportStatus.SUBMITTED,
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now, nullable=False)

    reporter: Mapped["User"] = relationship(foreign_keys=[reporter_id])
    investigation: Mapped["Investigation | None"] = relationship(
        back_populates="report",
        uselist=False,
        cascade="all, delete-orphan",
    )


class Investigation(Base):
    """Admin review record evaluating evidence before any blacklist or suspension decision."""

    __tablename__ = "investigations"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    report_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("fraud_reports.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    reviewer_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    decision: Mapped[InvestigationDecision] = mapped_column(
        SAEnum(InvestigationDecision, name="investigation_decision"),
        default=InvestigationDecision.PENDING,
        nullable=False,
    )
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(nullable=True)

    report: Mapped["FraudReport"] = relationship(back_populates="investigation")
    reviewer: Mapped["User | None"] = relationship(foreign_keys=[reviewer_id])
    evidence: Mapped[list["InvestigationEvidence"]] = relationship(
        back_populates="investigation",
        cascade="all, delete-orphan",
    )
    appeals: Mapped[list["Appeal"]] = relationship(
        back_populates="investigation",
        cascade="all, delete-orphan",
    )


class InvestigationEvidence(Base):
    """Evidence artifact collected during a fraud investigation."""

    __tablename__ = "investigation_evidence"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    investigation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("investigations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    submitted_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    evidence_type: Mapped[str] = mapped_column(String(100), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)

    investigation: Mapped["Investigation"] = relationship(back_populates="evidence")
    submitter: Mapped["User | None"] = relationship(foreign_keys=[submitted_by])


class Appeal(Base):
    """Formal appeal against an investigation outcome or blacklist decision."""

    __tablename__ = "appeals"
    __table_args__ = (
        CheckConstraint(
            "reviewed_by IS NULL OR reviewed_by != appellant_id",
            name="no_self_appeal_review",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    investigation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("investigations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    appellant_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_evidence: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    status: Mapped[AppealStatus] = mapped_column(
        SAEnum(AppealStatus, name="appeal_status"),
        default=AppealStatus.PENDING,
        nullable=False,
        index=True,
    )
    reviewed_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(nullable=True)

    investigation: Mapped["Investigation"] = relationship(back_populates="appeals")
    appellant: Mapped["User"] = relationship(foreign_keys=[appellant_id])
    reviewer: Mapped["User | None"] = relationship(foreign_keys=[reviewed_by])


class BlacklistEntry(Base):
    """Evidence-backed blacklist entry linked to a formal investigation and admin approval."""

    __tablename__ = "blacklist_entries"
    __table_args__ = (
        Index("ix_blacklist_entries_subject", "subject_type", "subject_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    subject_type: Mapped[FraudTargetType] = mapped_column(
        SAEnum(FraudTargetType, name="fraud_target_type"),
        nullable=False,
    )
    subject_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    investigation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("investigations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_reference: Mapped[str | None] = mapped_column(String(512), nullable=True)
    approved_by: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[BlacklistStatus] = mapped_column(
        SAEnum(BlacklistStatus, name="blacklist_status"),
        default=BlacklistStatus.ACTIVE,
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(nullable=True)

    investigation: Mapped["Investigation"] = relationship(foreign_keys=[investigation_id])
    approver: Mapped["User"] = relationship(foreign_keys=[approved_by])

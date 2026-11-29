from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, Uuid
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType, utc_now
from app.models.enums import ConsentStatus

if TYPE_CHECKING:
    from app.models.offer import Offer
    from app.models.user import User


class ConsentRequest(Base):
    """Granular, time-limited, revocable permission to view offer compensation details."""

    __tablename__ = "consent_requests"
    __table_args__ = (
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        CheckConstraint("candidate_id != requester_id", name="no_self_consent_request"),
        Index("ix_consent_requests_candidate_status", "candidate_id", "status"),
        Index("ix_consent_requests_requester_offer", "requester_id", "offer_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    offer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("offers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    candidate_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requester_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    organization_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    requested_fields: Mapped[list[str]] = mapped_column(JSONType, nullable=False)
    purpose: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[ConsentStatus] = mapped_column(
        SAEnum(ConsentStatus, name="consent_status"),
        default=ConsentStatus.PENDING,
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(nullable=True)
    rejected_at: Mapped[datetime | None] = mapped_column(nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(nullable=True)

    offer: Mapped["Offer"] = relationship(back_populates="consent_requests")
    candidate: Mapped["User"] = relationship(foreign_keys=[candidate_id])
    requester: Mapped["User"] = relationship(foreign_keys=[requester_id])
    access_logs: Mapped[list["ConsentAccessLog"]] = relationship(
        back_populates="consent_request",
        cascade="all, delete-orphan",
    )


class ConsentAccessLog(Base):
    """Immutable log of every authorized read of consent-gated compensation fields."""

    __tablename__ = "consent_access_logs"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    consent_request_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("consent_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    accessed_by: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    accessed_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False, index=True)
    fields_accessed: Mapped[list[str]] = mapped_column(JSONType, nullable=False)

    consent_request: Mapped["ConsentRequest"] = relationship(back_populates="access_logs")
    accessor: Mapped["User"] = relationship(foreign_keys=[accessed_by])

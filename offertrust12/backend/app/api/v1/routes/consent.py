from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select

from app.core.database import utc_now
from app.core.exceptions import (
    AuthorizationError,
    InvalidStateTransitionError,
    NotFoundError,
)
from app.core.permissions import ActiveUser, DbSession
from app.models.consent import ConsentAccessLog, ConsentRequest
from app.models.enums import (
    ConsentStatus,
    MembershipStatus,
    OrganizationRole,
    UserRole,
    VerificationStatus,
)
from app.models.offer import Offer
from app.models.organization import OrganizationMember
from app.schemas.offer import CompensationResponse

router = APIRouter(tags=["consent"])
ALLOWED_COMPENSATION_FIELDS = {
    "ctc",
    "fixed_compensation",
    "variable_compensation",
    "bonus",
    "equity_value",
    "currency",
}


def _is_expired(expires_at: datetime) -> bool:
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return expires_at <= utc_now()


class ConsentCreate(BaseModel):
    offer_id: UUID
    requested_fields: list[str] = Field(min_length=1)
    purpose: str | None = Field(default=None, max_length=1000)
    expires_in_hours: int = Field(default=168, ge=1, le=720)

    @field_validator("requested_fields")
    @classmethod
    def validate_requested_fields(cls, fields: list[str]) -> list[str]:
        invalid = set(fields) - ALLOWED_COMPENSATION_FIELDS
        if invalid:
            raise ValueError(f"Unsupported compensation fields: {', '.join(sorted(invalid))}")
        if len(fields) != len(set(fields)):
            raise ValueError("Compensation fields must not be repeated.")
        return fields


def _require_active_organization_membership(offer: Offer, user: ActiveUser, db: DbSession) -> None:
    if UserRole.RECRUITER not in {assignment.role for assignment in user.roles}:
        raise AuthorizationError("Only recruiters can request compensation access.")
    membership = db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == offer.organization_id,
            OrganizationMember.user_id == user.id,
            OrganizationMember.organization_role.in_(
                [OrganizationRole.OWNER, OrganizationRole.ORG_ADMIN, OrganizationRole.RECRUITER]
            ),
            OrganizationMember.membership_status == MembershipStatus.ACTIVE,
        )
    )
    if membership is None:
        raise AuthorizationError("You must be an authorized member of the issuing organization.")


def _require_pending_and_unexpired(consent: ConsentRequest, db: DbSession) -> None:
    if consent.status != ConsentStatus.PENDING:
        raise InvalidStateTransitionError("Only pending consent requests can be decided.")
    if _is_expired(consent.expires_at):
        consent.status = ConsentStatus.EXPIRED
        db.commit()
        raise InvalidStateTransitionError("This consent request has expired.")


@router.post("/consent")
def request_consent(req: ConsentCreate, user: ActiveUser, db: DbSession):
    offer = db.get(Offer, req.offer_id)
    if not offer:
        raise NotFoundError("Offer not found.")
    if offer.candidate_id == user.id:
        raise AuthorizationError("Candidates cannot create self-access consent requests.")
    if offer.verification_status != VerificationStatus.VERIFIED:
        raise InvalidStateTransitionError("Compensation access can only be requested for verified offers.")
    _require_active_organization_membership(offer, user, db)
    now = utc_now()
    consent = ConsentRequest(
        offer_id=offer.id,
        candidate_id=offer.candidate_id,
        requester_id=user.id,
        organization_id=offer.organization_id,
        requested_fields=req.requested_fields,
        purpose=req.purpose,
        expires_at=now + timedelta(hours=req.expires_in_hours),
    )
    db.add(consent)
    db.commit()
    db.refresh(consent)
    return consent


@router.get("/consent")
def list_consent(user: ActiveUser, db: DbSession):
    return db.scalars(
        select(ConsentRequest).where(
            (ConsentRequest.candidate_id == user.id) | (ConsentRequest.requester_id == user.id)
        ).order_by(ConsentRequest.created_at.desc())
    ).all()


@router.post("/consent/{consent_id}/approve")
def approve_consent(consent_id: UUID, user: ActiveUser, db: DbSession):
    consent = db.get(ConsentRequest, consent_id)
    if not consent:
        raise NotFoundError("Consent request not found.")
    if consent.candidate_id != user.id:
        raise AuthorizationError("Only the candidate can approve this request.")
    _require_pending_and_unexpired(consent, db)
    consent.status = ConsentStatus.APPROVED
    consent.approved_at = utc_now()
    db.commit()
    db.refresh(consent)
    return consent


@router.post("/consent/{consent_id}/reject")
def reject_consent(consent_id: UUID, user: ActiveUser, db: DbSession):
    consent = db.get(ConsentRequest, consent_id)
    if not consent:
        raise NotFoundError("Consent request not found.")
    if consent.candidate_id != user.id:
        raise AuthorizationError("Only the candidate can reject this request.")
    _require_pending_and_unexpired(consent, db)
    consent.status = ConsentStatus.REJECTED
    consent.rejected_at = utc_now()
    db.commit()
    db.refresh(consent)
    return consent


@router.post("/consent/{consent_id}/revoke")
def revoke_consent(consent_id: UUID, user: ActiveUser, db: DbSession):
    consent = db.get(ConsentRequest, consent_id)
    if not consent:
        raise NotFoundError("Consent request not found.")
    if consent.candidate_id != user.id and consent.requester_id != user.id:
        raise AuthorizationError("You cannot revoke this consent.")
    if consent.status not in {ConsentStatus.PENDING, ConsentStatus.APPROVED}:
        raise InvalidStateTransitionError("Only pending or approved consent can be revoked.")
    consent.status = ConsentStatus.REVOKED
    consent.revoked_at = utc_now()
    db.commit()
    db.refresh(consent)
    return consent


@router.get("/consent/{consent_id}/compensation", response_model=CompensationResponse)
def get_consented_compensation(consent_id: UUID, user: ActiveUser, db: DbSession):
    consent = db.get(ConsentRequest, consent_id)
    if consent is None:
        raise NotFoundError("Consent request not found.")
    if consent.requester_id != user.id:
        raise AuthorizationError("Only the requesting recruiter can view this compensation.")
    if consent.status != ConsentStatus.APPROVED:
        raise AuthorizationError("The candidate has not approved this compensation request.")
    if _is_expired(consent.expires_at):
        consent.status = ConsentStatus.EXPIRED
        db.commit()
        raise AuthorizationError("This compensation permission has expired.")

    offer = db.get(Offer, consent.offer_id)
    if offer is None or offer.verification_status != VerificationStatus.VERIFIED:
        raise InvalidStateTransitionError("Only verified offer compensation can be shared.")
    _require_active_organization_membership(offer, user, db)

    requested_fields = [
        field for field in consent.requested_fields if field in ALLOWED_COMPENSATION_FIELDS
    ]
    shared_values = {
        field: getattr(offer, field)
        for field in requested_fields
        if field != "currency"
    }
    db.add(
        ConsentAccessLog(
            consent_request_id=consent.id,
            accessed_by=user.id,
            fields_accessed=requested_fields,
        )
    )
    db.commit()
    return CompensationResponse(
        offer_id=offer.id,
        currency=offer.currency if "currency" in requested_fields else None,
        consented_fields=requested_fields,
        **shared_values,
    )

"""Verification service: automated checks, duplicate detection, case management."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utc_now
from app.core.exceptions import (
    AuthorizationError,
    InvalidStateTransitionError,
)
from app.models.enums import DocumentScanStatus, UserRole, VerificationStatus
from app.models.offer import OfferDocument
from app.models.user import User
from app.models.verification import (
    VerificationCase,
    VerificationReview,
)

VALID_TRANSITIONS: dict[VerificationStatus, set[VerificationStatus]] = {
    VerificationStatus.NOT_SUBMITTED: {VerificationStatus.PENDING},
    VerificationStatus.PENDING: {
        VerificationStatus.IN_REVIEW,
        VerificationStatus.VERIFIED,
        VerificationStatus.REJECTED,
        VerificationStatus.NEEDS_INFORMATION,
    },
    VerificationStatus.IN_REVIEW: {VerificationStatus.VERIFIED, VerificationStatus.REJECTED, VerificationStatus.NEEDS_INFORMATION},
    VerificationStatus.NEEDS_INFORMATION: {VerificationStatus.IN_REVIEW, VerificationStatus.REJECTED},
    VerificationStatus.VERIFIED: set(),
    VerificationStatus.REJECTED: set(),
    VerificationStatus.EXPIRED: set(),
}


def run_automated_checks(offer_id: UUID, db: Session) -> dict:
    """Run automated checks before human review. Returns check results dict."""
    documents = db.scalars(
        select(OfferDocument).where(OfferDocument.offer_id == offer_id)
    ).all()
    hashes = {document.sha256 for document in documents}
    duplicate_found = bool(
        hashes
        and db.scalar(
            select(OfferDocument.id)
            .where(
                OfferDocument.sha256.in_(hashes),
                OfferDocument.offer_id != offer_id,
            )
            .limit(1)
        )
    )
    return {
        "has_documents": bool(documents),
        "duplicate_document_detected": duplicate_found,
        "ocr_data_extracted": any(document.ocr_extracted_data for document in documents),
        "all_documents_scanned": bool(documents)
        and all(document.scan_status == DocumentScanStatus.CLEAN for document in documents),
    }


def transition_verification(
    case: VerificationCase,
    new_status: VerificationStatus,
    reviewer: User,
    notes: str | None,
    db: Session,
) -> VerificationCase:
    allowed = VALID_TRANSITIONS.get(case.status, set())
    if new_status not in allowed:
        raise InvalidStateTransitionError(
            f"Cannot transition verification from '{case.status.value}' to '{new_status.value}'."
        )
    user_roles = {r.role for r in reviewer.roles}
    if UserRole.ADMIN not in user_roles:
        raise AuthorizationError("Only admins can review verification cases.")
    if reviewer.id in {case.candidate_user_id, case.recruiter_user_id}:
        raise AuthorizationError("A subject cannot review their own verification case.")

    case.status = new_status
    case.reviewer_id = reviewer.id
    case.review_notes = notes
    case.reviewed_at = utc_now()

    # Append immutable review record (decision = new status, reason = notes)
    db.add(VerificationReview(
        verification_case_id=case.id,
        reviewer_id=reviewer.id,
        decision=new_status,
        reason=notes or f"Transitioned to {new_status.value}",
    ))
    return case


def list_cases(db: Session, status: str | None = None, skip: int = 0, limit: int = 20) -> list:
    q = select(VerificationCase)
    if status:
        try:
            q = q.where(VerificationCase.status == VerificationStatus(status.upper()))
        except ValueError:
            pass
    return list(db.scalars(q.offset(skip).limit(limit)).all())

from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.exceptions import (
    AuthorizationError,
    InvalidStateTransitionError,
    NotFoundError,
)
from app.core.permissions import ActiveUser, AdminUser, DbSession
from app.models.audit import AuditLog
from app.models.enums import (
    MembershipStatus,
    NotificationType,
    UserRole,
    VerificationStatus,
    VerificationType,
)
from app.models.notification import Notification
from app.models.offer import Offer, OfferStatusHistory
from app.models.organization import Organization, OrganizationMember
from app.models.profile import CandidateProfile, RecruiterProfile
from app.models.profile_activity import ProfileUpdate
from app.models.verification import VerificationCase
from app.services.verification_service import transition_verification

router = APIRouter(prefix="/verification", tags=["verification"])


class VerificationDecision(BaseModel):
    decision: VerificationStatus
    reason: str = Field(min_length=3)


@router.get("/cases")
def list_cases(
    user: AdminUser,
    db: DbSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
):
    return db.scalars(
        select(VerificationCase)
        .order_by(VerificationCase.submitted_at.desc())
        .offset(skip)
        .limit(limit)
    ).all()


@router.get("/cases/{case_id}")
def get_case(case_id: UUID, user: ActiveUser, db: DbSession):
    case = db.get(VerificationCase, case_id)
    if not case:
        raise NotFoundError("Verification case not found.")
    if UserRole.ADMIN in {assignment.role for assignment in user.roles}:
        return case
    if user.id in {
        case.candidate_user_id,
        case.recruiter_user_id,
        case.reviewer_id,
    }:
        return case
    organization_id = case.organization_id
    if case.offer_id:
        offer = db.get(Offer, case.offer_id)
        organization_id = offer.organization_id if offer else None
    if organization_id:
        membership = db.scalar(
            select(OrganizationMember.id).where(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.user_id == user.id,
                OrganizationMember.membership_status == MembershipStatus.ACTIVE,
            )
        )
        if membership:
            return case
    raise AuthorizationError("You do not have access to this verification case.")


@router.post("/cases/{case_id}/review")
def review_case(case_id: UUID, req: VerificationDecision, user: AdminUser, db: DbSession):
    case = db.get(VerificationCase, case_id)
    if not case:
        raise NotFoundError("Verification case not found.")
    if req.decision not in {
        VerificationStatus.IN_REVIEW,
        VerificationStatus.VERIFIED,
        VerificationStatus.REJECTED,
        VerificationStatus.NEEDS_INFORMATION,
    }:
        raise InvalidStateTransitionError(
            "Reviewer decision must be in_review, verified, rejected, or needs_information."
        )
    transition_verification(case, req.decision, user, req.reason, db)

    subject_type = case.subject_type.value
    if case.offer_id:
        offer = db.get(Offer, case.offer_id)
        previous_status = offer.verification_status
        offer.verification_status = req.decision
        db.add(
            OfferStatusHistory(
                offer_id=offer.id,
                changed_by=user.id,
                previous_verification_status=previous_status,
                new_verification_status=req.decision,
                reason=req.reason,
            )
        )
        recipients = [offer.candidate_id]
        subject_id = offer.id
    elif case.organization_id:
        organization = db.get(Organization, case.organization_id)
        organization.verification_status = req.decision
        recipients = list(
            db.scalars(
                select(OrganizationMember.user_id).where(
                    OrganizationMember.organization_id == organization.id,
                    OrganizationMember.membership_status == MembershipStatus.ACTIVE,
                )
            ).all()
        )
        subject_id = organization.id
    elif case.candidate_user_id:
        profile_update_id = (
            case.automated_checks.get("profile_update_id")
            if case.verification_type == VerificationType.EMPLOYMENT_HISTORY
            and case.automated_checks
            else None
        )
        if profile_update_id:
            profile_update = db.get(ProfileUpdate, UUID(profile_update_id))
            if (
                profile_update is None
                or profile_update.author_id != case.candidate_user_id
                or profile_update.update_type != "internship"
            ):
                raise NotFoundError("Internship update verification target not found.")
            profile_update.verification_status = req.decision
            recipients = [case.candidate_user_id]
            subject_id = profile_update.id
            subject_type = "profile_update"
        else:
            candidate_profile = db.scalar(
                select(CandidateProfile).where(
                    CandidateProfile.user_id == case.candidate_user_id
                )
            )
            if candidate_profile:
                if case.verification_type == VerificationType.STUDENT_IDENTITY:
                    candidate_profile.student_verification_status = req.decision
                else:
                    candidate_profile.identity_verification_status = req.decision
            recipients = [case.candidate_user_id]
            subject_id = case.candidate_user_id
    else:
        recruiter_profile = db.scalar(
            select(RecruiterProfile).where(RecruiterProfile.user_id == case.recruiter_user_id)
        )
        if recruiter_profile:
            recruiter_profile.verification_status = req.decision
        recipients = [case.recruiter_user_id]
        subject_id = case.recruiter_user_id

    for recipient_id in recipients:
        db.add(
            Notification(
                user_id=recipient_id,
                type=NotificationType.VERIFICATION_UPDATE,
                title="Verification status updated",
                message=f"Your {subject_type} verification status is {req.decision.value}.",
                resource_type=subject_type,
                resource_id=subject_id,
            )
        )
    db.add(
        AuditLog(
            actor_id=user.id,
            action="verification.case_reviewed",
            resource_type=subject_type,
            resource_id=subject_id,
            outcome=req.decision.value,
            metadata_json={"case_id": str(case.id), "reason": req.reason},
        )
    )
    db.commit()
    db.refresh(case)
    return case

from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.v1.routes.consent import (
    ConsentCreate,
    approve_consent,
    get_consented_compensation,
    request_consent,
    revoke_consent,
)
from app.api.v1.routes.fraud import (
    FraudReportDecision,
    decide_investigation,
    start_investigation,
)
from app.api.v1.routes.jobs import (
    get_job,
    get_job_matches,
    list_jobs,
    refresh_my_recommendations,
)
from app.api.v1.routes.profiles import get_candidate_profile
from app.api.v1.routes.verification import VerificationDecision, review_case
from app.core.database import Base
from app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    InvalidStateTransitionError,
    NotFoundError,
)
from app.models.audit import AuditLog
from app.models.consent import ConsentAccessLog
from app.models.enums import (
    AccountStatus,
    DocumentScanStatus,
    EmploymentType,
    FraudReportStatus,
    FraudTargetType,
    InvestigationDecision,
    JobStatus,
    MembershipStatus,
    NotificationType,
    OfferEmploymentStatus,
    OrganizationRole,
    ProfileVisibility,
    UserRole,
    VerificationStatus,
    VerificationSubjectType,
    VerificationType,
)
from app.models.fraud import BlacklistEntry, FraudReport
from app.models.job import Job, JobMatch
from app.models.notification import Notification
from app.models.offer import Offer, OfferDocument
from app.models.organization import Organization, OrganizationMember
from app.models.profile import CandidateProfile, RecruiterProfile
from app.models.user import User, UserRoleAssignment
from app.models.verification import VerificationCase, VerificationReview
from app.schemas.offer import OfferCreate, OfferUpdate
from app.services.offer_service import (
    create_offer,
    submit_offer_for_verification,
    update_offer_status,
)


@pytest.fixture()
def db_session(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'critical_workflows.db'}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = test_session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _create_user(db: Session, email: str, role: UserRole) -> User:
    user = User(
        email=email,
        password_hash="not-used-in-this-test",
        email_verified=True,
        account_status=AccountStatus.ACTIVE,
    )
    db.add(user)
    db.flush()
    db.add(UserRoleAssignment(user_id=user.id, role=role))
    db.flush()
    return user


def _add_member(db: Session, organization: Organization, user: User) -> None:
    db.add(
        OrganizationMember(
            organization_id=organization.id,
            user_id=user.id,
            organization_role=OrganizationRole.RECRUITER,
            membership_status=MembershipStatus.ACTIVE,
        )
    )


def test_fraud_report_requires_investigation_before_blacklist(db_session: Session):
    reporter = _create_user(db_session, "reporter@example.test", UserRole.CANDIDATE)
    admin = _create_user(db_session, "fraud.admin@example.test", UserRole.ADMIN)
    organization = Organization(
        legal_name="Reported Legal",
        display_name="Reported Co",
        verification_status=VerificationStatus.VERIFIED,
    )
    db_session.add(organization)
    db_session.flush()
    report = FraudReport(
        reporter_id=reporter.id,
        target_type=FraudTargetType.ORGANIZATION,
        target_id=organization.id,
        reason="Misleading compensation",
        description="The organization has posted compensation details that differ from the evidence.",
    )
    db_session.add(report)
    db_session.commit()

    investigation = start_investigation(report.id, admin, db_session)
    assert investigation.decision == InvestigationDecision.PENDING
    db_session.refresh(report)
    assert report.status == FraudReportStatus.UNDER_INVESTIGATION

    with pytest.raises(InvalidStateTransitionError):
        decide_investigation(
            report.id,
            FraudReportDecision(
                decision=InvestigationDecision.SUSPEND,
                reason="Suspension is not part of this workflow yet.",
            ),
            admin,
            db_session,
        )
    db_session.refresh(investigation)
    assert investigation.closed_at is None

    decide_investigation(
        report.id,
        FraudReportDecision(
            decision=InvestigationDecision.BLACKLIST,
            reason="Verified evidence supports the fraud report.",
        ),
        admin,
        db_session,
    )
    db_session.refresh(report)
    assert report.status == FraudReportStatus.RESOLVED_SUBSTANTIATED
    blacklist = db_session.scalar(
        select(BlacklistEntry).where(
            BlacklistEntry.subject_type == FraudTargetType.ORGANIZATION,
            BlacklistEntry.subject_id == organization.id,
        )
    )
    assert blacklist is not None
    db_session.refresh(organization)
    assert organization.is_blacklisted is True


def test_offer_number_is_rejected_case_insensitively_for_the_same_org(db_session: Session):
    candidate = _create_user(db_session, "duplicate.candidate@example.test", UserRole.CANDIDATE)
    recruiter = _create_user(db_session, "duplicate.recruiter@example.test", UserRole.RECRUITER)
    organization = Organization(
        legal_name="Duplicate Test Legal",
        display_name="Duplicate Test Co",
        verification_status=VerificationStatus.VERIFIED,
    )
    db_session.add(organization)
    db_session.flush()
    _add_member(db_session, organization, recruiter)

    request = OfferCreate(
        candidate_id=candidate.id,
        organization_id=organization.id,
        offer_number=" OT-DUP-001 ",
        job_title="Engineer",
        ctc=Decimal(1200000),
        fixed_compensation=Decimal(1000000),
        variable_compensation=Decimal(200000),
    )
    created_offer = create_offer(request, candidate, db_session)
    assert created_offer.offer_number == "OT-DUP-001"

    request.offer_number = "ot-dup-001"
    with pytest.raises(ConflictError):
        create_offer(request, candidate, db_session)


def test_compensation_requires_org_consent_and_logs_limited_access(db_session: Session):
    candidate = _create_user(db_session, "candidate@example.test", UserRole.CANDIDATE)
    recruiter = _create_user(db_session, "recruiter@example.test", UserRole.RECRUITER)
    outsider = _create_user(db_session, "outsider@example.test", UserRole.RECRUITER)
    organization = Organization(
        legal_name="Example Legal",
        display_name="Example Co",
        verification_status=VerificationStatus.VERIFIED,
    )
    db_session.add(organization)
    db_session.flush()
    _add_member(db_session, organization, recruiter)
    offer = Offer(
        candidate_id=candidate.id,
        organization_id=organization.id,
        created_by=recruiter.id,
        offer_number="OT-TEST-CONSENT-01",
        job_title="Engineer",
        ctc=Decimal(1200000),
        fixed_compensation=Decimal(1000000),
        variable_compensation=Decimal(200000),
        verification_status=VerificationStatus.VERIFIED,
    )
    db_session.add(offer)
    db_session.commit()

    request = ConsentCreate(
        offer_id=offer.id,
        requested_fields=["ctc"],
        purpose="Candidate-approved compensation check",
    )
    with pytest.raises(AuthorizationError):
        request_consent(request, outsider, db_session)

    consent = request_consent(request, recruiter, db_session)
    approve_consent(consent.id, candidate, db_session)
    result = get_consented_compensation(consent.id, recruiter, db_session)

    assert result.ctc == Decimal("1200000.00")
    assert result.fixed_compensation is None
    assert result.currency is None
    assert result.consented_fields == ["ctc"]
    access_log = db_session.scalar(
        select(ConsentAccessLog).where(ConsentAccessLog.consent_request_id == consent.id)
    )
    assert access_log is not None
    assert access_log.fields_accessed == ["ctc"]

    revoke_consent(consent.id, candidate, db_session)
    with pytest.raises(AuthorizationError):
        get_consented_compensation(consent.id, recruiter, db_session)

    currency_consent = request_consent(
        ConsentCreate(offer_id=offer.id, requested_fields=["currency"]),
        recruiter,
        db_session,
    )
    approve_consent(currency_consent.id, candidate, db_session)
    currency_result = get_consented_compensation(
        currency_consent.id, recruiter, db_session
    )
    assert currency_result.ctc is None
    assert currency_result.currency == offer.currency


def test_offer_submission_creates_review_case_and_enforces_candidate_statuses(db_session: Session):
    candidate = _create_user(db_session, "offer.candidate@example.test", UserRole.CANDIDATE)
    organization = Organization(legal_name="Sample Legal", display_name="Sample Co")
    db_session.add(organization)
    db_session.flush()
    offer = Offer(
        candidate_id=candidate.id,
        organization_id=organization.id,
        created_by=candidate.id,
        offer_number="OT-TEST-WORKFLOW-01",
        job_title="Analyst",
        ctc=Decimal(900000),
        fixed_compensation=Decimal(800000),
        variable_compensation=Decimal(100000),
    )
    db_session.add(offer)
    db_session.flush()
    assert offer.verification_status == VerificationStatus.NOT_SUBMITTED
    db_session.add(
        OfferDocument(
            offer_id=offer.id,
            uploaded_by=candidate.id,
            storage_key=f"offers/{uuid4()}.pdf",
            sha256="a" * 64,
            mime_type="application/pdf",
            file_size=20,
            scan_status=DocumentScanStatus.PENDING,
        )
    )
    db_session.commit()

    updated_offer = submit_offer_for_verification(offer.id, candidate, db_session)
    case = db_session.scalar(
        select(VerificationCase).where(VerificationCase.offer_id == offer.id)
    )

    assert updated_offer.verification_status == VerificationStatus.PENDING
    assert case is not None
    assert case.automated_checks["has_documents"] is True
    assert case.automated_checks["all_documents_scanned"] is False

    accepted_offer = update_offer_status(
        offer.id,
        OfferUpdate(employment_status="accepted"),
        candidate,
        db_session,
    )
    assert accepted_offer.employment_status == OfferEmploymentStatus.ACCEPTED
    with pytest.raises(InvalidStateTransitionError):
        update_offer_status(
            offer.id,
            OfferUpdate(employment_status="declined"),
            candidate,
            db_session,
        )


def test_public_jobs_hide_unverified_and_draft_roles_and_protect_matches(db_session: Session):
    candidate = _create_user(db_session, "job.candidate@example.test", UserRole.CANDIDATE)
    recruiter = _create_user(db_session, "job.recruiter@example.test", UserRole.RECRUITER)
    other_recruiter = _create_user(db_session, "other.recruiter@example.test", UserRole.RECRUITER)
    verified_org = Organization(
        legal_name="Verified Legal",
        display_name="Verified Co",
        verification_status=VerificationStatus.VERIFIED,
    )
    pending_org = Organization(
        legal_name="Pending Legal",
        display_name="Pending Co",
        verification_status=VerificationStatus.PENDING,
    )
    db_session.add_all([verified_org, pending_org])
    db_session.flush()
    _add_member(db_session, verified_org, recruiter)

    published_job = Job(
        organization_id=verified_org.id,
        created_by=recruiter.id,
        title="Published Role",
        description="A published example role",
        employment_type=EmploymentType.FULL_TIME,
        status=JobStatus.PUBLISHED,
    )
    pending_org_job = Job(
        organization_id=pending_org.id,
        created_by=other_recruiter.id,
        title="Pending Organization Role",
        description="A pending example role",
        employment_type=EmploymentType.FULL_TIME,
        status=JobStatus.PUBLISHED,
    )
    draft_job = Job(
        organization_id=verified_org.id,
        created_by=recruiter.id,
        title="Draft Role",
        description="A draft example role",
        employment_type=EmploymentType.FULL_TIME,
        status=JobStatus.DRAFT,
    )
    db_session.add_all([published_job, pending_org_job, draft_job])
    db_session.flush()
    db_session.add(
        JobMatch(
            job_id=published_job.id,
            candidate_id=candidate.id,
            match_score=Decimal(75),
            matched_skills=["python"],
        )
    )
    db_session.commit()

    response = list_jobs(db_session, skip=0, limit=20)

    assert [job.title for job in response.items] == ["Published Role"]
    with pytest.raises(NotFoundError):
        get_job(draft_job.id, db_session)
    with pytest.raises(AuthorizationError):
        get_job_matches(published_job.id, other_recruiter, db_session, limit=10)
    assert len(get_job_matches(published_job.id, recruiter, db_session, limit=10)) == 1


def test_recommendations_exclude_unverified_organizations(db_session, monkeypatch):
    candidate = _create_user(db_session, "recommend.candidate@example.test", UserRole.CANDIDATE)
    verified_org = Organization(
        legal_name="Public Legal",
        display_name="Public Co",
        verification_status=VerificationStatus.VERIFIED,
    )
    pending_org = Organization(
        legal_name="Unverified Legal",
        display_name="Unverified Co",
        verification_status=VerificationStatus.PENDING,
    )
    db_session.add_all([verified_org, pending_org])
    db_session.flush()
    visible_job = Job(
        organization_id=verified_org.id,
        created_by=candidate.id,
        title="Visible Role",
        description="A published example role",
        employment_type=EmploymentType.FULL_TIME,
        status=JobStatus.PUBLISHED,
    )
    hidden_job = Job(
        organization_id=pending_org.id,
        created_by=candidate.id,
        title="Hidden Role",
        description="A published role at an unverified organization",
        employment_type=EmploymentType.FULL_TIME,
        status=JobStatus.PUBLISHED,
    )
    db_session.add_all([visible_job, hidden_job])
    db_session.commit()

    def matching_job(job_id, candidate_id, db):
        return SimpleNamespace(
            job_id=job_id,
            candidate_id=candidate_id,
            score=Decimal(75),
            matched_skills=[],
            details={},
        )

    monkeypatch.setattr(
        "app.api.v1.routes.jobs.matching_service.compute_match",
        matching_job,
    )

    recommendations = refresh_my_recommendations(candidate, db_session)

    assert [item.job_id for item in recommendations] == [visible_job.id]


def test_verified_only_candidate_profiles_require_verified_recruiter(db_session: Session):
    candidate = _create_user(db_session, "private.candidate@example.test", UserRole.CANDIDATE)
    recruiter = _create_user(db_session, "unverified.recruiter@example.test", UserRole.RECRUITER)
    candidate_profile = CandidateProfile(
        user_id=candidate.id,
        full_name="Private Candidate",
        profile_visibility=ProfileVisibility.VERIFIED_ONLY,
    )
    recruiter_profile = RecruiterProfile(
        user_id=recruiter.id,
        full_name="Recruiter",
        verification_status=VerificationStatus.PENDING,
    )
    db_session.add_all([candidate_profile, recruiter_profile])
    db_session.commit()

    with pytest.raises(NotFoundError):
        get_candidate_profile(candidate.id, recruiter, db_session)

    recruiter_profile.verification_status = VerificationStatus.VERIFIED
    db_session.commit()
    assert get_candidate_profile(candidate.id, recruiter, db_session).user_id == candidate.id

    candidate_profile.profile_visibility = ProfileVisibility.PRIVATE
    db_session.commit()
    with pytest.raises(NotFoundError):
        get_candidate_profile(candidate.id, recruiter, db_session)
    assert get_candidate_profile(candidate.id, candidate, db_session).user_id == candidate.id


def test_admin_offer_review_updates_offer_and_writes_audit_records(db_session: Session):
    candidate = _create_user(db_session, "review.candidate@example.test", UserRole.CANDIDATE)
    admin = _create_user(db_session, "review.admin@example.test", UserRole.ADMIN)
    organization = Organization(legal_name="Review Legal", display_name="Review Co")
    db_session.add(organization)
    db_session.flush()
    offer = Offer(
        candidate_id=candidate.id,
        organization_id=organization.id,
        created_by=candidate.id,
        offer_number="OT-TEST-REVIEW-01",
        job_title="Engineer",
        ctc=Decimal(1000000),
        fixed_compensation=Decimal(1000000),
        variable_compensation=Decimal(0),
        verification_status=VerificationStatus.PENDING,
    )
    db_session.add(offer)
    db_session.flush()
    case = VerificationCase(
        subject_type=VerificationSubjectType.OFFER,
        verification_type=VerificationType.OFFER_DOCUMENT,
        offer_id=offer.id,
        status=VerificationStatus.PENDING,
    )
    db_session.add(case)
    db_session.commit()

    reviewed = review_case(
        case.id,
        VerificationDecision(decision=VerificationStatus.VERIFIED, reason="Issuer confirmed."),
        admin,
        db_session,
    )

    assert reviewed.status == VerificationStatus.VERIFIED
    assert db_session.get(Offer, offer.id).verification_status == VerificationStatus.VERIFIED
    assert db_session.scalar(
        select(VerificationReview).where(VerificationReview.verification_case_id == case.id)
    ).decision == VerificationStatus.VERIFIED
    assert db_session.scalar(
        select(AuditLog).where(AuditLog.resource_id == offer.id)
    ).action == "verification.case_reviewed"
    assert db_session.scalar(
        select(Notification).where(
            Notification.user_id == candidate.id,
            Notification.type == NotificationType.VERIFICATION_UPDATE,
        )
    ) is not None

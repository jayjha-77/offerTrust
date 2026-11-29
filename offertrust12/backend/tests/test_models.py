from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.main import app
from app.models import (
    AccountStatus,
    Appeal,
    AppealStatus,
    AuditLog,
    Base,
    CandidateProfile,
    ConsentAccessLog,
    ConsentRequest,
    ConsentStatus,
    DocumentScanStatus,
    EmploymentType,
    FraudReport,
    FraudReportStatus,
    FraudTargetType,
    Investigation,
    InvestigationDecision,
    InvestigationEvidence,
    Job,
    JobMatch,
    JobSkill,
    JobStatus,
    JobTag,
    MembershipStatus,
    Notification,
    NotificationType,
    Offer,
    OfferDocument,
    OfferEmploymentStatus,
    Organization,
    OrganizationMember,
    OrganizationRole,
    ProfileVisibility,
    RecruiterProfile,
    RefreshToken,
    Skill,
    SkillAlias,
    SkillProficiency,
    User,
    UserRole,
    UserRoleAssignment,
    UserSkill,
    UserTag,
    VerificationCase,
    VerificationEvidence,
    VerificationStatus,
    VerificationSubjectType,
    VerificationType,
)

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture()
def db_session(tmp_path: Path):
    """Provide an isolated SQLite session with foreign key and check constraints active."""
    db_path = tmp_path / "test_offertrust.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_conn, _connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_alembic_upgrade_downgrade_roundtrip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Verify the initial Alembic migration upgrades, downgrades, and re-upgrades cleanly."""
    db_path = tmp_path / "alembic_roundtrip.db"
    db_url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")
    engine = create_engine(db_url)
    tables_after_upgrade = set(inspect(engine).get_table_names())
    expected_tables = {
        "alembic_version",
        "users",
        "user_roles",
        "refresh_tokens",
        "candidate_profiles",
        "recruiter_profiles",
        "organizations",
        "organization_members",
        "verification_cases",
        "verification_evidence",
        "skills",
        "skill_aliases",
        "user_skills",
        "user_tags",
        "jobs",
        "job_applications",
        "job_skills",
        "job_tags",
        "job_matches",
        "offers",
        "offer_documents",
        "consent_requests",
        "consent_access_logs",
        "fraud_reports",
        "investigations",
        "investigation_evidence",
        "appeals",
        "notifications",
        "audit_logs",
        "user_preferences",
        "profile_updates",
        "user_follows",
    }
    assert expected_tables.issubset(tables_after_upgrade)
    profile_update_columns = {
        column["name"] for column in inspect(engine).get_columns("profile_updates")
    }
    assert {
        "metadata_json",
        "media_storage_key",
        "media_type",
        "verification_status",
    }.issubset(profile_update_columns)
    candidate_profile_columns = {
        column["name"] for column in inspect(engine).get_columns("candidate_profiles")
    }
    assert {"avatar_storage_key", "projects"}.issubset(candidate_profile_columns)

    command.downgrade(alembic_cfg, "base")
    tables_after_downgrade = set(inspect(engine).get_table_names())
    assert tables_after_downgrade == {"alembic_version"}

    command.upgrade(alembic_cfg, "head")
    tables_after_reupgrade = set(inspect(engine).get_table_names())
    assert expected_tables.issubset(tables_after_reupgrade)
    engine.dispose()


def test_health_endpoint():
    """Verify FastAPI app initializes and responds on /api/v1/health."""
    client = TestClient(app)
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "offertrust-api"}


def test_milestone_1_core_entities_and_relationships(db_session: Session):
    """Create candidate, recruiter, org, membership, and verification case and query relations."""
    admin_user = User(
        email="admin@offertrust.in",
        password_hash="argon2id$hashed",
        email_verified=True,
        account_status=AccountStatus.ACTIVE,
    )
    candidate_user = User(
        email="ananya@college.edu.in",
        password_hash="argon2id$hashed",
        email_verified=True,
        account_status=AccountStatus.ACTIVE,
    )
    recruiter_user = User(
        email="hr@acme.in",
        password_hash="argon2id$hashed",
        email_verified=True,
        account_status=AccountStatus.ACTIVE,
    )
    db_session.add_all([admin_user, candidate_user, recruiter_user])
    db_session.flush()

    db_session.add_all(
        [
            UserRoleAssignment(user_id=admin_user.id, role=UserRole.ADMIN),
            UserRoleAssignment(user_id=candidate_user.id, role=UserRole.CANDIDATE),
            UserRoleAssignment(user_id=recruiter_user.id, role=UserRole.RECRUITER),
        ]
    )

    candidate_profile = CandidateProfile(
        user_id=candidate_user.id,
        full_name="Ananya Sharma",
        headline="Python Backend Developer",
        college_name="NIT Trichy",
        graduation_year=2026,
        location="Bengaluru",
        preferred_roles=["Backend Intern", "Python Developer"],
        interests=["Backend Development"],
        profile_visibility=ProfileVisibility.PUBLIC,
    )
    recruiter_profile = RecruiterProfile(
        user_id=recruiter_user.id,
        full_name="Rohan Verma",
        designation="Technical Recruiter",
    )
    organization = Organization(
        legal_name="Acme Technologies Pvt Ltd",
        display_name="Acme Tech",
        website="https://acme.in",
        official_email_domain="acme.in",
        cin="U72900KA2020PTC123456",
        verification_status=VerificationStatus.VERIFIED,
    )
    db_session.add_all([candidate_profile, recruiter_profile, organization])
    db_session.flush()

    membership = OrganizationMember(
        organization_id=organization.id,
        user_id=recruiter_user.id,
        organization_role=OrganizationRole.RECRUITER,
        membership_status=MembershipStatus.ACTIVE,
        authorized_by=admin_user.id,
        joined_at=datetime.now(UTC),
    )
    verification_case = VerificationCase(
        subject_type=VerificationSubjectType.CANDIDATE,
        candidate_user_id=candidate_user.id,
        verification_type=VerificationType.STUDENT_IDENTITY,
        status=VerificationStatus.IN_REVIEW,
        reviewer_id=admin_user.id,
        automated_checks={"email_domain_valid": True},
    )
    db_session.add_all([membership, verification_case])
    db_session.flush()

    evidence = VerificationEvidence(
        verification_case_id=verification_case.id,
        uploaded_by=candidate_user.id,
        evidence_type="student_id_card",
        storage_key=f"evidence/{uuid4()}.pdf",
        original_filename="student_id.pdf",
        mime_type="application/pdf",
        file_size=102400,
        sha256="a" * 64,
    )
    db_session.add(evidence)
    db_session.commit()

    fetched_org = db_session.scalar(
        select(Organization).where(Organization.id == organization.id)
    )
    assert fetched_org is not None
    assert len(fetched_org.members) == 1
    assert fetched_org.members[0].user.recruiter_profile.full_name == "Rohan Verma"

    fetched_candidate = db_session.scalar(
        select(User).where(User.id == candidate_user.id)
    )
    assert fetched_candidate is not None
    assert fetched_candidate.candidate_profile.college_name == "NIT Trichy"
    assert [r.role for r in fetched_candidate.roles] == [UserRole.CANDIDATE]

    fetched_case = db_session.scalar(
        select(VerificationCase).where(VerificationCase.id == verification_case.id)
    )
    assert fetched_case is not None
    assert fetched_case.candidate_user.email == "ananya@college.edu.in"
    assert len(fetched_case.evidence) == 1


def test_recruitment_offer_consent_and_fraud_models(db_session: Session):
    """Exercise jobs, skills, offers, consent logs, fraud investigations, and audit logs."""
    now = datetime.now(UTC)
    candidate = User(email="cand@example.com", password_hash="hash", account_status=AccountStatus.ACTIVE)
    recruiter = User(email="rec@company.com", password_hash="hash", account_status=AccountStatus.ACTIVE)
    admin = User(email="mod@offertrust.in", password_hash="hash", account_status=AccountStatus.ACTIVE)
    db_session.add_all([candidate, recruiter, admin])
    db_session.flush()

    cand_profile = CandidateProfile(user_id=candidate.id, full_name="Priya Nair")
    org = Organization(legal_name="Beta Corp", display_name="Beta")
    db_session.add_all([cand_profile, org])
    db_session.flush()

    skill = Skill(name="FastAPI", normalized_name="fastapi", category="Backend")
    db_session.add(skill)
    db_session.flush()

    alias = SkillAlias(skill_id=skill.id, alias="Fast API", normalized_alias="fast api")
    user_skill = UserSkill(
        profile_id=cand_profile.id,
        skill_id=skill.id,
        proficiency=SkillProficiency.ADVANCED,
        experience_months=18,
    )
    user_tag = UserTag(profile_id=cand_profile.id, tag="#fastapi")
    job = Job(
        organization_id=org.id,
        created_by=recruiter.id,
        title="Backend Intern",
        description="Build APIs",
        employment_type=EmploymentType.INTERNSHIP,
        status=JobStatus.PUBLISHED,
        salary_min=Decimal("25000.00"),
        salary_max=Decimal("40000.00"),
    )
    db_session.add_all([alias, user_skill, user_tag, job])
    db_session.flush()

    db_session.add_all(
        [
            JobSkill(job_id=job.id, skill_id=skill.id, is_required=True, weight=5.0),
            JobTag(job_id=job.id, tag="#fastapi"),
            JobMatch(
                job_id=job.id,
                candidate_id=candidate.id,
                match_score=Decimal("100.00"),
                matched_skills=["fastapi"],
            ),
        ]
    )

    offer = Offer(
        candidate_id=candidate.id,
        organization_id=org.id,
        created_by=recruiter.id,
        offer_number="OT-2026-BETA-00001",
        job_title="Backend Intern",
        currency="INR",
        ctc=Decimal("1200000.00"),
        fixed_compensation=Decimal("1000000.00"),
        variable_compensation=Decimal("200000.00"),
        issue_date=date(2026, 11, 1),
        expiry_date=date(2026, 12, 1),
        verification_status=VerificationStatus.VERIFIED,
        employment_status=OfferEmploymentStatus.ACCEPTED,
    )
    db_session.add(offer)
    db_session.flush()

    offer_doc = OfferDocument(
        offer_id=offer.id,
        uploaded_by=candidate.id,
        storage_key=f"offers/{uuid4()}.pdf",
        sha256="b" * 64,
        mime_type="application/pdf",
        file_size=204800,
        scan_status=DocumentScanStatus.CLEAN,
        ocr_extracted_data={"company": "Beta Corp", "ctc": "1200000"},
        ocr_processor_version="tesseract-v1",
    )
    consent = ConsentRequest(
        offer_id=offer.id,
        candidate_id=candidate.id,
        requester_id=recruiter.id,
        requested_fields=["ctc", "fixed_compensation"],
        purpose="Compensation verification",
        status=ConsentStatus.APPROVED,
        created_at=now,
        expires_at=now + timedelta(days=7),
        approved_at=now,
    )
    db_session.add_all([offer_doc, consent])
    db_session.flush()

    access_log = ConsentAccessLog(
        consent_request_id=consent.id,
        accessed_by=recruiter.id,
        fields_accessed=["ctc"],
    )
    report = FraudReport(
        reporter_id=recruiter.id,
        target_type=FraudTargetType.OFFER,
        target_id=offer.id,
        reason="Suspected alteration",
        description="Offer number format mismatch",
        status=FraudReportStatus.UNDER_INVESTIGATION,
    )
    db_session.add_all([access_log, report])
    db_session.flush()

    investigation = Investigation(
        report_id=report.id,
        reviewer_id=admin.id,
        decision=InvestigationDecision.NO_ACTION,
        decision_reason="Confirmed authentic by organization",
    )
    db_session.add(investigation)
    db_session.flush()

    inv_evidence = InvestigationEvidence(
        investigation_id=investigation.id,
        submitted_by=admin.id,
        evidence_type="issuer_confirmation_email",
        storage_key=f"inv/{uuid4()}.eml",
        sha256="c" * 64,
    )
    appeal = Appeal(
        investigation_id=investigation.id,
        appellant_id=candidate.id,
        explanation="Original offer verified",
        status=AppealStatus.APPROVED,
        reviewed_by=admin.id,
    )
    notif = Notification(
        user_id=candidate.id,
        type=NotificationType.OFFER_UPDATE,
        title="Offer Verified",
        message="Your Beta Corp offer is verified.",
    )
    audit = AuditLog(
        actor_id=admin.id,
        action="offer.verified",
        resource_type="offer",
        resource_id=offer.id,
        outcome="success",
    )
    token = RefreshToken(
        user_id=candidate.id,
        token_hash="sha256-refresh-token",
        expires_at=now + timedelta(days=7),
    )
    db_session.add_all([inv_evidence, appeal, notif, audit, token])
    db_session.commit()

    assert len(offer.documents) == 1
    assert len(consent.access_logs) == 1
    assert report.investigation.decision == InvestigationDecision.NO_ACTION


def test_database_constraints_enforced(db_session: Session):
    """Ensure unique and check constraints reject invalid data at the database level."""
    u1 = User(email="dup@example.com", password_hash="h1")
    u2 = User(email="dup@example.com", password_hash="h2")
    db_session.add(u1)
    db_session.flush()
    db_session.add(u2)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    user = User(email="user1@example.com", password_hash="h1")
    org = Organization(legal_name="Org 1", display_name="Org 1")
    db_session.add_all([user, org])
    db_session.flush()

    # VerificationCase with 0 subjects must fail exactly_one_subject check constraint
    bad_case = VerificationCase(
        subject_type=VerificationSubjectType.CANDIDATE,
        verification_type=VerificationType.EMAIL_OTP,
    )
    db_session.add(bad_case)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # VerificationCase with self-review must fail no_self_review check constraint
    user = User(email="user2@example.com", password_hash="h1")
    db_session.add(user)
    db_session.flush()
    self_review_case = VerificationCase(
        subject_type=VerificationSubjectType.CANDIDATE,
        candidate_user_id=user.id,
        reviewer_id=user.id,
        verification_type=VerificationType.STUDENT_IDENTITY,
    )
    db_session.add(self_review_case)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Offer with fixed + variable > ctc must fail comp_breakdown_within_ctc
    cand = User(email="cand2@example.com", password_hash="h1")
    rec = User(email="rec2@example.com", password_hash="h1")
    org2 = Organization(legal_name="Org 2", display_name="Org 2")
    db_session.add_all([cand, rec, org2])
    db_session.flush()

    bad_offer = Offer(
        candidate_id=cand.id,
        organization_id=org2.id,
        created_by=rec.id,
        offer_number="OT-BAD-1",
        job_title="SWE",
        ctc=Decimal("100000.00"),
        fixed_compensation=Decimal("80000.00"),
        variable_compensation=Decimal("30000.00"),
    )
    db_session.add(bad_offer)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
